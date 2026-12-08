"""Check exact artist URI filters before market totals and song selection."""

import sys
import unittest
from datetime import date
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import queries
from test_metric_details import FIXTURE


class ArtistOriginFilterTests(unittest.TestCase):
    def setUp(self):
        self.connection = duckdb.connect()
        self.addCleanup(self.connection.close)
        self.connection.execute(FIXTURE)
        self.connection.execute("""
            INSERT INTO dim_artist VALUES ('spotify:artist:guest-extra', 'Unrelated artist');
            INSERT INTO dim_song VALUES (
                'prefix', 'Unrelated song', 'Unrelated artist',
                'spotify:artist:guest-extra', 'Label A', '2026-01-01'
            );
            INSERT INTO mart_songs_weekly VALUES (
                '2026-01-12','ee','prefix','Label A',500,1,true,true,250,1,250,100,false,1
            );
        """)
        self.week = date(2026, 1, 12)
        self.verified = ("spotify:artist:guest",)

    def fetch(self, spec):
        return self.connection.execute(*spec).fetchdf()

    def test_none_keeps_all_artists(self):
        default = self.fetch(queries.top_songs("ee", self.week))
        explicit = self.fetch(queries.top_songs("ee", self.week, estonian_artist_uris=None))
        self.assertEqual(default.song_id.tolist(), explicit.song_id.tolist())
        self.assertEqual(set(default.song_id), {"one", "two", "prefix"})

    def test_a_credited_guest_includes_the_collaboration_without_a_substring_match(self):
        frame = self.fetch(queries.top_songs(
            "ee", self.week, estonian_artist_uris=self.verified,
        ))
        self.assertEqual(frame.song_id.tolist(), ["one"])
        self.assertEqual(frame.primary_artist_uri.tolist(), ["spotify:artist:one"])
        self.assertEqual(frame.weekly_streams.tolist(), [200])

    def test_multiple_verified_artists_match_any_credit(self):
        frame = self.fetch(queries.top_songs(
            "ee", self.week,
            estonian_artist_uris=self.verified + ("spotify:artist:two",),
        ))
        self.assertEqual(frame.song_id.tolist(), ["one", "two"])

    def test_empty_verified_list_returns_no_market_rows(self):
        specs = [
            queries.top_songs("ee", self.week, estonian_artist_uris=()),
            queries.market_summary("ee", self.week, estonian_artist_uris=()),
            queries.market_trend(
                "ee", date(2026, 1, 1), date(2026, 2, 28), estonian_artist_uris=(),
            ),
        ]
        for index, spec in enumerate(specs):
            with self.subTest(query=index):
                self.assertTrue(self.fetch(spec).empty)

    def test_summary_and_trend_apply_the_same_filter_before_totals(self):
        summary = self.fetch(queries.market_summary(
            "ee", self.week, estonian_artist_uris=self.verified,
        ))
        self.assertEqual(summary.chart_streams.tolist(), [100, 200])
        self.assertEqual(summary.charted_songs.tolist(), [1, 1])
        trend = self.fetch(queries.market_trend(
            "ee", date(2026, 1, 1), date(2026, 2, 28),
            estonian_artist_uris=self.verified,
        ))
        self.assertEqual(trend.chart_streams.tolist(), [100, 200, 450])
        self.assertEqual(trend.charted_songs.tolist(), [1, 1, 2])

    def test_existing_label_and_artist_filters_remain_intersections(self):
        included = self.fetch(queries.top_songs(
            "ee", self.week, "Label A", "spotify:artist:one",
            estonian_artist_uris=self.verified,
        ))
        self.assertEqual(included.song_id.tolist(), ["one"])
        for options in (
            {"label": "Label B"},
            {"artist": "spotify:artist:two"},
        ):
            with self.subTest(options=options):
                self.assertTrue(self.fetch(queries.top_songs(
                    "ee", self.week, **options, estonian_artist_uris=self.verified,
                )).empty)

    def test_verified_filter_applies_before_the_limit(self):
        frame = self.fetch(queries.top_songs(
            "ee", self.week, None, None, 1, self.verified,
        ))
        self.assertEqual(frame.song_id.tolist(), ["one"])

    def test_artist_identifiers_remain_bound_values(self):
        untrusted = ("spotify:artist:guest') OR TRUE --",)
        spec = queries.top_songs("ee", self.week, estonian_artist_uris=untrusted)
        self.assertNotIn(untrusted[0], spec[0])
        self.assertIn(list(untrusted), spec[1])
        self.assertTrue(self.fetch(spec).empty)

    def test_missing_artist_credits_do_not_match(self):
        self.connection.execute("UPDATE dim_song SET artist_uris = NULL WHERE song_id = 'one'")
        self.assertTrue(self.fetch(queries.top_songs(
            "ee", self.week, estonian_artist_uris=self.verified,
        )).empty)


if __name__ == "__main__":
    unittest.main()
