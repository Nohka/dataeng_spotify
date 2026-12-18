# What’s Hot?!

## Music Trend Insights for Radio Hosts

**Project 3 poster**
**Format:** A0, portrait
**Team:** Tarvo Metspalu, Kristel Saul, Laura Jõgi, and Kadi-Liis Kivi
**University of Tartu logo:** Use the official logo in the poster layout.

## Business objective

Help radio hosts compare established chart leaders with songs that gain weekly chart streams.
Support an informed playlist review with visible definitions, filters, and limitations.

## Two selected questions

**Q2. What is the hottest song in Estonia this week?**
Rank songs by weekly streams from Spotify’s daily Top 200.

**Q4. Which songs are breakout candidates?**
Compare stream gains for songs absent, or outside the Top 20, in the previous week.

## Data and pipeline

```text
Kaggle CSV files
       ↓
Airflow → PostgreSQL raw tables
       ↓
dbt models and tests → DuckDB gold tables
       ↓
Validated immutable Parquet snapshot
       ↓
Streamlit dashboard: filters, charts, tables, CSV
```

The publisher changes the current snapshot only after a successful build and export.
Dashboard reads continue from the previous validated snapshot during an update.

**Frozen results:** Kaggle version 185
**Chart observations:** Through December 8, 2026
**Selected complete week:** November 30–December 6, 2026
**Selected market:** Estonia
**Snapshot:** `caa2137db86144f890203e05991bc1d7`

## Version and dashboard

**Version note:** Figures use Kaggle version 185 and the filters shown. Newer versions can give different results. Use the saved CSVs to review the original figures if Kaggle no longer serves version 185.

**Dashboard image:** Market overview with the selected country, week, artist menu, and weekly leader. The image uses version 185.

## Finding 1: The overall market and domestic artist selection move differently

| Selection | Chart streams | Songs | Weekly change |
|---|---:|---:|---:|
| All artists | 2,283,109 | 278 | +6.6% |
| Verified Estonian artists | 707,492 | 75 | −10.2% |

**Full-market leader:** “Last Christmas,” with 34,295 streams, up 22.9%.
**Verified Estonian selection leader:** “ütle mulle,” with 27,251 streams, down 22.4%.

**Interpretation:** The positive market total does not describe every artist group.
The shared artist filter helps a host compare broad chart demand with a domestic artist segment.

**Visual:** Show the two market totals and weekly changes together.
Show the leading songs with adjacent current-week and previous-week bars.
Use a shared zero baseline for the song bars.

**Limit:** Chart streams exclude listening outside the daily Top 200.
The verified artist list can omit eligible artists.
Collaborations remain eligible.

## Finding 2: A breakout candidate does not need a Top-20 entry

| Candidate | Previous streams | Current streams | Gain |
|---|---:|---:|---:|
| VOGUE | No observation | 8,764 | +8,764 |
| The Christmas Song — Nat King Cole | 4,356 | 12,781 | +8,425 |
| eurokraav — verified Estonian selection | No observation | 4,861 | +4,861 |
| push it — verified Estonian selection | 1,119 | 4,886 | +3,767 |

Nat King Cole’s candidate changes from best daily rank 27 to 25.
“push it” changes from 168 to 144.
Both qualify without a Top-20 entry.

**Interpretation:** The candidate list supports a review queue beyond the established leaders.
Absolute gain measures additions to observed chart streams.
Growth percentages add context only when a measured baseline exists.

**Visual:** Compare absolute gains with direct values.
Distinguish absent previous observations from measured stream baselines.

**Limit:** An absent chart observation does not mean zero listening.
The gain formula uses zero for that missing baseline.
Percentage growth remains unavailable.
A seasonal explanation is plausible but does not establish cause.

## Correctness and filter behavior

- The analytical grain is song × country × week.
- Both adjacent country weeks must be complete for breakout comparisons.
- Gold-table calculations reconcile displayed metrics, song rows, and chart data.
- The artist filter changes the market from 2,283,109 to 707,492 streams.
- The same artist scope also filters breakout candidates.
- Country, week, and minimum-stream filters apply to their own analysis.
- Snapshot metadata records 42 successful dbt tests.

## Design choices and limits

Streamlit fits the existing Python and Docker Compose project.
Immutable extracts separate dashboard reads from warehouse writes.
Visible filters, adjacent bars, and direct labels support quick comparisons.
The source describes Spotify chart observations, not all music demand.
The results support editorial judgment rather than automatic playlist selection.

## Repository, references, and credits

**Repository:** <https://github.com/Nohka/dataeng_spotify>
**README:** <https://github.com/Nohka/dataeng_spotify/blob/main/README.md>
**Submission version:** See the root README.

**Source:** Kaggle, Spotify Charts (Daily Updated).
**Metric definitions:** `project3/README.md`.
**Checks:** `spotify_charts_pipeline/dashboard/validate_project3.py`.
**AI disclosure:** `AI_DISCLOSURE.md`.

**Contributions:** Tarvo Metspalu — dashboard and tests, 25%.
Kristel Saul — tests and pipeline improvements, 25%.
Laura Jõgi — pipeline implementation and integration, 25%.
Kadi-Liis Kivi — tests and documentation, 25%.
