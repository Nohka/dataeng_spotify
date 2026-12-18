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


if __name__ == "__main__":
    unittest.main()
