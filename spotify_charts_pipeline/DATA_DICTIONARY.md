# Data Dictionary — Spotify Charts Warehouse

**Project:** `spotify_charts_pipeline` (Airflow + Postgres raw layer + dbt/DuckDB warehouse)
**Source:** Kaggle *Spotify Charts (Daily Updated)* — 4 CSV files, ~14 GB, all years from 2017.
**Analysis window:** chart rows from `start_date` onward (dbt var `start_date`; default `2025-01-01`, set via `PIPELINE_START_DATE` in `.env` or the DAG trigger form).
**Refresh:** on demand (no schedule). `kaggle_to_raw` reloads the raw tables and triggers `dbt_transform`, which rebuilds every model in full — nothing is incremental.

Column types are the types DuckDB reports. Sums of integers are reported as `HUGEINT`; read them as integers.

## Conventions

| Topic | Rule |
|---|---|
| Layers | **Bronze** `raw.*` (Postgres) → **silver** `stg_*`, `int_*` (dbt views) → **gold** `mart_*`, `dim_*` (dbt tables in `data/warehouse/spotify.duckdb`). |
| Keys | Natural keys only, no surrogate keys: `song_id` (the song's main URI), `artist_uri`, `country_code`. |
| Week identity | Weekly facts carry `week_start`, the **Monday** of the ISO week. There is no `dim_date`; derive calendar attributes with `DATE_TRUNC`/`EXTRACT` at query time. |
| Songs and URIs | One song can have several Spotify URIs (single, album version, re-release). `songs.all_uris` lists them; every chart row gets a `song_id`. |
| Unknown members | `dim_song.is_unknown_song` and `dim_artist.is_unknown_artist` mark members found on the charts but missing from `songs.csv` / `artists.csv`, so no fact row loses its dimension member. |
| Missing labels | A song without a label has `label = NULL` (empty strings become NULL in staging). There is no `'(unknown)'` label member and no label dimension. |
| Country | `country_code` is a lower-case ISO-2 code, or `'global'` for the worldwide chart. `'global'` overlaps the real countries — exclude it when adding up across countries (`mart_artist_country_weekly_presence` already excludes it). |
| Additivity | `weekly_streams`, `stream_gain_wow`, `days_on_chart`, `chart_days`, `rank_sum`, `presence_points` are additive. `best_rank` and `avg_rank` are **semi-additive**: never SUM them. `stream_growth_pct_wow` is a **ratio**: never SUM it. |
| Complete weeks | A country-week is complete when its chart has all 7 days (`is_complete_week`). The first and latest week are usually incomplete; filter on it before comparing weeks. |

---

# 1. Bronze layer — `raw` schema (PostgreSQL)

Loaded by the Airflow DAG `kaggle_to_raw`. Every column is `TEXT` and the files are stored as they are; dbt staging owns the casts. Each table also has `_loaded_at` (`TIMESTAMPTZ`, load time). Defined in `sql/create_raw_tables.sql`.

| Table | Grain | Load | Notes |
|---|---|---|---|
| `raw.charts_songs_daily` | date × country × rank | Rows from `start_date` on; delete + insert in one transaction | Daily Top-200 song chart with streams. |
| `raw.charts_artists_daily` | date × country × rank | Same | Daily artist chart. No streams. |
| `raw.songs` | `track_uri` | Full snapshot, replaced each run | Song metadata. `all_uris` lists every URI of the song. |
| `raw.artists` | `artist_uri` | Full snapshot, replaced each run | Artist metadata. Listener columns are not used downstream. |

Raw column names differ slightly from staging: chart tables use `"date"`, `country`, `"rank"`, `uri`; the artist chart has `artist_name`; the song chart has `artist_names` and `artist_uris`.

The `load_*` tasks are idempotent (each deletes exactly what it inserts, in one transaction). The source file contains all years; rows before `start_date` never reach Postgres.

### Raw quality gate (`check_raw_quality`)
Fails the DAG run — so dbt does not start — if: the window is empty; key columns are NULL; a (date, country, rank) position repeats; a rank is outside 1–200; or a `track_uri` / `artist_uri` is duplicated in the dimension files.

### Known source characteristics

Measured during data discovery (`notebooks/data_pipelines.ipynb`); figures can differ for other start dates or dataset versions.

| Characteristic | Measured | Handling |
|---|---|---|
| Same song URI twice on one chart day (different ranks) | 192 cases, always identical streams | One entry recorded twice. `int_charts_songs_daily` keeps the better rank. Test `assert_duplicate_song_rows_have_equal_streams` guards the assumption. |
| One song under several URIs | `songs.all_uris` | Mapped to one `song_id` in `int_song_uri_map`; streams of different URIs are summed per song. Not duplicates. |
| Chart URIs missing from `songs.csv` | 43 URIs (no name or label) | Keep their own URI as `song_id` and become unknown songs in `dim_song`. Warning test `assert_chart_uris_are_mapped` fires above 100. |
| Same-name artist listed under another artist's URI | e.g. two *Luis Gabriel* (ro), *VCT* (vn) | "Side histories" removed in `int_charts_artists_daily`. |
| Artist names are not unique | 329 names map to more than one artist | Always key on `artist_uri`. |
| Missing label | Many chart rows | `label = NULL`; such songs are excluded from Q3. |
| `release_date` is the album the track is linked to **now** | Often later than the first release | `mart_song_chart_lifespan.release_date` uses the earlier of `release_date` and the first chart entry anywhere. |
| `entry_date`, `peak_rank`, `days_on_chart` | Counted from the start of the dataset | Left-censored: they reach back before `start_date`. |
| Artist names `'N/A'`, `'None'` | — | Real values in the source, not NULLs. |

---

# 2. Silver layer — staging (`stg_*`, views)

Renames and casts only; `-1 → NULL` on `previous_rank`, `'' → NULL` on labels. The only filter is the analysis window (`chart_date >= start_date`) on the two chart files. No joins, no derived columns. Sources are declared in `_sources.yml` (catalog `raw`, schema `raw`).

### `stg_charts_songs_daily`
Grain: `chart_date` × `country_code` × `chart_rank`.

| Column | Type | Description |
|---|---|---|
| `chart_date` | DATE | Chart day. Not null. |
| `country_code` | VARCHAR | Lower-case ISO-2 market, or `'global'`. Not null. |
| `chart_rank` | INTEGER | Position, 1–200. Not null. |
| `track_uri` | VARCHAR | Track URI **as published** (release-specific); resolved to a song downstream. Not null. |
| `track_name` | VARCHAR | Song title on the chart row. |
| `artist_names` | VARCHAR | `\|`-separated artist names. |
| `artist_uris` | VARCHAR | `\|`-separated artist URIs. |
| `label` | VARCHAR | Record label, trimmed; NULL when empty. |
| `streams` | BIGINT | Streams that day in that country. |
| `peak_rank` | INTEGER | Best position reached to date. |
| `previous_rank` | INTEGER | Position the previous day; source `-1` becomes NULL. |
| `days_on_chart`, `consecutive_days` | INTEGER | The source's own running counts. |
| `entry_status` | VARCHAR | Entry status as published. |
| `peak_date`, `entry_date` | DATE | Date the peak was reached; date of first entry on this country's chart (left-censored). |
| `entry_rank` | INTEGER | Position on first entry. |
| `release_date` | DATE | Release date of the album the track is currently linked to (`TRY_CAST`; NULL if invalid). |

### `stg_charts_artists_daily`
Grain: `chart_date` × `country_code` × `chart_rank`. Same chart columns as above (`chart_date`, `country_code`, `chart_rank`, `peak_rank`, `previous_rank`, `days_on_chart`, `consecutive_days`, `entry_status`, `peak_date`, `entry_rank`, `entry_date`; no streams, track, label or release columns) plus:

| Column | Type | Description |
|---|---|---|
| `artist_uri` | VARCHAR | Spotify artist URI. Not null. |
| `artist_name` | VARCHAR | Artist name on the chart row. |

`entry_date` is not null here: with `artist_uri` and `country_code` it identifies one *chart history*.

### `stg_songs`
Grain: `track_uri` (unique, not null).

| Column | Type | Description |
|---|---|---|
| `track_uri` | VARCHAR | The song's main URI; becomes `song_id`. |
| `track_name` | VARCHAR | Song title. |
| `artist_names`, `artist_uris` | VARCHAR | `\|`-separated, aligned. |
| `label` | VARCHAR | Record label, trimmed; NULL when empty. |
| `release_date` | DATE | Release date (`TRY_CAST`; NULL if invalid). |
| `all_uris` | VARCHAR | `\|`-separated list of every URI of this song. |

### `stg_artists`
Grain: `artist_uri` (unique, not null).

| Column | Type | Description |
|---|---|---|
| `artist_uri` | VARCHAR | Spotify artist URI. |
| `artist_name` | VARCHAR | Display name. **Not unique.** |
| `monthly_listeners`, `monthly_listeners_peak_listeners` | BIGINT | Listener snapshot; not used downstream. |
| `monthly_listeners_rank`, `monthly_listeners_peak_rank` | INTEGER | Listener rank snapshot; not used downstream. |

---

# 3. Silver layer — intermediate (`int_*`, views)

All joins, key resolution and metrics live here; the gold models only expose them (`SELECT * FROM int_...`).

| Model | Grain | Purpose |
|---|---|---|
| `int_song_uri_map` | `track_uri` | Maps every URI in `songs.all_uris` to its `song_id`. |
| `int_charts_songs_daily` | `chart_date` × `country_code` × `track_uri` | Cleaned daily song chart with `song_id` and `week_start`. |
| `int_charts_artists_daily` | `chart_date` × `country_code` × `artist_uri` | Daily artist chart without side histories. |
| `int_song` | `song_id` | Logic of `dim_song`. |
| `int_artist` | `artist_uri` | Logic of `dim_artist`. |
| `int_songs_weekly` | `week_start` × `country_code` × `song_id` | Logic of `mart_songs_weekly`. |
| `int_artist_country_weekly_presence` | `week_start` × `country_code` × `artist_uri` | Logic of `mart_artist_country_weekly_presence`. |
| `int_song_chart_lifespan` | `song_id` × `country_code` | Logic of `mart_song_chart_lifespan`. |

The five `int_` models behind a fact or dimension have the same columns as the gold model and are documented in section 4. The others:

### `int_song_uri_map`
| Column | Type | Description |
|---|---|---|
| `track_uri` | VARCHAR | Any Spotify URI of a song. **Unique**, not null; the build fails if a URI is ever listed under two songs. |
| `song_id` | VARCHAR | The song's main URI (`songs.track_uri`). Not null. |

Must stay a view (or a fully rebuilt table): if the source changes a song's main URI, every chart row has to be re-mapped.

### `int_charts_songs_daily`
Grain: `chart_date` × `country_code` × `track_uri`; also unique on (`chart_date`, `country_code`, `chart_rank`).

A URI that appears twice on one day (identical streams) is kept once, at the better rank. Different URIs of the *same song* on the same day are **kept as separate rows** (own streams, own chart history) and combined later in `int_songs_weekly`.

| Column | Type | Description |
|---|---|---|
| `chart_date` | DATE | Chart day. |
| `week_start` | DATE | Monday of the chart day's ISO week. |
| `country_code` | VARCHAR | Market or `'global'`. |
| `chart_rank` | INTEGER | Position, 1–200. |
| `track_uri` | VARCHAR | URI as published. |
| `song_id` | VARCHAR | Song the URI belongs to; falls back to `track_uri` for URIs missing from `songs.csv`. Not null. |
| `track_name`, `artist_names`, `label` | VARCHAR | As on the chart row. |
| `streams` | BIGINT | Streams that day. |
| `entry_date` | DATE | First entry date on this country's chart (left-censored). |
| `release_date` | DATE | Release date as published on the chart row. |

### `int_charts_artists_daily`
Grain: `chart_date` × `country_code` × `artist_uri`; also unique on (`chart_date`, `country_code`, `chart_rank`). Columns as in `stg_charts_artists_daily`.

The oldest chart history (artist URI × country × `entry_date`) owns the URI. Later histories of the same URI and country that collide with it on the same day (side histories) are deleted; moving them to the right URI was tested and is not reliable. Remaining duplicate rows for the same URI and day are reduced to the best rank.

---

# 4. Gold layer — star schema (`mart_*`, `dim_*`, tables in DuckDB)

```
 dim_country ───────┬──────────────────────┬─────────────────────┐
                    │                      │                     │
          mart_songs_weekly   mart_song_chart_lifespan   mart_artist_country_weekly_presence
                    │                      │                     │
                    └───────── dim_song ───┘                 dim_artist
```

Three facts and three dimensions. `mart_songs_weekly` and `mart_artist_country_weekly_presence` are **periodic snapshot** facts (one row per week); `mart_song_chart_lifespan` is an **accumulating** fact (one row per song and country, rebuilt as the data grows).

| Fact | Joins to (enforced by dbt `relationships` tests) |
|---|---|
| `mart_songs_weekly` | `dim_song` (`song_id`), `dim_country` (`country_code`) |
| `mart_artist_country_weekly_presence` | `dim_artist` (`artist_uri`), `dim_country` (`country_code`) |
| `mart_song_chart_lifespan` | `dim_song` (`song_id`), `dim_country` (`country_code`) |

## `mart_songs_weekly`
**Grain: one row per ISO week × country × song that charted.** Questions: Q2 (hottest song), Q3 (labels with hits), Q4 (breakouts).

Different URIs of one song are combined: streams are summed, rank is the best position of any URI.

| Column | Type | Key / measure | Description |
|---|---|---|---|
| `week_start` | DATE | Time | Monday of the ISO week. |
| `country_code` | VARCHAR | FK → `dim_country.country_code` | Market or `'global'`. |
| `song_id` | VARCHAR | FK → `dim_song.song_id` | Song (main URI). |
| `track_name` | VARCHAR | Attribute | Name from the song's best-ranked row of the week. |
| `artist_names` | VARCHAR | Attribute | `\|`-separated, from the best-ranked row of the week. |
| `label` | VARCHAR | Attribute | Label from the best-ranked row of the week that has one; NULL if none. |
| `weekly_streams` | HUGEINT | Additive | Sum of daily streams over all days and all URIs of the song. Only streams while in the Top 200 are known. |
| `best_rank` | INTEGER | Semi-additive | Best daily rank of any URI that week (lowest number). Never SUM. |
| `days_on_chart` | BIGINT | Additive | Distinct chart days (a day with two URIs counts once), 1–7. |
| `is_complete_week` | BOOLEAN | Flag | The country's chart has all 7 days in this week. |
| `is_prev_week_complete` | BOOLEAN | Flag | The country's previous week exists, is exactly 7 days earlier and has all 7 days. Prevents a short previous week from inflating growth. |
| `prev_week_streams` | HUGEINT | Additive | `weekly_streams` of the song's previous week; NULL unless that week is exactly 7 days earlier. |
| `prev_week_best_rank` | INTEGER | Semi-additive | `best_rank` of the previous week; NULL after a gap. |
| `stream_gain_wow` | HUGEINT | Additive | `weekly_streams − COALESCE(prev_week_streams, 0)`; a new entry gains all its streams. **Q4's ranking measure.** |
| `stream_growth_pct_wow` | DOUBLE | Ratio | Week-over-week growth in %, 1 decimal. NULL if the song was not on the chart last week. Never SUM. |
| `was_outside_top_n_prev_week` | BOOLEAN | Flag | Last week's best rank was worse than 20 (`breakout_top_n` in the model), or the song did not chart. Not charting counts as outside. |
| `streams_rank_in_week` | BIGINT | Rank | Position in this country and week by streams (1 = most streamed; ties broken by `best_rank`). **Q2's measure.** |

## `mart_artist_country_weekly_presence`
**Grain: one row per ISO week × country × artist that charted.** Question: Q1 (strongest country). `'global'` is excluded.

All metrics are additive or rebuildable from additive ones, so any period can be computed by summing weeks.

| Column | Type | Key / measure | Description |
|---|---|---|---|
| `week_start` | DATE | Time | Monday of the ISO week. |
| `country_code` | VARCHAR | FK → `dim_country.country_code` | Market (never `'global'`). |
| `artist_uri` | VARCHAR | FK → `dim_artist.artist_uri` | Artist. |
| `artist_name` | VARCHAR | Attribute | From `artists.csv` when present, otherwise the latest chart spelling. **Not unique.** |
| `chart_days` | BIGINT | Additive | Days the artist was on the country's chart that week, 1–7. |
| `best_rank` | INTEGER | Semi-additive | Best daily rank that week. Never SUM. |
| `rank_sum` | HUGEINT | Additive | Sum of daily ranks. Average rank over any period = `SUM(rank_sum) / SUM(chart_days)` (do not average the weekly averages). |
| `avg_rank` | DOUBLE | Semi-additive | `rank_sum / chart_days`, 1 decimal, this week only. |
| `presence_points` | HUGEINT | Additive | `SUM(201 − daily rank)`: 200 points for rank 1 down to 1 for rank 200; at most 1400 per week. **Q1's measure**: sum over the period, then rank the countries. |
| `is_complete_week` | BOOLEAN | Flag | The country's artist chart has all 7 days in this week. |
| `country_rank_for_artist_in_week` | BIGINT | Rank | 1 = the country where this artist's presence was strongest in this week. |

## `mart_song_chart_lifespan`
**Grain: one row per song × country**, for songs released on or after `start_date` (so their whole chart life is inside the data). Question: Q5 (how long songs stay on the chart). Use rows with `is_still_charting = FALSE` for "typical" lengths, and medians rather than averages.

| Column | Type | Key / measure | Description |
|---|---|---|---|
| `song_id` | VARCHAR | FK → `dim_song.song_id` | Song. |
| `country_code` | VARCHAR | FK → `dim_country.country_code` | Market or `'global'`. |
| `track_name`, `artist_names` | VARCHAR | Attribute | From the song's best-ranked row in this country. |
| `release_date` | DATE | Attribute | Earliest of the source `release_date` and the song's first chart entry (`entry_date`) anywhere. |
| `first_chart_date`, `last_chart_date` | DATE | Measure | First and last day on this country's chart. |
| `chart_days` | BIGINT | Additive | Days actually on the chart (gaps excluded). |
| `best_rank` | INTEGER | Semi-additive | Best rank in this country. |
| `days_release_to_entry` | BIGINT | Measure | `first_chart_date − release_date`. |
| `days_release_to_exit` | BIGINT | Measure | `last_chart_date − release_date + 1` (release day is day 1). |
| `is_still_charting` | BOOLEAN | Flag | The song is on the chart on the country's latest data day, so the run is not finished. |

## `dim_song` · **SCD Type 1**
**Grain: one song** (`song_id` = the song's main URI).

SCD justification: Type 1. A corrected title or release date should overwrite the old value; nobody asks what a song was called last year.

| Column | Type | Description |
|---|---|---|
| `song_id` | VARCHAR | **PK**, natural key. Unique, not null. |
| `track_name` | VARCHAR | Song title. Usually NULL for unknown-song members. |
| `artist_names` | VARCHAR | `\|`-separated, primary artist first. Display only: `dim_artist` cannot be joined through names. |
| `artist_uris` | VARCHAR | `\|`-separated, aligned with `artist_names`. NULL for unknown-song members. |
| `label` | VARCHAR | Record label from `songs.csv` (unknown songs: from the best-ranked chart row). NULL if none. |
| `release_date` | DATE | Source release date — the album the track is currently linked to, so often later than the first release. For the real first release use `mart_song_chart_lifespan.release_date`. Unknown songs: earliest chart-row release date. |
| `uri_count` | BIGINT | Number of URIs in `all_uris` (1 for unknown songs). |
| `is_unknown_song` | BOOLEAN | TRUE for a member created from the charts because `songs.csv` has no row for that URI. |

## `dim_artist` · **SCD Type 1**
**Grain: one artist URI.**

SCD justification: Type 1. Only `artist_uri` and `artist_name`; a respelling is a correction, not a business event. Listener numbers from `artists.csv` are left out on purpose: they are a one-day snapshot and are measures, not attributes.

| Column | Type | Description |
|---|---|---|
| `artist_uri` | VARCHAR | **PK**, natural key. Unique, not null. |
| `artist_name` | VARCHAR | From `artists.csv`; for unknown artists the latest chart spelling. **Not unique**: 329 names map to several artists. Always filter and group by `artist_uri`. |
| `is_unknown_artist` | BOOLEAN | TRUE for an artist on the chart that is missing from `artists.csv`. |

## `dim_country` · **static (from seed)**
**Grain: one country**, built from the ISO 3166 seed `seeds/countries.csv` plus one extra row for the worldwide chart (`'global'`). ~249 countries + `'global'`.

SCD justification: static reference data; changes only if the seed file is replaced.

| Column | Type | Description |
|---|---|---|
| `country_code` | VARCHAR | **PK.** Lower-case ISO alpha-2 (matches the chart data), or `'global'`. Unique, not null. |
| `iso_alpha2` | VARCHAR | Upper-case ISO alpha-2. NULL for `'global'`. |
| `iso_alpha3` | VARCHAR | ISO alpha-3. NULL for `'global'`. |
| `country_name` | VARCHAR | English country name (`'Global'` for the worldwide chart). |
| `region` | VARCHAR | Continent-level region. NULL when empty or for `'global'`. |
| `sub_region` | VARCHAR | UN sub-region. NULL when empty or for `'global'`. |

---

# 5. Business questions → models

| # | Question | Model(s) | Key columns |
|---|---|---|---|
| Q1 | For a given artist, in which country is their chart presence strongest? | `mart_artist_country_weekly_presence`, `dim_artist` | `SUM(presence_points)` per country; filter by `artist_uri`, not name |
| Q2 | What is the hottest song in Estonia this week? | `mart_songs_weekly` | `country_code = 'ee'`, latest `week_start`, `streams_rank_in_week = 1` |
| Q3 | Which labels consistently produce hits? | `mart_songs_weekly` | First week with `best_rank <= 10` per song, grouped by `LOWER(label)`; share of months with a new hit |
| Q4 | Which songs are breaking out? | `mart_songs_weekly` | `was_outside_top_n_prev_week`, largest `stream_gain_wow`, on complete weeks |
| Q5 | How long does a song stay on the chart after release, by country? | `mart_song_chart_lifespan` | `days_release_to_exit` (median), `is_still_charting = FALSE` |

The SQL is in `sql/queries/`.

---

# 6. Data quality checks

| Where | Check |
|---|---|
| **Airflow** `check_raw_quality` | Window not empty; key columns not NULL; no repeated (date, country, rank); ranks within 1–200; no duplicate song/artist URIs. A failure stops the run before dbt starts. |
| **dbt, staging** | `not_null` on `chart_date`, `country_code`, `chart_rank`, `track_uri` / `artist_uri`, and `entry_date` (artist chart); `unique` + `not_null` on `stg_songs.track_uri` and `stg_artists.artist_uri`. |
| **dbt, intermediate** | `unique` + `not_null` on `int_song_uri_map.track_uri`; `not_null` on `song_id`; grain uniqueness (concatenated key) on every int model, including (`chart_date`, `country_code`, `chart_rank`) on both daily models; `unique` + `not_null` on `int_song.song_id` and `int_artist.artist_uri`. |
| **dbt, gold** | `unique` + `not_null` on `dim_song.song_id`, `dim_artist.artist_uri`, `dim_country.country_code`; `relationships` from each fact to its dimensions (section 4). |
| **dbt, source assumptions** (`dbt_project/tests/`) | `assert_duplicate_song_rows_have_equal_streams` — the assumption behind the deduplication; fails if a new dataset version breaks it. `assert_chart_uris_are_mapped` — **warning only**; fires when more than 100 chart URIs are missing from the song mapping. |

---

# 7. Lineage

```
raw.songs ───────────► stg_songs ──► int_song_uri_map ──┐
raw.charts_songs_daily ► stg_charts_songs_daily ─────────┴► int_charts_songs_daily ─┬► int_songs_weekly ─────────► mart_songs_weekly
                                                                                      └► int_song_chart_lifespan ──► mart_song_chart_lifespan
raw.artists ─────────► stg_artists ─────────────────────────────┐
raw.charts_artists_daily ► stg_charts_artists_daily ► int_charts_artists_daily ─┬► int_artist_country_weekly_presence ─► mart_artist_country_weekly_presence
                                                                                └► int_artist ──► dim_artist   (also reads stg_artists)
stg_songs + int_charts_songs_daily ► int_song ──► dim_song
seeds/countries.csv ──► dim_country
```

`int_artist` reads `stg_artists` and `int_charts_artists_daily` (to add chart artists missing from `artists.csv`). `int_song` reads `stg_songs` and `int_charts_songs_daily` (to add chart songs missing from `songs.csv`). The exact graph is generated by `dbt docs generate`.

---

# 8. What changed compared with [Project 1](../archive/project1/README.md)

| Area | Outline (archived) | Pipeline (current) |
|---|---|---|
| Engine | PostgreSQL 16, dbt only | Airflow loads raw into Postgres; dbt builds the warehouse in **DuckDB** |
| Schemas | `raw`, `analytics_staging`, `analytics_intermediate`, `analytics_marts` | `raw` (Postgres); `stg_*`/`int_*` views and `mart_*`/`dim_*` tables in one DuckDB file |
| Facts | `fact_song_weekly`, `fact_artist_weekly` | `mart_songs_weekly`, `mart_artist_country_weekly_presence`, `mart_song_chart_lifespan` (new, Q5) |
| Dimensions | `dim_date`, `dim_song`, `dim_artist`, `dim_label` | `dim_song`, `dim_artist`, `dim_country` (new, seed-based). `dim_date` and `dim_label` removed |
| Song key | `track_uri` (canonical, via `int_song_uri_aliases`) | `song_id` (main URI, via `int_song_uri_map`) |
| Week key | `week_date_key` (`yyyymmdd` integer) | `week_start` (DATE) |
| Labels | `(unknown)` member in `dim_label`; heuristic parent label group | Plain `label` column, NULL when missing; no label dimension (Q3 groups on `LOWER(label)`) |
| Scores | `heat_score`, `presence_score` | Replaced by `streams_rank_in_week`, `stream_gain_wow` / `stream_growth_pct_wow`, and additive `presence_points` |
| Dedup | `rank` in the daily grain; both positions kept | One row per URI per day, better rank kept (streams are identical); artist side histories removed |
| Materialisation | Incremental daily models (last 7 days) | Full rebuild every run; silver = views, gold = tables |
| Window | From 2026-01-05 | From `start_date` (default 2025-01-01) |
| Tests | Stream and row reconciliation, Monday check | Grain/key/relationship tests plus two source-assumption tests |
| Removed columns | `days_top10`, `days_top20`, `charted_prev_week`, `chart_week_no`, `weeks_since_release`, `is_top10`/`is_top20` | Not carried over |
