"""Check the artist scope across visible market metrics and charts."""

import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import duckdb
import streamlit as st
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from artist_scope import ArtistScopeUnavailable
from snapshots import TABLES
from test_dashboard import FIXTURE
from view_test_support import analysis_view, select_view


EMPTY_ARTWORK = {
    "image": "", "spotify_url": "", "title": "", "kind": "",
    "image_source": "", "available": False,
}


class MarketArtistScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        identifier = "a" * 32
        directory = self.root / "versions" / identifier
        directory.mkdir(parents=True)
        with duckdb.connect() as connection:
            connection.execute(FIXTURE)
            connection.execute("""
                INSERT INTO dim_artist VALUES ('spotify:artist:guest', 'Guest artist');
                INSERT INTO mart_songs_weekly VALUES
                ('2026-01-05','us','one','First song','Taylor Swift','Label A',100,5,7,true,false,NULL,NULL,100,NULL,true,2),
                ('2026-01-05','us','two','Second song','Other artist','Label B',500,2,7,true,false,NULL,NULL,500,NULL,true,1),
                ('2026-01-12','us','one','First song','Taylor Swift','Label A',200,2,7,true,true,100,5,100,100,false,2);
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

    def country(self, app):
        return next(control for control in app.selectbox if control.label == "Country")

    def artist_toggle(self, app):
        return next(control for control in app.toggle if control.label == "🇪🇪 Only Estonian artists")

    def assert_market(self, app, chart, country, streams, song_count, change, tracks, trend, hero):
        self.assertFalse(app.exception)
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(metrics["Chart streams"], streams)
        self.assertEqual(metrics["Charted songs"], str(song_count))
        self.assertEqual(metrics["Change from previous week"], change)
        self.assertEqual(app.dataframe[0].value["Track"].tolist(), tracks)
        self.assertIn(f"#1 · {hero}", [element.value for element in app.subheader])
        scale = next(control for control in app.selectbox if control.label == "Trend scale")
        self.assertEqual(scale.options, ["Focused linear", "From zero"])
        self.assertEqual(scale.value, "Focused linear")
        suffix = " · Estonian artists" if self.artist_toggle(app).value else ""
        headings = [element.value for element in app.markdown]
        self.assertIn(f"**Weekly chart streams{suffix}**", headings)
        self.assertTrue(any(
            heading.startswith(f"**Top songs in the selected week{suffix}**")
            for heading in headings
        ))
        self.assertEqual(chart.call_args_list[-2].args[0].data.chart_streams.tolist(), trend)
        self.assertEqual(self.country(app).value, country)

    def test_toggle_resets_country_once_and_changes_market_results(self):
        with (
            patch.dict(os.environ, {"DASHBOARD_DATA_DIR": str(self.root)}),
            patch("refresh.refresh_status", return_value={"can_refresh": False}),
            patch("artwork.lookup", return_value=EMPTY_ARTWORK),
            patch("artist_scope.estonian_artist_uris", return_value=("spotify:artist:guest",)),
            patch("streamlit.altair_chart", wraps=st.altair_chart) as chart,
        ):
            app = AppTest.from_file(self.app_file, default_timeout=30).run()
            self.assertFalse(app.exception)
            self.country(app).set_value("us").run()
            artist = next(control for control in app.selectbox if control.label == "Artist")
            self.assertEqual(artist.options, ["All artists", "Guest artist", "Other artist", "Taylor Swift"])
            artist.select("Other artist").run()
            self.assertEqual(app.metric[0].value, "999")
            self.assert_market(
                app, chart, "us", "999", 1, "+99.8%", ["Second song"], [500, 999], "Second song",
            )
            self.artist_toggle(app).set_value(True).run()
            self.assertEqual(self.country(app).value, "ee")
            self.assertEqual(
                next(control for control in app.selectbox if control.label == "Artist").options,
                ["All artists", "Guest artist"],
            )
            next(control for control in app.selectbox if control.label == "Week").set_value(date(2026, 1, 12)).run()
            self.assert_market(
                app, chart, "ee", "200", 1, "+100.0%",
                ["First song"], [100, 200], "First song",
            )
            self.country(app).set_value("us").run()
            self.assert_market(
                app, chart, "us", "200", 1, "+100.0%",
                ["First song"], [100, 200], "First song",
            )
            self.assertIn("include collaborations", self.artist_toggle(app).proto.help)
            self.artist_toggle(app).set_value(False).run()
            self.assert_market(
                app, chart, "us", "1,199", 2, "+99.8%",
                ["Second song", "First song"], [600, 1199], "Second song",
            )

    def test_analysis_filters_persist_across_main_tabs(self):
        with (
            patch.dict(os.environ, {"DASHBOARD_DATA_DIR": str(self.root)}),
            patch("refresh.refresh_status", return_value={"can_refresh": False}),
            patch("artwork.lookup", return_value=EMPTY_ARTWORK),
        ):
            app = AppTest.from_file(self.app_file, default_timeout=30).run()
            self.country(app).set_value("us").run()
            next(control for control in app.selectbox if control.label == "Label").set_value("Label A").run()
            next(control for control in app.selectbox if control.label == "Trend weeks").set_value(8).run()
            next(control for control in app.selectbox if control.label == "Trend scale").set_value("From zero").run()
            select_view(app, "Breakouts")
            breakout = analysis_view(app, "Breakouts")
            next(control for control in breakout.selectbox if control.label == "Country").select("All countries").run()
            reach = analysis_view(app, "Artist reach")
            next(control for control in reach.multiselect if control.label == "Countries").set_value(["us"]).run()
            reach = analysis_view(app, "Artist reach")
            next(control for control in reach.checkbox if control.label == "Complete weeks").set_value(False).run()
            select_view(app, "Label consistency")
            select_view(app, "Market overview")
            self.assertFalse(app.exception)
            self.assertEqual(self.country(app).value, "us")
            self.assertEqual(next(control for control in app.selectbox if control.label == "Label").value, "Label A")
            self.assertEqual(next(control for control in app.selectbox if control.label == "Trend weeks").value, 8)
            self.assertEqual(next(control for control in app.selectbox if control.label == "Trend scale").value, "From zero")
            select_view(app, "Breakouts")
            self.assertFalse(app.exception)
            breakout = analysis_view(app, "Breakouts")
            country = next(control for control in breakout.selectbox if control.label == "Country")
            self.assertEqual(country.options[country.index], "All countries")
            reach = analysis_view(app, "Artist reach")
            self.assertEqual(next(control for control in reach.multiselect if control.label == "Countries").value, ["us"])
            self.assertFalse(next(control for control in reach.checkbox if control.label == "Complete weeks").value)

    def test_unavailable_artist_list_does_not_display_unfiltered_metrics(self):
        with (
            patch.dict(os.environ, {"DASHBOARD_DATA_DIR": str(self.root)}),
            patch("refresh.refresh_status", return_value={"can_refresh": False}),
            patch("artwork.lookup", return_value=EMPTY_ARTWORK),
            patch(
                "artist_scope.estonian_artist_uris",
                side_effect=ArtistScopeUnavailable("The verified Estonian artist list is unavailable."),
            ),
        ):
            app = AppTest.from_file(self.app_file, default_timeout=30).run()
            self.artist_toggle(app).set_value(True).run()
            self.assertFalse(app.exception)
            self.assertTrue(any("artist list is unavailable" in item.value for item in app.info))
            self.assertFalse(app.metric)
            self.assertFalse(app.dataframe)


if __name__ == "__main__":
    unittest.main()
