# Spotify Charts Warehouse

A dbt-powered data warehouse that turns daily Spotify Top-200 chart data into a clean, analytics-ready star schema. 
Enabling questions such as: 
*What's the hottest song in Estonia this week? Where is an artist strongest? Which labels dominated last quarter?*


## The idea in one minute

Spotify publishes a Top-200 chart for every country, every day - 
[Spotify Charts (Daily Updated)](https://www.kaggle.com/datasets/gonzalopezgil/spotify-charts-daily-updated). 
That's a lot of rows (almost 4 million song rows since January 2026) 
and the raw files are messy: songs have several URIs, the same artist sometimes appears twice on one day's chart,
labels go missing, and release dates are unreliable.

This project cleans the data in three steps and produces a **star schema**:
three fact tables and three dimension tables. Analysts query the star schema without access to the raw data.

```
raw CSVs  ──►  staging  ──►  intermediate  ──►  marts and dims (star schema)
 (as-is)      (clean types)  (joins, keys,      (what you query)
                              metrics)
```


## How the project is organised

```
spotify_charts_outline/        # project 1: Archived
   tests/                      # tests
   demo_queries/               # example SQL queries
   DATA_DICTIONARY.md          # data definitions
   README.md                   # original project documentation

spotify_charts_pipeline/       # project 2: Main project
   README.md                   # project overview, documentation and instructions
   dags/                       # Airflow DAGs
   dbt_project/                # dbt models and transformations
   notebooks/                  # exploratory analysis and model prototypes
   sql/                        # updated SQL scripts

project3/                      # project 3: selected findings, checks, and PDF drafts

README.md                      # repository overview
```

## Project 3: weekly leaders and breakout candidates

The [Project 3 submission guide](project3/README.md) selects **Q2 and Q4** for radio hosts:

1. Which songs lead Estonia's latest complete chart week?
2. Which songs gain the most chart streams after a previous week outside the Top 20 or without an observation?

These questions support a weekly playlist review and a separate queue of songs to inspect.
The other three analyses remain available as additional context.
Project 2 replaced the proposed blended hotness score with weekly chart streams and separate growth.
Project 3 retains those definitions and adds the dashboard, filters, validated extracts, and checks.

The review version is **`project3-review-20261213`**.
Its [frozen results](project3/results/validation.json) use Kaggle version **185** and snapshot `caa2137db86144f890203e05991bc1d7`.
The selected complete week is **November 30–December 6, 2026**.
Later chart observations through December 8 belong to an incomplete week.
The live dashboard can advance beyond these frozen results.

| Selected question | Observed answer | Interpretation and limit |
|---|---|---|
| Q2: Weekly leaders | “Last Christmas” leads with 34,295 chart streams, up 22.9%. The market total rises 6.6%. | The verified Estonian artist selection falls 10.2%. Overall growth does not describe every artist group. These are Top-200 chart streams. |
| Q4: Breakout candidates | “VOGUE” leads Estonia's candidates with a gain of 8,764. Nat King Cole's “The Christmas Song” gains 8,425. | “VOGUE” has no measured previous-week baseline. The gain rule uses zero, but percentage growth remains unavailable. |

The [findings and filter checks](project3/README.md#findings-and-filter-behavior) explain the metrics, joins, units, exact selections, and limitations.
The [reproduction commands](project3/README.md#reproduce-the-results) rebuild the gold layer and validate displayed results.
The [retrospective](project3/Retrospective.pdf) and [A0 portrait poster](project3/Poster.pdf) are review drafts with reproducible sources.

| Member | Project 3 responsibility | Contribution |
|---|---|---:|
| Laura | Pipeline implementation and integration | 25% |
| Kristel | Tests and pipeline improvements | 25% |
| Kadi | Tests and documentation | 25% |
| Tarvo Metspalu | Dashboard and tests | 25% |
| **Total** | | **100%** |

The Project 3 shares follow the group's declaration.
The [submission checklist](project3/README.md#submission-checklist) separates verified repository requirements from final review and Moodle submission.

## Streamlit dashboard

The [dashboard](spotify_charts_pipeline/dashboard/README.md) adds five analyses to the existing Docker Compose stack.
Three pages display the analyses:

| Page | Analyses | Business questions |
|---|---|---|
| Market overview | Weekly streams, top songs, and weekly change | Which songs lead the selected market? |
| Discovery & reach | Breakouts and artist reach, visible together | Which songs gain streams? Where is an artist strongest? |
| Labels & lifespan | Label consistency and chart lifespan, visible together | Which labels produce regular hits? How long do songs remain in the charts? |

The pages retain the five [business questions](spotify_charts_pipeline/README.md#business-questions).
Each analysis keeps its own filters and metric definition.
The shared **🇪🇪 Only Estonian artists** control applies a verified artist list across all analyses.
Metric guides explain complete weeks, first-hit dates, estimated release dates, and incomplete chart histories.
Details remain available as tables and CSV downloads.

### Why Streamlit

Streamlit keeps the interface in Python alongside the existing data code.
The app reuses DuckDB for SQL, pandas for result tables, and Altair for charts.
Native controls provide filters, tabs, metrics, and downloads without a separate frontend build.
The dashboard and its internal refresh service fit the existing Compose deployment.

The interface favors direct comparisons, visible filters, and short paths from a business question to its results.
Song bars compare adjacent weeks and use artist colors.
Country bars and a local map show artist reach.
A monthly heatmap shows label consistency beside chart-duration distributions.
Optional Spotify artwork identifies songs and artists.

### How the dashboard was built

The dashboard adds parameterized SQL over the existing gold tables.
The dbt models and five example SQL files retain their original definitions.
The app extends those queries with market, period, artist, label, and cohort filters.
The [metric comparison](spotify_charts_pipeline/dashboard/README.md#metric-limits) records the differences from the example queries.

```mermaid
flowchart LR
    raw["Kaggle → raw tables"] --> dbt["dbt models and tests"]
    dbt --> publish["Publish one validated Parquet generation"]
    publish --> pointer["Atomically replace latest.json"]
    pointer --> app["Streamlit: read-only snapshot"]
    app --> request["Explicit source update request"]
    request --> broker["Internal refresh service"]
    broker --> raw
```

The publisher runs after a successful dbt build and its tests.
It exports a complete snapshot before it changes the current snapshot pointer.
The dashboard queries immutable Parquet files through a separate DuckDB connection for each request.
This architecture avoids conflicts with the DuckDB warehouse writer.
A failed update preserves the previous validated snapshot.

Tests cover query definitions, filter scope, publication failures, refresh controls, and the Streamlit interface.
The [validation record](spotify_charts_pipeline/dashboard/validation-ux.md) includes browser checks and comparisons with the actual warehouse.
Synthetic test data does not serve as analytical evidence.

### Setup considerations

Follow the [pipeline setup](spotify_charts_pipeline/README.md) and [dashboard instructions](spotify_charts_pipeline/dashboard/README.md#start-the-dashboard).
Build and start the services from the pipeline directory:

```bash
cd spotify_charts_pipeline
docker compose up -d --build
docker compose ps -a
```

Open `http://localhost:8501`, or use the Compose host address.
The first successful dbt publication supplies the dashboard data.
Before that publication, the app displays an empty state.

| Consideration | Implementation |
|---|---|
| Dependencies | The dashboard image pins Streamlit, DuckDB, pandas, and Altair in [requirements.txt](spotify_charts_pipeline/dashboard/requirements.txt). |
| Port and memory | `DASHBOARD_PORT` defaults to 8501. The container limit is 1 GB. Each query engine uses two threads and a 512 MB limit. |
| Pipeline period | The verified deployment uses `PIPELINE_START_DATE=2026-01-01`. The local `.env` supplies pipeline settings and credentials. |
| Source updates | `DASHBOARD_REFRESH_TOKEN` needs at least 32 characters. A blank token disables source updates. |
| Update interval | `DASHBOARD_REFRESH_COOLDOWN_SECONDS` defaults to 21600. The interval applies to all users. |
| Access | The dashboard mounts only its snapshot directory with read-only access. The internal refresh service has no host port or Docker socket. |
| Network and disk | Source downloads require Kaggle access and sufficient disk space. Optional artwork requires Spotify HTTPS access. |
| Map | The country map uses a local Natural Earth asset. It requires no map service or API key. |
| Screen size | Browser checks cover laptop and mobile widths. Expanded tables and larger selections can require scroll. |
| Public deployment | Streamlit needs a persistent Python service. GitHub Pages alone cannot run this app. Public hosting remains a later decision. |

Keep `.env` outside version control.
The header links to GitHub and the pipeline README.
The [dashboard guide](spotify_charts_pipeline/dashboard/README.md) contains all environment variables, commands, metric limits, and evidence links.
The [condensed AI collaboration record](spotify_charts_pipeline/CHAT_HISTORY.md) groups the dashboard work into three stages.

