"""Check visible column names, artist colors, and chart comparisons."""

import colorsys
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import presentation


def songs():
    return pd.DataFrame([
        {
            "week_start": "2026-11-09", "market_stream_rank": 1,
            "track_name": "First song", "artist_names": "Artist One",
            "primary_artist_uri": "spotify:artist:one",
            "primary_artist_name": "Artist One", "weekly_streams": 200,
            "prev_week_streams": 100, "stream_growth_pct_wow": 100.0,
            "stream_gain_wow": 100, "image": "https://i.scdn.co/image/one",
            "spotify_url": "https://open.spotify.com/track/one",
        },
        {
            "week_start": "2026-11-09", "market_stream_rank": 2,
            "track_name": "Second song", "artist_names": "Artist Two",
            "primary_artist_uri": "spotify:artist:two",
            "primary_artist_name": "Artist Two", "weekly_streams": 150,
            "prev_week_streams": 200, "stream_growth_pct_wow": -25.0,
            "stream_gain_wow": -50, "image": "",
            "spotify_url": "https://open.spotify.com/track/two",
        },
        {
            "week_start": "2026-11-09", "market_stream_rank": 3,
            "track_name": "Third song", "artist_names": "Artist One, Guest",
            "primary_artist_uri": "spotify:artist:one",
            "primary_artist_name": "Artist One", "weekly_streams": 100,
            "prev_week_streams": None, "stream_growth_pct_wow": None,
            "stream_gain_wow": 100, "image": "",
            "spotify_url": "https://open.spotify.com/track/three",
        },
    ])


class PresentationTests(unittest.TestCase):
    def test_artist_colors_remain_stable_after_a_filter_or_sort(self):
        full = presentation.colored_tracks(songs())
        filtered = presentation.colored_tracks(songs().iloc[[2, 0]])
        self.assertEqual(full.iloc[0].artist_color, full.iloc[2].artist_color)
        self.assertNotEqual(full.iloc[0].artist_color, full.iloc[1].artist_color)
        self.assertEqual(filtered.artist_color.tolist(), [full.iloc[2].artist_color, full.iloc[0].artist_color])
        self.assertRegex(full.iloc[0].artist_color, r"^#[0-9a-f]{6}$")

    def test_missing_artist_uri_uses_the_credited_name(self):
        row = pd.Series({"primary_artist_uri": None, "primary_artist_name": "Artist One"})
        self.assertEqual(presentation.artist_key(row), "Artist One")

    def test_close_real_artist_colors_use_the_same_separated_chart_and_table_palette(self):
        frame = songs().iloc[:2].copy()
        keys = ["spotify:artist:6kvEy25jX5e1RtdFn1Eo3X", "spotify:artist:45dkTj5sMRSjrmBSBeiHym"]
        frame["primary_artist_uri"] = keys
        palette = presentation.artist_palette(frame)
        hues = [
            colorsys.rgb_to_hls(*[int(palette[key][index:index + 2], 16) / 255 for index in (1, 3, 5)])[0]
            for key in keys
        ]
        distance = min(abs(hues[0] - hues[1]), 1 - abs(hues[0] - hues[1]))
        self.assertGreater(distance, 1 / 12)
        self.assertEqual(palette, presentation.artist_palette(frame.iloc[::-1]))
        spec = presentation.song_chart(frame).to_dict()
        colors = spec["layer"][0]["encoding"]["color"]["scale"]
        self.assertEqual(dict(zip(colors["domain"], colors["range"])), palette)
        with patch.object(presentation.st, "dataframe") as display, patch.object(
            presentation.st, "download_button"
        ):
            presentation.metric_table(
                frame, ["track_name", "artist_names"], "songs.csv", artist_rows=True,
            )
        styles = display.call_args.args[0]._compute().ctx
        for row, key in enumerate(keys):
            self.assertEqual(dict(styles[(row, 0)])["background-color"], presentation.tint(palette[key]))
            self.assertEqual(dict(styles[(row, 1)])["color"], palette[key])

    def test_tooltip_artist_credits_use_readable_separators_without_a_source_change(self):
        frame = songs()
        frame.loc[0, "artist_names"] = "Artist One|Guest"
        formatted = presentation.colored_tracks(frame)
        self.assertEqual(formatted.iloc[0].artist_names, "Artist One · Guest")
        self.assertEqual(frame.iloc[0].artist_names, "Artist One|Guest")

    def test_growth_style_distinguishes_positive_negative_and_missing(self):
        self.assertIn("#087F5B", presentation.change_style(2))
        self.assertIn("#B42318", presentation.change_style(-2))
        self.assertEqual(presentation.change_style(float("nan")), presentation.change_style(0))

    def test_visible_table_and_download_use_readable_columns(self):
        with patch.object(presentation.st, "dataframe") as display, patch.object(
            presentation.st, "download_button"
        ) as download:
            presentation.metric_table(
                songs(), [
                    "market_stream_rank", "track_name", "artist_names",
                    "weekly_streams", "stream_growth_pct_wow",
                ], "songs.csv", artist_rows=True,
            )
        styled = display.call_args.args[0]
        self.assertEqual(
            styled.data.columns.tolist(), ["Top", "Track", "Artist(s)", "Streams", "Change (%)"],
        )
        csv = download.call_args.args[1].decode()
        self.assertEqual(csv.splitlines()[0], "Top,Track,Artist(s),Streams,Change (%)")
        self.assertNotIn("week_start", csv)
        self.assertEqual(download.call_args.args[2], "songs.csv")
        styles = styled._compute().ctx
        first_background = dict(styles[(0, 0)])["background-color"]
        third_background = dict(styles[(2, 0)])["background-color"]
        expected = presentation.tint(presentation.artist_color("spotify:artist:one"))
        self.assertEqual(first_background, expected)
        self.assertEqual(third_background, expected)
        self.assertEqual(dict(styles[(0, 4)])["color"], "#087F5B")
        self.assertEqual(dict(styles[(1, 4)])["color"], "#B42318")

    def test_song_chart_compares_weekly_streams_with_adjacent_bars(self):
        spec = presentation.song_chart(songs(), previous=True).to_dict()
        bar = spec["layer"][0]
        self.assertEqual(bar["mark"]["type"], "bar")
        self.assertEqual(bar["transform"][0]["fold"], ["weekly_streams", "prev_week_streams"])
        self.assertEqual(bar["encoding"]["x"]["field"], "bar_streams")
        self.assertTrue(bar["encoding"]["x"]["scale"]["zero"])
        self.assertEqual(bar["encoding"]["yOffset"]["field"], "period")
        self.assertEqual(bar["encoding"]["yOffset"]["sort"], ["This week", "Previous week"])
        opacity = bar["encoding"]["opacity"]
        self.assertEqual(opacity["scale"]["domain"], ["This week", "Previous week"])
        self.assertGreater(opacity["scale"]["range"][0], opacity["scale"]["range"][1])
        self.assertEqual(opacity["legend"]["orient"], "top")
        self.assertEqual(bar["encoding"]["href"]["field"], "spotify_url")
        image = [item for item in bar["encoding"]["tooltip"] if item["field"] == "image"]
        self.assertEqual(image[0]["title"], "image")
        self.assertIsNone(bar["encoding"]["y"]["axis"])
        palette = bar["encoding"]["color"]["scale"]
        self.assertEqual(len(palette["domain"]), 2)
        self.assertEqual(palette["range"][0], presentation.artist_color("spotify:artist:one"))

    def test_previous_week_bars_allow_a_decline_and_omit_an_absent_baseline(self):
        spec = presentation.song_chart(songs(), previous=True).to_dict()
        bar = spec["layer"][0]
        data = spec["datasets"][spec["data"]["name"]]
        declining = next(row for row in data if row["track_name"] == "Second song")
        self.assertGreater(declining["prev_week_streams"], declining["weekly_streams"])
        self.assertEqual(declining["label_streams"], declining["prev_week_streams"])
        scale = bar["encoding"]["x"]["scale"]
        self.assertNotIn("domain", scale)
        self.assertNotIn("domainMax", scale)
        absent = next(row for row in data if row["track_name"] == "Third song")
        self.assertIsNone(absent["prev_week_streams"])
        self.assertEqual(absent["label_streams"], absent["weekly_streams"])
        self.assertEqual(bar["transform"][0]["as"], ["week_measure", "bar_streams"])
        self.assertEqual(bar["transform"][1]["filter"], "isValid(datum.bar_streams)")

    def test_title_and_artist_labels_follow_each_bar_with_distinct_styles(self):
        for options in ({}, {"previous": True}, {"value": "stream_gain_wow"}):
            with self.subTest(options=options):
                spec = presentation.song_chart(songs(), **options).to_dict()
                bar, title, artist = spec["layer"]
                for label in (title, artist):
                    self.assertEqual(label["mark"]["type"], "text")
                    self.assertEqual(label["mark"]["align"], "left")
                    self.assertEqual(label["mark"]["dx"], 8)
                    self.assertEqual(label["encoding"]["x"]["field"], "label_streams")
                    self.assertEqual(
                        label["encoding"]["x"]["scale"], bar["encoding"]["x"]["scale"],
                    )
                    self.assertIn("width", label["mark"]["limit"]["expr"])
                self.assertEqual(title["encoding"]["text"]["field"], "chart_title")
                self.assertEqual(artist["encoding"]["text"]["field"], "chart_artist")
                self.assertGreater(title["mark"]["fontSize"], artist["mark"]["fontSize"])
                self.assertEqual(title["mark"]["fontWeight"], 700)
                self.assertNotEqual(title["mark"]["color"], artist["mark"]["color"])
                self.assertLess(title["mark"]["dy"], 0)
                self.assertGreater(artist["mark"]["dy"], 0)
                data = spec["datasets"][spec["data"]["name"]]
                self.assertEqual(data[0]["chart_title"], "1. First song")
                self.assertEqual(data[2]["chart_artist"], "Artist One, Guest")
                if not options:
                    self.assertEqual([row["label_streams"] for row in data], [200, 150, 100])

    def test_breakout_chart_uses_stream_gain_and_preserves_negative_values(self):
        spec = presentation.song_chart(
            songs(), value="stream_gain_wow", title="Stream gain",
        ).to_dict()
        bar = spec["layer"][0]
        self.assertEqual(bar["encoding"]["x"]["field"], "stream_gain_wow")
        self.assertTrue(bar["encoding"]["x"]["scale"]["zero"])
        data = spec["datasets"][spec["data"]["name"]]
        self.assertEqual([row["stream_gain_wow"] for row in data], [100, -50, 100])
        self.assertEqual([row["label_streams"] for row in data], [100, 0, 100])
        self.assertTrue(any(
            item["field"] == "stream_gain_wow" for item in bar["encoding"]["tooltip"]
        ))

    def test_percentage_columns_use_a_zero_to_one_hundred_bar(self):
        frame = pd.DataFrame({"pct_months_with_new_hit": [75.0]})
        with patch.object(presentation.st, "dataframe") as display, patch.object(
            presentation.st, "download_button"
        ):
            presentation.metric_table(
                frame, ["pct_months_with_new_hit"], "labels.csv",
                progress=["pct_months_with_new_hit"],
            )
        config = display.call_args.kwargs["column_config"]["Consistency (%)"]["type_config"]
        self.assertEqual(config["type"], "progress")
        self.assertEqual(config["min_value"], 0)
        self.assertEqual(config["max_value"], 100)

    def test_stream_counts_use_grouped_integers(self):
        frame = pd.DataFrame({"weekly_streams": [47883.0]})
        with patch.object(presentation.st, "dataframe") as display, patch.object(
            presentation.st, "download_button"
        ):
            presentation.metric_table(frame, ["weekly_streams"], "songs.csv")
        markup = display.call_args.args[0].to_html()
        self.assertIn("47,883", markup)
        self.assertNotIn("47883.000000", markup)

    def test_country_flags_include_a_worldwide_indicator(self):
        self.assertEqual(presentation.country_flag("ee"), "🇪🇪")
        self.assertEqual(presentation.country_flag("global"), "🌐")
        self.assertEqual(presentation.country_flag("unknown"), "🌍")


if __name__ == "__main__":
    unittest.main()
