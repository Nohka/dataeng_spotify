# Dashboard validation: December 8, 2026

See the [interface and source refresh validation](validation-ux.md) for the later update and Kaggle version 183.
The historical results below describe the initial dashboard validation.

The dashboard runs in the existing Docker Compose stack on `giga.in.gscan.eu`.
The host maps port 8501 to the dashboard container.
The validation uses repository base `93fef036df30e171c1e75e1b5b5c9972f0822ffe` and the dashboard changes on `feat/streamlit-dashboard`.

## Scope and results

| Check | Actual result |
|---|---|
| Compose configuration | Valid |
| Dashboard container | Healthy |
| Raw and Airflow PostgreSQL containers | Healthy |
| Airflow initialization | Exit code 0 |
| Airflow health endpoint | Metadata database and scheduler healthy |
| Airflow DAG import errors | 0 |
| Dashboard, Airflow, CloudBeaver HTTP checks | HTTP 200 |
| Dashboard tests with synthetic fixtures | 12 passed |
| Fresh dbt build | 18 models and 1 seed succeeded |
| Fresh dbt tests | 42 passed |
| `dbt_transform` tasks | `dbt_build` and `publish_dashboard` succeeded |
| Original SQL queries against warehouse and snapshot | All five matched |
| Parameterized Estonia top-song query | Matched original Q2 |
| Streamlit tests with actual data | All five views completed without exceptions |
| Concurrent snapshot reads and HTTP checks | 57 passed during the fresh dbt run and publication |

The dbt run used the existing raw data.
This validation did not download or ingest a new Kaggle dataset.
The unchanged dbt models and original SQL files define the analytical metrics.
Saved notebook output does not serve as evidence.

The local environment uses `PIPELINE_START_DATE=2026-01-01` and `DUCKDB_MEMORY_LIMIT=8GB`.
The dashboard uses a separate image with its own pinned Python dependencies.
Its container has a 1 GB memory limit and requires host port 8501 by default.
Airflow initialization creates the snapshot directory and gives the Airflow user write access.
The host checks used `sudo -n docker compose`.
A restricted Docker CLI check failed in plugin cleanup.
The same configuration passed with host Docker privileges.
The [Docker CLI error](evidence/docker-cli-sandbox.txt) records that environment failure.

The source changes add the dashboard, snapshot publisher, and publication task.
The ingestion task passes the resolved dataset version to that task through `dbt_transform`.
Compose adds the dashboard service and publisher mount.
The existing models required no defect correction during this validation.

The remote browser could not access the host through its localhost route.
Streamlit AppTest checked all five views with actual data.
These checks do not establish visual layout quality or external browser access.

## Fresh transformation

- Airflow run: `dashboard_validation_20261208T083512Z`.
- Start: December 8, 2026, at 08:35:21 UTC.
- End: December 8, 2026, at 08:36:55 UTC.
- dbt execution time: 87.27 seconds.
- dbt invocation: `81ba78e2-e32c-4e9f-b6a0-f23f7bf024f1`.
- Snapshot: `a59a02bc48b44c89ac1d7311871c9e6a`.
- Analysis start: January 1, 2026.
- Kaggle dataset version: 173.
- Latest chart observation: November 20, 2026.

The successful build does not make the source data more recent.
The dashboard shows the observation date and a warning for data older than seven days.
The ingestion task template also passes version 173 from the earlier successful download through the dbt configuration.
That template check did not execute ingestion.

| Published table | Rows |
|---|---:|
| `dim_artist` | 74,319 |
| `dim_country` | 250 |
| `dim_song` | 218,511 |
| `mart_artist_country_weekly_presence` | 717,546 |
| `mart_song_chart_lifespan` | 33,184 |
| `mart_songs_weekly` | 847,554 |

## Analytical checks

The comparison executed each original SQL file against both data sources.
It compared row values and duplicate counts.
It ignored order differences between rows with equal sort values.

| Original query | Rows | Warehouse and snapshot |
|---|---:|---|
| Q1: Artist's strongest country | 5 | Match |
| Q2: Hottest songs in Estonia | 5 | Match |
| Q3: Labels with consistent hits | 10 | Match |
| Q4: Breakout songs | 10 | Match |
| Q5: Chart lifespan by country | 73 | Match |

The Streamlit checks used the default filters for each view.

| View | Visible table rows | Exceptions |
|---|---:|---:|
| Market overview | 10 | 0 |
| Breakouts | 10 | 0 |
| Artist reach | 70 | 0 |
| Label consistency | 20 | 0 |
| Chart lifespan | 1 | 0 |

## Availability during publication

The monitor kept a reader open on the previous snapshot throughout the fresh dbt run.
It checked dashboard HTTP health and the previous snapshot every two seconds.
All 57 checks passed between 08:35:04 and 08:36:56 UTC.
The previous weekly table retained 847,554 rows after the new snapshot became current.

The publisher created a complete generation before it replaced the pointer.
The dashboard did not hold a connection to the live DuckDB warehouse.
Synthetic tests also verified that failed builds and exports preserve the previous snapshot.

## Evidence files

- [Compose, Airflow, dbt, and snapshot results](evidence/compose-validation.json).
- [Original SQL comparison and actual Streamlit view results](evidence/warehouse-parity.json).
- [Concurrent refresh results](evidence/concurrent-refresh.json).
- [Ingestion task template results](evidence/ingestion-template.json).

The [dashboard guide](README.md#checks) contains commands for the repeatable dashboard checks.
The original README sections and both local reports remain intact.
