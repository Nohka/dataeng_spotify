# Project 3 · Spotify Charts dashboard

The dashboard helps radio hosts review weekly leaders (Q2) and find breakout candidates (Q4).
Project 1 proposed a blended hotness score. Project 2 adopted weekly chart streams and displays growth separately.
Project 3 retains that definition and adds filters, chart comparisons, and CSV downloads.
The other three analyses remain available for context.

Follow the [pipeline setup](../spotify_charts_pipeline/README.md#start-and-load) to run the dashboard at http://localhost:8501.
See the [retrospective](Retrospective.pdf), [poster](Poster.pdf), and [AI disclosure](../AI_DISCLOSURE.md).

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

### Dashboard filters and limits

| View | Measures and controls |
|---|---|
| Market overview | Country, week, label, and artist apply to the metrics, top song, trend, and song rows. Type an artist name in the menu to search the selected week. Trend length and linear scale affect only the trend chart. |
| Breakouts | Country, week, and minimum streams apply to the candidates and gain chart. Result count limits the chart, table, and CSV. |
| Artist reach | Artist, countries, week range, and complete weeks apply to the map and country comparison. The original strongest-country result uses presence points. The Estonian overview uses credited-song streams. |
| Label consistency | Month range and label filter apply to new Top-10 hits. The denominator counts observed months, including months without new hits for the label. |
| Chart lifespan | Release cohort and countries select song and country histories. The active-history option includes active rows in the distribution. The completed-history summary excludes those rows. |

The verified Estonian artist switch applies across all five views. Song views include collaborations.
When the switch turns on, Market overview and Breakouts select Estonia in place of another single country.
Users can select other countries again. Breakouts retains **All countries** when selected.
Each tab retains its own country and week. The Market artist menu lists artists that match the current country, week, label, and scope.

### Screenshots

Market overview shows the review interface with version 185. The two companion views show the earlier version 183 interface.
The saved results below use version 185.

![Market overview with weekly trend and song comparison](../spotify_charts_pipeline/dashboard/evidence/market-overview.png)

[Discovery & reach](../spotify_charts_pipeline/dashboard/evidence/discovery-and-reach.png) · [Labels & lifespan](../spotify_charts_pipeline/dashboard/evidence/labels-and-lifespan.png)

## Data version and evidence

| Field | Submitted result |
|---|---|
| Source | Spotify Charts (Daily Updated), Kaggle version **185** |
| First chart date | January 1, 2026 |
| Last chart observation | December 8, 2026 |
| Selected complete Estonia week | November 30–December 6, 2026 |
| Published extract | `caa2137db86144f890203e05991bc1d7` |
| dbt invocation | `0d1fdb11-1328-4b88-8b0f-ffce7bc1a93a` (42 tests passed) |

The poster, retrospective, and four CSVs record version 185 and the filters above.
The live dashboard shows its actual dataset version under **Data updates**.
Newer versions can change the latest complete week, source records, and reported values.

If Kaggle still serves version 185, use the [pipeline command](../spotify_charts_pipeline/README.md#start-and-load) with `dataset_version` set to `185`.
If version 185 is unavailable, set `dataset_version` to `latest` to run the dashboard.
Use the [four result CSVs](results/) and [version 185 validation record](results/validation.json) to inspect the submitted figures.
The CSVs contain result rows. The application uses the full gold extract generated by the pipeline.

## Dashboard design

Streamlit uses the existing Python and Docker Compose stack.
It provides filters, tables, and interactive charts through Altair with one local web service.
The dashboard reads immutable Parquet extracts with DuckDB. dbt can rebuild the warehouse while the current dashboard extract remains available.
The publisher switches the current extract only after a successful build and publication.
Spotify artwork is optional. The charts and results still work when images are unavailable.
The metric guide under each view explains its scope and limits.

Q2 and Q4 join weekly song facts to `dim_song` on `song_id`.
Q4 joins `dim_country` on `country_code` for display.
The gold fact grain is one song, country, and week. Stream counts describe observed daily Top-200 charts.
See the [weekly model](../spotify_charts_pipeline/dbt_project/models/intermediate/int_songs_weekly.sql), [dashboard queries](../spotify_charts_pipeline/dashboard/queries.py), and [publisher](../spotify_charts_pipeline/scripts/publish_dashboard.py).

## Validation

The [version 185 record](results/validation.json) contains the extract hashes and the actual-data checks.
Direct gold SQL matches displayed metrics, trends, song rows, and the top-song card.
The artist filter changes Estonia's weekly result from 2,283,109 to 707,492 streams.
The checks also cover restoration of the full scope and changes to the breakout country and minimum streams.

The [warehouse comparison](results/warehouse-parity.json) records matches for the five original SQL queries and five parameterized comparisons.
The [unit-test record](results/unit-tests.txt) covers synthetic cases separately.
An earlier browser run passed 37 checks, including the 1280 × 720 and 1440 × 800 layouts.
At 390 pixels, use the Label consistency table for values that are hard to compare in the heatmap.

From `spotify_charts_pipeline/`, run the tests and actual-data checks after a successful publication:

```bash
docker compose run --rm --no-deps \
  -v "$PWD/scripts:/publisher:ro" \
  dashboard python -m unittest discover -s tests -v

docker compose run --rm --no-deps \
  -v "$PWD/data/warehouse:/warehouse:ro" \
  -v "$PWD/sql/queries:/queries:ro" \
  dashboard python validate_snapshot.py \
    --warehouse /warehouse/spotify.duckdb --sql-directory /queries --views

mkdir -p data/project3-check
docker compose run --rm --no-deps \
  --user "$(id -u):$(id -g)" -v "$PWD/data/project3-check:/output" \
  dashboard python validate_project3.py --output-directory /output
```

Run the warehouse comparison when dbt is idle.
Pass the current identifier to `validate_project3.py` with `--snapshot-id` to require a specific extract.
The validator uses the current extract and blocks source updates.
A rebuild creates a new extract identifier. Compare the data version, selected weeks, and result rows.

## Build the PDFs

Install the DejaVu Sans fonts. From the repository root, run:

```bash
python3 -m venv .venv-project3
.venv-project3/bin/pip install -r project3/requirements.txt
.venv-project3/bin/python project3/build_documents.py
```

The builder uses the [retrospective source](retrospective.md), [poster source](poster.md), version 185 results, and the [university logo](assets/README.md).

## Submission version

After the PR merges and the team confirms the deliverables, tag the exact commit to submit on `main`.
These commands assume a clean checkout:

```bash
git switch main
git pull --ff-only origin main
git tag -a project3-final -m "Project 3 submission"
git push origin refs/tags/project3-final
```

Submit the link to `project3-final`, `Retrospective.pdf`, and `Poster.pdf` through Moodle by January 7, 2027 at 23:59 Europe/Tallinn.
