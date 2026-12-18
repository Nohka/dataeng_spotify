# Spotify Charts pipeline

Airflow loads the [Spotify Charts (Daily Updated)](https://www.kaggle.com/datasets/gonzalopezgil/spotify-charts-daily-updated) CSV files into PostgreSQL.
dbt builds the gold star schema in DuckDB. Streamlit reads the published extract.
See the [Project 3 guide](../project3/README.md) for dashboard use, screenshots, and validation.

## Requirements

- Docker with Compose v2, a browser, and outbound access to Kaggle and image registries.
- At least 8 GB of memory for the stack and about 30 GB of available disk. Allow more space for retained extracts.
- Optional Kaggle credentials if anonymous access fails. Compose installs the pinned Python dependencies.
- Optional CloudBeaver for SQL inspection. The dashboard and DAGs work independently of it.

## Start and load

Run the following commands from this directory. On the first run, copy `.env.example` to `.env`.
For the Project 3 analysis window, set `PIPELINE_START_DATE=2026-01-01`.
Keep `.env` outside Git.

```bash
docker compose up -d --build
docker compose ps -a
docker compose exec -T airflow-scheduler airflow dags list-import-errors --output json
```

Wait for both PostgreSQL services to become healthy and for `airflow-init` to exit with code zero.
Airflow must report no import errors.
Open [Airflow](http://localhost:8080) with the local credentials in `.env.example`, or trigger the DAGs below.

```bash
docker compose exec -T airflow-scheduler airflow dags unpause kaggle_to_raw
docker compose exec -T airflow-scheduler airflow dags unpause dbt_transform
docker compose exec -T airflow-scheduler airflow dags trigger kaggle_to_raw \
  --conf '{"start_date":"2026-01-01","dataset_version":"latest"}'
```

`latest` downloads the current public dataset. The first download is about 14 GB.
To request the submitted results' source, replace `latest` with `185` if Kaggle still serves that version.
See the [fallback and version 185 evidence](../project3/README.md#data-version-and-evidence) if Kaggle no longer serves it.
The DAG records the actual version in the `download_files` log and XCom.
Wait for the ingestion DAG and its associated `dbt_transform` run, including `publish_dashboard`, to succeed.
Open [Streamlit](http://localhost:8501). The dashboard shows its first data after publication.

## Environment settings

The [example file](.env.example) lists all defaults, ports, and database and Airflow credentials.
These settings control the analysis and dashboard:

| Variable | Default | Purpose |
|---|---|---|
| `PIPELINE_START_DATE` | `2025-01-01` | Earliest chart date loaded and used in dbt. The submission uses `2026-01-01`. |
| `KAGGLE_DATASET_VERSION` | Blank, latest | Optional version for manual ingestion. DAG parameters override it. |
| `KAGGLE_USERNAME`, `KAGGLE_KEY` | Optional | Credentials if Kaggle rejects anonymous requests. |
| `DUCKDB_MEMORY_LIMIT` | `4GB` | dbt memory limit. Reserve memory for the other services. |
| `DASHBOARD_PORT` | `8501` | Streamlit port on the host. |
| `DASHBOARD_REFRESH_TOKEN` | Blank, disabled | Shared secret of at least 32 characters for the refresh service. |
| `DASHBOARD_REFRESH_COOLDOWN_SECONDS` | `21600` | Minimum interval between accepted refresh requests. Minimum setting is `60`. |

Compose sets the internal dashboard paths and service URL.
Only the Airflow and raw database credentials in `.env` apply to the services configured by that file.

## Refresh the data

Use the ingestion command again to fetch a source version and rebuild gold.
With a refresh token configured, **Data updates → Update from Kaggle** requests the latest version with the configured start date.
For a local token, generate a value with `python3 -c 'import secrets; print(secrets.token_hex(32))'`.
Set the value in `.env` and recreate the dashboard and refresh services.
The service permits one accepted pipeline request at a time.

To rebuild gold from the current raw data, with no other run active:

```bash
docker compose exec -T airflow-scheduler airflow dags trigger dbt_transform \
  --conf '{"start_date":"2026-01-01"}'
```

The dashboard reads the previous extract while the new build runs.
After publication, use **Load latest results** in the update menu when it appears, or reload the page.
**Data updates** shows the loaded source version, chart date, and dbt test count.

## Business questions

1. For a given artist, in which country is their chart presence the strongest?
2. What is the hottest song in Estonia this week?
3. Which record labels are consistently producing hits?
4. Which songs are breaking out (largest absolute weekly stream gain among songs outside the previous Top 20)?
5. How long does a song typically stay on the chart after release, and does it differ by country?

## Architecture

```
 Kaggle (4 CSV files, ~14 GB)
      │
      │  DAG kaggle_to_raw: download_files → load_<table> ×4 → check_raw_quality → trigger_dbt_transform
      ▼
 ┌──────────────────────────────┐
 │ raw-db (Postgres)            │   bronze: the CSV files as text columns
 │ schema raw: 4 tables         │
 └──────────────┬───────────────┘
                │  attached read-only as catalog "raw"
                │  DAG dbt_transform: dbt_build
                ▼
 ┌──────────────────────────────────────────────┐
 │ warehouse: data/warehouse/spotify.duckdb     │
 │   stg_*           renames, types, window     │   silver (views)
 │   int_*           all logic                  │
 │   mart_* / dim_*  star schema                │   gold (tables)
 └──────────────────────────────────────────────┘
                │  DAG dbt_transform: publish_dashboard
                ▼
 data/dashboard/versions/ (validated Parquet snapshots)
                │  read-only
                ▼
 Streamlit dashboard (http://localhost:8501)

 airflow-db (Postgres): Airflow's own metadata
 cloudbeaver: browser UI to look at both databases (http://localhost:8978)
```


**Star schema (gold layer).** The gold models are tables stored in the DuckDB file; the silver models
(`stg_*`, `int_*`) are views (see *Why views for silver and tables for gold*).

| Model | Type | Grain | Questions |
|---|---|---|---|
| `mart_artist_country_weekly_presence` | Fact | week × country × artist | Q1 |
| `mart_songs_weekly` | Fact | week × country × song | Q2, Q3, Q4 |
| `mart_song_chart_lifespan` | Fact | song × country | Q5 |
| `dim_song` | Dimension (SCD 1) | song | Q2, Q4 |
| `dim_artist` | Dimension (SCD 1) | artist | Q1 |
| `dim_country` | Dimension (static, from seed) | country | Q1, Q4, Q5 |

<img width="1077" height="103" alt="image" src="https://github.com/user-attachments/assets/800b8328-b37b-4b7d-bd82-c3796d75afb1" />

_Figure 1. Airflow DAG graph for kaggle_to_raw._

<img width="202" height="98" alt="image" src="https://github.com/user-attachments/assets/26678b8b-af70-4e08-b9cb-c8f7d27bd62d" />

_Figure 2. Airflow DAG graph for dbt_transform._

<img width="1164" height="848" alt="image" src="https://github.com/user-attachments/assets/c310b450-4fa8-4489-8134-d8d0110ac6b1" />

_Figure 3. dbt model dependencies._

See the [data dictionary](DATA_DICTIONARY.md) for keys, grain, and quality rules.
The [original design](../archive/project1/README.md) uses proposed date and label dimensions.
The implementation uses calendar expressions, label attributes, and a country dimension from the seed.
The silver views resolve track URIs and chart duplicates. Gold tables rebuild from the raw window on each run.
The raw quality task checks keys, ranks, and uniqueness. dbt checks the model grain, required keys, and relationships.

## Inspect the warehouse

Use [CloudBeaver](http://localhost:8978) if you need a SQL interface.
Complete admin setup and enable its DuckDB driver.
Use `raw-db:5432` from CloudBeaver and the raw database credentials in `.env`.
Open `/warehouse/spotify.duckdb` with `duckdb.read_only=true`.
Close that connection before a gold build so dbt can open the file for write access.
Silver views also require the PostgreSQL extension and the read-only `raw` catalog. See the [dbt profile](dbt_project/profiles.yml).

The original [Q1–Q5 sample SQL](sql/queries/) runs against the gold tables.
The screenshots below document the Project 2 sample results. The [Project 3 finding tables](../project3/README.md#findings-and-filter-behavior) use a separate extract.

<details>
<summary>Project 2 analytical result screenshots</summary>

1. For a given artist, in which country is their chart presence the strongest?
<img width="943" height="136" alt="image" src="https://github.com/user-attachments/assets/69e6bcc4-9b2e-4b3b-b824-89f70d493dc8" />

2. What is the hottest song in Estonia this week?
<img width="1037" height="129" alt="image" src="https://github.com/user-attachments/assets/0b46ae40-859f-41fd-9059-41b9eff30071" />

3. Which record labels are consistently producing hits?
<img width="885" height="231" alt="image" src="https://github.com/user-attachments/assets/0009d453-a339-4ae4-b2aa-a6c9de136f54" />

4. Which songs are breaking out (largest week-over-week stream growth among songs not in the Top 20 the week before)?
<img width="1078" height="129" alt="image" src="https://github.com/user-attachments/assets/5bd07815-124b-4e16-b0a9-131a51c76230" />

5. How long does a song typically stay on the chart after release, and does it differ by country? (Example for Estonia, Finland and USA)
<img width="1020" height="88" alt="image" src="https://github.com/user-attachments/assets/464daf05-6145-4571-98e0-7a297a28e56f" />

</details>

## Troubleshooting

| Symptom | Check |
|---|---|
| Kaggle returns 401 or 403 | Set `KAGGLE_USERNAME` and `KAGGLE_KEY` in `.env`. Recreate the Airflow services before retry. |
| Kaggle returns 404 for a fixed version | Check the dataset version on Kaggle. Use an available version if the target is no longer served. |
| dbt reports a file lock | Disconnect SQL clients from the DuckDB file. Clear the failed dbt task and rerun it. |
| A process runs out of memory | Raise the Docker memory allocation or lower the DuckDB memory limit. |
| CloudBeaver setup time expires | Restart CloudBeaver and complete admin setup after it starts. |
| Dashboard process is healthy but shows no data | Check the Airflow status of `publish_dashboard`. The service health check covers the web process. |
