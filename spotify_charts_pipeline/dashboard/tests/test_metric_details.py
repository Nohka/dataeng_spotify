"""Check artist identity, coverage, label examples, and chart duration."""

import sys
import unittest
from datetime import date
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import queries


FIXTURE = """
CREATE TABLE dim_artist (artist_uri VARCHAR, artist_name VARCHAR);
INSERT INTO dim_artist VALUES ('spotify:artist:one', 'Taylor Swift'),
    ('spotify:artist:two', 'Other artist'), ('spotify:artist:guest', 'Guest artist');
CREATE TABLE dim_country (country_code VARCHAR, country_name VARCHAR);
INSERT INTO dim_country VALUES ('ee', 'Estonia'), ('us', 'United States');
CREATE TABLE dim_song (
    song_id VARCHAR, track_name VARCHAR, artist_names VARCHAR, artist_uris VARCHAR,
    label VARCHAR, release_date DATE
);
INSERT INTO dim_song VALUES
    ('one','First song','Taylor Swift, Guest artist','spotify:artist:one|spotify:artist:guest','Label A','2026-01-01'),
    ('two','Second song','Other artist','spotify:artist:two','Label B','2026-01-10'),
    ('three','Third song','Guest artist','spotify:artist:guest','Label A','2026-02-01');
CREATE TABLE mart_songs_weekly (
    week_start DATE, country_code VARCHAR, song_id VARCHAR, label VARCHAR,
    weekly_streams BIGINT, best_rank INTEGER, is_complete_week BOOLEAN,
    is_prev_week_complete BOOLEAN, prev_week_streams BIGINT,
    prev_week_best_rank INTEGER, stream_gain_wow BIGINT,
    stream_growth_pct_wow DOUBLE, was_outside_top_n_prev_week BOOLEAN,
    streams_rank_in_week INTEGER
);
INSERT INTO mart_songs_weekly VALUES
    ('2026-01-05','ee','one','Label A',100,5,true,false,NULL,NULL,100,NULL,true,1),
    ('2026-01-12','ee','one','Label A',200,2,true,true,100,5,100,100,false,1),
    ('2026-01-12','ee','two','Label B',80,30,true,true,NULL,NULL,80,NULL,true,2),
    ('2026-02-02','ee','one','Label A',300,2,true,false,NULL,NULL,300,NULL,true,1),
    ('2026-02-02','ee','three','Label A',150,4,true,false,NULL,NULL,150,NULL,true,2);
CREATE TABLE mart_artist_country_weekly_presence (
    week_start DATE, country_code VARCHAR, artist_uri VARCHAR, chart_days INTEGER,
    best_rank INTEGER, rank_sum INTEGER, presence_points INTEGER,
    is_complete_week BOOLEAN
);
INSERT INTO mart_artist_country_weekly_presence VALUES
    ('2026-01-05','ee','spotify:artist:one',7,5,105,1302,true),
    ('2026-01-12','ee','spotify:artist:one',7,1,7,1400,true),
    ('2026-01-19','ee','spotify:artist:two',7,1,14,1393,true),
    ('2026-01-12','us','spotify:artist:one',3,10,93,510,false);
CREATE TABLE mart_song_chart_lifespan (
    song_id VARCHAR, country_code VARCHAR, release_date DATE,
    first_chart_date DATE, last_chart_date DATE, chart_days INTEGER,
    days_release_to_entry INTEGER, days_release_to_exit INTEGER,
    is_still_charting BOOLEAN
);
INSERT INTO mart_song_chart_lifespan VALUES
    ('one','ee','2026-01-01','2026-01-05','2026-01-18',14,4,17,false),
    ('two','ee','2026-01-10','2026-01-12','2026-01-12',1,2,2,false),
    ('three','ee','2026-02-01','2026-02-02','2026-02-21',20,1,20,true),
    ('two','us','2026-01-10','2026-01-12','2026-01-31',20,2,21,true);
"""


class MetricDetailTests(unittest.TestCase):
    def setUp(self):
        self.connection = duckdb.connect()
        self.addCleanup(self.connection.close)
        self.connection.execute(FIXTURE)
        self.start = date(2026, 1, 1)
        self.end = date(2026, 2, 28)

    def fetch(self, spec):
        return self.connection.execute(*spec).fetchdf()

    def test_song_details_keep_primary_artist_and_prior_streams(self):
        frame = self.fetch(queries.top_songs(
            "ee", date(2026, 1, 12), artist="spotify:artist:guest",
        ))
        self.assertEqual(frame.song_id.tolist(), ["one"])
        self.assertEqual(frame.primary_artist_uri.tolist(), ["spotify:artist:one"])
        self.assertEqual(frame.primary_artist_name.tolist(), ["Taylor Swift"])
        self.assertEqual(frame.prev_week_streams.tolist(), [100])

    def test_breakout_details_preserve_a_missing_prior_song(self):
        frame = self.fetch(queries.breakouts("ee", date(2026, 1, 12)))
        self.assertEqual(frame.song_id.tolist(), ["two"])
        self.assertEqual(frame.primary_artist_name.tolist(), ["Other artist"])
        self.assertTrue(frame.prev_week_streams.isna().all())

    def test_country_coverage_includes_weeks_without_the_artist(self):
        frame = self.fetch(queries.artist_reach(
            "spotify:artist:one", self.start, self.end, ("ee",),
        ))
        row = frame.iloc[0]
        self.assertEqual(row.charted_weeks, 2)
        self.assertEqual(row.available_weeks, 3)
        self.assertEqual(row.charted_week_pct, 66.7)
        self.assertEqual(row.avg_rank, 8.0)
        self.assertEqual(row.avg_presence_points_per_chart_day, 193.0)
        self.assertEqual(row.avg_presence_points_per_week, 900.7)
        self.assertEqual(row.country_code, "ee")

    def test_partial_week_is_optional_for_artist_coverage(self):
        spec = ("spotify:artist:one", self.start, self.end, ("us",))
        self.assertTrue(self.fetch(queries.artist_reach(*spec)).empty)
        row = self.fetch(queries.artist_reach(*spec, complete=False)).iloc[0]
        self.assertEqual(row.available_weeks, 1)
        self.assertEqual(row.charted_week_pct, 100.0)
        self.assertEqual(row.avg_rank, 31.0)

    def test_label_examples_use_only_new_hits_in_selected_months(self):
        frame = self.fetch(queries.label_consistency(
            date(2026, 2, 1), date(2026, 2, 1),
        ))
        self.assertEqual(frame.hit_songs.tolist(), [1])
        self.assertEqual(frame.artist_examples.tolist(), ["Guest artist"])
        self.assertEqual(frame.months_in_period.tolist(), [1])
        frame = self.fetch(queries.label_consistency(
            date(2026, 1, 1), date(2026, 2, 1), "Label A",
        ))
        self.assertEqual(frame.months_in_period.tolist(), [2])
        self.assertEqual(frame.pct_months_with_new_hit.tolist(), [100.0])
        self.assertIn("Taylor Swift", frame.iloc[0].artist_examples)

    def test_lifespan_cohort_separates_active_histories(self):
        row = self.fetch(queries.lifespan_cohort(
            self.start, self.end, ("ee",),
        )).iloc[0]
        self.assertEqual(row.songs, 3)
        self.assertEqual(row.completed_songs, 2)
        self.assertEqual(row.active_songs, 1)
        self.assertEqual(row.pct_still_charting, 33.3)
        frame = self.fetch(queries.lifespan_distribution(
            self.start, self.end, ("ee",), completed=False,
        ))
        self.assertEqual(frame.chart_day_band.tolist(), ["1 day", "8–14 days", "15–30 days"])
        self.assertEqual(frame.songs.tolist(), [1, 1, 1])
        self.assertEqual(frame.is_still_charting.tolist(), [False, False, True])
        self.assertEqual(frame.pct_songs.tolist(), [33.3, 33.3, 33.3])

    def test_lifespan_details_use_chart_days_and_exclude_active_by_default(self):
        frame = self.fetch(queries.lifespan_songs(
            self.start, self.end, ("ee",),
        ))
        self.assertEqual(frame.song_id.tolist(), ["one", "two"])
        self.assertEqual(frame.chart_days.tolist(), [14, 1])
        frame = self.fetch(queries.lifespan_songs(
            self.start, self.end, ("ee",), completed=False, limit=1,
        ))
        self.assertEqual(frame.track_name.tolist(), ["Third song"])
        self.assertTrue(frame.iloc[0].is_still_charting)

    def test_empty_country_selection_returns_no_lifespan_rows(self):
        for function in (
            queries.lifespan_cohort, queries.lifespan_distribution, queries.lifespan_songs,
        ):
            with self.subTest(function=function.__name__):
                self.assertTrue(self.fetch(function(self.start, self.end, ())).empty)


if __name__ == "__main__":
    unittest.main()
