# Dashboard interface validation: December 8, 2026

The final dashboard passed **102 tests**, all five warehouse comparisons, and **37 browser checks**.
All five analyses completed without exceptions under both artist scopes.
The dashboard uses Kaggle version **183** and snapshot `4a9842368c874fd09ab4cafa142db75a`.
Chart observations extend through **December 6, 2026**.

The [pipeline validation](validation.md) records the successful ingestion, 42 dbt tests, publication, service checks, and analytical outputs.
The final audit did not start another source update, dbt run, or publication.
Saved notebook output does not serve as evidence.

## Data updates menu: December 10, 2026

The update button tooltip covered menu text.
The compact paragraph style also reduced the source heading's layout height.
The fix removes redundant button tooltips and restores the final paragraph margin inside popovers.
Button labels retain their original height.

All 12 isolated browser cases passed at 1280 × 720 and 390 × 844.
The cases cover ready, active, complete, failed, unavailable, and missing-snapshot states.
Active status details remain readable after expansion.
Both live browser checks passed after deployment without text overlap, horizontal overflow, or page errors.

The live snapshot reports Kaggle version 185 and chart observations through December 8, 2026.
These interface checks did not request a source update.
Local records remain in the ignored directory `evidence/archive/2026-12-10-update-menu/`.
No new screenshots enter the repository.

## Current interface and business questions

The dashboard has three main pages.
Each combined page displays both analyses.
There is no second analysis selector.
Each analysis retains its own metric definitions and visible filters.

| Page | Analysis and business question |
|---|---|
| Market overview | Q2: Songs with the most streams in a selected complete week |
| Discovery & reach | Q4: Breakout songs and Q1: Artist's strongest country |
| Labels & lifespan | Q3: Labels with consistent new hits and Q5: Chart duration after release |

The shared **🇪🇪 Only Estonian artists** control retains its value across pages.
The flag and text share one label.
Page titles and analysis headings identify the selected scope.
Songs qualify when at least one credited artist appears in the [verified list](data/README.md).
Collaborations remain eligible.
The source dataset does not establish nationality, and the list can omit eligible artists.

The market view places trend controls beside the trend chart.
It offers **Focused linear** and **From zero**.
The separate top-song card groups artwork, title, artist, and stream figures.
Each song has adjacent current-week and previous-week bars.
Bold titles and smaller artist credits appear directly after the bars.
The **Metric guide** remains below the market charts.

Artist reach uses country bars, flags, direct values, and a local country map.
The Estonian artist scope starts with an overview of credited-song streams inside and outside Estonia.
Artist totals overlap when artists share a song credit.
Summary metrics and map totals count each song observation once.
Foreign observations do not establish an artist's full international audience.

The label heatmap shows first-hit counts by label and observed month.
Its default selection contains 12 months and 15 displayed labels.
Each row starts with the consistency percentage.
Tooltips retain full label names and artist examples.
Lifespan results distinguish completed and active observed histories.
The [dashboard guide](README.md#metric-limits) defines the metrics and their limits.

## Tests and analytical comparisons

The [final test output](evidence/three-page-unit-tests.txt) records **102 successful tests** in 97.116 seconds.
The fixtures check query filters, complete weeks, growth baselines, first-hit dates, release cohorts, scope, and empty states.
They also check publication, refresh authorization, concurrent requests, persistent cooldown, artwork fallback, and interface rules.
Synthetic fixtures do not serve as analytical evidence.

The [warehouse comparison](evidence/three-page-warehouse-parity.json) confirms:

- All five original SQL outputs match the snapshot.
- All five parameterized dashboard comparisons match the original shared columns.
- All five analyses complete without exceptions under both artist scopes.

For Estonia's complete week that starts on November 30, 2026, the scope comparison returns:

| Artist scope | Chart streams | Charted songs | Weekly change |
|---|---:|---:|---:|
| All artists | 2,283,109 | 278 | +6.6% |
| Only Estonian artists | 707,492 | 75 | −10.2% |

The Estonian artist overview returns 46 artists, five foreign chart markets, and 322,497 foreign chart streams.
Foreign streams represent 0.61% of its observed streams.
The Estonian lifespan cohort contains 108 histories, including 80 completed histories and 28 active histories.
The scoped label results contain 15 labels and retain the full selected period's 12-month denominator.
The [actual SQL results](evidence/source-refresh-queries/README.md) remain separate from interface test fixtures.

## Desktop and mobile layout

The [browser record](evidence/three-page-layout-validation.json) records **37 successful browser checks**, including the mobile smoke check.
The checks cover all three pages, artist scope, stream scales, filter retention, and displayed controls.
All main charts fit within 1280 × 720 and 1440 × 800 viewports with the default selections.
The final browser checks report no page errors, console errors, or horizontal page overflow.

| Chart | Bottom edge at 1280 × 720 |
|---|---:|
| Market trend | 697 px |
| Market songs | 717 px |
| Breakouts | 657 px |
| Artist country bars | 716 px |
| Artist country map | 706 px |
| Monthly label heatmap | 679 px |
| Chart lifespan distribution | 705 px |

The Metric guide starts below the market charts at 723 pixels.
It contains three lists with nine items.
The Data updates menu separates snapshot details from source update controls.
The United States selection and its metrics persist after a page change.
The restored Estonia selection retains its original metrics.
Expanded details, larger selections, and metric definitions can require page scroll.

| Retained screenshot | Purpose |
|---|---|
| [Market overview](evidence/three-page-market-overview-1280x720-popover-final.png) | Two charts, top-song card, and scope control |
| [Discovery & reach](evidence/three-page-discovery-and-reach-1280x720-popover-final.png) | Both analyses, country bars, and map |
| [Labels & lifespan](evidence/three-page-labels-and-lifespan-1280x720-popover-final.png) | Monthly heatmap and chart duration |
| [Data updates](evidence/three-page-data-updates-final.png) | Snapshot details and source controls |
| [Metric guide](evidence/three-page-metric-guide-final.png) | Definitions below the charts |
| [Mobile heatmap](evidence/three-page-mobile-heatmap.png) | Known limit at a 390-pixel width |

At 390 pixels, all three pages remain accessible without horizontal page overflow or browser errors.
The heatmap cells become too narrow for reliable comparison.
Use a wider screen or the detail table and CSV.
The mobile checks establish access and error-free page display, not full chart readability.

## Code audit and recorded failures

The final audit corrected filter retention across inactive pages and the **All countries** selection.
The publisher now reads chart freshness from the full daily chart relation.
It attaches PostgreSQL read-only through existing Airflow settings when the daily relation requires the raw catalog.
The dashboard receives no raw database credentials.
The audit also removed an unused query, navigation constant, refresh field, and eight obsolete tests.

The [freshness record](evidence/publication-freshness-validation.json) confirms that the full daily source and snapshot both report `2026-12-06`.
It also confirms the read-only attachment and unchanged snapshot pointer.
The [Compose record](evidence/three-page-compose.json) confirms healthy dashboard, refresh, and database services.
Airflow and CloudBeaver remain active.
The initialization service retains exit code zero.

| Recorded failure | Cause and resolution |
|---|---|
| [Filter regression](evidence/filter-persistence-attempt-1.txt) | Streamlit discarded inactive-page widget values. Analysis-specific state now retains the filters. |
| [Daily-source query](evidence/publication-freshness-initial-failure.log) | The separate DuckDB connection lacked the raw catalog. The publisher now attaches the source read-only. |
| [Restricted Docker CLI](evidence/docker-cli-sandbox.txt) | The Docker CLI failed during plugin cleanup. The same configuration passed with host Docker privileges. |

An initial map used a stream color for absent observations.
The corrected map uses a separate gray layer for those countries.
Earlier heatmap labels and helper assertions also failed during interface development.
The final browser checks passed after those corrections.
One deployment attempt reported `net::ERR_NETWORK_CHANGED` for static assets.
Those assets later returned HTTP 200, and a fresh browser completed the final checks.

The [evidence guide](evidence/README.md) lists the current records.
Intermediate records remain in a local ignored archive.
The [condensed AI account](../CHAT_HISTORY.md) groups the work into three stages without presenting a verbatim transcript.

## Operating limits

- The refresh interval defaults to six hours for all users.
- Active pipeline runs block another dashboard refresh request.
- The broker lock serializes dashboard requests.
- Manual Airflow triggers do not use the broker lock.
- Avoid manual pipeline triggers during a dashboard refresh.
- Artwork requires external Spotify endpoints and image hosts.
- Missing artwork does not stop chart queries or source refresh.
- The dashboard retains the previous validated snapshot until publication succeeds.
