"""Check domestic and foreign artist presence in the selected observations."""

import sys
import unittest
from datetime import date
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import queries
from test_metric_details import FIXTURE as LABEL_FIXTURE


FIXTURE = """
CREATE TABLE dim_artist (artist_uri VARCHAR, artist_name VARCHAR);
INSERT INTO dim_artist VALUES
    ('spotify:artist:local', 'Domestic artist'),
    ('spotify:artist:export', 'Export artist'),
    ('spotify:artist:foreign', 'Foreign-only artist'),
    ('spotify:artist:export-extra', 'Unverified artist');
CREATE TABLE dim_country (country_code VARCHAR, country_name VARCHAR);
INSERT INTO dim_country VALUES
    ('ee', 'Estonia'), ('fi', 'Finland'), ('us', 'United States'),
    ('global', 'Global');
CREATE TABLE mart_artist_country_weekly_presence (
    week_start DATE, country_code VARCHAR, artist_uri VARCHAR, chart_days INTEGER,
    rank_sum INTEGER, presence_points INTEGER, is_complete_week BOOLEAN
);
INSERT INTO mart_artist_country_weekly_presence VALUES
    ('2026-01-05','ee','spotify:artist:local',2,302,100,true),
    ('2026-01-12','ee','spotify:artist:local',2,202,200,true),
    ('2026-01-05','ee','spotify:artist:export',3,3,600,true),
    ('2026-01-05','us','spotify:artist:export',4,404,400,true),
    ('2026-01-12','fi','spotify:artist:export',2,102,300,true),
    ('2026-01-12','us','spotify:artist:export',1,1,200,false),
    ('2026-01-12','us','spotify:artist:foreign',1,101,100,true),
    ('2026-01-05','us','spotify:artist:export-extra',7,7,1400,true),
    ('2026-01-05','global','spotify:artist:local',7,7,1400,true),
    ('2026-01-19','us','spotify:artist:local',7,7,1400,true);
"""

VERIFIED = (
    "spotify:artist:local", "spotify:artist:export", "spotify:artist:foreign",
)

SONG_FIXTURE = """
CREATE TABLE dim_song (song_id VARCHAR, artist_uris VARCHAR);
INSERT INTO dim_song VALUES
    ('collaboration', 'spotify:artist:local|spotify:artist:export|spotify:artist:local'),
    ('domestic', 'spotify:artist:local'),
    ('export', 'spotify:artist:export'),
    ('unverified', 'spotify:artist:export-extra'),
    ('foreign', 'spotify:artist:foreign');
CREATE TABLE mart_songs_weekly (
    week_start DATE, country_code VARCHAR, song_id VARCHAR,
    weekly_streams BIGINT, is_complete_week BOOLEAN
);
INSERT INTO mart_songs_weekly VALUES
    ('2026-01-05','ee','collaboration',100,true),
    ('2026-01-05','us','collaboration',300,true),
    ('2026-01-12','us','collaboration',200,false),
    ('2026-01-12','ee','domestic',50,true),
    ('2026-01-12','fi','export',20,true),
    ('2026-01-12','us','unverified',900,true),
    ('2026-01-12','us','foreign',30,true),
    ('2026-01-05','global','collaboration',400,true),
    ('2026-01-19','us','domestic',500,true);
"""


class ArtistReachTrendTests(unittest.TestCase):
    def setUp(self):
        self.connection = duckdb.connect()
        self.addCleanup(self.connection.close)
        self.connection.execute(FIXTURE)
        self.start = date(2026, 1, 5)
        self.end = date(2026, 1, 12)

    def fetch(self, spec):
        return self.connection.execute(*spec).fetchdf()

    def test_trend_uses_selected_artist_and_complete_real_country_weeks(self):
        frame = self.fetch(queries.artist_reach_trend(
            "spotify:artist:export", self.start, self.end,
        ))
        self.assertEqual(frame.week_start.dt.date.tolist(), [self.start, self.end])
        self.assertEqual(frame.presence_points.tolist(), [1000, 300])
        self.assertEqual(frame.chart_days.tolist(), [7, 2])
        self.assertEqual(frame.avg_rank.tolist(), [58.1, 51])
        self.assertEqual(frame.country_count.tolist(), [2, 1])

    def test_trend_respects_country_range_and_incomplete_week_option(self):
        frame = self.fetch(queries.artist_reach_trend(
            "spotify:artist:export", self.end, self.end, ("us",), complete=False,
        ))
        self.assertEqual(frame.presence_points.tolist(), [200])
        self.assertEqual(frame.chart_days.tolist(), [1])
        self.assertEqual(frame.avg_rank.tolist(), [1])
        self.assertEqual(frame.country_count.tolist(), [1])
        self.assertTrue(self.fetch(queries.artist_reach_trend(
            "spotify:artist:export", self.end, self.end, ("us",),
        )).empty)
        frame = self.fetch(queries.artist_reach_trend(
            "spotify:artist:local", self.start, self.end,
        ))
        self.assertEqual(frame.presence_points.tolist(), [100, 200])

    def test_trend_optional_verified_scope_restricts_selected_artist(self):
        for identifiers in ((), ("spotify:artist:local",), ("spotify:artist:missing",)):
            with self.subTest(identifiers=identifiers):
                self.assertTrue(self.fetch(queries.artist_reach_trend(
                    "spotify:artist:export", self.start, self.end,
                    estonian_artist_uris=identifiers,
                )).empty)
        frame = self.fetch(queries.artist_reach_trend(
            "spotify:artist:export", self.start, self.end,
            estonian_artist_uris=VERIFIED,
        ))
        self.assertEqual(frame.presence_points.tolist(), [1000, 300])


class CreditedSongReachTests(unittest.TestCase):
    def setUp(self):
        self.connection = duckdb.connect()
        self.addCleanup(self.connection.close)
        self.connection.execute(FIXTURE)
        self.connection.execute(SONG_FIXTURE)
        self.start = date(2026, 1, 5)
        self.end = date(2026, 1, 12)

    def fetch(self, spec):
        return self.connection.execute(*spec).fetchdf()

    def overview(self, **options):
        return self.fetch(queries.estonian_song_reach(
            self.start, self.end, VERIFIED, **options,
        )).set_index("artist_uri")

    def test_full_song_streams_apply_once_to_each_credited_artist(self):
        frame = self.overview()
        self.assertEqual(set(frame.index), set(VERIFIED))
        row = frame.loc["spotify:artist:local"]
        self.assertEqual(row.streams, 450)
        self.assertEqual(row.estonia_streams, 150)
        self.assertEqual(row.foreign_streams, 300)
        self.assertEqual(row.foreign_share_pct, 66.7)
        self.assertEqual(row.song_count, 2)
        self.assertEqual(row.country_count, 2)
        self.assertEqual(row.foreign_country_count, 1)
        self.assertEqual(row.strongest_country, "United States")
        self.assertEqual(row.strongest_country_code, "us")
        self.assertEqual(row.strongest_foreign_country_code, "us")
        row = frame.loc["spotify:artist:export"]
        self.assertEqual(row.streams, 420)
        self.assertEqual(row.estonia_streams, 100)
        self.assertEqual(row.foreign_streams, 320)
        self.assertEqual(row.foreign_share_pct, 76.2)
        self.assertEqual(row.song_count, 2)
        self.assertEqual(row.foreign_country_count, 2)

    def test_map_counts_collaborations_once_across_verified_artists(self):
        frame = self.fetch(queries.song_reach_countries(
            self.start, self.end, VERIFIED,
        )).set_index("country_code")
        self.assertEqual(set(frame.index), {"ee", "us", "fi"})
        self.assertEqual(frame.streams.sum(), 500)
        self.assertEqual(frame.loc["ee"].streams, 150)
        self.assertEqual(frame.loc["ee"].song_count, 2)
        self.assertEqual(frame.loc["ee"].artist_count, 2)
        self.assertEqual(frame.loc["ee"].observed_weeks, 2)
        self.assertEqual(frame.loc["us"].streams, 330)
        self.assertEqual(frame.loc["us"].artist_count, 3)
        self.assertEqual(frame.loc["us"].song_count, 2)

    def test_duplicate_observations_and_repeated_credits_do_not_multiply_streams(self):
        self.connection.execute(
            "INSERT INTO mart_songs_weekly "
            "SELECT * FROM mart_songs_weekly WHERE song_id = 'collaboration'"
        )
        frame = self.overview()
        self.assertEqual(frame.loc["spotify:artist:local"].streams, 450)
        self.assertEqual(frame.loc["spotify:artist:export"].streams, 420)
        countries = self.fetch(queries.song_reach_countries(
            self.start, self.end, VERIFIED,
        ))
        self.assertEqual(countries.streams.sum(), 500)

    def test_country_selection_changes_totals_and_strongest_country(self):
        frame = self.overview(countries=("ee",))
        self.assertEqual(set(frame.index), {"spotify:artist:local", "spotify:artist:export"})
        row = frame.loc["spotify:artist:local"]
        self.assertEqual(row.streams, 150)
        self.assertEqual(row.foreign_streams, 0)
        self.assertEqual(row.foreign_share_pct, 0)
        self.assertEqual(row.foreign_country_count, 0)
        self.assertIsNone(row.strongest_foreign_country)
        self.assertIsNone(row.strongest_foreign_country_code)
        row = self.overview(countries=("fi",)).loc["spotify:artist:export"]
        self.assertEqual(row.streams, 20)
        self.assertEqual(row.foreign_share_pct, 100)
        self.assertEqual(row.strongest_country_code, "fi")
        countries = self.fetch(queries.song_reach_countries(
            self.start, self.end, VERIFIED, ("ee",),
        ))
        self.assertEqual(countries.country_code.tolist(), ["ee"])
        self.assertEqual(countries.streams.tolist(), [150])

    def test_complete_option_and_date_range_apply_to_artist_and_map(self):
        row = self.overview(complete=False).loc["spotify:artist:local"]
        self.assertEqual(row.streams, 650)
        self.assertEqual(row.foreign_streams, 500)
        self.assertEqual(row.song_count, 2)
        countries = self.fetch(queries.song_reach_countries(
            self.start, self.end, VERIFIED, complete=False,
        )).set_index("country_code")
        self.assertEqual(countries.loc["us"].streams, 530)
        self.assertEqual(countries.loc["us"].observed_weeks, 2)
        frame = self.fetch(queries.estonian_song_reach(
            self.end, self.end, VERIFIED,
        )).set_index("artist_uri")
        self.assertEqual(frame.loc["spotify:artist:local"].streams, 50)
        self.assertEqual(frame.loc["spotify:artist:local"].foreign_streams, 0)
        self.assertEqual(frame.loc["spotify:artist:export"].streams, 20)
        countries = self.fetch(queries.song_reach_countries(
            self.end, self.end, VERIFIED,
        ))
        self.assertEqual(countries.streams.sum(), 100)

    def test_missing_verified_profiles_fail_closed_in_both_queries(self):
        for query in (queries.estonian_song_reach, queries.song_reach_countries):
            for identifiers in (None, (), ("spotify:artist:missing",)):
                with self.subTest(query=query.__name__, identifiers=identifiers):
                    self.assertTrue(self.fetch(query(
                        self.start, self.end, identifiers,
                    )).empty)

    def test_verified_identity_is_exact_and_all_inputs_use_bound_parameters(self):
        frame = self.fetch(queries.estonian_song_reach(
            self.start, self.end, ("spotify:artist:export",),
        ))
        self.assertEqual(frame.artist_uri.tolist(), ["spotify:artist:export"])
        self.assertEqual(frame.streams.tolist(), [420])
        countries = self.fetch(queries.song_reach_countries(
            self.start, self.end, ("spotify:artist:export",),
        ))
        self.assertEqual(countries.streams.sum(), 420)
        malicious = "spotify:artist:export' OR TRUE --"
        for query in (queries.estonian_song_reach, queries.song_reach_countries):
            spec = query(self.start, self.end, (malicious,), ("us' OR TRUE --",))
            self.assertNotIn(malicious, spec[0])
            self.assertTrue(self.fetch(spec).empty)

    def test_strongest_country_ties_use_country_code(self):
        self.connection.execute(
            "UPDATE mart_songs_weekly SET weekly_streams=300 WHERE song_id='export'"
        )
        row = self.overview().loc["spotify:artist:export"]
        self.assertEqual(row.strongest_country_code, "fi")
        self.assertEqual(row.strongest_foreign_country, "Finland")


class LabelHitMonthTests(unittest.TestCase):
    def setUp(self):
        self.connection = duckdb.connect()
        self.addCleanup(self.connection.close)
        self.connection.execute(LABEL_FIXTURE)
        self.connection.execute("""
            INSERT INTO dim_artist VALUES ('spotify:artist:guest-extra', 'Unrelated artist');
            INSERT INTO dim_song VALUES
                ('prefix','Unrelated song','Unrelated artist',
                 'spotify:artist:guest-extra','Label A','2026-02-01'),
                ('old','Old hit','Other artist',
                 'spotify:artist:two','Label C','2025-12-01');
            INSERT INTO mart_songs_weekly VALUES
                ('2026-03-02','ee','two','Label B',500,8,true,true,100,25,400,400,true,1),
                ('2026-02-02','ee','prefix','Label A',80,2,true,true,10,25,70,700,true,1),
                ('2025-12-29','ee','old','Label C',90,2,true,true,10,25,80,800,true,1),
                ('2026-01-12','ee','old','Label C',90,2,true,true,10,2,80,800,false,1),
                ('2026-01-05','us','one','Label A',100,4,true,true,10,25,90,900,true,1);
        """)
        self.start, self.end = date(2026, 1, 1), date(2026, 4, 1)
        self.months = [date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1)]

    def fetch(self, spec):
        return self.connection.execute(*spec).fetchdf()

    def test_observed_months_include_explicit_zero_hit_gaps(self):
        frame = self.fetch(queries.label_hit_months(self.start, self.end))
        self.assertEqual(frame.label_name.drop_duplicates().tolist(), ["Label A", "Label B"])
        self.assertEqual(len(frame), 6)
        label_a = frame[frame.label_name == "Label A"]
        self.assertEqual(label_a.month.dt.date.tolist(), self.months)
        self.assertEqual(label_a.hit_songs.tolist(), [1, 2, 0])
        label_b = frame[frame.label_name == "Label B"]
        self.assertEqual(label_b.hit_songs.tolist(), [0, 0, 1])
        self.assertNotIn(date(2026, 4, 1), frame.month.dt.date.tolist())
        self.assertIn("Unrelated artist", label_a.artist_examples.iloc[0])
        self.assertEqual(label_a.artist_examples.nunique(), 1)

    def test_monthly_counts_match_consistency_totals_and_observed_denominator(self):
        monthly = self.fetch(queries.label_hit_months(self.start, self.end))
        summary = self.fetch(queries.label_consistency(self.start, self.end))
        self.assertEqual(monthly.label_name.drop_duplicates().tolist(), summary.label_name.tolist())
        for row in summary.itertuples():
            with self.subTest(label=row.label_name):
                counts = monthly[monthly.label_name == row.label_name].hit_songs
                self.assertEqual(counts.sum(), row.hit_songs)
                self.assertEqual((counts > 0).sum(), row.months_with_new_hit)
                self.assertEqual(len(counts), row.months_in_period)

    def test_artist_scope_uses_exact_credits_after_first_hit_dates(self):
        frame = self.fetch(queries.label_hit_months(
            self.start, self.end, estonian_artist_uris=("spotify:artist:guest",),
        ))
        self.assertEqual(frame.label_name.tolist(), ["Label A"] * 3)
        self.assertEqual(frame.month.dt.date.tolist(), self.months)
        self.assertEqual(frame.hit_songs.tolist(), [1, 1, 0])
        self.assertIn("Taylor Swift", frame.artist_examples.iloc[0])
        self.assertNotIn("Unrelated artist", frame.artist_examples.iloc[0])
        self.assertTrue(self.fetch(queries.label_hit_months(
            self.start, self.end, "Label C",
        )).empty)
        february = self.fetch(queries.label_hit_months(
            date(2026, 2, 1), date(2026, 2, 1),
            estonian_artist_uris=("spotify:artist:guest",),
        ))
        self.assertEqual(february.hit_songs.tolist(), [1])
        self.assertEqual(february.artist_examples.tolist(), ["Guest artist"])

    def test_limit_selects_labels_before_the_month_cross_join(self):
        frame = self.fetch(queries.label_hit_months(self.start, self.end, limit=1))
        self.assertEqual(frame.label_name.tolist(), ["Label A"] * 3)
        self.assertEqual(frame.month.dt.date.tolist(), self.months)
        self.assertTrue(self.fetch(queries.label_hit_months(
            self.start, self.end, limit=0,
        )).empty)

    def test_label_filter_is_case_insensitive_and_retains_zero_months(self):
        frame = self.fetch(queries.label_hit_months(self.start, self.end, "lAbEl B"))
        self.assertEqual(frame.label_name.tolist(), ["Label B"] * 3)
        self.assertEqual(frame.hit_songs.tolist(), [0, 0, 1])

    def test_empty_scope_and_untrusted_values_do_not_return_unfiltered_rows(self):
        for identifiers in ((), ("spotify:artist:missing",), ("spotify:artist:guest') OR TRUE --",)):
            with self.subTest(identifiers=identifiers):
                spec = queries.label_hit_months(
                    self.start, self.end, estonian_artist_uris=identifiers,
                )
                for identifier in identifiers:
                    self.assertNotIn(identifier, spec[0])
                self.assertTrue(self.fetch(spec).empty)
        label = "Label A' OR TRUE --"
        spec = queries.label_hit_months(self.start, self.end, label)
        self.assertNotIn(label, spec[0])
        self.assertTrue(self.fetch(spec).empty)
        self.assertTrue(self.fetch(queries.label_hit_months(
            self.start, self.end,
        )).equals(self.fetch(queries.label_hit_months(
            self.start, self.end, estonian_artist_uris=None,
        ))))

    def test_tied_labels_use_the_same_stable_order_as_consistency(self):
        self.connection.execute("""
            INSERT INTO dim_song VALUES
                ('tie','Tied label song','Other artist','spotify:artist:two',
                 'A smaller label','2026-03-01');
            INSERT INTO mart_songs_weekly VALUES
                ('2026-03-02','ee','tie','A smaller label',60,5,true,true,10,25,50,500,true,2);
        """)
        summary = self.fetch(queries.label_consistency(self.start, self.end))
        monthly = self.fetch(queries.label_hit_months(self.start, self.end))
        self.assertEqual(summary.label_name.tolist(), ["Label A", "A smaller label", "Label B"])
        self.assertEqual(monthly.label_name.drop_duplicates().tolist(), summary.label_name.tolist())
        limited = self.fetch(queries.label_hit_months(self.start, self.end, limit=2))
        self.assertEqual(limited.label_name.drop_duplicates().tolist(), ["Label A", "A smaller label"])


if __name__ == "__main__":
    unittest.main()
