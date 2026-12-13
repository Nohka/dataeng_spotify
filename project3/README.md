# Project 3 submission guide

This directory applies the revised Project 3 brief dated December 11, 2026.
The submission focuses on Q2 and Q4 for radio hosts.
The dashboard retains the other analyses as additional context.
Question numbers follow the implemented pipeline README.
The archived Project 1 demo filenames use a different numbering order.

| Deliverable | File | Status |
|---|---|---|
| Repository and instructions | [Root README](../README.md) | Code, setup, findings, contributions, and checks |
| Retrospective | [Retrospective.pdf](Retrospective.pdf), [source](retrospective.md) | Review draft |
| A0 portrait poster | [Poster.pdf](Poster.pdf), [source](poster.md) | Review draft |
| Frozen analytical evidence | [validation.json](results/validation.json) and four result CSVs | Actual extract and displayed-result checks |

The review version is the Git tag **`project3-review-20261213`**.
The tag identifies the repository revision, both PDF drafts, and their source files.
It does not submit the project to Moodle.

## Selected questions and continuity

Radio hosts need both established weekly leaders and a separate list of songs to inspect.
Q2 supports a weekly playlist review.
Q4 identifies candidates beyond the previous week's Top 20.
These results support editorial judgment, rather than automatic song selection.

| Stage | Continuity and change |
|---|---|
| Project 1 | Defined the radio-host objective, five business questions, and a proposed blended hotness score. |
| Project 2 | Implemented Airflow, PostgreSQL raw tables, dbt, and six DuckDB gold tables. Refined hotness to weekly chart streams with growth shown separately. |
| Project 3 | Retains the gold models and five example SQL files. Adds Streamlit, parameterized filters, validated Parquet extracts, source-update controls, and displayed-result checks. |

The implemented model uses three fact tables and three dimensions.
It replaces the outline's separate date and label dimensions with SQL calendar expressions and label attributes.
It adds a country dimension from the existing seed.
The [pipeline guide](../spotify_charts_pipeline/README.md#architecture) and [data dictionary](../spotify_charts_pipeline/DATA_DICTIONARY.md) describe these Project 2 changes.

The source chart dataset remains unchanged.
Project 3 adds a [referenced Estonian artist list](../spotify_charts_pipeline/dashboard/data/README.md) because chart data lacks nationality.
The list supports a filter and does not establish complete national coverage.
Optional artwork and the country-map asset affect presentation, not the selected metrics.

## Findings and filter behavior

Results use Estonia, the complete week **November 30–December 6, 2026**, all labels, and no individual artist filter.
Breakouts use zero minimum streams and ten displayed candidates.
The artist switch selects either all artists or songs with a verified Estonian artist credit.
Collaborations qualify.

### Q2: Which songs lead the selected week?

Weekly chart streams sum observed daily Top-200 streams at **song × country × week** grain.
The top-song chart orders this total.
The market trend sums the same eligible song rows by week.
The `Top` field retains the full-market rank after an artist or label filter.

| Result | All artists | Verified Estonian artists |
|---|---:|---:|
| Chart streams | 2,283,109 | 707,492 |
| Distinct songs | 278 | 75 |
| Previous-week streams | 2,141,583 | 787,582 |
| Weekly change | +6.6% | −10.2% |
| Leading song | Last Christmas — Wham! | ütle mulle — säm |
| Leading song's streams | 34,295 | 27,251 |
| Leading song's weekly change | +22.9% | −22.4% |

“Last Christmas” leads the full selection.
Its 34,295 streams compare with 27,899 in the previous week.
The full market rises while the verified domestic artist selection falls.
A radio host can therefore distinguish broad chart demand from that domestic segment.
The observation period suggests a possible seasonal influence, but these results do not establish its cause.

The measure excludes streams outside the daily Top 200.
It does not measure radio demand or all Spotify activity.
The artist list can omit eligible artists.

Complete rows: [all artists](results/q2_top_songs_all_artists.csv) and [Estonian artist scope](results/q2_top_songs_estonian_artists.csv).

### Q4: Which songs are breakout candidates?

Both adjacent country weeks must be complete.
Candidates were absent, or had a best daily rank worse than 20, in the previous week.
The result orders **absolute stream gain**, not percentage growth.
Gain equals current streams minus the previous observed streams, with zero used for an absent baseline.
Percentage growth remains unavailable when that baseline is absent or zero.

| Candidate and scope | Previous streams | Current streams | Gain | Growth |
|---|---:|---:|---:|---:|
| VOGUE — all artists | No observation | 8,764 | 8,764 | Unavailable |
| The Christmas Song — Nat King Cole, all artists | 4,356 | 12,781 | 8,425 | +193.4% |
| eurokraav — verified Estonian scope | No observation | 4,861 | 4,861 | Unavailable |
| push it — verified Estonian scope | 1,119 | 4,886 | 3,767 | +336.6% |

“VOGUE” leads the full candidate selection by gain.
Nat King Cole's candidate moves from best daily rank 27 to 25.
“push it” moves from 168 to 144.
These examples qualify without a current Top-20 entry.
The list gives a host an inspection queue beyond the established leaders.

An absent chart observation does not establish zero listening, a new release, or future growth.
The rule can admit negative gains.
The result is a candidate list, rather than proof of commercial success.

Complete rows: [all artists](results/q4_breakouts_all_artists.csv) and [Estonian artist scope](results/q4_breakouts_estonian_artists.csv).

### Charts and filter scope

| Control | Affected outputs |
|---|---|
| Market country, week, label, and artist | Market metrics, top-song card, weekly trend, top-song comparison, and download |
| Market trend length and scale | Trend chart only |
| Shared Estonian artist switch | Both selected analyses and all their metrics, charts, tables, and downloads |
| Breakout country, week, and minimum streams | Breakout candidates, gain chart, table, and download |
| Breakout result count | Number of displayed candidates and downloaded rows |

The country and week controls retain separate values for each analysis.
Changing the market country does not change the breakout country.
The [actual-data validator](../spotify_charts_pipeline/dashboard/validate_project3.py) checks the shared artist switch, its restoration, and the breakout country and minimum-stream filters.
It reconciles displayed market metrics, chart data, song tables, and the top-song card with direct gold SQL.
The extract's unique keys prevent duplicate dimension rows from multiplying the joins.

### Dashboard screenshots

These retained interface screenshots date from December 8 and show Kaggle version 183.
They document the layout, not the provenance of the version 185 results above.
The December 10 update-menu repair appears in the [interface validation](../spotify_charts_pipeline/dashboard/validation-ux.md#data-updates-menu-december-10-2026).

![Market overview: weekly trend, song comparison, and shared artist control](../spotify_charts_pipeline/dashboard/evidence/three-page-market-overview-1280x720-popover-final.png)

![Discovery and reach: breakout candidates beside the additional artist analysis](../spotify_charts_pipeline/dashboard/evidence/three-page-discovery-and-reach-1280x720-popover-final.png)

## Data version and gold integration

| Field | Frozen result value |
|---|---|
| Dataset | Kaggle Spotify Charts (Daily Updated), version **185** |
| Analysis start | `2026-01-01` |
| Latest chart observation | `2026-12-08` |
| Snapshot | `caa2137db86144f890203e05991bc1d7` |
| dbt invocation | `0d1fdb11-1328-4b88-8b0f-ffce7bc1a93a` |
| dbt build | `2026-12-10T09:57:06.473119Z` |
| Successful dbt tests | **42** |

December 7–8 observations do not form a complete week.
The selected latest complete Estonia week therefore starts on November 30.
The [result record](results/validation.json) includes metadata and SHA-256 hashes for all six extract files and the artist list.
Earlier [Project 2 results](../spotify_charts_pipeline/dashboard/evidence/source-refresh-queries/README.md) remain labeled as version 183.

Q2 and Q4 read `mart_songs_weekly` joined to `dim_song` on `song_id`.
Q4 also joins `dim_country` on `country_code`.
The fact grain is week, country, and canonical song.
The publisher exports these gold tables without another metric transformation.
Dashboard SQL applies bound filters and aggregations over the extract.
The six gold tables and all original queries remain in the repository.

Relevant code:

- [Weekly gold transformation](../spotify_charts_pipeline/dbt_project/models/intermediate/int_songs_weekly.sql)
- [Dashboard queries](../spotify_charts_pipeline/dashboard/queries.py)
- [Extract generator](../spotify_charts_pipeline/scripts/publish_dashboard.py)
- [Publication after dbt](../spotify_charts_pipeline/dags/dbt_transform.py)
- [Warehouse and extract comparison](../spotify_charts_pipeline/dashboard/validate_snapshot.py)
- [Project 3 displayed-result and filter checks](../spotify_charts_pipeline/dashboard/validate_project3.py)

## Reproduce the results

### Setup and data access

Install Docker with Compose.
Use the [pipeline setup](../spotify_charts_pipeline/README.md#requirements) for the complete dependencies, memory, disk, ports, and optional Kaggle credentials.
The [dashboard guide](../spotify_charts_pipeline/dashboard/README.md#start-the-dashboard) provides all dashboard settings and commands.
The images install their pinned Python dependencies.

From the repository root, prepare the local configuration:

```bash
cd spotify_charts_pipeline
cp .env.example .env
```

Set these values in `.env`:

```dotenv
PIPELINE_START_DATE=2026-01-01
KAGGLE_DATASET_VERSION=185
DUCKDB_MEMORY_LIMIT=8GB
```

Reserve memory for the other services in addition to the DuckDB limit.
Keep `.env` outside Git.
A blank `DASHBOARD_REFRESH_TOKEN` disables dashboard source updates.
Set a random token of at least 32 characters to enable that optional action.
The [refresh guide](../spotify_charts_pipeline/dashboard/README.md#refresh-source-data) provides the token command and all refresh settings.

Start the existing stack:

```bash
docker compose up -d --build
docker compose ps -a
```

The raw and metadata databases must be healthy.
The initialization container must exit with code zero.
Open the dashboard at `http://localhost:8501`.
The initial empty state persists until the first successful gold publication.

The public dataset supplies the data.
This repository does not include the large raw files, warehouse, or Parquet generations.
The four CSVs in this directory contain actual result rows for review, not a substitute dashboard extract.

### Build the pinned gold version

Execute these commands only when no other source update or dbt run is active:

```bash
docker compose exec -T airflow-scheduler airflow dags unpause kaggle_to_raw
docker compose exec -T airflow-scheduler airflow dags unpause dbt_transform
docker compose exec -T airflow-scheduler airflow dags trigger kaggle_to_raw \
  --conf '{"start_date":"2026-01-01","dataset_version":"185"}'
```

Require both ingestion and its associated `dbt_transform` run to succeed.
Require `publish_dashboard` to succeed.
The new generation receives a new snapshot identifier even for the same dataset version.
Compare its table hashes and results with the frozen record.
Do not treat a changed identifier alone as a data difference.

To update only the gold layer from existing raw tables:

```bash
docker compose exec -T airflow-scheduler airflow dags trigger dbt_transform \
  --conf '{"start_date":"2026-01-01"}'
```

The dashboard's **Update from Kaggle** requests the latest version.
It does not reproduce pinned version 185.
After publication, reload the page or select **Load latest results**.
The [refresh documentation](../spotify_charts_pipeline/dashboard/README.md#data-access-and-freshness) explains snapshots, cache behavior, and source freshness.

### Check analytical correctness

When the frozen snapshot is still current, run:

```bash
mkdir -p data/project3-check
docker compose run --rm --no-deps \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/data/project3-check:/output" \
  dashboard python validate_project3.py \
  --snapshot-id caa2137db86144f890203e05991bc1d7 \
  --output-directory /output
```

The identifier check prevents an unnoticed change of data generation.
For a rebuilt generation, inspect its metadata and use its identifier instead.
The validator reads snapshots and blocks source-update requests.
It writes four CSVs and `validation.json` after all checks pass.
Compare those files with [results/](results/).

Run the broader [warehouse parity and unit checks](../spotify_charts_pipeline/dashboard/README.md#checks) when no dbt writer holds the warehouse.
The [saved parity record](results/warehouse-parity.json) covers all five original queries and their parameterized counterparts.
The [unit-test output](results/unit-tests.txt) covers synthetic edge cases separately from actual findings.
The December 13 review passes all 102 tests and all ten SQL comparisons.
Both artist scopes run without exceptions across all five analyses.
The displayed-result checks request no source update.

### Build the PDF drafts

The PDF build requires Python, the packages in [requirements.txt](requirements.txt), and the DejaVu Sans font family.
The [build script](build_documents.py) reads the Markdown sources and frozen CSVs.
It uses the [official logo](assets/README.md) and creates vector charts without extra chart PNGs.

From the repository root:

```bash
python3 -m venv .venv-project3
.venv-project3/bin/pip install -r project3/requirements.txt
.venv-project3/bin/python project3/build_documents.py
```

The PDF drafts require a group content review before submission.

## Contributions and AI use

| Member | Project 3 responsibility | Contribution |
|---|---|---:|
| Laura | Pipeline implementation and integration | 25% |
| Kristel | Tests and pipeline improvements | 25% |
| Kadi | Tests and documentation | 25% |
| Tarvo Metspalu | Dashboard and tests | 25% |
| **Total** | | **100%** |

The responsibilities follow the final Project 2 report and the group's Project 3 update.
The group confirmed equal Project 3 shares.
The earlier Project 2 percentages do not apply here.

Codex assisted with substantial implementation, tests, documentation, and these draft deliverables.
The [retrospective](retrospective.md#ai-assessment) assesses verification, corrections, rejected options, and remaining limits.
The [AI disclosure](../spotify_charts_pipeline/LLM_DISCLOSURE.md) records the earlier tools and available session links.
The [condensed account](../spotify_charts_pipeline/CHAT_HISTORY.md) is not a verbatim transcript or a claim of three exchanges.
A share link for the Codex conversation is not available in the supplied materials.

## Submission checklist

- [x] Select two questions and explain their value for radio hosts.
- [x] Retain complete Airflow, dbt, dashboard, query, and extract code.
- [x] Document setup, dependencies, variables, data access, and refresh.
- [x] Include dashboard screenshots and metric limitations.
- [x] Save actual-data reconciliation and filter checks.
- [x] Identify the review version, dataset, extract, and contributions totaling 100%.
- [x] Generate report and A0 portrait poster drafts with source files.
- [ ] Complete the group's final content review and add a Codex share link if available.
- [ ] Submit the repository link, `Retrospective.pdf`, and `Poster.pdf` through Moodle.
- [ ] Prepare each member to explain their contribution, choices, and results during the poster session.

The revised brief sets submission for **January 7, 2027, at 23:59 Europe/Tallinn**.
The poster session is **January 15, 2027, from 14:00 to 18:00 Europe/Tallinn**.
Printing arrangements remain a course announcement.
