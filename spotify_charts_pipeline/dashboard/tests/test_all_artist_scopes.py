"""Check the artist scope across breakouts, reach, labels, and lifespan."""

import sys
import unittest
from datetime import date
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import queries
from test_metric_details import FIXTURE


class AllArtistScopeTests(unittest.TestCase):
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
            INSERT INTO mart_songs_weekly VALUES
                ('2026-01-12','ee','prefix','Label A',500,1,true,true,100,25,400,400,true,1),
                ('2026-03-02','ee','two','Label B',5000,8,true,true,1000,25,4000,400,true,1);
            UPDATE mart_songs_weekly
            SET best_rank = 25 WHERE song_id = 'one' AND week_start = '2026-01-05';
            UPDATE mart_songs_weekly
            SET prev_week_best_rank = 25, was_outside_top_n_prev_week = true
            WHERE song_id = 'one' AND week_start = '2026-01-12';
            UPDATE mart_songs_weekly SET best_rank = 8
            WHERE song_id = 'two' AND week_start = '2026-01-12';
        """)
        self.start, self.end = date(2026, 1, 1), date(2026, 3, 31)
        self.week = date(2026, 1, 12)
        self.verified = ("spotify:artist:guest",)

    def fetch(self, spec):
        return self.connection.execute(*spec).fetchdf()

    def scoped_queries(self, identifiers):
        options = {"estonian_artist_uris": identifiers}
        return [
            queries.artists("", **options),
            queries.breakouts("ee", self.week, **options),
            queries.artist_reach("spotify:artist:one", self.start, self.end, ("ee",), **options),
            queries.label_consistency(self.start, self.end, **options),
            queries.lifespan(self.start, self.end, ("ee",), **options),
            queries.lifespan_cohort(self.start, self.end, ("ee",), **options),
            queries.lifespan_distribution(self.start, self.end, ("ee",), **options),
            queries.lifespan_songs(self.start, self.end, ("ee",), **options),
        ]

    def test_artist_search_only_returns_exact_verified_profiles(self):
        frame = self.fetch(queries.artists("", estonian_artist_uris=self.verified))
        self.assertEqual(frame.artist_uri.tolist(), ["spotify:artist:guest"])
        self.assertEqual(frame.artist_name.tolist(), ["Guest artist"])
        self.assertTrue(self.fetch(queries.artists(
            "Taylor", estonian_artist_uris=self.verified,
        )).empty)

    def test_breakout_scope_includes_a_collaboration_and_excludes_uri_substrings(self):
        frame = self.fetch(queries.breakouts(
            "ee", self.week, limit=1, estonian_artist_uris=self.verified,
        ))
        self.assertEqual(frame.song_id.tolist(), ["one"])
        self.assertEqual(frame.primary_artist_uri.tolist(), ["spotify:artist:one"])
        self.assertEqual(frame.stream_gain_wow.tolist(), [100])
        self.assertTrue(self.fetch(queries.breakouts(
            "ee", self.week, minimum_streams=201, estonian_artist_uris=self.verified,
        )).empty)

    def test_cross_country_breakouts_keep_country_completeness_and_exclude_global(self):
        self.connection.execute("""
            INSERT INTO dim_country VALUES ('global', 'Worldwide');
            INSERT INTO mart_songs_weekly VALUES
                ('2026-01-12','us','one','Label A',250,3,true,true,10,25,240,2400,true,1),
                ('2026-01-12','us','two','Label B',10000,1,false,true,10,25,9990,99900,true,1),
                ('2026-01-12','global','one','Label A',100000,1,true,true,10,25,99990,999900,true,1),
                ('2026-07-06','global','one','Label A',100000,1,true,true,10,25,99990,999900,true,1),
                ('2026-07-13','us','one','Label A',100000,1,false,true,10,25,99990,999900,true,1);
        """)
        frame = self.fetch(queries.breakouts(None, self.week))
        self.assertEqual(frame.country_name.tolist(), ["Estonia", "United States", "Estonia", "Estonia"])
        self.assertEqual(frame.stream_gain_wow.tolist(), [400, 240, 100, 80])
        scoped = self.fetch(queries.breakouts(
            None, self.week, estonian_artist_uris=self.verified,
        ))
        self.assertEqual(scoped.country_name.tolist(), ["United States", "Estonia"])
        self.assertEqual(scoped.song_id.tolist(), ["one", "one"])
        weeks = self.fetch(queries.weeks(None, breakout=True)).week_start.dt.date.tolist()
        self.assertIn(self.week, weeks)
        self.assertNotIn(date(2026, 7, 6), weeks)
        self.assertNotIn(date(2026, 7, 13), weeks)

    def test_artist_reach_filters_the_artist_but_preserves_all_observed_country_weeks(self):
        self.assertTrue(self.fetch(queries.artist_reach(
            "spotify:artist:one", self.start, self.end, ("ee",),
            estonian_artist_uris=self.verified,
        )).empty)
        row = self.fetch(queries.artist_reach(
            "spotify:artist:one", self.start, self.end, ("ee",),
            estonian_artist_uris=("spotify:artist:one",),
        )).iloc[0]
        self.assertEqual(row.charted_weeks, 2)
        self.assertEqual(row.available_weeks, 3)
        self.assertEqual(row.charted_week_pct, 66.7)
        self.assertEqual(row.avg_rank, 8.0)

    def test_label_scope_keeps_first_hit_dates_and_all_observed_months(self):
        frame = self.fetch(queries.label_consistency(
            self.start, self.end, estonian_artist_uris=self.verified,
        ))
        self.assertEqual(frame.label_name.tolist(), ["Label A"])
        self.assertEqual(frame.hit_songs.tolist(), [2])
        self.assertEqual(frame.months_with_new_hit.tolist(), [2])
        self.assertEqual(frame.months_in_period.tolist(), [3])
        self.assertEqual(frame.pct_months_with_new_hit.tolist(), [66.7])
        self.assertNotIn("Unrelated artist", frame.iloc[0].artist_examples)
        self.assertNotIn("Other artist", frame.iloc[0].artist_examples)
        self.assertIn("Taylor Swift", frame.iloc[0].artist_examples)
        february = self.fetch(queries.label_consistency(
            date(2026, 2, 1), date(2026, 2, 1), "Label A",
            estonian_artist_uris=self.verified,
        ))
        self.assertEqual(february.hit_songs.tolist(), [1])
        self.assertEqual(february.artist_examples.tolist(), ["Guest artist"])
        self.assertTrue(self.fetch(queries.label_consistency(
            self.start, self.end, "Label B", estonian_artist_uris=self.verified,
        )).empty)

    def test_lifespan_scope_keeps_release_cohorts_and_chart_status(self):
        options = {"estonian_artist_uris": self.verified}
        cohort = self.fetch(queries.lifespan_cohort(
            self.start, self.end, ("ee",), **options,
        )).iloc[0]
        self.assertEqual(cohort.songs, 2)
        self.assertEqual(cohort.completed_songs, 1)
        self.assertEqual(cohort.active_songs, 1)
        self.assertEqual(cohort.pct_still_charting, 50.0)
        summary = self.fetch(queries.lifespan(
            self.start, self.end, ("ee",), **options,
        )).iloc[0]
        self.assertEqual(summary.songs, 1)
        self.assertEqual(summary.median_chart_days, 14)
        details = self.fetch(queries.lifespan_songs(
            self.start, self.end, ("ee",), completed=False, **options,
        ))
        self.assertEqual(details.song_id.tolist(), ["three", "one"])
        self.assertEqual(details.is_still_charting.tolist(), [True, False])
        january = self.fetch(queries.lifespan_songs(
            self.start, date(2026, 1, 31), ("ee",), completed=False, **options,
        ))
        self.assertEqual(january.song_id.tolist(), ["one"])

    def test_lifespan_distribution_denominator_uses_scoped_histories_in_each_country(self):
        options = {"estonian_artist_uris": self.verified}
        frame = self.fetch(queries.lifespan_distribution(
            self.start, self.end, ("ee",), completed=False, **options,
        ))
        self.assertEqual(frame.chart_day_band.tolist(), ["8–14 days", "15–30 days"])
        self.assertEqual(frame.pct_songs.tolist(), [50.0, 50.0])
        completed = self.fetch(queries.lifespan_distribution(
            self.start, self.end, ("ee",), **options,
        ))
        self.assertEqual(completed.songs.tolist(), [1])
        self.assertEqual(completed.pct_songs.tolist(), [100.0])

    def test_empty_verified_list_returns_no_rows_in_every_view(self):
        for index, spec in enumerate(self.scoped_queries(())):
            with self.subTest(query=index):
                self.assertTrue(self.fetch(spec).empty)

    def test_all_scoped_queries_bind_untrusted_identifiers(self):
        identifier = "spotify:artist:guest') OR TRUE --"
        for index, spec in enumerate(self.scoped_queries((identifier,))):
            with self.subTest(query=index):
                self.assertNotIn(identifier, spec[0])
                self.assertIn([identifier], spec[1])
                self.assertTrue(self.fetch(spec).empty)

    def test_default_queries_match_an_explicit_unfiltered_scope(self):
        defaults = [
            queries.artists(""),
            queries.breakouts("ee", self.week),
            queries.artist_reach("spotify:artist:one", self.start, self.end, ("ee",)),
            queries.label_consistency(self.start, self.end),
            queries.lifespan(self.start, self.end, ("ee",)),
            queries.lifespan_cohort(self.start, self.end, ("ee",)),
            queries.lifespan_distribution(self.start, self.end, ("ee",)),
            queries.lifespan_songs(self.start, self.end, ("ee",)),
        ]
        for index, (default, explicit) in enumerate(zip(defaults, self.scoped_queries(None))):
            with self.subTest(query=index):
                self.assertTrue(self.fetch(default).equals(self.fetch(explicit)))


if __name__ == "__main__":
    unittest.main()
