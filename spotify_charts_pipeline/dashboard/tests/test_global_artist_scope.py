"""Check the shared artist scope across all five dashboard views."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snapshots import TABLES
from test_dashboard import FIXTURE
from test_market_artist_scope import EMPTY_ARTWORK
from view_test_support import analysis_view, select_view as select_dashboard_view


class GlobalArtistScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        identifier = "b" * 32
        directory = self.root / "versions" / identifier
        directory.mkdir(parents=True)
        with duckdb.connect() as connection:
            connection.execute(FIXTURE)
            connection.execute("""
                INSERT INTO dim_artist VALUES ('spotify:artist:guest', 'säm');
                INSERT INTO mart_artist_country_weekly_presence VALUES
                    ('2026-01-12','ee','spotify:artist:guest',7,3,70,1337,true);
                UPDATE mart_songs_weekly SET best_rank = 25
                WHERE song_id = 'one' AND week_start = '2026-01-05';
                UPDATE mart_songs_weekly
                SET prev_week_best_rank = 25, was_outside_top_n_prev_week = true
                WHERE song_id = 'one' AND week_start = '2026-01-12';
                INSERT INTO mart_songs_weekly
                SELECT week_start, 'us', song_id, track_name, artist_names, label,
                       120, best_rank, days_on_chart, is_complete_week,
                       is_prev_week_complete, NULL, NULL, 120, NULL, true, 1
                FROM mart_songs_weekly
                WHERE song_id = 'one' AND country_code = 'ee'
                  AND week_start = '2026-01-12';
            """)
            for table in TABLES:
                path = str(directory / f"{table}.parquet").replace("'", "''")
                connection.execute(f"COPY {table} TO '{path}' (FORMAT PARQUET)")
        metadata = {
            "format_version": 1, "snapshot_id": identifier,
            "latest_chart_date": "2026-02-02", "dbt_generated_at": "2026-12-08T09:00:00Z",
            "analysis_start_date": "2026-01-01", "dbt_test_count": 1,
        }
        (directory / "manifest.json").write_text(json.dumps(metadata))
        (self.root / "latest.json").write_text(json.dumps({"snapshot_id": identifier}))
        self.app_file = str(Path(__file__).resolve().parents[1] / "app.py")

    def scope_toggle(self, app):
        return next(control for control in app.toggle if control.label == "🇪🇪 Only Estonian artists")

    def select_view(self, app, view):
        select_dashboard_view(app, view)
        self.assertFalse(app.exception, view)
        self.assertIsNotNone(analysis_view(app, view))
        self.assertTrue(self.scope_toggle(app).value, view)
        self.assertTrue(app.session_state["estonian_artists_only"], view)

    def test_shared_scope_persists_and_filters_every_tab_without_a_foreign_artist_fallback(self):
        with (
            patch.dict(os.environ, {"DASHBOARD_DATA_DIR": str(self.root)}),
            patch("refresh.refresh_status", return_value={"can_refresh": False}),
            patch("artwork.lookup", return_value=EMPTY_ARTWORK),
            patch("artist_scope.estonian_artist_uris", return_value=("spotify:artist:guest",)),
        ):
            app = AppTest.from_file(self.app_file, default_timeout=30).run()
            self.assertFalse(app.exception)
            self.scope_toggle(app).set_value(True).run()
            self.assertFalse(app.exception)
            self.assertEqual(
                analysis_view(app, "Market overview").dataframe[0].value["Track"].tolist(),
                ["First song"],
            )

            self.select_view(app, "Breakouts")
            self.assertEqual(
                analysis_view(app, "Breakouts").dataframe[0].value["Track"].tolist(),
                ["First song"],
            )

            self.select_view(app, "Artist reach")
            reach = analysis_view(app, "Artist reach")
            reach_view = next(
                control for control in reach.get("button_group")
                if control.label == "Reach view"
            )
            self.assertEqual(reach_view.value, "Estonian overview")
            self.assertFalse(any(control.label == "Artist" for control in reach.selectbox))
            overview = reach.dataframe[0].value
            self.assertEqual(overview["Artist"].tolist(), ["säm"])
            self.assertEqual(overview["Foreign chart streams"].tolist(), [120])
            self.assertEqual(overview["Estonia chart streams"].tolist(), [300])
            self.assertEqual(overview["Chart markets"].tolist(), [2])
            self.assertEqual(overview["Strongest foreign market"].tolist(), ["United States"])
            metrics = {metric.label: metric.value for metric in reach.metric}
            self.assertEqual(metrics["Artists with charted songs"], "1")
            self.assertEqual(metrics["Foreign chart markets"], "1")
            self.assertEqual(metrics["Foreign chart streams"], "120")
            self.assertEqual(metrics["Foreign share of chart streams"], "28.57%")
            countries = next(control for control in reach.multiselect if control.label == "Countries")
            countries.set_value(["ee"]).run()
            self.assertFalse(app.exception)
            reach = analysis_view(app, "Artist reach")
            self.assertEqual(reach.dataframe[0].value["Foreign chart streams"].tolist(), [0])
            metrics = {metric.label: metric.value for metric in reach.metric}
            self.assertEqual(metrics["Foreign chart markets"], "0")
            self.assertEqual(metrics["Foreign chart streams"], "0")
            self.assertEqual(metrics["Foreign share of chart streams"], "0.00%")
            countries = next(control for control in reach.multiselect if control.label == "Countries")
            countries.set_value([]).run()
            self.assertFalse(app.exception)
            reach = analysis_view(app, "Artist reach")
            reach_view = next(
                control for control in reach.get("button_group")
                if control.label == "Reach view"
            )
            reach_view.set_value("Selected artist").run()
            self.assertFalse(app.exception)
            self.assertTrue(self.scope_toggle(app).value)
            reach = analysis_view(app, "Artist reach")
            artist = next(control for control in reach.selectbox if control.label == "Artist")
            self.assertEqual(artist.value, "spotify:artist:guest")
            self.assertEqual(reach.dataframe[0].value["Country"].tolist(), ["Estonia"])
            search = next(control for control in reach.text_input if control.label == "Artist search")
            search.set_value("Taylor Swift").run()
            self.assertFalse(app.exception)
            reach = analysis_view(app, "Artist reach")
            self.assertFalse(reach.dataframe)
            self.assertFalse(any(control.label == "Artist" for control in reach.selectbox))
            self.assertTrue(any("No artists match" in item.value for item in reach.info))
            search = next(control for control in reach.text_input if control.label == "Artist search")
            search.set_value("säm").run()
            self.assertFalse(app.exception)
            self.assertTrue(analysis_view(app, "Artist reach").dataframe)

            self.select_view(app, "Label consistency")
            self.assertEqual(
                analysis_view(app, "Label consistency").dataframe[0].value["Label"].tolist(),
                ["Label A"],
            )

            self.select_view(app, "Chart lifespan")
            lifespan = analysis_view(app, "Chart lifespan")
            metrics = {metric.label: metric.value for metric in lifespan.metric}
            self.assertEqual(metrics["Song–country histories"], "1")
            self.assertEqual(lifespan.dataframe[0].value["Songs"].tolist(), [1])
            self.assertEqual(lifespan.dataframe[1].value["Track"].tolist(), ["First song"])

            self.scope_toggle(app).set_value(False).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.session_state["estonian_artists_only"])
            lifespan = analysis_view(app, "Chart lifespan")
            metrics = {metric.label: metric.value for metric in lifespan.metric}
            self.assertEqual(metrics["Song–country histories"], "2")
            self.assertEqual(lifespan.dataframe[0].value["Songs"].tolist(), [2])
            select_dashboard_view(app, "Label consistency")
            self.assertFalse(app.exception)
            self.assertEqual(
                set(analysis_view(app, "Label consistency").dataframe[0].value["Label"]),
                {"Label A", "Label B"},
            )
            self.assertFalse(self.scope_toggle(app).value)


if __name__ == "__main__":
    unittest.main()
