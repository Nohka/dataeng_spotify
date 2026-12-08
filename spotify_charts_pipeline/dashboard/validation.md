# Dashboard pipeline validation: December 8, 2026

The source update ingested Kaggle version **183** and published snapshot `4a9842368c874fd09ab4cafa142db75a`.
All **42 dbt tests** passed.
Chart observations extend through **December 6, 2026**.
The [interface validation](validation-ux.md) records the final 102 dashboard tests and browser checks.
Saved notebook output does not serve as evidence.

## Environment and service checks

The dashboard runs in the existing Docker Compose stack on `giga.in.gscan.eu`, with host port 8501.
The environment uses `PIPELINE_START_DATE=2026-01-01` and `DUCKDB_MEMORY_LIMIT=8GB`.
The dashboard uses pinned dependencies, a 1 GB container limit, two query threads, and a 512 MB query memory limit.
The host checks used `sudo -n docker compose`.

| Check | Result |
|---|---|
| Dashboard and internal refresh service | Healthy |
| Raw and Airflow PostgreSQL services | Healthy |
| Airflow scheduler, web server, and CloudBeaver | Active |
| Airflow initialization | Exit code 0 |
| Airflow DAG import errors | Zero |
| Dashboard, Airflow, and CloudBeaver HTTP checks | HTTP 200 |
| Airflow scheduler and metadata database checks | Healthy |

The [final Compose record](evidence/three-page-compose.json) records container states after deployment.
The [source run record](evidence/source-refresh-run.json) includes the HTTP, Airflow, and DAG checks.
A restricted Docker CLI check failed during plugin cleanup.
The same configuration passed with host Docker privileges.
The [Docker CLI error](evidence/docker-cli-sandbox.txt) records this environment failure.

## Source update and transformation

The dashboard submitted one explicit source update with `dataset_version=latest` and `start_date=2026-01-01`.
Ingestion resolved the Kaggle dataset version to `183`.
The [source run record](evidence/source-refresh-run.json) contains the actual run and task states.
Times in this table use UTC.

| Item | Result |
|---|---|
| Ingestion run | `dashboard_refresh__20261208T093051818189Z_41f0acd1` |
| Ingestion start | 2026-12-08 09:30:58.761831 |
| Ingestion end | 2026-12-08 09:41:48.942929 |
| Ingestion tasks | All seven succeeded |
| Associated transformation run | `manual__2026-12-08T09:41:48.368371+00:00` |
| Transformation start | 2026-12-08 09:41:48.929403 |
| Transformation end | 2026-12-08 09:45:04.559153 |
| Transformation tasks | `dbt_build` and `publish_dashboard` succeeded |
| dbt results | 18 models, one seed, and 42 tests succeeded |
| dbt execution time | 186.93 seconds |
| dbt invocation | `8b1cafcc-001b-46f6-a153-792838637266` |
| Snapshot publication | 2026-12-08 09:45:04.344494 |

The final interface audit did not start another source update, dbt run, or snapshot publication.
The original dbt models and five example SQL files remain unchanged.

## Source and snapshot counts

The analysis window starts on January 1, 2026.
Both raw chart tables extend through December 6, 2026.

| Raw table | Rows |
|---|---:|
| `songs` | 219,455 |
| `artists` | 74,517 |
| `charts_songs_daily` | 4,770,483 |
| `charts_artists_daily` | 4,739,686 |

| Published gold table | Rows |
|---|---:|
| `dim_artist` | 74,517 |
| `dim_country` | 250 |
| `dim_song` | 219,464 |
| `mart_artist_country_weekly_presence` | 749,058 |
| `mart_song_chart_lifespan` | 35,054 |
| `mart_songs_weekly` | 886,248 |

The [freshness check](evidence/publication-freshness-validation.json) compares the snapshot with the full daily chart relation.
Both dates equal `2026-12-06`.
The check confirms a read-only raw database attachment and an unchanged snapshot pointer.
Publication time does not establish source freshness.

## Analytical results

The [warehouse comparison](evidence/three-page-warehouse-parity.json) executes the five unchanged SQL files against the warehouse and snapshot.
All five outputs match.
The comparison checks row values and duplicate counts.
It ignores order differences between rows with equal sort values.
All five parameterized dashboard comparisons also match the original shared columns.
The Q1 comparison excludes the worldwide chart and uses the original artist identifier.

| Original query | Rows | Actual CSV output |
|---|---:|---|
| Q1: Artist's strongest country | 5 | [Q1 CSV](evidence/source-refresh-queries/q1_artist_strongest_country.csv) |
| Q2: Hottest songs in Estonia | 5 | [Q2 CSV](evidence/source-refresh-queries/q2_hottest_song_estonia.csv) |
| Q3: Labels with consistent new hits | 10 | [Q3 CSV](evidence/source-refresh-queries/q3_labels_consistent_hits.csv) |
| Q4: Breakout songs | 10 | [Q4 CSV](evidence/source-refresh-queries/q4_breakout_songs.csv) |
| Q5: Chart lifespan by country | 73 | [Q5 CSV](evidence/source-refresh-queries/q5_chart_lifespan_by_country.csv) |

Q5 returns 73 country cohorts.
Its Estonia cohort contains 534 completed histories with a median of 3.5 observed chart days.
The [query result tables](evidence/source-refresh-queries/README.md) provide compact tables and CSV links.
Each CSV retains all returned rows and columns.

## Availability during publication

The [availability monitor](evidence/source-refresh-availability.json) passed **76 HTTP and snapshot-query checks**.
The recorded interval runs from 09:42:35.613566 to 09:45:06.017104 UTC.
The monitor read all 847,554 weekly song rows from the previous snapshot and detected the new snapshot after publication.

The monitor started after the interface deployment.
Its results cover the recorded interval, not the full source download or transformation.
Later interface deployments restarted the web process outside that interval.
Synthetic tests also verify that failed builds and exports preserve the previous snapshot.

The [dashboard guide](README.md#checks) contains the repeatable test and warehouse comparison commands.
The [evidence guide](evidence/README.md) lists the retained records.
