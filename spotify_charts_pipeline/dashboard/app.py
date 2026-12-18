"""Explore validated Spotify chart metrics."""

import os
from datetime import date, timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import queries
from artist_scope import ArtistScopeUnavailable, estonian_artist_uris
from artwork import enrich_tracks
from presentation import country_flag, metric_table, song_chart
from refresh import RefreshUnavailable, refresh_status, request_refresh
from snapshots import SnapshotUnavailable, current_snapshot, query


REPOSITORY = "https://github.com/Nohka/dataeng_spotify"
README = REPOSITORY + "/blob/main/README.md"
POSTER_DATASET_VERSION = "185"
ALL_COUNTRIES = "__all_countries__"
ALL_ARTISTS = "__all_artists__"
ASSETS = Path(__file__).with_name("assets")
SECTIONS = {
    "Market overview": ["Market overview"],
    "Discovery & reach": ["Breakouts", "Artist reach"],
    "Labels & lifespan": ["Label consistency", "Chart lifespan"],
}

st.set_page_config(page_title="Spotify Charts", page_icon="🎵", layout="wide")
st.html(ASSETS / "dashboard.css")


@st.cache_data(ttl=300, max_entries=96, show_spinner=False)
def cached_query(directory, sql, parameters=()):
    return query(directory, sql, parameters)


def dates(frame, column):
    return [pd.Timestamp(value).date() for value in frame[column]]


def scoped_title(title, artist_origin):
    return f"{title} · Estonian artists" if artist_origin is not None else title


def reset_country_for_estonian_scope():
    if st.session_state["estonian_artists_only"]:
        for view in ("Market overview", "Breakouts"):
            key = f"filter:{view}:country"
            if key in st.session_state and st.session_state[key] != ALL_COUNTRIES:
                st.session_state[key] = "ee"


def spotify_credit():
    icon = (ASSETS / "spotify-icon.svg").read_text()
    st.html(
        '<div class="spotify-credit">' + icon
        + "<span>Artwork from Spotify · Select a song bar or Spotify link to open the original item.</span></div>"
    )


def track_hero(row):
    with st.container(border=True, key="market-track"):
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            with st.container(width=48):
                if row.get("image"):
                    st.image(row["image"], width=48)
                else:
                    st.markdown("### ♪")
            with st.container(width="stretch"):
                st.subheader(f"#1 · {row['track_name']}")
                st.caption(str(row["artist_names"]).replace("|", " · "))
                prior = row.get("prev_week_streams")
                previous = "Previous week unavailable" if pd.isna(prior) else f"previous week {int(prior):,}"
                source = f"[Spotify ↗]({row['spotify_url']}) · " if row.get("spotify_url") else ""
                st.caption(f"{source}{int(row['weekly_streams']):,} streams · {previous}")


def detail_table(frame, columns, filename, *, artist_rows=False, progress=(), title="Details and CSV download"):
    with st.expander(title):
        metric_table(frame, columns, filename, artist_rows=artist_rows, progress=progress)


@st.fragment(run_every="15s")
def refresh_controls(published_at=None):
    st.markdown("**Source update**")
    try:
        status = refresh_status()
    except RefreshUnavailable:
        st.info("Source updates are unavailable.")
        st.button(
            "Update from Kaggle", disabled=True,
            width="stretch",
        )
        st.caption("The current validated snapshot remains available.")
        return
    active = status.get("active", False)
    run = status.get("run") or {}
    stage = run.get("stage")
    if active:
        with st.status("Pipeline run in progress", expanded=False, state="running"):
            st.write("The current results remain available until the update succeeds.")
            active_dags = sorted({item["dag_id"] for item in status.get("active_runs", [])})
            if active_dags:
                st.write("Active DAGs: " + ", ".join(active_dags))
    elif stage == "success":
        st.success("Source update complete.")
        requested_at = run.get("requested_at")
        newer_results = not published_at or not requested_at or pd.Timestamp(published_at) < pd.Timestamp(requested_at)
        if newer_results:
            if st.button("Load latest results", key="load_latest_results", width="stretch"):
                st.rerun()
        else:
            st.caption("The latest results are loaded.")
    elif stage == "failed":
        st.error("Source update failed. The previous snapshot remains available.")
    if run.get("dataset_version"):
        st.caption(f"Last requested Kaggle version: {run['dataset_version']}")
    cooldown = int(status.get("cooldown_seconds", 0))
    if cooldown and not active:
        minutes = (cooldown + 59) // 60
        hours, minutes = divmod(minutes, 60)
        remaining = f"{hours} h {minutes} min" if hours else f"{minutes} min"
        st.caption(f"Next update available in {remaining}.")
    if st.button(
        "Update from Kaggle", type="primary",
        disabled=not status.get("can_refresh", False),
        width="stretch",
    ):
        try:
            request_refresh()
        except RefreshUnavailable as error:
            st.error(str(error))
        else:
            st.rerun()
    st.markdown(
        "- The update downloads the latest Kaggle version.\n"
        "- Ingestion, dbt tests, and publication must all succeed.\n"
        "- The current snapshot remains available during the update."
    )


def main():
    root = os.environ.get(
        "DASHBOARD_DATA_DIR", str(Path(__file__).resolve().parents[1] / "data/dashboard")
    )
    try:
        directory, metadata = current_snapshot(root)
    except SnapshotUnavailable as error:
        st.title("Spotify Charts")
        st.info(str(error))
        st.caption("The dashboard will show data after the next successful pipeline publication.")
        with st.popover("Data updates"):
            refresh_controls()
        return
    observed = date.fromisoformat(metadata["latest_chart_date"])
    built = metadata["dbt_generated_at"].replace("T", " ")[:19]
    version = metadata.get("dataset_version")
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        with st.container(width="stretch", horizontal=True, vertical_alignment="center", gap="small"):
            st.title(
                "Spotify Charts · Estonian artists"
                if st.session_state.get("estonian_artists_only", False) else "Spotify Charts",
                width="content",
            )
            st.caption(
                f"Data through {observed:%d %b %Y} · Kaggle {version or 'version unavailable'}"
                f" · Poster: v{POSTER_DATASET_VERSION}"
            )
        with st.container(
            width=270, border=True, key="artist-scope",
            horizontal=True, vertical_alignment="center", gap="small",
        ):
            only_estonian = st.toggle(
                "🇪🇪 Only Estonian artists", key="estonian_artists_only",
                on_change=reset_country_for_estonian_scope,
                help=(
                    "Use the verified artist list in all views. Song views include collaborations. "
                    "Switching on resets single-country market and breakout filters to Estonia."
                ),
            )
        with st.popover("Data updates", width="content"):
            st.markdown(
                "**Displayed snapshot**\n\n"
                f"- **Chart date:** {observed:%d %b %Y}\n"
                f"- **Kaggle version:** {version or 'Unavailable'}\n"
                f"- **dbt build:** {built} UTC\n"
                f"- **dbt tests:** {metadata['dbt_test_count']} passed\n"
                f"- **Analysis start:** {metadata.get('analysis_start_date', 'Unavailable')}"
            )
            st.caption(
                f"The poster and submitted CSVs use Kaggle version {POSTER_DATASET_VERSION} and fixed filters. "
                "Other versions or filters can give different results."
            )
            st.divider()
            refresh_controls(metadata.get("published_at"))
        st.link_button("GitHub", REPOSITORY)
        st.link_button("README", README)
    artist_origin = None
    if only_estonian:
        try:
            artist_origin = estonian_artist_uris()
        except ArtistScopeUnavailable as error:
            st.info(str(error))
            return
    age = (date.today() - observed).days
    if age > 7:
        st.warning(
            f"The latest chart observation is {age} days old. "
            "Open “Data updates” to request the latest source data."
        )
    # Preserve filters when their analysis tab is inactive.
    active_views = SECTIONS[st.session_state.get("section", "Market overview")]
    for key in list(st.session_state):
        if key.startswith("filter:") and key.split(":")[1] not in active_views:
            st.session_state[key] = st.session_state[key]
    tabs = st.tabs(list(SECTIONS), key="section", on_change="rerun")
    for section, tab in zip(SECTIONS, tabs):
        if tab.open:
            with tab:
                views = SECTIONS[section]
                slots = [st] if len(views) == 1 else st.columns([1.08, 1], gap="small")
                for view, slot in zip(views, slots):
                    key = "analysis-" + view.lower().replace(" ", "-")
                    with slot.container(border=len(views) > 1, key=key):
                        if len(views) > 1:
                            st.subheader(scoped_title(view, artist_origin))
                        render_view(view, directory, metadata, artist_origin, compact=len(views) > 1)


def render_view(view, directory, metadata, artist_origin=None, compact=False):
    def filter_key(name):
        return f"filter:{view}:{name}"

    def fetch(spec):
        sql, parameters = (spec, ()) if isinstance(spec, str) else spec
        return cached_query(str(directory), sql, tuple(parameters))

    countries = fetch(queries.COUNTRIES)
    names = dict(zip(countries.country_code, countries.country_name))
    codes = list(names)

    def country_picker(include_global=True, target=st, all_countries=False):
        options = codes if include_global else [code for code in codes if code != "global"]
        if all_countries:
            options = [ALL_COUNTRIES] + options
        default = options.index("ee") if "ee" in options else 0
        key = filter_key("country")
        if key in st.session_state and st.session_state[key] not in options:
            st.session_state[key] = options[default]
        selected = target.selectbox(
            "Country", options, index=default,
            format_func=lambda value: "All countries" if value == ALL_COUNTRIES else f"{country_flag(value)} {names[value]}",
            key=key,
        )
        return None if selected == ALL_COUNTRIES else selected

    def week_picker(country, breakout=False, target=st):
        options = dates(fetch(queries.weeks(country, breakout)), "week_start")
        if not options:
            st.info("No complete chart weeks match this country.")
            return None
        return target.selectbox(
            "Week", options, index=len(options) - 1,
            format_func=lambda value: value.strftime("%d %b %Y"),
            key=filter_key("week"),
        )

    def artist_picker(target=st, choice_target=None):
        search = target.text_input(
            "Artist search", value="säm" if artist_origin is not None else "Taylor Swift",
            placeholder="Search by artist name",
            key=filter_key("artist_search"),
        )
        matches = fetch(queries.artists(search.strip(), estonian_artist_uris=artist_origin))
        if matches.empty:
            target.info("No artists match this search and artist scope.")
            return "__no_artist__"
        artist_names = dict(zip(matches.artist_uri, matches.artist_name))
        return (choice_target or target).selectbox(
            "Artist", list(artist_names),
            key=filter_key("artist"),
            format_func=lambda uri: f"{artist_names[uri]} · {uri.rsplit(':', 1)[-1][-6:]}",
        )

    if view == "Market overview":
        filters = st.container(border=True, key="market-filters")
        first_row = filters.columns([1, 1.1, 2])
        country = country_picker(target=first_row[0])
        week = week_picker(country, target=first_row[1])
        if week is None:
            return
        options = fetch(queries.labels(country)).label.tolist()
        label = first_row[2].selectbox(
            "Label", [None] + options,
            format_func=lambda value: "All labels" if value is None else value,
            key=filter_key("label"),
        )
        artists = fetch(queries.market_artists(country, week, label, artist_origin))
        artist_names = dict(zip(artists.artist_uri, artists.artist_name))
        duplicate_names = set(artists.loc[artists.artist_name.duplicated(keep=False), "artist_name"])
        for uri, name in artist_names.items():
            if name in duplicate_names:
                artist_names[uri] = f"{name} · {uri[-6:]}"
        artist_key = filter_key("artist")
        artist_options = [ALL_ARTISTS, *artist_names]
        if st.session_state.get(artist_key, ALL_ARTISTS) not in artist_options:
            st.session_state[artist_key] = ALL_ARTISTS
        second_row = filters.columns([2, 1])
        selected_artist = second_row[0].selectbox(
            "Artist", artist_options, key=artist_key,
            label_visibility="collapsed",
            format_func=lambda uri: "All artists" if uri == ALL_ARTISTS else artist_names[uri],
            help="Type a name to find an artist who charted in this country and week.",
        )
        artist = None if selected_artist == ALL_ARTISTS else selected_artist
        trend_weeks = second_row[1].selectbox(
            "Trend weeks", list(range(4, 53)), index=8,
            format_func=lambda value: f"{value}-week trend", label_visibility="collapsed",
            key=filter_key("trend_weeks"),
        )
        if artist is not None:
            filters.caption("An individual artist filter is active.")
        summary = fetch(queries.market_summary(
            country, week, label, artist, estonian_artist_uris=artist_origin,
        ))
        current = summary[summary.week_start == pd.Timestamp(week)]
        if current.empty:
            st.info("No chart observations match these filters.")
            return
        previous = summary[summary.week_start == pd.Timestamp(week - timedelta(days=7))]
        streams = int(current.iloc[0].chart_streams)
        change = None
        if not previous.empty and previous.iloc[0].chart_streams > 0:
            change = 100 * (streams / previous.iloc[0].chart_streams - 1)
        top = enrich_tracks(fetch(queries.top_songs(
            country, week, label, artist, estonian_artist_uris=artist_origin,
        )))
        with st.container(key="market-summary"):
            metrics, top_song = st.columns([1, 1.25], vertical_alignment="center")
            with metrics.container(border=True, key="market-metrics"):
                columns = st.columns([1, 0.8, 1.2])
                columns[0].metric("Chart streams", f"{streams:,}")
                columns[1].metric("Charted songs", f"{int(current.iloc[0].charted_songs):,}")
                columns[2].metric(
                    "Change from previous week",
                    "Unavailable" if change is None else f"{change:+.1f}%",
                )
            if not top.empty:
                with top_song:
                    track_hero(top.iloc[0])
        start = week - timedelta(weeks=trend_weeks - 1)
        trend = fetch(queries.market_trend(
            country, start, week, label, artist, estonian_artist_uris=artist_origin,
        ))
        left, right = st.columns([1, 1.25])
        with left:
            chart_heading, chart_control = st.columns([1.5, 1], vertical_alignment="center")
            chart_heading.write(f"**{scoped_title('Weekly chart streams', artist_origin)}**")
            scale = chart_control.selectbox(
                "Trend scale", ["Focused linear", "From zero"],
                label_visibility="collapsed",
                key=filter_key("trend_scale"),
                help=(
                    "Focused linear highlights absolute changes within the observed range. "
                    "From zero shows the full stream total. Both options use equal spacing for equal stream differences."
                ),
            )
            axis = alt.Axis(tickCount=5, format="~s")
            domain = alt.Scale(zero=scale == "From zero", nice=scale == "From zero")
            chart = alt.Chart(trend).mark_line(point=True, color="#087F5B").encode(
                x=alt.X("week_start:T", title="Week start"),
                y=alt.Y(
                    "chart_streams:Q", title=f"Chart streams · {scale.lower()}",
                    scale=domain, axis=axis,
                ),
                tooltip=[
                    alt.Tooltip("week_start:T", title="Week"),
                    alt.Tooltip("chart_streams:Q", title="Chart streams", format=","),
                    alt.Tooltip("charted_songs:Q", title="Charted songs", format=","),
                ],
            )
            st.altair_chart(chart.properties(height=338), width="stretch")
        with right:
            st.write(f"**{scoped_title('Top songs in the selected week', artist_origin)}** · streams")
            st.altair_chart(song_chart(top, previous=True, compact=True), width="stretch")
        with st.expander("Metric guide"):
            st.markdown(
                "**Metrics**\n\n"
                "- **Chart streams:** Total streams from daily Top-200 chart observations in the selected week.\n"
                "- **Charted songs:** Distinct songs in those observations.\n"
                "- **Weekly change:** Percentage change from the previous complete week with the same filters.\n\n"
                "**Charts**\n\n"
                "- **Trend:** Focused linear shows small absolute changes. From zero shows the full stream total.\n"
                "- **Song bars:** The darker bar shows this week. The lighter bar shows the previous week.\n"
                "- **Top rank:** The rank uses the full market. Artist and label filters do not recalculate it.\n\n"
                "**Scope and limits**\n\n"
                "- Country, label, artist, and Estonian artist filters apply to every market result.\n"
                "- Only complete chart weeks appear. Streams do not include songs outside the daily Top 200.\n"
                "- The Estonian artist list can be incomplete. Songs with any verified credited artist qualify. Collaborations qualify."
            )
        spotify_credit()
        with st.expander("Song details and CSV download"):
            st.caption(
                f"Complete week: {week:%d %b}–{week + timedelta(days=6):%d %b %Y}. "
                "Top uses the full market rank. Colors identify the first credited artist. "
                "Each song has two bars. The darker upper bar shows this week. The lighter lower bar shows the previous week. "
                "Both bars use the same stream scale. Hover for artwork and full credits."
            )
            metric_table(
                top, [
                    "market_stream_rank", "track_name", "artist_names", "label",
                    "weekly_streams", "prev_week_streams", "best_rank", "stream_growth_pct_wow",
                ], "top_songs.csv", artist_rows=True,
            )

    elif view == "Breakouts":
        filters = st.container(border=True).columns([1, 1.2, 1.2, 1.2])
        country = country_picker(include_global=False, target=filters[0], all_countries=True)
        week = week_picker(country, breakout=True, target=filters[1])
        if week is None:
            return
        minimum = filters[2].number_input(
            "Minimum weekly streams", min_value=0, value=0, step=1000,
            key=filter_key("minimum_streams"),
        )
        limit = filters[3].slider("Songs to show", 5, 50, 10, key=filter_key("song_limit"))
        scope_name = names[country] if country else "All countries"
        st.caption(f"{scope_name} · Week of {week:%d %b %Y} · Two adjacent complete country weeks")
        st.caption(
            "A breakout candidate had a previous best daily rank of 21 or worse, or no previous-week chart entry. "
            "The list orders candidates by absolute stream gain."
        )
        frame = enrich_tracks(fetch(queries.breakouts(
            country, week, int(minimum), limit, estonian_artist_uris=artist_origin,
        )))
        if frame.empty:
            st.info("No breakout candidates match these filters.")
            return
        chart = song_chart(
            frame, value="stream_gain_wow", title="Stream gain from the previous week",
            compact=True, include_country=country is None,
        )
        if compact:
            chart = chart.properties(height=max(320, len(frame) * 30 + 32))
        st.altair_chart(chart, width="stretch")
        st.caption("Artist colors match the table. Hover for artwork and the previous-week comparison.")
        spotify_credit()
        with st.expander("How does the breakout rule work?"):
            st.write(
                "For example, 10,000 streams after 2,000 give a gain of 8,000 and growth of 400%. "
                "A new chart entry with 10,000 streams gives a gain of 10,000. "
                "Its percentage growth is unavailable because its previous baseline is absent."
            )
            st.write(
                "A candidate does not need to enter the Top 20 this week. "
                "The rule can also return a negative gain when every eligible song declines."
            )
        detail_table(frame, [
            "country_name", "track_name", "artist_names", "prev_week_best_rank", "best_rank",
            "prev_week_streams", "weekly_streams", "stream_gain_wow", "stream_growth_pct_wow",
        ], "breakout_songs.csv", artist_rows=True)

    elif view == "Artist reach":
        from reach import render_artist_reach

        render_artist_reach(
            fetch, countries, artist_origin, artist_picker, detail_table, spotify_credit,
            filter_key=filter_key, compact=compact,
        )

    elif view == "Label consistency":
        filters = st.container(border=True).columns([2, 1])
        options = dates(fetch(queries.MONTHS), "month")
        start, end = filters[0].select_slider(
            "Month range", options=options, value=(options[0], options[-1]),
            format_func=lambda value: value.strftime("%b %Y"),
            key=filter_key("months"),
        )
        labels = fetch(
            "SELECT DISTINCT label FROM mart_songs_weekly WHERE label IS NOT NULL ORDER BY label"
        ).label.tolist()
        label = filters[1].selectbox(
            "Label", [None] + labels,
            format_func=lambda value: "All labels" if value is None else value,
            key=filter_key("label"),
        )
        st.caption(f"{start:%b %Y}–{end:%b %Y} · All charts, including the worldwide chart")
        st.caption(
            "A new hit is a song's first observed week with a daily Top-10 rank. "
            "Consistency is the share of observed months with at least one such hit."
        )
        frame = fetch(queries.label_consistency(start, end, label, estonian_artist_uris=artist_origin))
        if frame.empty:
            st.info("No first observed hits match these filters.")
            return
        period = int(frame.iloc[0].months_in_period)
        most_consistent = frame.iloc[0]
        first, second, third = st.columns([1, 1.7, 1])
        first.metric("Observed months in the selected period", period)
        second.metric("Most consistent label", most_consistent.label_name)
        third.metric("Best label consistency", f"{most_consistent.pct_months_with_new_hit:.1f}%")
        monthly = fetch(queries.label_hit_months(
            start, end, label, estonian_artist_uris=artist_origin,
        ))
        percentages = dict(zip(frame.label_name, frame.pct_months_with_new_hit))
        row_labels = {
            name: f"{percentages[name]:.1f}% · {name}" for name in frame.head(15).label_name
        }
        monthly["label_with_consistency"] = monthly.label_name.map(row_labels)
        monthly["month_label"] = pd.to_datetime(monthly.month).dt.strftime("%b %y")
        month_order = monthly.sort_values("month").month_label.drop_duplicates().tolist()
        heatmap = alt.Chart(monthly).mark_rect(cornerRadius=2).encode(
            x=alt.X(
                "month_label:O", title=None, sort=month_order,
                axis=alt.Axis(labelAngle=-45 if compact else 0, labelOverlap=False, labelFontSize=10),
            ),
            y=alt.Y(
                "label_with_consistency:N", sort=list(row_labels.values()), title=None,
                axis=alt.Axis(labelLimit=175 if compact else 260, labelOverlap=False, labelFontSize=11),
            ),
            color=alt.Color(
                "hit_songs:Q", title="New Top-10 hits",
                scale=alt.Scale(scheme="greens", zero=True),
                legend=alt.Legend(orient="right", tickCount=4, gradientLength=140),
            ),
            tooltip=[
                alt.Tooltip("label_name:N", title="Label"),
                alt.Tooltip("month:T", title="Month", format="%b %Y"),
                alt.Tooltip("hit_songs:Q", title="New Top-10 hits"),
                alt.Tooltip("label_with_consistency:N", title="Label consistency"),
                alt.Tooltip("artist_examples:N", title="Example artists in the period"),
            ],
        )
        counts = heatmap.mark_text(fontSize=10).encode(
            text=alt.Text("hit_songs:Q", format=","),
            color=alt.condition(
                alt.datum.hit_songs > float(monthly.hit_songs.max()) * 0.6,
                alt.value("#ffffff"), alt.value("#172b3a"),
            ),
        )
        st.write(f"**{scoped_title('New Top-10 hits by month', artist_origin)}**")
        st.altair_chart(
            (heatmap + counts).properties(height=max(220, len(row_labels) * (18 if compact else 20))),
            width="stretch",
        )
        st.caption(
            "Each cell counts songs in their first observed Top-10 week. The week belongs to the month of its Monday. "
            "A zero means an observed month without a new hit. "
            "Percentages beside labels show the share of observed months with a new hit."
        )
        with st.expander("How are first hits and artist examples selected?"):
            st.write(
                "The month filter selects first-hit cohorts. It does not recalculate an older song's first hit. "
                "Each week belongs to the month of its Monday. Partial boundary weeks remain eligible."
            )
            st.write(
                "Artist examples come from the selected labels' actual first-hit songs in this dataset. "
                "They do not establish a current label contract."
            )
        detail_table(frame, [
            "label_name", "hit_songs", "months_with_new_hit", "pct_months_with_new_hit", "artist_examples",
        ], "label_consistency.csv", progress=["pct_months_with_new_hit"])

    else:
        filters = st.container(border=True)
        first_row = filters.columns([1.4, 1.2])
        limits = fetch(queries.COHORT_DATES).iloc[0]
        minimum_date, maximum_date = [pd.Timestamp(value).date() for value in limits]
        selected_dates = first_row[0].date_input(
            "Estimated release cohort", value=(minimum_date, maximum_date),
            min_value=minimum_date, max_value=maximum_date,
            key=filter_key("cohort"),
        )
        selected = first_row[1].multiselect(
            "Countries", codes, default=["ee"] if "ee" in codes else [codes[0]],
            max_selections=5,
            format_func=lambda value: f"{country_flag(value)} {names[value]}",
            key=filter_key("countries"),
        )
        if len(selected_dates) != 2:
            st.info("Select the start and end of the release cohort.")
            return
        start, end = selected_dates
        second_row = filters.columns([1, 1])
        minimum = second_row[0].number_input(
            "Minimum cohort histories per country", min_value=1, value=1,
            help="The cohort count includes both completed and active histories.",
            key=filter_key("minimum_cohort"),
        )
        include_active = second_row[1].checkbox(
            "Include active histories", value=False, key=filter_key("include_active"),
        )
        st.caption(f"Estimated release cohort {start:%d %b %Y}–{end:%d %b %Y}")
        cohort = fetch(queries.lifespan_cohort(
            start, end, tuple(selected), estonian_artist_uris=artist_origin,
        ))
        if cohort.empty:
            st.info("No chart histories match these filters.")
            return
        eligible = cohort[cohort.songs >= int(minimum)]
        if eligible.empty:
            st.info("No country meets the minimum cohort size.")
            return
        chosen = tuple(eligible.country_code)
        summary = fetch(queries.lifespan(
            start, end, chosen, 1, completed=True, estonian_artist_uris=artist_origin,
        ))
        total, active = int(eligible.songs.sum()), int(eligible.active_songs.sum())
        first, second, third = st.columns(3)
        first.metric("Song–country histories", f"{total:,}")
        second.metric("Completed observed histories", f"{total - active:,}")
        third.metric("Still active at the last observation", f"{100 * active / total:.1f}%")
        if len(summary) == 1:
            row = summary.iloc[0]
            st.caption(
                f"In {row.country_name}, half of completed histories last {row.median_chart_days:g} chart days or less. "
                f"Median time from estimated release to last observation: {row.median_days_release_to_exit:g} days."
            )
        else:
            st.write("Compare the distribution of short stays and longer chart runs across the selected countries.")
        distribution = fetch(queries.lifespan_distribution(
            start, end, chosen, completed=not include_active, estonian_artist_uris=artist_origin,
        ))
        if distribution.empty:
            st.info("No completed histories match this cohort. Select “Include active histories” to inspect the available observations.")
        else:
            status_colors = {
                "Completed chart history": "#087F5B",
                "Active at last observation": "#D59224",
            }
            statuses = [status for status in status_colors if status in set(distribution.chart_status)]
            chart = alt.Chart(distribution).mark_bar().encode(
                x=alt.X("pct_songs:Q", title="Share of the selected histories (%)"),
                y=alt.Y(
                    "chart_day_band:N", sort=alt.SortField("band_order"),
                    title="Observed chart days", axis=alt.Axis(labelOverlap=False),
                ),
                color=alt.Color(
                    "chart_status:N", title="History status",
                    scale=alt.Scale(
                        domain=statuses, range=[status_colors[status] for status in statuses],
                    ),
                    legend=alt.Legend(orient="bottom"),
                ),
                tooltip=[
                    alt.Tooltip("country_name:N", title="Country"),
                    alt.Tooltip("chart_day_band:N", title="Chart days"),
                    alt.Tooltip("chart_status:N", title="History status"),
                    alt.Tooltip("songs:Q", title="Songs"),
                    alt.Tooltip("pct_songs:Q", title="Share (%)", format=".1f"),
                ],
            ).properties(height=240 if compact else 260)
            if len(chosen) > 1:
                chart = chart.properties(width=340).facet(
                    facet=alt.Facet("country_name:N", title=None), columns=2,
                )
            st.altair_chart(chart, width="stretch")
            scope = "all selected histories" if include_active else "completed histories only"
            st.caption(f"Distribution denominator: {scope}, calculated separately for each country.")
        st.caption(
            "Active histories can continue beyond the last observation. Their duration remains incomplete. "
            "Chart days count observations and exclude gaps."
        )
        if not summary.empty:
            detail_table(summary, [
                "country_name", "songs", "median_chart_days", "avg_chart_days",
                "median_days_release_to_entry", "median_days_release_to_exit",
            ], "completed_chart_histories.csv")
        with st.expander("What can this view tell us?"):
            st.write(
                "The release filter selects song cohorts, not chart activity dates. "
                "A completed observed history ends before the country's last observed chart date."
            )
            st.write(
                "A later return remains possible. The data does not establish a final lifetime or a survival probability. "
                "The release estimate uses the earlier release date or first chart entry."
            )
        details = fetch(queries.lifespan_songs(
            start, end, chosen, completed=not include_active, estonian_artist_uris=artist_origin,
        ))
        if not details.empty:
            detail_columns = [
                "country_name", "track_name", "artist_names", "chart_days", "first_chart_date",
                "last_chart_date",
            ]
            if include_active:
                detail_columns.append("is_still_charting")
            detail_table(
                details, detail_columns, "longest_chart_histories.csv",
                title="Longest chart histories and CSV download",
            )


if __name__ == "__main__":
    main()
