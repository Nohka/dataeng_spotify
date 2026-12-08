"""Compare a published snapshot with actual warehouse query results."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path

import duckdb
import pandas as pd

import queries
from snapshots import current_snapshot, query, snapshot_connection
from view_test_support import analysis_view, select_view


def records(frame, columns):
    """Return rows with a consistent representation for absent values."""
    return Counter(
        tuple(None if pd.isna(value) else value for value in row)
        for row in frame[columns].itertuples(index=False, name=None)
    )


def compare_parameterized(report, name, actual, expected, columns, **scope):
    if records(actual, columns) != records(expected, columns):
        raise AssertionError(f"The parameterized query differs from {name}.")
    report[name] = {"rows": len(actual), "matches": True, "columns": columns, **scope}


def validate(warehouse, sql_directory, root, views=False):
    directory, metadata = current_snapshot(root)
    report = {
        "snapshot_id": metadata["snapshot_id"], "sql_parity": {},
        "parameterized_sql_parity": {},
    }
    references = {}
    with duckdb.connect(str(warehouse), read_only=True) as source:
        source.execute("SET threads = 2")
        with snapshot_connection(directory) as snapshot:
            for file in sorted(Path(sql_directory).glob("q*.sql")):
                sql = file.read_text()
                expected = source.execute(sql).fetchall()
                actual = snapshot.execute(sql).fetchall()
                if Counter(actual) != Counter(expected):
                    raise AssertionError(f"Snapshot results differ for {file.name}.")
                report["sql_parity"][file.name] = {"rows": len(actual), "matches": True}
                references[file.name] = source.execute(sql).fetchdf()
            if len(report["sql_parity"]) != 5:
                raise AssertionError("Expected all five example SQL files.")
            country = "ee"
            week = snapshot.execute(
                "SELECT MAX(week_start) FROM mart_songs_weekly "
                "WHERE country_code = ? AND is_complete_week", [country],
            ).fetchone()[0]
            adapted = query(directory, *queries.top_songs(country, week, limit=5))
            actual_top = adapted[[
                "week_start", "market_stream_rank", "track_name", "artist_names",
                "weekly_streams", "best_rank", "stream_growth_pct_wow",
            ]]
            original_top = references["q2_hottest_song_estonia.sql"]
            if list(actual_top.itertuples(index=False, name=None)) != list(
                original_top.itertuples(index=False, name=None)
            ):
                raise AssertionError("The parameterized top-song query differs from Q2.")
            report["parameterized_top_songs_match_q2"] = True
            parity = report["parameterized_sql_parity"]
            compare_parameterized(
                parity, "Q2", actual_top.rename(columns={"market_stream_rank": "streams_rank_in_week"}),
                original_top, original_top.columns.tolist(), country=country, week=str(week),
            )
            first_month, last_month = snapshot.execute(
                "SELECT MIN(DATE_TRUNC('month', week_start))::DATE, "
                "MAX(DATE_TRUNC('month', week_start))::DATE FROM mart_songs_weekly"
            ).fetchone()
            original_labels = references["q3_labels_consistent_hits.sql"]
            compare_parameterized(
                parity, "Q3",
                query(directory, *queries.label_consistency(first_month, last_month, limit=10)),
                original_labels, original_labels.columns.tolist(),
                first_month=str(first_month), last_month=str(last_month),
            )
            original_breakouts = references["q4_breakout_songs.sql"]
            if not original_breakouts.empty:
                breakout_week = original_breakouts.week_start.max().date()
                compare_parameterized(
                    parity, "Q4",
                    query(directory, *queries.breakouts(None, breakout_week, limit=10)),
                    original_breakouts, original_breakouts.columns.tolist(),
                    countries="All non-global countries", week=str(breakout_week),
                )
            else:
                parity["Q4"] = {"skipped": "The original query has no eligible breakout week."}
            first_release, last_release = snapshot.execute(queries.COHORT_DATES).fetchone()
            all_countries = tuple(row[0] for row in snapshot.execute(
                "SELECT DISTINCT country_code FROM mart_song_chart_lifespan"
            ).fetchall())
            original_lifespan = references["q5_chart_lifespan_by_country.sql"]
            compare_parameterized(
                parity, "Q5",
                query(directory, *queries.lifespan(first_release, last_release, all_countries)),
                original_lifespan, original_lifespan.columns.tolist(),
                first_release=str(first_release), last_release=str(last_release),
                completed_histories_only=True,
            )
            original_reach = references["q1_artist_strongest_country.sql"]
            if not original_reach.empty:
                artist = original_reach.iloc[0].artist_uri
                global_names = {row[0] for row in snapshot.execute(
                    "SELECT country_name FROM dim_country WHERE country_code = 'global'"
                ).fetchall()}
                expected_reach = original_reach[
                    (original_reach.artist_uri == artist)
                    & ~original_reach.country_name.isin(global_names)
                ]
                first_week, last_week = snapshot.execute(
                    "SELECT MIN(week_start), MAX(week_start) "
                    "FROM mart_artist_country_weekly_presence"
                ).fetchone()
                actual_reach = query(directory, *queries.artist_reach(
                    artist, first_week, last_week, complete=False,
                ))
                actual_reach = actual_reach[
                    actual_reach.country_name.isin(expected_reach.country_name)
                ]
                compare_parameterized(
                    parity, "Q1", actual_reach, expected_reach,
                    ["country_name", "chart_days", "best_rank", "avg_rank", "presence_points"],
                    artist_uri=artist, complete_weeks_only=False,
                    note="Compare the original top-five country results for this artist. "
                    "The original SQL permits the global chart. This comparison excludes it.",
                )
            else:
                parity["Q1"] = {"skipped": "The original query has no artist observations."}
    if views:
        from streamlit.testing.v1 import AppTest

        os.environ["DASHBOARD_DATA_DIR"] = str(root)
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=40).run()
        report["dashboard_views_by_artist_scope"] = {}
        for scope, enabled in [("All artists", False), ("Only Estonian artists", True)]:
            toggle = next(item for item in app.toggle if item.key == "estonian_artists_only")
            toggle.set_value(enabled).run()
            results = {}
            for view in [
                "Market overview", "Breakouts", "Artist reach",
                "Label consistency", "Chart lifespan",
            ]:
                select_view(app, view)
                if app.exception:
                    raise AssertionError(f"The {view} view failed for {scope}: {app.exception}")
                analysis = analysis_view(app, view)
                if app.session_state["estonian_artists_only"] != enabled:
                    raise AssertionError("The artist scope changed after a tab selection.")
                results[view] = {
                    "exceptions": 0,
                    "section": app.session_state["section"],
                    "analysis_container": "analysis-" + view.lower().replace(" ", "-"),
                    "table_rows": len(analysis.dataframe[0].value) if analysis.dataframe else 0,
                    "table_row_counts": [len(item.value) for item in analysis.dataframe],
                    "metrics": [
                        {"label": item.label, "value": item.value, "delta": item.delta}
                        for item in analysis.metric
                    ],
                    "information": [item.value for item in analysis.info],
                }
            report["dashboard_views_by_artist_scope"][scope] = results
        report["dashboard_views"] = report["dashboard_views_by_artist_scope"]["All artists"]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warehouse", required=True)
    parser.add_argument("--sql-directory", required=True)
    parser.add_argument("--root", default=os.environ.get("DASHBOARD_DATA_DIR", "/dashboard-data"))
    parser.add_argument("--views", action="store_true")
    args = parser.parse_args()
    print(json.dumps(validate(
        args.warehouse, args.sql_directory, args.root, args.views,
    ), indent=2))
