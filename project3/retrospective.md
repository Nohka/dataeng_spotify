# What’s Hot?! Music Trend Insights for Radio Hosts

## Project 3 retrospective — review draft

**Review date:** December 13, 2026  
**Selected questions:** Q2, weekly leaders in Estonia, and Q4, breakout candidates  
**Results:** Kaggle version 185, chart observations through December 8, 2026  
**Snapshot:** `caa2137db86144f890203e05991bc1d7`

This document is a review draft.
The Git tag `project3-review-20261213` identifies its repository version.

## 1. Objective and continuity

Radio hosts need a clear view of established weekly leaders and songs that gain chart streams.
We select two questions from the earlier projects:

1. What is the hottest song in Estonia this week?
2. Which songs are breakout candidates among songs outside the previous week’s Top 20?

The first question supports a weekly playlist review.
The second question helps a host inspect songs beyond the established leaders.
Neither result recommends a song without editorial judgment.
Audience fit, broadcast suitability, and chart coverage remain separate considerations.

Project 1 proposed a blended heat score.
Project 2 refined “hottest” to weekly chart streams, with weekly growth as a separate measure.
Project 3 retains that definition.
The dashboard therefore separates a song’s scale from its recent change.
We do not interpret the largest stream total as the fastest growth.

The source remains the Kaggle Spotify Charts dataset.
The existing PostgreSQL raw layer, Airflow DAGs, DuckDB warehouse, and dbt gold models remain the analytical foundation.
Project 3 adds the Streamlit interface, parameterized queries, validated extracts, and explicit source-update controls.
The application retains five analyses, but this report and the poster focus on Q2 and Q4.

The [pipeline guide](../spotify_charts_pipeline/README.md) identifies the original questions and six gold tables.
The [dashboard guide](../spotify_charts_pipeline/dashboard/README.md) records the refined definitions and additional filters.

## 2. Findings: weekly leaders in Estonia

The selected complete week runs from November 30 through December 6, 2026.
The market is Estonia.
The initial selection includes all artists and all labels.

**Metric.** A song’s weekly chart streams equal the sum of its observed daily chart streams.
The analytical grain is one song, country, and week.
The top-song chart orders songs by this total.
The trend chart shows weekly totals for the same artist and label selection.
Both charts use complete country weeks.

| Result | All artists | Only verified Estonian artists |
|---|---:|---:|
| Chart streams | 2,283,109 | 707,492 |
| Distinct charted songs | 278 | 75 |
| Change from the previous complete week | +6.6% | −10.2% |
| Leading song | Last Christmas | ütle mulle |
| Leading song’s chart streams | 34,295 | 27,251 |
| Leading song’s weekly change | +22.9% | −22.4% |

“Last Christmas” leads the full selection with 34,295 streams.
Its previous-week total is 27,899.
That difference gives a 22.9% increase.
The verified Estonian artist selection has a different leader and a negative market change.
The full market’s positive change therefore does not describe every artist group.

For a radio host, this comparison separates broad chart demand from the verified domestic artist selection.
It supports a deliberate choice between a general chart segment and a segment about Estonian artists.
The seasonal song title and observation period suggest a possible seasonal influence.
The chart does not establish that seasonality caused the increase.

**Limitations.** Streams cover songs present in Spotify’s daily Top 200.
They do not measure all Spotify streams or radio demand.
The verified artist list is a separate reference because the source lacks nationality.
The list can omit eligible artists.
Collaborations qualify when at least one credited artist appears in that list.

The shared artist control affects the market metrics, trend, song comparison, and top-song card.
It also affects breakout candidates.
The country and week controls apply to their own analysis.
The two analyses retain separate filter values.

## 3. Findings: breakout candidates in Estonia

We use the same complete week and country.
The example selection has a minimum of zero weekly streams and a maximum of ten displayed candidates.

**Metric.** A candidate was absent, or had a best daily rank worse than 20, in the previous week.
Both adjacent country weeks must be complete.
The result orders candidates by absolute stream gain.
A candidate does not need to enter the current week’s Top 20.
Ranks refer to each week’s best daily chart position.

| Candidate | Previous streams | Current streams | Absolute gain | Growth |
|---|---:|---:|---:|---:|
| VOGUE | No observation | 8,764 | 8,764 | Unavailable |
| The Christmas Song — Nat King Cole | 4,356 | 12,781 | 8,425 | +193.4% |
| eurokraav — verified Estonian selection | No observation | 4,861 | 4,861 | Unavailable |
| push it — verified Estonian selection | 1,119 | 4,886 | 3,767 | +336.6% |

“VOGUE” leads the full candidate selection by absolute gain.
Its previous-week chart observation is absent.
The gain formula uses a zero baseline, but this rule does not establish zero listening in that week.
Percentage growth remains unavailable because no measured baseline exists.

Nat King Cole’s candidate has a measured baseline and an 8,425-stream gain.
Its best daily rank changes from 27 to 25.
“push it” changes from 168 to 144.
Both examples show why “breakout candidate” does not mean entry into the Top 20.

For a host, the list supports an inspection queue alongside the weekly leaders.
Absolute gain favors larger additions to observed chart streams.
Percentage growth adds context for candidates with a measured baseline.
It must not replace that baseline check.

**Limitations.** A new observation can indicate a new chart entry, a return, or a source boundary.
It does not prove a new release or future growth.
The definition can also admit negative gains.
The application explains these rules rather than presenting every candidate as a commercial success.
Seasonal demand is a possible interpretation, not a measured cause.

## 4. Implementation, checks, and lessons

### A dashboard that can coexist with warehouse updates

Streamlit keeps the interface in Python with the existing SQL and data tools.
DuckDB supplies the query engine, pandas supplies tables, and Altair supplies charts.
The existing Docker Compose stack runs the application.
This choice avoids a separate frontend build and preserves the course pipeline.

Direct dashboard reads from the warehouse would compete with DuckDB writes.
The publisher instead exports all six gold tables after a successful dbt build and tests.
It writes an immutable Parquet generation before it replaces `latest.json`.
The application reads that snapshot with read-only access.
A failed export preserves the previous validated generation.

The relevant implementation is in:

- [`dashboard/queries.py`](../spotify_charts_pipeline/dashboard/queries.py), for metric and filter queries.
- [`scripts/publish_dashboard.py`](../spotify_charts_pipeline/scripts/publish_dashboard.py), for validated extracts.
- [`dags/dbt_transform.py`](../spotify_charts_pipeline/dags/dbt_transform.py), for publication after dbt.
- [`scripts/dashboard_refresh.py`](../spotify_charts_pipeline/scripts/dashboard_refresh.py), for explicit source-update requests.

### Evidence and analytical correctness

The frozen snapshot records Kaggle version 185 and 42 successful dbt tests.
The analysis starts on January 1, 2026.
The report uses the latest complete week, although the source contains later partial-week observations.
The [Project 3 validator](../spotify_charts_pipeline/dashboard/validate_project3.py) compares dashboard results with independent gold-table calculations.
It checks key uniqueness, displayed metrics, table values, chart data, top-song identity, and filter changes.

The artist-scope example changes 2,283,109 streams to 707,492 streams.
That change provides a concrete filter check.
Restoration of the full selection must restore the original values.
Breakout checks also cover country selection, minimum streams, and artist scope.
These checks use actual project data.
Synthetic unit fixtures test edge cases but do not support the analytical findings.

### Concrete problems and improvements

The interface initially lost filter values after a page change.
Streamlit removed widget state for inactive pages.
Analysis-specific state keys now preserve those selections.
The regression check tests the user-visible behavior.

An early freshness check used an incomplete view of the latest observations.
The publisher now reads the full daily chart relation through a read-only source attachment.
This repair distinguishes source freshness from publication time.

The first layouts placed charts below the laptop viewport and separated song labels from their bars.
Browser measurements and user screenshots guided a compact layout.
Adjacent weekly bars, artist colors, bold titles, and smaller artist credits make the comparison easier to follow.
Logarithmic trend scales were rejected after interface review.
The trend now offers focused linear and zero-based scales beside its chart.

The update menu also had an overlapping tooltip and insufficient paragraph height.
The December 10 repair removed redundant help and restored paragraph spacing inside popovers.
Twelve isolated state checks and two live viewport checks passed.
The [interface validation](../spotify_charts_pipeline/dashboard/validation-ux.md) records these repairs and their limits.

The next improvements should follow observed needs.
A broader verified artist list would improve the domestic filter’s coverage.
A lightweight sample extract would reduce the cost of a first review.
Small-screen charts need further design work because the label heatmap becomes too dense at 390 pixels.

## 5. Contributions, AI assessment, and submission limits

| Member | Project 3 role | Contribution |
|---|---|---:|
| Tarvo Metspalu | Dashboard and tests | 25% |
| Kristel | Tests and pipeline improvements | 25% |
| Laura | Pipeline implementation and integration | 25% |
| Kadi | Tests and documentation | 25% |
| **Total** | | **100%** |

The roles follow the final Project 2 report and the user’s Project 3 update.
The user confirmed the dashboard addition and equal Project 3 shares.
The Project 2 contribution shares do not apply to this table.

### AI assessment

Codex, an OpenAI coding assistant, assisted with implementation, query extensions, tests, deployment checks, and documentation.
The user supplied the business requirements, deployment choice, screenshots, and detailed interface feedback.
AI assistance covered substantial implementation work.
It was not limited to minor text changes.

Verification used actual SQL results, warehouse comparisons, automated tests, and browser inspection.
The process found errors that an apparently successful page display did not reveal.
Examples include filter state loss, freshness metadata, and overlapping update-menu text.
These corrections show why generated code and prose require checks against their intended behavior.

Several initial choices changed after review.
Song labels moved closer to their bars.
The trend lost its logarithmic option.
Related analyses became visible together.
Intermediate screenshots were removed from Git after review because the evidence folder became excessive.
The repository retains a small set of screenshots and essential validation records.

The [AI disclosure](../spotify_charts_pipeline/LLM_DISCLOSURE.md) records the tools, purposes, checks, and known limits.
The [dashboard account](../spotify_charts_pipeline/CHAT_HISTORY.md) is a condensed reconstruction, not a verbatim chat or evidence of only three exchanges.
The earlier Claude session link appears in the disclosure.
A share link for the Codex conversation remains unavailable in this draft.

AI verification does not establish complete source data, nationality coverage, or causal business conclusions.
The team must review both PDFs before submission.
The repository’s root [README](../README.md) identifies the review tag and the remaining submission steps.
This review draft does not declare the deliverables complete.

### References

1. [Repository](https://github.com/Nohka/dataeng_spotify).
2. [Pipeline setup, gold model, and original questions](../spotify_charts_pipeline/README.md).
3. [Dashboard setup, filters, metrics, and limitations](../spotify_charts_pipeline/dashboard/README.md).
4. [Project 3 analytical validator](../spotify_charts_pipeline/dashboard/validate_project3.py).
5. [Recorded interface checks and corrections](../spotify_charts_pipeline/dashboard/validation-ux.md).
6. [AI assistance disclosure](../spotify_charts_pipeline/LLM_DISCLOSURE.md).
