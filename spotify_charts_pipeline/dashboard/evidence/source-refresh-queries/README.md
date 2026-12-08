# Analytical results after the source refresh

These results come from the five unchanged SQL files in `sql/queries/`.
The queries used the warehouse after ingestion and dbt succeeded on December 8, 2026.
Kaggle version 183 contains chart observations through December 6, 2026.
All five results match the published snapshot.
Saved notebook output does not serve as evidence.

The tables below show selected columns from the first five result rows.
Each CSV contains the complete query result and original column names.
The [validation record](../../validation-ux.md) contains run identifiers, counts, and metric limits.

## Q1: Taylor Swift's strongest countries

The original query orders countries by total presence points.
The dashboard also offers weighted average rank and week coverage.

| Country | Presence points | Average rank | Chart days |
|---|---:|---:|---:|
| Philippines | 67,932 | 1.2 | 340 |
| Singapore | 67,735 | 1.8 | 340 |
| Australia | 67,649 | 2.0 | 340 |
| Canada | 67,529 | 2.4 | 340 |
| United Kingdom of Great Britain and Northern Ireland | 67,395 | 2.8 | 340 |

[Complete CSV: 5 rows](q1_artist_strongest_country.csv).

## Q2: Estonia's hottest songs

The latest complete week starts on November 30, 2026.
Top means weekly chart streams, not the best daily rank.

| Top | Track | Streams | Change (%) |
|---:|---|---:|---:|
| 1 | Last Christmas | 34,295 | +22.9 |
| 2 | All I Want for Christmas Is You | 30,119 | +27.1 |
| 3 | Flower In A Hurricane (feat. Tame Impala, SZA, King Gizzard & the Lizard Wizard) [From GTAVI: Original Score] | 27,746 | -21.7 |
| 4 | ütle mulle | 27,251 | -22.4 |
| 5 | PÕMM | 25,716 | -13.4 |

[Complete CSV: 5 rows](q2_hottest_song_estonia.csv).

## Q3: Labels with consistent new hits

The result uses 12 observed months.
The month follows each week's Monday, which can fall outside the daily analysis window.

| Label | New Top-10 hits | Months with a new hit | Consistency (%) |
|---|---:|---:|---:|
| Alda Music | 122 | 12 | 100.0 |
| WM Finland | 119 | 12 | 100.0 |
| WEA Latina | 65 | 12 | 100.0 |
| Columbia | 53 | 12 | 100.0 |
| Universal Music Oy | 39 | 12 | 100.0 |

[Complete CSV: 10 rows](q3_labels_consistent_hits.csv).

## Q4: Breakout candidates

The original query compares countries and orders candidates by absolute stream gain.
The latest eligible week starts on November 30, 2026.
A missing previous observation gives zero baseline streams for this gain.

| Country | Track | Previous streams | Current streams | Stream gain |
|---|---|---:|---:|---:|
| United States of America | VOGUE (feat. Tame Impala & FKA Twigs) | — | 3,859,740 | 3,859,740 |
| United States of America | $100,000,000 | — | 2,548,542 | 2,548,542 |
| United States of America | CENTERSTAGE (feat. Roy Blair) | — | 2,523,519 | 2,523,519 |
| United States of America | MSG (feat. SZA) | — | 2,448,816 | 2,448,816 |
| Brazil | BATE COXA | 869,066 | 3,167,986 | 2,298,920 |

[Complete CSV: 10 rows](q4_breakout_songs.csv).

## Q5: Completed chart histories

This result contains 73 countries and excludes histories active at each country's last observation.
Chart days count observed dates and exclude gaps.
These figures do not establish a final song lifetime.

| Country | Songs | Median chart days | Average chart days |
|---|---:|---:|---:|
| Egypt | 223 | 17.0 | 39.1 |
| Viet Nam | 292 | 15.0 | 26.7 |
| Kazakhstan | 151 | 13.0 | 38.5 |
| Japan | 231 | 12.0 | 29.1 |
| Colombia | 272 | 11.5 | 27.2 |

[Complete CSV: 73 rows](q5_chart_lifespan_by_country.csv).
