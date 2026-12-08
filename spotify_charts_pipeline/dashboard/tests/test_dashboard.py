"""Check filter scope, snapshot publication, and dashboard views."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import queries
from snapshots import SnapshotUnavailable, current_snapshot, query, snapshot_connection
from view_test_support import analysis_view, select_view

publisher_path = Path(__file__).resolve().parents[2] / "scripts/publish_dashboard.py"
if not publisher_path.is_file():
    publisher_path = Path("/publisher/publish_dashboard.py")
spec = importlib.util.spec_from_file_location("publisher", publisher_path)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


FIXTURE = """
CREATE TABLE int_charts_songs_daily (chart_date DATE);
INSERT INTO int_charts_songs_daily VALUES ('2026-01-12'), ('2026-02-02');
CREATE TABLE dim_artist (artist_uri VARCHAR, artist_name VARCHAR);
INSERT INTO dim_artist VALUES ('spotify:artist:one', 'Taylor Swift'),
                             ('spotify:artist:two', 'Other artist');
CREATE TABLE dim_country (country_code VARCHAR, country_name VARCHAR);
INSERT INTO dim_country VALUES ('ee', 'Estonia'), ('us', 'United States'), ('global', 'Global');
CREATE TABLE dim_song (
    song_id VARCHAR, track_name VARCHAR, artist_names VARCHAR,
    artist_uris VARCHAR, label VARCHAR, release_date DATE
);
INSERT INTO dim_song VALUES
('one', 'First song', 'Taylor Swift', 'spotify:artist:one|spotify:artist:guest', 'Label A', '2026-01-01'),
('two', 'Second song', 'Other artist', 'spotify:artist:two', 'Label B', '2026-01-10');
CREATE TABLE mart_songs_weekly (
    week_start DATE, country_code VARCHAR, song_id VARCHAR, track_name VARCHAR,
    artist_names VARCHAR, label VARCHAR, weekly_streams BIGINT, best_rank INTEGER,
    days_on_chart INTEGER, is_complete_week BOOLEAN, is_prev_week_complete BOOLEAN,
    prev_week_streams BIGINT, prev_week_best_rank INTEGER, stream_gain_wow BIGINT,
    stream_growth_pct_wow DOUBLE, was_outside_top_n_prev_week BOOLEAN,
    streams_rank_in_week INTEGER
);
INSERT INTO mart_songs_weekly VALUES
('2026-01-05','ee','one','First song','Taylor Swift','Label A',100,5,7,true,false,NULL,NULL,100,NULL,true,1),
('2026-01-12','ee','one','First song','Taylor Swift','Label A',200,2,7,true,true,100,5,100,100,false,1),
('2026-01-12','ee','two','Second song','Other artist','Label B',80,30,7,true,true,NULL,NULL,80,NULL,true,2),
('2026-01-12','us','two','Second song','Other artist','Label B',999,8,7,true,true,20,40,979,4895,true,1),
('2026-01-19','ee','one','First song','Taylor Swift','Label A',1000,1,3,false,true,200,2,800,400,false,1),
('2026-02-02','ee','one','First song','Taylor Swift','Label A',300,2,7,true,false,NULL,NULL,300,NULL,true,1);
CREATE TABLE mart_artist_country_weekly_presence (
    week_start DATE, country_code VARCHAR, artist_uri VARCHAR,
    chart_days INTEGER, best_rank INTEGER, rank_sum INTEGER,
    presence_points INTEGER, is_complete_week BOOLEAN
);
INSERT INTO mart_artist_country_weekly_presence VALUES
('2026-01-05','ee','spotify:artist:one',7,5,105,100,true),
('2026-01-12','ee','spotify:artist:one',7,1,7,1400,true),
('2026-01-12','us','spotify:artist:one',3,10,93,300,false);
CREATE TABLE mart_song_chart_lifespan (
    song_id VARCHAR, country_code VARCHAR, release_date DATE,
    first_chart_date DATE, last_chart_date DATE, chart_days INTEGER,
    days_release_to_entry INTEGER, days_release_to_exit INTEGER,
    is_still_charting BOOLEAN
);
INSERT INTO mart_song_chart_lifespan VALUES
('one','ee','2026-01-01','2026-01-05','2026-01-12',14,4,11,false),
('two','ee','2026-01-10','2026-01-12','2026-01-12',1,2,2,false),
('two','us','2026-01-10','2026-01-12','2026-02-02',20,2,23,true);
"""


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.warehouse = self.root / "warehouse.duckdb"
        self.target = self.root / "target"
        self.destination = self.root / "dashboard"
        self.target.mkdir()
        with duckdb.connect(str(self.warehouse)) as connection:
            connection.execute(FIXTURE)
        self.results = {
            "metadata": {
                "invocation_id": "test-run",
                "generated_at": "2026-12-08T09:00:00Z",
            },
            "args": {"vars": {"start_date": "2026-01-01"}},
            "results": [
                {"unique_id": "model.spotify_charts." + table, "status": "success"}
                for table in publisher.TABLES
            ] + [{"unique_id": "test.spotify_charts.fixture", "status": "pass"}],
        }
        self.write_results()
        (self.target / "manifest.json").write_text(json.dumps({
            "metadata": {"invocation_id": "test-run"},
        }))
        self.publish()
        self.directory, self.metadata = current_snapshot(self.destination)

    def write_results(self):
        (self.target / "run_results.json").write_text(json.dumps(self.results))

    def publish(self):
        return publisher.publish(self.warehouse, self.target, self.destination)

    def fetch(self, spec):
        return query(self.directory, *spec)

    def test_filters_apply_before_totals(self):
        frame = self.fetch(queries.market_trend(
            "ee", date(2026, 1, 5), date(2026, 1, 19), "Label A",
            "spotify:artist:guest",
        ))
        self.assertEqual(frame.chart_streams.tolist(), [100, 200])
        self.assertEqual(frame.charted_songs.tolist(), [1, 1])

    def test_artist_values_are_bound_parameters(self):
        frame = self.fetch(queries.artists("%' OR 1=1 --"))
        self.assertTrue(frame.empty)

    def test_breakouts_require_two_complete_country_weeks(self):
        frame = self.fetch(queries.breakouts("ee", date(2026, 1, 12)))
        self.assertEqual(frame.track_name.tolist(), ["Second song"])
        self.assertEqual(frame.stream_gain_wow.tolist(), [80])
        self.assertTrue(frame.stream_growth_pct_wow.isna().all())
        frame = self.fetch(queries.breakouts("ee", date(2026, 2, 2)))
        self.assertTrue(frame.empty)

    def test_artist_rank_uses_chart_day_weights(self):
        frame = self.fetch(queries.artist_reach(
            "spotify:artist:one", date(2026, 1, 5), date(2026, 1, 12), ("ee",),
        ))
        self.assertEqual(frame.iloc[0].avg_rank, 8.0)
        self.assertEqual(frame.iloc[0].presence_points, 1500)

    def test_month_filter_does_not_reclassify_an_old_hit(self):
        frame = self.fetch(queries.label_consistency(date(2026, 2, 1), date(2026, 2, 1)))
        self.assertTrue(frame.empty)
        january = self.fetch(queries.label_consistency(date(2026, 1, 1), date(2026, 1, 1)))
        self.assertEqual(int(january.hit_songs.sum()), 2)

    def test_release_cohort_excludes_active_histories(self):
        frame = self.fetch(queries.lifespan(date(2026, 1, 5), date(2026, 1, 31), ("ee", "us")))
        self.assertEqual(frame.country_name.tolist(), ["Estonia"])
        self.assertEqual(frame.iloc[0].songs, 1)
        self.assertEqual(frame.iloc[0].median_chart_days, 1)
        self.assertTrue(self.fetch(queries.lifespan(
            date(2026, 1, 1), date(2026, 1, 31), (),
        )).empty)

    def test_publication_uses_latest_daily_date_outside_the_release_cohort(self):
        with duckdb.connect(str(self.warehouse)) as connection:
            connection.execute(
                "ALTER TABLE int_charts_songs_daily RENAME TO daily_observations"
            )
            connection.execute(
                "INSERT INTO daily_observations VALUES ('2026-02-03')"
            )
            connection.execute(
                "CREATE VIEW int_charts_songs_daily AS SELECT * FROM daily_observations"
            )
        metadata = self.publish()
        self.assertEqual(metadata["latest_chart_date"], "2026-02-03")
        directory, saved_metadata = current_snapshot(self.destination)
        self.assertEqual(saved_metadata["latest_chart_date"], "2026-02-03")
        self.assertEqual(
            query(directory, "SELECT MAX(last_chart_date) AS day FROM mart_song_chart_lifespan")
            .iloc[0].day.date(),
            date(2026, 2, 2),
        )

    def test_publication_quotes_raw_database_connection_values(self):
        settings = {
            "RAW_DB_HOST": "raw host",
            "RAW_DB_NAME": "spotify data",
            "RAW_DB_USER": "reader'name",
            "RAW_DB_PASSWORD": "a\\b'c",
        }
        connection_string = publisher.raw_connection_string(settings)
        with duckdb.connect() as connection:
            sql_literal = "'" + connection_string.replace("'", "''") + "'"
            self.assertEqual(
                connection.execute("SELECT " + sql_literal).fetchone()[0],
                "port='5432' host='raw host' dbname='spotify data' "
                "user='reader\\'name' password='a\\\\b\\'c'",
            )

    def test_missing_or_ambiguous_daily_relation_preserves_current_snapshot(self):
        before = (self.destination / "latest.json").read_bytes()
        with duckdb.connect(str(self.warehouse)) as connection:
            connection.execute("ALTER TABLE int_charts_songs_daily RENAME TO daily_observations")
        for ambiguous in (False, True):
            with self.subTest(ambiguous=ambiguous):
                if ambiguous:
                    with duckdb.connect(str(self.warehouse)) as connection:
                        connection.execute("CREATE SCHEMA duplicate")
                        connection.execute(
                            "CREATE VIEW main.int_charts_songs_daily "
                            "AS SELECT * FROM daily_observations"
                        )
                        connection.execute(
                            "CREATE VIEW duplicate.int_charts_songs_daily "
                            "AS SELECT * FROM main.daily_observations"
                        )
                with self.assertRaisesRegex(
                    ValueError, "Expected one relation named int_charts_songs_daily"
                ):
                    self.publish()
                self.assertEqual((self.destination / "latest.json").read_bytes(), before)

    def test_failed_build_preserves_current_snapshot(self):
        before = (self.destination / "latest.json").read_bytes()
        self.results["results"][-1]["status"] = "fail"
        self.write_results()
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual((self.destination / "latest.json").read_bytes(), before)

    def test_export_failure_preserves_current_snapshot(self):
        before = (self.destination / "latest.json").read_bytes()
        with duckdb.connect(str(self.warehouse)) as connection:
            connection.execute("DELETE FROM dim_artist")
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual((self.destination / "latest.json").read_bytes(), before)

    def test_dashboard_read_does_not_lock_the_warehouse(self):
        with snapshot_connection(self.directory) as reader:
            reader.execute("SELECT COUNT(*) FROM mart_songs_weekly").fetchone()
            with duckdb.connect(str(self.warehouse)) as writer:
                writer.execute("UPDATE mart_songs_weekly SET weekly_streams = 777")
            self.assertEqual(
                reader.execute("SELECT SUM(weekly_streams) FROM mart_songs_weekly").fetchone()[0],
                2679,
            )
        self.publish()
        directory, metadata = current_snapshot(self.destination)
        self.assertNotEqual(metadata["snapshot_id"], self.metadata["snapshot_id"])
        self.assertTrue(self.directory.is_dir())
        self.assertEqual(
            query(directory, "SELECT MAX(weekly_streams) AS n FROM mart_songs_weekly").iloc[0].n,
            777,
        )

    def test_invalid_snapshot_pointer_is_rejected(self):
        (self.destination / "latest.json").write_text('{"snapshot_id": "../../warehouse"}')
        with self.assertRaises(SnapshotUnavailable):
            current_snapshot(self.destination)

    def test_all_five_views_and_empty_filters(self):
        from streamlit.testing.v1 import AppTest

        with (
            patch.dict(os.environ, {"DASHBOARD_DATA_DIR": str(self.destination)}),
            patch("refresh.refresh_status", return_value={"can_refresh": False}),
            patch("artwork.lookup", return_value={
                "image": "", "spotify_url": "", "title": "", "kind": "",
                "image_source": "", "available": False,
            }),
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"),
                default_timeout=30,
            ).run()
            self.assertFalse(app.exception)
            self.assertEqual(
                [tab.label for tab in app.tabs],
                ["Market overview", "Discovery & reach", "Labels & lifespan"],
            )
            self.assertFalse(app.sidebar.selectbox)
            expected_columns = {
                "Market overview": "Track", "Breakouts": "Stream gain",
                "Artist reach": "Average rank", "Label consistency": "Consistency (%)",
                "Chart lifespan": "Median chart days",
            }
            for view, column in expected_columns.items():
                select_view(app, view)
                self.assertFalse(app.exception, view)
                analysis = analysis_view(app, view)
                self.assertIn(column, analysis.dataframe[0].value.columns, view)
                self.assertFalse(any(
                    control.label == "Analysis" for control in app.get("button_group")
                ))
            countries = next(
                control for control in analysis_view(app, "Chart lifespan").multiselect
                if control.label == "Countries"
            )
            countries.set_value([]).run()
            self.assertFalse(app.exception)
            self.assertTrue(analysis_view(app, "Chart lifespan").info)

    def test_app_handles_missing_snapshot(self):
        from streamlit.testing.v1 import AppTest

        with (
            patch.dict(os.environ, {"DASHBOARD_DATA_DIR": str(self.root / "absent")}),
            patch("refresh.refresh_status", return_value={"can_refresh": False}),
            patch("artwork.lookup", return_value={
                "image": "", "spotify_url": "", "title": "", "kind": "",
                "image_source": "", "available": False,
            }),
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"),
                default_timeout=30,
            ).run()
            self.assertFalse(app.exception)
            self.assertIn("No validated chart data", app.info[0].value)


if __name__ == "__main__":
    unittest.main()
