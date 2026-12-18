"""Reconcile Project 3 results with gold SQL and the displayed dashboard."""

import argparse
from contextlib import ExitStack
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from artist_scope import ARTIST_LIST, estonian_artist_uris
import queries
from snapshots import TABLES, current_snapshot, query, snapshot_connection
from view_test_support import analysis_view, select_view


EMPTY_ARTWORK = {
    "image": "", "spotify_url": "", "title": "", "kind": "",
    "image_source": "", "available": False,
}
TOP_COLUMNS = [
    "market_stream_rank", "track_name", "artist_names", "label", "weekly_streams",
    "prev_week_streams", "best_rank", "stream_growth_pct_wow",
]
BREAKOUT_COLUMNS = [
    "country_name", "track_name", "artist_names", "prev_week_best_rank", "best_rank",
    "prev_week_streams", "weekly_streams", "stream_gain_wow", "stream_growth_pct_wow",
]
HEADERS = {
    "market_stream_rank": "Top", "track_name": "Track", "artist_names": "Artist(s)",
    "label": "Label", "weekly_streams": "Streams", "prev_week_streams": "Previous streams",
    "best_rank": "Best daily rank", "stream_growth_pct_wow": "Change (%)",
    "country_name": "Country", "prev_week_best_rank": "Previous best rank",
    "stream_gain_wow": "Stream gain",
}


def equal(actual, expected, columns):
    pd.testing.assert_frame_equal(
        actual[columns].reset_index(drop=True), expected[columns].reset_index(drop=True),
        check_dtype=False, check_exact=True,
    )


def visible(frame, columns):
    result = frame[columns].rename(columns=HEADERS).copy()
    result["Artist(s)"] = result["Artist(s)"].str.replace("|", " · ", regex=False)
    return result


def control(elements, key):
    return next(element for element in elements if element.key == key)


def chart_data(chart):
    if isinstance(chart.data, pd.DataFrame):
        return chart.data
    return chart_data(chart.layer[0])


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def reference(directory, country, week, scope, breakout=False, minimum=0, start=None):
    """Use direct gold SQL without the dashboard's query helpers."""
    clauses, values = ["w.week_start BETWEEN ? AND ?", "w.is_complete_week"], [start or week, week]
    if country is not None:
        clauses.append("w.country_code = ?")
        values.append(country)
    if scope is not None:
        clauses.append("list_has_any(string_split(COALESCE(s.artist_uris, ''), '|'), ?)")
        values.append(list(scope))
    if breakout:
        clauses += [
            "w.country_code <> 'global'", "w.is_prev_week_complete",
            "COALESCE(w.prev_week_best_rank, 999) > 20", "w.weekly_streams >= ?",
        ]
        values.append(minimum)
    sql = """
        SELECT w.week_start, w.song_id, c.country_name, s.track_name, s.artist_names,
               w.label, w.streams_rank_in_week AS market_stream_rank,
               w.weekly_streams, w.prev_week_streams, w.best_rank, w.prev_week_best_rank,
               w.weekly_streams - COALESCE(w.prev_week_streams, 0) AS stream_gain_wow,
               ROUND(100.0 * (w.weekly_streams - w.prev_week_streams) /
                     NULLIF(w.prev_week_streams, 0), 1) AS stream_growth_pct_wow
        FROM mart_songs_weekly w JOIN dim_song s USING (song_id)
        JOIN dim_country c USING (country_code) WHERE """ + " AND ".join(clauses)
    return query(directory, sql, values)


def validate(root, output, required_snapshot=None, country="ee"):
    directory, metadata = current_snapshot(root)
    if required_snapshot and metadata["snapshot_id"] != required_snapshot:
        raise AssertionError("The current snapshot differs from --snapshot-id.")
    with snapshot_connection(directory) as connection:
        for table, keys in [
            ("dim_song", "song_id"), ("dim_country", "country_code"),
            ("dim_artist", "artist_uri"),
            ("mart_songs_weekly", "week_start, country_code, song_id"),
        ]:
            if connection.execute(
                f"SELECT 1 FROM {table} GROUP BY {keys} HAVING COUNT(*) > 1 LIMIT 1"
            ).fetchone():
                raise AssertionError(f"Duplicate analytical keys in {table}.")
        week, breakout_week = connection.execute(
            "SELECT MAX(week_start), MAX(week_start) FILTER (WHERE is_prev_week_complete) "
            "FROM mart_songs_weekly WHERE country_code = ? AND is_complete_week", [country],
        ).fetchone()
    if not week or not breakout_week:
        raise AssertionError("The selected country lacks complete comparison weeks.")
    scopes = {"all_artists": None, "estonian_artists": estonian_artist_uris()}
    report = {"snapshot": metadata, "country": country, "week": str(week),
              "breakout_week": str(breakout_week), "checks": {}, "results": {}}
    expected, exports = {}, {}
    for name, scope in scopes.items():
        history = reference(directory, country, week, scope, start=week - timedelta(weeks=11))
        trend = history.groupby("week_start", as_index=False).agg(
            chart_streams=("weekly_streams", "sum"), charted_songs=("song_id", "nunique"),
        )
        equal(query(directory, *queries.market_trend(
            country, week - timedelta(weeks=11), week, estonian_artist_uris=scope,
        )), trend, ["week_start", "chart_streams", "charted_songs"])
        summary = trend[trend.week_start >= pd.Timestamp(week - timedelta(days=7))]
        equal(query(directory, *queries.market_summary(
            country, week, estonian_artist_uris=scope,
        )), summary, ["week_start", "chart_streams", "charted_songs"])
        top = history[history.week_start == pd.Timestamp(week)].sort_values(
            ["weekly_streams", "song_id"], ascending=[False, True],
        ).head(10)
        equal(query(directory, *queries.top_songs(
            country, week, estonian_artist_uris=scope,
        )), top, ["song_id"] + TOP_COLUMNS)
        current = summary[summary.week_start == pd.Timestamp(week)].iloc[0]
        previous = summary[summary.week_start == pd.Timestamp(week - timedelta(days=7))]
        change = None if previous.empty or previous.iloc[0].chart_streams == 0 else (
            100 * (current.chart_streams / previous.iloc[0].chart_streams - 1)
        )
        metrics = {
            "Chart streams": f"{int(current.chart_streams):,}",
            "Charted songs": f"{int(current.charted_songs):,}",
            "Change from previous week": "Unavailable" if change is None else f"{change:+.1f}%",
        }
        expected[name] = (trend, top, metrics)
        exports[f"q2_top_songs_{name}.csv"] = top
        candidates = reference(directory, country, breakout_week, scope, breakout=True)
        minimum = int(candidates.weekly_streams.max()) if not candidates.empty else 0
        cases = {}
        for case, selected_country, threshold in [
            ("country", country, 0), ("minimum_streams", country, minimum),
            ("all_countries", None, 0),
        ]:
            direct = reference(
                directory, selected_country, breakout_week, scope, breakout=True, minimum=threshold,
            ).sort_values(["stream_gain_wow", "song_id"], ascending=[False, True]).head(10)
            equal(query(directory, *queries.breakouts(
                selected_country, breakout_week, threshold, 10, scope,
            )), direct, ["song_id"] + BREAKOUT_COLUMNS)
            cases[case] = (direct, threshold)
        expected[name] += (cases,)
        exports[f"q4_breakouts_{name}.csv"] = cases["country"][0]
        report["results"][name] = {
            "displayed_market_metrics": metrics,
            "breakout_filter_rows": {case: len(data[0]) for case, data in cases.items()},
            "minimum_weekly_streams": minimum,
        }
    if expected["all_artists"][2] == expected["estonian_artists"][2]:
        raise AssertionError("The selected data does not demonstrate a changed artist scope.")
    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {"DASHBOARD_DATA_DIR": str(root)}))
        status = stack.enter_context(patch("refresh.refresh_status", return_value={"can_refresh": False}))
        action = stack.enter_context(patch("refresh.request_refresh", side_effect=AssertionError("Unexpected source update.")))
        stack.enter_context(patch("artwork.lookup", return_value=EMPTY_ARTWORK))
        charts = stack.enter_context(patch("streamlit.altair_chart", wraps=st.altair_chart))
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=60).run()
        control(app.selectbox, "filter:Market overview:country").set_value(country).run()
        control(app.selectbox, "filter:Market overview:week").set_value(week).run()
        for name, enabled in [("all_artists", False), ("estonian_artists", True), ("all_artists", False)]:
            control(app.toggle, "estonian_artists_only").set_value(enabled).run()
            if app.exception:
                raise AssertionError(str(app.exception))
            view = analysis_view(app, "Market overview")
            trend, top, metrics, _ = expected[name]
            if {item.label: item.value for item in view.metric} != metrics:
                raise AssertionError("Displayed market metrics differ from gold SQL.")
            equal(view.dataframe[0].value, visible(top, TOP_COLUMNS), list(HEADERS[c] for c in TOP_COLUMNS))
            equal(chart_data(charts.call_args_list[-2].args[0]), trend, list(trend.columns))
            equal(chart_data(charts.call_args_list[-1].args[0]), top, ["song_id", "weekly_streams", "prev_week_streams"])
            if f"#1 · {top.iloc[0].track_name}" not in [item.value for item in view.subheader]:
                raise AssertionError("The top-song card differs from gold SQL.")
        select_view(app, "Breakouts")
        control(app.selectbox, "filter:Breakouts:country").set_value(country).run()
        control(app.selectbox, "filter:Breakouts:week").set_value(breakout_week).run()
        for name, enabled in [("all_artists", False), ("estonian_artists", True)]:
            control(app.toggle, "estonian_artists_only").set_value(enabled).run()
            for case, selected_country in [("country", country), ("minimum_streams", country), ("all_countries", "__all_countries__")]:
                direct, threshold = expected[name][3][case]
                control(app.selectbox, "filter:Breakouts:country").set_value(selected_country).run()
                control(app.number_input, "filter:Breakouts:minimum_streams").set_value(threshold).run()
                if app.exception:
                    raise AssertionError(str(app.exception))
                view = analysis_view(app, "Breakouts")
                if direct.empty:
                    if view.dataframe:
                        raise AssertionError("An empty breakout result displays table rows.")
                else:
                    equal(view.dataframe[0].value, visible(direct, BREAKOUT_COLUMNS),
                          list(HEADERS[c] for c in BREAKOUT_COLUMNS))
        if not status.called or action.called:
            raise AssertionError("The source-update isolation check failed.")
    if current_snapshot(root)[1]["snapshot_id"] != metadata["snapshot_id"]:
        raise AssertionError("The current snapshot changed during validation.")
    report["checks"] = {
        "unique_gold_keys": True, "direct_gold_sql_parity": True,
        "displayed_metrics_tables_charts_and_top_song": True,
        "artist_scope_changes_and_restores_market_results": True,
        "breakout_country_minimum_streams_and_artist_scope": True,
        "source_update_requests": 0,
    }
    files = [directory / "manifest.json", *(directory / f"{table}.parquet" for table in TABLES), ARTIST_LIST]
    report["sha256"] = {
        str(path.relative_to(directory)) if path.is_relative_to(directory) else "data/estonian_artists.csv":
        sha256(path) for path in files
    }
    output.mkdir(parents=True, exist_ok=True)
    for filename, frame in exports.items():
        frame.to_csv(output / filename, index=False)
    (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=os.environ.get("DASHBOARD_DATA_DIR", "/dashboard-data"))
    parser.add_argument("--snapshot-id")
    parser.add_argument("--country", default="ee")
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args()
    result = validate(Path(args.root), args.output_directory, args.snapshot_id, args.country)
    print(json.dumps({"snapshot_id": result["snapshot"]["snapshot_id"], "checks": result["checks"]}, indent=2))
