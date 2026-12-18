# Spotify Charts Warehouse

This project helps radio hosts find weekly chart leaders and breakout candidates.
Airflow loads Spotify chart data from Kaggle into PostgreSQL.
dbt builds a DuckDB star schema and publishes the validated gold tables as Parquet.
Streamlit reads those extracts in the same Docker Compose stack.

## Start here

| Stage | Where to find it |
|---|---|
| Project 3 · Dashboard and results | [Dashboard guide, screenshots, frozen findings, and checks](project3/README.md) |
| Project 2 · Working pipeline | [Docker setup, dependencies, environment variables, and refresh](spotify_charts_pipeline/README.md) |
| Project 1 · Original design | [Archived outline, data dictionary, and example queries](archive/project1/README.md) |

The poster, retrospective, and result CSVs use **Kaggle version 185**.
The dashboard displays its current version. Newer versions can change the results.
If version 185 is unavailable from Kaggle, use the [saved CSVs and validation record](project3/README.md#data-version-and-evidence) to review the reported figures.

[Retrospective PDF](project3/Retrospective.pdf) · [A0 poster PDF](project3/Poster.pdf) · [AI disclosure](AI_DISCLOSURE.md)

![Market overview with Estonia's weekly chart stream trend and top songs](spotify_charts_pipeline/dashboard/evidence/market-overview.png)

## Project 3 team

| Member | Role | Contribution |
|---|---|---:|
| Laura Jõgi | Pipeline implementation and integration | 25% |
| Kristel Saul | Tests and pipeline improvements | 25% |
| Kadi-Liis Kivi | Tests and documentation | 25% |
| Tarvo Metspalu | Dashboard and tests | 25% |
| **Total** | | **100%** |

Use the **`project3-final`** tag for submission after it exists on `main`.
After the PR merges and final checks pass, tag the exact commit to submit. [Tag instructions](project3/README.md#submission-version)
