"""Metric queries over the six published gold tables."""

from datetime import timedelta


COUNTRIES = """
SELECT c.country_code, c.country_name
FROM dim_country c
WHERE c.country_code IN (SELECT DISTINCT country_code FROM mart_songs_weekly)
ORDER BY c.country_name
"""

MONTHS = """
SELECT DISTINCT CAST(DATE_TRUNC('month', week_start) AS DATE) AS month
FROM mart_songs_weekly ORDER BY month
"""

COHORT_DATES = "SELECT MIN(release_date), MAX(release_date) FROM mart_song_chart_lifespan"


def _credited_artist_scope(identifiers, column="s.artist_uris"):
    if identifiers is None:
        return "TRUE", []
    if not identifiers:
        return "FALSE", []
    return (
        f"list_has_any(string_split(COALESCE({column}, ''), '|'), ?)",
        [list(identifiers)],
    )


def _song_origin_scope(identifiers, song_id):
    scope, parameters = _credited_artist_scope(identifiers, "origin_song.artist_uris")
    if identifiers is None or not identifiers:
        return scope, parameters
    return (
        "EXISTS (SELECT 1 FROM dim_song origin_song "
        f"WHERE origin_song.song_id = {song_id} AND {scope})",
        parameters,
    )


def artists(search, estonian_artist_uris=None):
    scope = ""
    parameters = [search]
    if estonian_artist_uris is not None:
        scope = " AND list_contains(?, artist_uri)"
        parameters.append(list(estonian_artist_uris))
    return (
        "SELECT artist_uri, artist_name FROM dim_artist "
        f"WHERE artist_name ILIKE '%' || ? || '%' {scope} "
        "ORDER BY artist_name, artist_uri LIMIT 40",
        tuple(parameters),
    )


def labels(country):
    return (
        "SELECT DISTINCT label FROM mart_songs_weekly "
        "WHERE country_code = ? AND label IS NOT NULL ORDER BY label",
        (country,),
    )


def weeks(country, breakout=False):
    extra = " AND is_prev_week_complete" if breakout else ""
    country_scope = "country_code = ?"
    parameters = (country,)
    if country is None:
        country_scope = "country_code <> 'global'" if breakout else "TRUE"
        parameters = ()
    return (
        "SELECT DISTINCT week_start FROM mart_songs_weekly "
        f"WHERE {country_scope} AND is_complete_week{extra} ORDER BY week_start",
        parameters,
    )


def song_scope(country, start, end, label=None, artist=None, estonian_artist_uris=None):
    clauses = [
        "w.country_code = ?", "w.week_start BETWEEN ? AND ?", "w.is_complete_week",
    ]
    parameters = [country, start, end]
    if label is not None:
        clauses.append("w.label = ?")
        parameters.append(label)
    if artist is not None:
        clauses.append("list_contains(string_split(COALESCE(s.artist_uris, ''), '|'), ?)")
        parameters.append(artist)
    if estonian_artist_uris is not None:
        if estonian_artist_uris:
            clauses.append("list_has_any(string_split(COALESCE(s.artist_uris, ''), '|'), ?)")
            parameters.append(list(estonian_artist_uris))
        else:
            clauses.append("FALSE")
    return " AND ".join(clauses), parameters


def market_artists(country, week, label=None, estonian_artist_uris=None):
    scope, parameters = song_scope(country, week, week, label, estonian_artist_uris=estonian_artist_uris)
    artist_scope = ""
    if estonian_artist_uris is not None:
        artist_scope = "AND list_contains(?, a.artist_uri)"
        parameters.append(list(estonian_artist_uris))
    return (
        f"""
        SELECT DISTINCT a.artist_uri, a.artist_name
        FROM mart_songs_weekly w
        JOIN dim_song s USING (song_id)
        CROSS JOIN UNNEST(string_split(s.artist_uris, '|')) AS credits(credited_uri)
        JOIN dim_artist a ON a.artist_uri = credits.credited_uri
        WHERE {scope} AND a.artist_name IS NOT NULL {artist_scope}
        ORDER BY LOWER(a.artist_name), a.artist_uri
        """,
        parameters,
    )


def market_trend(country, start, end, label=None, artist=None, estonian_artist_uris=None):
    scope, parameters = song_scope(country, start, end, label, artist, estonian_artist_uris)
    return (
        "SELECT w.week_start, SUM(w.weekly_streams) AS chart_streams, "
        "COUNT(DISTINCT w.song_id) AS charted_songs "
        "FROM mart_songs_weekly w JOIN dim_song s USING (song_id) "
        f"WHERE {scope} GROUP BY w.week_start ORDER BY w.week_start",
        tuple(parameters),
    )


def top_songs(country, week, label=None, artist=None, limit=10, estonian_artist_uris=None):
    scope, parameters = song_scope(country, week, week, label, artist, estonian_artist_uris)
    return (
        "SELECT w.week_start, w.streams_rank_in_week AS market_stream_rank, "
        "s.song_id, s.track_name, s.artist_names, "
        "NULLIF(SPLIT_PART(s.artist_uris, '|', 1), '') AS primary_artist_uri, "
        "COALESCE(a.artist_name, s.artist_names, 'Unknown artist') AS primary_artist_name, "
        "w.label, w.weekly_streams, w.prev_week_streams, "
        "w.best_rank, w.stream_growth_pct_wow "
        "FROM mart_songs_weekly w JOIN dim_song s USING (song_id) "
        "LEFT JOIN dim_artist a ON a.artist_uri = NULLIF(SPLIT_PART(s.artist_uris, '|', 1), '') "
        f"WHERE {scope} ORDER BY w.weekly_streams DESC, w.song_id LIMIT ?",
        tuple(parameters + [limit]),
    )


def market_summary(country, week, label=None, artist=None, estonian_artist_uris=None):
    return market_trend(
        country, week - timedelta(days=7), week, label, artist, estonian_artist_uris,
    )


def breakouts(country, week, minimum_streams=0, limit=20, estonian_artist_uris=None):
    scope, parameters = _credited_artist_scope(estonian_artist_uris)
    country_scope = "w.country_code = ? AND " if country is not None else ""
    country_parameters = [country] if country is not None else []
    return (
        "SELECT w.week_start, c.country_name, s.song_id, s.track_name, s.artist_names, "
        "NULLIF(SPLIT_PART(s.artist_uris, '|', 1), '') AS primary_artist_uri, "
        "COALESCE(a.artist_name, s.artist_names, 'Unknown artist') AS primary_artist_name, "
        "w.prev_week_best_rank, w.best_rank, w.prev_week_streams, "
        "w.weekly_streams, w.stream_gain_wow, w.stream_growth_pct_wow "
        "FROM mart_songs_weekly w JOIN dim_song s USING (song_id) "
        "JOIN dim_country c USING (country_code) "
        "LEFT JOIN dim_artist a ON a.artist_uri = NULLIF(SPLIT_PART(s.artist_uris, '|', 1), '') "
        f"WHERE {country_scope}w.country_code <> 'global' "
        "AND w.week_start = ? AND w.is_complete_week AND w.is_prev_week_complete "
        f"AND w.was_outside_top_n_prev_week AND w.weekly_streams >= ? AND {scope} "
        "ORDER BY w.stream_gain_wow DESC, w.song_id LIMIT ?",
        tuple(country_parameters + [week, minimum_streams] + parameters + [limit]),
    )


def artist_reach(artist, start, end, countries=(), complete=True, estonian_artist_uris=None):
    clauses = ["p.artist_uri = ?", "p.week_start BETWEEN ? AND ?"]
    parameters = [artist, start, end]
    if complete:
        clauses.append("p.is_complete_week")
    if countries:
        clauses.append("p.country_code IN (" + ", ".join("?" for _ in countries) + ")")
        parameters.extend(countries)
    if estonian_artist_uris is not None:
        clauses.append("list_contains(?, p.artist_uri)")
        parameters.append(list(estonian_artist_uris))
    return (
        "WITH available AS ("
        "SELECT country_code, COUNT(DISTINCT week_start) AS available_weeks "
        "FROM mart_artist_country_weekly_presence "
        "WHERE week_start BETWEEN ? AND ? "
        + ("AND is_complete_week " if complete else "")
        + "GROUP BY country_code) "
        "SELECT p.country_code, c.country_name, SUM(p.chart_days) AS chart_days, "
        "MIN(p.best_rank) AS best_rank, "
        "ROUND(SUM(p.rank_sum) / SUM(p.chart_days), 1) AS avg_rank, "
        "SUM(p.presence_points) AS presence_points, "
        "COUNT(DISTINCT p.week_start) AS charted_weeks, "
        "MAX(a.available_weeks) AS available_weeks, "
        "ROUND(100.0 * COUNT(DISTINCT p.week_start) / "
        "NULLIF(MAX(a.available_weeks), 0), 1) AS charted_week_pct, "
        "ROUND(SUM(p.presence_points) / NULLIF(SUM(p.chart_days), 0), 1) "
        "AS avg_presence_points_per_chart_day, "
        "ROUND(SUM(p.presence_points) / NULLIF(MAX(a.available_weeks), 0), 1) "
        "AS avg_presence_points_per_week "
        "FROM mart_artist_country_weekly_presence p "
        "JOIN dim_country c USING (country_code) "
        "JOIN available a USING (country_code) "
        f"WHERE {' AND '.join(clauses)} GROUP BY p.country_code, c.country_name "
        "ORDER BY presence_points DESC, c.country_name",
        tuple([start, end] + parameters),
    )


def _artist_presence_scope(start, end, countries, complete, estonian_artist_uris, artist=None):
    clauses = ["p.week_start BETWEEN ? AND ?", "p.country_code <> 'global'"]
    parameters = [start, end]
    if artist is not None:
        clauses.append("p.artist_uri = ?")
        parameters.append(artist)
    if complete:
        clauses.append("p.is_complete_week")
    if countries:
        clauses.append("p.country_code IN (" + ", ".join("?" for _ in countries) + ")")
        parameters.extend(countries)
    if estonian_artist_uris is not None:
        clauses.append("list_contains(?, p.artist_uri)")
        parameters.append(list(estonian_artist_uris))
    return " AND ".join(clauses), parameters


def artist_reach_trend(
    artist, start, end, countries=(), complete=True, estonian_artist_uris=None,
):
    scope, parameters = _artist_presence_scope(
        start, end, countries, complete, estonian_artist_uris, artist,
    )
    return (
        "SELECT p.week_start, SUM(p.presence_points) AS presence_points, "
        "SUM(p.chart_days) AS chart_days, "
        "ROUND(SUM(p.rank_sum) / NULLIF(SUM(p.chart_days), 0), 1) AS avg_rank, "
        "COUNT(DISTINCT p.country_code) AS country_count "
        "FROM mart_artist_country_weekly_presence p "
        "JOIN dim_country c USING (country_code) "
        f"WHERE {scope} GROUP BY p.week_start ORDER BY p.week_start",
        tuple(parameters),
    )


def _credited_song_reach_scope(start, end, estonian_artist_uris, countries, complete):
    identifiers = () if estonian_artist_uris is None else estonian_artist_uris
    origin_scope, origin_parameters = _credited_artist_scope(identifiers)
    clauses = ["w.week_start BETWEEN ? AND ?", "w.country_code <> 'global'", origin_scope]
    parameters = [start, end] + origin_parameters
    if complete:
        clauses.append("w.is_complete_week")
    if countries:
        clauses.append("w.country_code IN (" + ", ".join("?" for _ in countries) + ")")
        parameters.extend(countries)
    return (
        """
        WITH eligible AS (
            SELECT DISTINCT w.week_start, w.country_code, w.song_id, w.weekly_streams
            FROM mart_songs_weekly w JOIN dim_song s USING (song_id)
            JOIN dim_country c USING (country_code)
            WHERE """ + " AND ".join(clauses) + """
        ), credits AS (
            SELECT e.*, credit.artist_uri
            FROM eligible e JOIN dim_song s USING (song_id)
            CROSS JOIN UNNEST(
                LIST_DISTINCT(STRING_SPLIT(COALESCE(s.artist_uris, ''), '|'))
            ) credit(artist_uri)
            WHERE list_contains(?, credit.artist_uri)
        )
        """,
        parameters + [list(identifiers)],
    )


def estonian_song_reach(start, end, estonian_artist_uris, countries=(), complete=True):
    common, parameters = _credited_song_reach_scope(
        start, end, estonian_artist_uris, countries, complete,
    )
    return (
        common + """
        , artist_totals AS (
            SELECT artist_uri, SUM(weekly_streams) AS streams,
                   SUM(CASE WHEN country_code = 'ee' THEN weekly_streams ELSE 0 END)
                       AS estonia_streams,
                   SUM(CASE WHEN country_code <> 'ee' THEN weekly_streams ELSE 0 END)
                       AS foreign_streams,
                   COUNT(DISTINCT country_code) AS country_count,
                   COUNT(DISTINCT country_code) FILTER (WHERE country_code <> 'ee')
                       AS foreign_country_count,
                   COUNT(DISTINCT song_id) AS song_count
            FROM credits GROUP BY artist_uri
        ), country_totals AS (
            SELECT artist_uri, country_code, SUM(weekly_streams) AS streams
            FROM credits GROUP BY artist_uri, country_code
        ), ranked AS (
            SELECT *,
                   ROW_NUMBER() OVER (
                       PARTITION BY artist_uri ORDER BY streams DESC, country_code
                   ) AS country_order,
                   ROW_NUMBER() OVER (
                       PARTITION BY artist_uri, country_code = 'ee'
                       ORDER BY streams DESC, country_code
                   ) AS region_order
            FROM country_totals
        ), leaders AS (
            SELECT r.artist_uri,
                   MAX(CASE WHEN r.country_order = 1 THEN c.country_name END)
                       AS strongest_country,
                   MAX(CASE WHEN r.country_order = 1 THEN r.country_code END)
                       AS strongest_country_code,
                   MAX(CASE WHEN r.country_code <> 'ee' AND r.region_order = 1
                            THEN c.country_name END) AS strongest_foreign_country,
                   MAX(CASE WHEN r.country_code <> 'ee' AND r.region_order = 1
                            THEN r.country_code END) AS strongest_foreign_country_code
            FROM ranked r JOIN dim_country c USING (country_code)
            GROUP BY r.artist_uri
        )
        SELECT t.artist_uri, COALESCE(a.artist_name, t.artist_uri) AS artist_name,
               t.streams, t.estonia_streams, t.foreign_streams,
               COALESCE(ROUND(100.0 * t.foreign_streams / NULLIF(t.streams, 0), 1), 0)
                   AS foreign_share_pct,
               t.country_count, t.foreign_country_count, t.song_count,
               l.strongest_country, l.strongest_country_code,
               l.strongest_foreign_country, l.strongest_foreign_country_code
        FROM artist_totals t JOIN leaders l USING (artist_uri)
        LEFT JOIN dim_artist a USING (artist_uri)
        ORDER BY t.foreign_streams DESC, t.streams DESC, artist_name, t.artist_uri
        """,
        tuple(parameters),
    )


def song_reach_countries(start, end, estonian_artist_uris, countries=(), complete=True):
    common, parameters = _credited_song_reach_scope(
        start, end, estonian_artist_uris, countries, complete,
    )
    return (
        common + """
        , country_totals AS (
            SELECT country_code, SUM(weekly_streams) AS streams,
                   COUNT(DISTINCT song_id) AS song_count,
                   COUNT(DISTINCT week_start) AS observed_weeks
            FROM eligible GROUP BY country_code
        ), artist_totals AS (
            SELECT country_code, COUNT(DISTINCT artist_uri) AS artist_count
            FROM credits GROUP BY country_code
        )
        SELECT t.country_code, c.country_name, t.streams, t.song_count,
               a.artist_count, t.observed_weeks
        FROM country_totals t JOIN dim_country c USING (country_code)
        JOIN artist_totals a USING (country_code)
        ORDER BY t.streams DESC, c.country_name
        """,
        tuple(parameters),
    )


def label_consistency(start, end, label=None, limit=20, estonian_artist_uris=None):
    label_filter = " AND f.label_key = LOWER(?)" if label is not None else ""
    origin_scope, origin_parameters = _song_origin_scope(estonian_artist_uris, "f.song_id")
    parameters = origin_parameters + [start, end, start, end, start, end]
    if label is not None:
        parameters.append(label)
    parameters.append(limit)
    return (
        """
        WITH first_hit AS (
            SELECT song_id, LOWER(label) AS label_key, label,
                   CAST(DATE_TRUNC('month', week_start) AS DATE) AS hit_month
            FROM mart_songs_weekly WHERE best_rank <= 10 AND label IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY song_id ORDER BY week_start, best_rank
            ) = 1
        ), scoped_hit AS (
            SELECT f.* FROM first_hit f WHERE """ + origin_scope + """
        ), period AS (
            SELECT COUNT(DISTINCT DATE_TRUNC('month', week_start)) AS months_in_period
            FROM mart_songs_weekly
            WHERE DATE_TRUNC('month', week_start) BETWEEN ? AND ?
        ), artist_hits AS (
            SELECT f.label_key, a.artist_name, COUNT(DISTINCT f.song_id) AS hit_songs
            FROM scoped_hit f
            JOIN dim_song s USING (song_id)
            CROSS JOIN UNNEST(STRING_SPLIT(COALESCE(s.artist_uris, ''), '|')) u(artist_uri)
            JOIN dim_artist a ON a.artist_uri = u.artist_uri
            WHERE f.hit_month BETWEEN ? AND ?
            GROUP BY f.label_key, a.artist_name
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY f.label_key ORDER BY hit_songs DESC, a.artist_name
            ) <= 5
        ), examples AS (
            SELECT label_key, STRING_AGG(artist_name, ', ' ORDER BY hit_songs DESC, artist_name)
                   AS artist_examples
            FROM artist_hits GROUP BY label_key
        )
        SELECT MODE(f.label) AS label_name, COUNT(*) AS hit_songs,
               COUNT(DISTINCT f.hit_month) AS months_with_new_hit,
               p.months_in_period,
               ROUND(100.0 * COUNT(DISTINCT f.hit_month) /
                     NULLIF(p.months_in_period, 0), 1) AS pct_months_with_new_hit,
               COALESCE(MAX(e.artist_examples), '') AS artist_examples
        FROM scoped_hit f CROSS JOIN period p
        LEFT JOIN examples e USING (label_key)
        WHERE f.hit_month BETWEEN ? AND ?
        """ + label_filter + """
        GROUP BY f.label_key, p.months_in_period
        ORDER BY months_with_new_hit DESC, hit_songs DESC, f.label_key LIMIT ?
        """,
        tuple(parameters),
    )


def label_hit_months(start, end, label=None, limit=15, estonian_artist_uris=None):
    selected_sql, selected_parameters = label_consistency(
        start, end, label, limit, estonian_artist_uris,
    )
    origin_scope, origin_parameters = _song_origin_scope(estonian_artist_uris, "f.song_id")
    return (
        "WITH selected_labels AS (" + selected_sql + """
        ), first_hit AS (
            SELECT song_id, LOWER(label) AS label_key,
                   CAST(DATE_TRUNC('month', week_start) AS DATE) AS hit_month
            FROM mart_songs_weekly WHERE best_rank <= 10 AND label IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY song_id ORDER BY week_start, best_rank
            ) = 1
        ), scoped_hit AS (
            SELECT f.* FROM first_hit f WHERE """ + origin_scope + """
        ), period AS (
            SELECT DISTINCT CAST(DATE_TRUNC('month', week_start) AS DATE) AS month
            FROM mart_songs_weekly
            WHERE DATE_TRUNC('month', week_start) BETWEEN ? AND ?
        ), monthly_hits AS (
            SELECT label_key, hit_month, COUNT(*) AS hit_songs
            FROM scoped_hit GROUP BY label_key, hit_month
        )
        SELECT s.label_name, p.month, COALESCE(h.hit_songs, 0) AS hit_songs,
               s.artist_examples
        FROM selected_labels s CROSS JOIN period p
        LEFT JOIN monthly_hits h
          ON h.label_key = LOWER(s.label_name) AND h.hit_month = p.month
        ORDER BY s.months_with_new_hit DESC, s.hit_songs DESC, LOWER(s.label_name), p.month
        """,
        selected_parameters + tuple(origin_parameters) + (start, end),
    )


def lifespan(start, end, countries, minimum_songs=0, completed=True, estonian_artist_uris=None):
    scope, parameters = _lifespan_scope(start, end, countries, completed, estonian_artist_uris)
    return (
        "SELECT c.country_name, COUNT(*) AS songs, "
        "MEDIAN(l.chart_days) AS median_chart_days, "
        "MEDIAN(l.days_release_to_exit) AS median_days_release_to_exit, "
        "MEDIAN(l.days_release_to_entry) AS median_days_release_to_entry, "
        "ROUND(AVG(l.chart_days), 1) AS avg_chart_days "
        "FROM mart_song_chart_lifespan l JOIN dim_country c USING (country_code) "
        f"WHERE {scope} "
        "GROUP BY c.country_name HAVING COUNT(*) >= ? "
        "ORDER BY median_chart_days DESC, c.country_name",
        parameters + (minimum_songs,),
    )


def _lifespan_scope(start, end, countries, completed=False, estonian_artist_uris=None):
    clauses = ["l.release_date BETWEEN ? AND ?"]
    parameters = [start, end]
    if countries:
        clauses.append("l.country_code IN (" + ", ".join("?" for _ in countries) + ")")
        parameters.extend(countries)
    else:
        clauses.append("FALSE")
    if completed:
        clauses.append("NOT l.is_still_charting")
    origin_scope, origin_parameters = _song_origin_scope(estonian_artist_uris, "l.song_id")
    clauses.append(origin_scope)
    parameters.extend(origin_parameters)
    return " AND ".join(clauses), tuple(parameters)


def lifespan_cohort(start, end, countries, estonian_artist_uris=None):
    """Count completed and active histories in the selected release cohort."""
    scope, parameters = _lifespan_scope(start, end, countries, estonian_artist_uris=estonian_artist_uris)
    return (
        "SELECT l.country_code, c.country_name, COUNT(*) AS songs, "
        "COUNT(*) FILTER (WHERE NOT l.is_still_charting) AS completed_songs, "
        "COUNT(*) FILTER (WHERE l.is_still_charting) AS active_songs, "
        "ROUND(100.0 * COUNT(*) FILTER (WHERE l.is_still_charting) / "
        "NULLIF(COUNT(*), 0), 1) AS pct_still_charting "
        "FROM mart_song_chart_lifespan l JOIN dim_country c USING (country_code) "
        f"WHERE {scope} GROUP BY l.country_code, c.country_name ORDER BY c.country_name",
        parameters,
    )


def lifespan_distribution(start, end, countries, completed=True, estonian_artist_uris=None):
    """Group actual chart days by country, duration, and chart status."""
    scope, parameters = _lifespan_scope(start, end, countries, completed, estonian_artist_uris)
    return (
        """
        WITH durations AS (
            SELECT c.country_name, l.is_still_charting,
                   CASE
                       WHEN l.chart_days = 1 THEN '1 day'
                       WHEN l.chart_days <= 7 THEN '2–7 days'
                       WHEN l.chart_days <= 14 THEN '8–14 days'
                       WHEN l.chart_days <= 30 THEN '15–30 days'
                       WHEN l.chart_days <= 90 THEN '31–90 days'
                       ELSE '91+ days'
                   END AS chart_day_band,
                   CASE
                       WHEN l.chart_days = 1 THEN 1
                       WHEN l.chart_days <= 7 THEN 2
                       WHEN l.chart_days <= 14 THEN 3
                       WHEN l.chart_days <= 30 THEN 4
                       WHEN l.chart_days <= 90 THEN 5
                       ELSE 6
                   END AS band_order
            FROM mart_song_chart_lifespan l JOIN dim_country c USING (country_code)
            WHERE """ + scope + """
        )
        SELECT country_name, chart_day_band, band_order, is_still_charting,
               CASE WHEN is_still_charting THEN 'Active at last observation'
                    ELSE 'Completed chart history' END AS chart_status,
               COUNT(*) AS songs,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (
                   PARTITION BY country_name
               ), 1) AS pct_songs
        FROM durations
        GROUP BY country_name, chart_day_band, band_order, is_still_charting
        ORDER BY country_name, band_order, is_still_charting
        """,
        parameters,
    )


def lifespan_songs(start, end, countries, completed=True, limit=20, estonian_artist_uris=None):
    """Return the songs with the most observed chart days."""
    scope, parameters = _lifespan_scope(start, end, countries, completed, estonian_artist_uris)
    return (
        "SELECT l.country_code, c.country_name, l.song_id, s.track_name, s.artist_names, "
        "l.release_date, l.first_chart_date, l.last_chart_date, l.chart_days, "
        "l.days_release_to_entry, l.days_release_to_exit, l.is_still_charting "
        "FROM mart_song_chart_lifespan l JOIN dim_country c USING (country_code) "
        "JOIN dim_song s USING (song_id) "
        f"WHERE {scope} ORDER BY l.chart_days DESC, l.song_id, l.country_code LIMIT ?",
        parameters + (limit,),
    )
