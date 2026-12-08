# Dashboard interface and source refresh validation: December 8, 2026

The dashboard update downloaded and ingested Kaggle version **183**.
The associated dbt run passed all **42 tests** and published a new snapshot.
Chart observations now extend through **December 6, 2026**.
The dashboard tests also passed after the later interface changes.

This record supplements the [initial dashboard validation](validation.md).
It uses the actual pipeline run and the saved evidence files.
Saved notebook output does not serve as evidence.

## Complete source update

The browser submitted one update request at **09:30:51.800 UTC**.
The request selected `dataset_version=latest` and `start_date=2026-01-01`.
The ingestion task resolved the source version to `183`.

| Check | Actual result |
|---|---|
| Ingestion run | `dashboard_refresh__20261208T093051818189Z_41f0acd1` |
| Ingestion start | 2026-12-08 09:30:58.761831 UTC |
| Ingestion end | 2026-12-08 09:41:48.942929 UTC |
| Ingestion tasks | All seven succeeded |
| Associated transformation run | `manual__2026-12-08T09:41:48.368371+00:00` |
| Transformation start | 2026-12-08 09:41:48.929403 UTC |
| Transformation end | 2026-12-08 09:45:04.559153 UTC |
| Transformation tasks | `dbt_build` and `publish_dashboard` succeeded |
| dbt results | 18 models, one seed, and 42 tests succeeded |
| dbt execution time | 186.93 seconds |
| DAG import errors | Zero |
| Dashboard, Airflow, and CloudBeaver HTTP checks | HTTP 200 |
| Airflow scheduler and metadata database | Healthy |

The [source refresh record](evidence/source-refresh-run.json) contains the run states, task states, and service checks.
Its collection time is **09:45:10.466659 UTC**.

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

The published snapshot is `4a9842368c874fd09ab4cafa142db75a`.
Its publication time is **09:45:04.344494 UTC**.
The snapshot and dbt artifacts share invocation `8b1cafcc-001b-46f6-a153-792838637266`.
The snapshot records source version `183` and all 42 successful dbt tests.

## Availability during transformation and publication

The [availability monitor](evidence/source-refresh-availability.json) passed **76 HTTP and snapshot-query checks**.
Its interval runs from **09:42:35.613566 UTC** to **09:45:06.017104 UTC**.
The monitor read all 847,554 weekly song rows from the previous snapshot during that interval.
It detected the new snapshot after publication.

The monitor started after the interface deployment at 09:42 UTC.
It does not cover the whole source download or the whole transformation.
Its result establishes availability during the recorded interval only.
Later interface deployments restarted the web process outside that interval.

## Dashboard tests

The [test output](evidence/ux-unit-tests.txt) records the dashboard test results.
The tests use synthetic fixtures.
They check query filters, metric rules, empty states, snapshot publication, refresh controls, artwork fallback, and presentation rules.
They also check native tab selection, filter placement, and the Estonian artist scope.
These fixtures do not serve as analytical results.

## Fresh analytical query comparison

All five original SQL queries returned the same results from the warehouse and the published snapshot.
The parameterized Estonia query also matched the original Q2 results.
All five Streamlit views completed without exceptions against the new snapshot.
The [comparison record](evidence/ux-warehouse-parity.json) contains these checks.

| Original query | Rows | Actual CSV output |
|---|---:|---|
| Q1: Artist's strongest country | 5 | [Q1 CSV](evidence/source-refresh-queries/q1_artist_strongest_country.csv) |
| Q2: Hottest songs in Estonia | 5 | [Q2 CSV](evidence/source-refresh-queries/q2_hottest_song_estonia.csv) |
| Q3: Labels with consistent new hits | 10 | [Q3 CSV](evidence/source-refresh-queries/q3_labels_consistent_hits.csv) |
| Q4: Breakout songs | 10 | [Q4 CSV](evidence/source-refresh-queries/q4_breakout_songs.csv) |
| Q5: Chart lifespan by country | 73 | [Q5 CSV](evidence/source-refresh-queries/q5_chart_lifespan_by_country.csv) |

The [complete query results](evidence/source-refresh-query-results.json) preserve all columns and returned rows.
Q5 returned 73 country cohorts.
Its Estonia cohort contains 534 completed histories with a median of 3.5 observed chart days.

## Browser checks and screenshots

The first stable browser pass after the source update ran from **09:45:38.749 UTC** to **09:45:53.096 UTC**.
It used the new source version `183`.
The [browser record](evidence/browser-validation.json) contains no page errors or console errors for this pass.
The source caption showed December 6, 2026 and version `183`.
The update controls showed successful publication and the refresh interval.

The market cover and image tooltip both loaded.
The tooltip identified **Last Christmas** by **Wham!**, with 34,295 current-week streams and 27,899 previous-week streams.
Repository and README links were present.
The lifespan view showed positive bar widths for one country and separate panels for multiple countries.
Its active-history control also completed without an exception.

| View | Screenshots |
|---|---|
| Market overview | [View](evidence/market-overview-browser.png), [image tooltip](evidence/market-song-hover-browser.png), [table](evidence/market-table-browser.png) |
| Breakouts | [View](evidence/breakouts-browser.png), [table](evidence/breakouts-table-browser.png) |
| Artist reach | [View](evidence/artist-reach-browser.png), [table](evidence/artist-reach-table-browser.png) |
| Label consistency | [View](evidence/label-consistency-browser.png), [table](evidence/label-consistency-table-browser.png), [artist examples](evidence/label-artists-hover-browser.png) |
| Chart lifespan | [View](evidence/chart-lifespan-browser.png), [table](evidence/chart-lifespan-table-browser.png), [countries](evidence/chart-lifespan-countries-browser.png), [active histories](evidence/chart-lifespan-active-browser.png) |

The browser record also retains earlier control checks from the active update.
Those checks used version `173` and completed at **09:41:20.158 UTC**.
They covered the stream scales, artist comparison choices, country flag, month denominator, and label artist tooltip.
The final active-history check repeated at **09:45:52.969 UTC** with version `183`.
The linked screenshots include the later navigation changes.
These screenshots do not establish continuous image-host availability.

## Navigation and Estonian artist scope

The later interface change replaces the sidebar view selector with native tabs.
Each tab places its filters below the view heading.
The separate **Data updates** section contains source refresh and result reload controls.
The reload action appears only when the successful request is newer than the displayed snapshot.

The market artist switch uses exact Spotify identifiers from a separate, referenced list.
An eligible song has at least one listed artist, including collaborators.
All market totals, trend points, top-song rows, and hero content use that scope.
The source dataset itself does not establish artist nationality.
The list can omit eligible artists.
The [reference guide](data/README.md) describes the sources for 148 profiles and the known coverage limits.

The [actual filter comparison](evidence/market-artist-scope.json) uses Estonia's complete week that starts on November 30, 2026.

| Artist scope | Chart streams | Charted songs | First song |
|---|---:|---:|---|
| All artists | 2,283,109 | 278 | Last Christmas, Wham! |
| Referenced Estonian artists | 707,492 | 75 | ütle mulle, säm |

The selected country remains Estonia when the switch changes.
The unrestricted setting restores the full market results.

The [navigation browser record](evidence/navigation-validation.json) verifies the earlier tab layout and artist switch.
Its desktop pass ran from 09:55:41 to 09:55:59 UTC.
All five tabs completed without page errors, console errors, or Streamlit exceptions.
The page contains no sidebar.
The **Data updates** section confirms that the latest results are loaded and omits the redundant reload button.
The browser did not request another source update.

The mobile check used a 390-pixel viewport at 09:57 UTC.
The page had no horizontal overflow.
The tab strip remained scrollable, and the final tab remained accessible.

- [Tab navigation and main filters](evidence/navigation-browser.png).
- [Market results with the Estonian artist scope](evidence/market-estonian-browser.png).
- [Mobile layout](evidence/navigation-mobile-browser.png).

## Compact laptop layout

This section records the first compact layout at 10:13 UTC.
The next section describes the later song labels and shared artist scope.

The later layout change reduces the header, margins, and gaps between elements.
The main market filters occupy one row.
The market metrics and top-song card share another row.
The two charts appear directly below that row.

**Data updates** appears beside the page title.
**More filters** contains artist search, trend length, stream scale, and metric definitions.
Each view keeps detailed tables and CSV downloads in closed expandable sections.
The artist comparison chart shows ten countries.
Its detail table retains every eligible country.

The [layout record](evidence/compact-layout-validation.json) compares the previous layout with the compact layout.
The browser checks use the actual published snapshot.
These checks do not request another source update.
The detailed tables require expansion and can require page scroll.

Both market charts fit within the initial viewport at 1280 × 720, 1440 × 800, and 1512 × 850.
Their top edge is 329 pixels from the viewport top.
Their bottom edge is 667 pixels from the viewport top.
All ten song labels and all nine artist legend entries remain visible.
The title and artist text do not overlap.
All 15 label names and all six lifespan bands appear.
The final browser pass completed at 10:13:37 UTC.

At 1440 × 800, every view shows its main chart without page scroll:

| View | Chart top | Chart bottom | Screenshot |
|---|---:|---:|---|
| Market overview | 329 px | 667 px | [Compact overview](evidence/compact-layout-after-1440x800.png) |
| Breakouts | 362 px | 700 px | [Compact breakouts](evidence/compact-breakouts-1440x800.png) |
| Artist reach | 390 px | 640 px | [Compact artist comparison](evidence/compact-artist-reach-1440x800.png) |
| Label consistency | 405 px | 705 px | [Compact label comparison](evidence/compact-label-consistency-1440x800.png) |
| Chart lifespan | 457 px | 717 px | [Compact distribution](evidence/compact-chart-lifespan-1440x800.png) |

The [1280 × 720 screenshot](evidence/compact-layout-after-1280x720.png) shows the market charts on the smallest tested laptop viewport.
The [390 × 844 screenshot](evidence/compact-layout-after-390x844.png) shows the mobile layout.
The mobile page has no horizontal overflow.
Its tab strip remains scrollable.
The browser checks report no page errors or console errors.
Larger result counts, open detail tables, expanded controls, and multiple lifespan countries can require page scroll.
The [service status](evidence/compact-layout-compose.json) records the healthy dashboard and the existing Compose services after deployment.

## Song comparisons and shared artist scope

The later song chart places each title directly after its bar pair.
The title uses bold text.
The artist uses smaller, lighter text below the title.
Both bars start at zero and share the same stream scale.
The darker upper bar shows this week.
The lighter lower bar shows the previous week.
A missing previous observation does not become a zero.
Long titles and complete credits remain available in the tooltip.

The shared **Only Estonian artists** switch applies to all five tabs.
The switch retains its value when the tab changes.
Song views include collaborations with at least one referenced artist.
Artist reach restricts the artist selector to referenced profiles.
Label consistency keeps its full-history first-hit dates and observed-month denominator.
Lifespan applies the artist scope before the minimum-country-size check.

Each view now answers its associated README business question:

| Question | Dashboard result |
|---|---|
| Q1: Strongest country | Artist reach identifies the country with the greatest total presence points for the selected period. |
| Q2: Hottest songs | Market overview orders songs by streams in the selected complete week. |
| Q3: Consistent labels | Label consistency charts the percentage of observed months with a new Top-10 hit. |
| Q4: Breakout songs | Breakouts offers one country or all countries in the selected eligible week. |
| Q5: Duration after release | Chart lifespan includes median chart days and median release-to-last-observation days for completed histories. |

The [actual comparison](evidence/ux-warehouse-parity.json) checks the parameterized queries against the original SQL results.
All five comparisons match the original shared columns.
The Q1 comparison excludes the worldwide chart and uses the original artist identifier.
The record also checks every view under both artist scopes.
All ten view-and-scope combinations complete without an exception.

With the Estonian artist scope, the current Estonia week contains 707,492 streams and 75 songs.
The lifespan cohort contains 108 histories, including 80 completed histories and 28 active histories.
The label view returns 15 labels and retains its 12-month denominator for the full selected period.
The verified artist list remains incomplete.

The [song layout record](evidence/song-label-layout-validation.json) records the bar and label geometry.
Each title starts eight pixels after the longer bar in its pair.
The song rows have 29.4 pixels between their centers.
The title and artist text do not overlap.
The stream axis remains visible.
At 1280 × 720 and 1440 × 800, both market charts fit within the initial viewport.
The song chart ends at approximately 715 pixels from the top.
The [final laptop screenshot](evidence/song-labels-final-1280x720.png) shows the result.
The [filtered laptop screenshot](evidence/song-labels-scope-final-1280x720.png) shows the same fit with the Estonian artist scope.
The [business-question browser record](evidence/business-question-browser-validation.json) confirms the shared switch, restricted artist selector, and cross-country breakout control.
The final browser pass reports no page errors, failed requests, or Streamlit exceptions.
The unrestricted market setting restores its original totals and first song.
The [previous-bar tooltip](evidence/paired-previous-bar-final.png) identifies 27,899 previous-week streams for Last Christmas.
The [long-title tooltip](evidence/paired-long-title-hover-final.png) retains the full song title, artist credits, and artwork.

The [test output](evidence/ux-unit-tests.txt) records **80 successful tests**.
The tests include shared scope across tabs, artist selection, first-hit dates, lifespan cohorts, and cross-country breakout candidates.
The chart tests cover missing previous observations, declines, label placement, and distinct title and artist styles.

## Country reach and visible filter rows

The later interface places market filters in two visible rows.
The country selector includes the flag and country name.
The duplicate country badge and **More filters** control are removed.
Artist reach also places its country and comparison controls in a visible second row.

The selected-artist view uses country bars, flags, direct values, and a country map.
Presence points remain the default comparison and determine the strongest country.
Average rank and observed-week coverage remain available.
If only one country contains artist observations, the view shows weekly presence instead of a one-country comparison.
The map uses the local [Natural Earth asset](assets/world_countries_SOURCE.md).
It requires no external map request or API key.

The Estonian artist scope starts with an overview of credited-song reach.
The original artist-chart comparison remains available under **Selected artist**.
The overview compares streams inside and outside Estonia.
Each credited artist receives the full streams of each song.
Artist totals overlap for shared credits.
Market totals and summary metrics count each song observation once.
The verified artist list can omit eligible artists.

The [warehouse comparison](evidence/reach-warehouse-parity.json) checks the original SQL and parameterized Q1–Q5 results.
All five comparisons match.
All ten combinations of view and artist scope complete without an exception.
The current default Estonian overview returns:

| Metric | Result |
|---|---:|
| Verified artists with charted songs | 46 |
| Foreign chart markets | 5 |
| Foreign chart streams | 322,497 |
| Foreign share of chart streams | 0.61% |

These results use the selected complete weeks from the published snapshot.
The results describe chart observations, not all Spotify streams or complete national artist coverage.
The [independent query record](evidence/reach-query-validation.json) checks all-country, Estonia-only, and Finland-only totals against direct fact-table sums.
All three comparisons match.
The map asset hash also matches its source record.
The browser inspection found that the first map version assigned pale green to missing stream values.
The [map diagnostic](evidence/reach-interface-validation.json) preserves the affected country values and exact colors.
The corrected map uses a separate gray layer for countries without selected observations.
The stream color scale receives only observed countries.
The final scoped map contains 242 country shapes.
Six observed shapes use the stream color scale.
The other 236 shapes use `#e0e7e4`.
Unobserved-country tooltips show the country name without a false stream value.

The [final browser record](evidence/reach-interface-validation.json) checks the visible rows, artist search, three country comparisons, single-country history, and shared scope.
The default market and selected-artist charts fit at both 1280 × 720 and 1440 × 800.
The final measurements use the deployed map correction:

| Chart | Top | Bottom |
|---|---:|---:|
| Market trend | 332 px | 670 px |
| Market songs | 332 px | 718 px |
| Artist country bars | 430 px | 700 px |
| Artist country map | 430 px | 690 px |

The [market screenshot](evidence/reach-interface-final-market-overview-1280x720.png) shows both filter rows and complete chart axes.
The [artist screenshot](evidence/reach-interface-final-artist-reach-1280x720.png) shows all ten country labels and direct values.
The [Estonian overview screenshot](evidence/artist-reach-estonian-map-gray-final.png) shows the corrected map colors.
Open detail tables and larger selections can require page scroll.
The offline browser check blocks every external browser request.
The map still shows 242 country shapes and 70 country markers.
Only two optional Spotify artwork requests are blocked.
No map request leaves the host.
The [offline screenshot](evidence/artist-reach-offline-map-final.png) records this result.
At 390 × 844, Market overview and Artist reach have no horizontal page overflow.
The tab strip scrolls within its own width.
The mobile map retains all 242 country shapes.
The final laptop, mobile, and offline checks report no browser exceptions.

The [final test output](evidence/reach-unit-tests.txt) records **99 successful tests**.
The tests cover credited-song reach, shared song credits, country filters, artist identity, and scope changes across tabs.
An earlier test still expected the removed header caption.
The collaboration note remains in the scope control's help text.
The corrected test checks that help text.
The [earlier failure output](evidence/reach-unit-tests-before-help-assertion.txt) preserves the exact assertion failure.

The [Compose record](evidence/reach-compose.json) confirms the healthy dashboard, refresh service, and databases after deployment.
The scheduler, web server, and CloudBeaver remain active.
The initialization service retains exit code zero.

## Combined pages and final code audit

The final interface uses three main pages and retains all five business questions.
Discovery & reach displays Breakouts and Artist reach together.
Labels & lifespan displays Label consistency and Chart lifespan together.
The combined pages have no second analysis selector.
Each analysis keeps its own filters and definitions.

The Estonian flag shares the artist scope label.
The page title and analysis headings identify the active artist scope.
Market overview groups the top song's artwork, title, artist, and stream figures in one card.
The trend offers **Focused linear** and **From zero** beside the chart.
The logarithmic trend option is removed.
The **Metric guide** appears below both market charts.
Its separate lists explain metrics, charts, and scope.
The **Data updates** menu separates displayed snapshot details from source update controls.

The label heatmap shows twelve observed months and fifteen labels in the default selection.
Month labels use an angle so adjacent labels do not overlap.
Each row starts with its consistency percentage.
Tooltips retain full label names and artist examples.
The heatmap assigns each first-hit week to the month of its Monday.

The final code audit produced these changes:

| Finding | Correction |
|---|---|
| Streamlit discarded filters on inactive pages. | Analysis-specific keys retain filter values across page changes. |
| A saved **All countries** selection returned to Estonia. | The widget uses a stable internal value and passes `None` to the query API. |
| Publication derived chart freshness from a release-filtered lifespan table. | The publisher reads the full daily chart relation. |
| The daily view requires the `raw` catalog in a separate DuckDB connection. | The publisher attaches PostgreSQL read-only through the existing Airflow settings when necessary. |
| A retired artist overview query and navigation constant had no production callers. | The unused code and eight obsolete tests are removed. |
| The refresh status contained an unused `enabled` field. | The unused field is removed. |

The dashboard does not receive raw database credentials.
The [freshness check](evidence/publication-freshness-validation.json) confirms the full daily source date and snapshot date both equal `2026-12-06`.
It also confirms the raw attachment is read-only and the snapshot pointer remains unchanged.
The audit did not start a source refresh, dbt run, or new publication.

The [final test output](evidence/three-page-unit-tests.txt) records **102 successful tests** in 97.116 seconds.
The [warehouse comparison](evidence/three-page-warehouse-parity.json) confirms all five original SQL outputs and all five parameterized comparisons match.
All five analyses complete without an exception in both artist scopes.
The [Compose record](evidence/three-page-compose.json) confirms healthy dashboard, refresh, and database services.
Airflow and CloudBeaver remain active.
The initialization service retains exit code zero.

The [final browser record](evidence/three-page-layout-validation.json) confirms 37 successful desktop checks.
All main charts fit at 1280 × 720 and 1440 × 800 with the default selections.
The 1280 × 720 chart bounds are:

| Chart | Bottom |
|---|---:|
| Market trend | 697 px |
| Market songs | 717 px |
| Breakouts | 657 px |
| Artist country bars | 716 px |
| Artist country map | 706 px |
| Monthly label heatmap | 679 px |
| Chart lifespan distribution | 705 px |

The metric guide starts below both market charts at 723 pixels.
It contains three lists with nine items.
The [Data updates screenshot](evidence/three-page-data-updates-final.png) shows snapshot details and source controls in separate sections.
The browser also confirms that United States remains selected after a page change.
The restored Estonia selection retains its original metrics.
The final browser reports no page errors, console errors, or horizontal page overflow.

At 390 pixels, the pages remain usable without horizontal page overflow.
The monthly heatmap cells become too narrow for reliable comparison at that width.
Use a wider screen or the detail table and CSV for those results.
The [mobile heatmap screenshot](evidence/three-page-mobile-heatmap.png) records this limit.
The mobile smoke check does not establish full chart readability.

Failed attempts remain available:

- The [filter regression failure](evidence/filter-persistence-attempt-1.txt) records the original state-loss case.
- The [daily-source failure](evidence/publication-freshness-initial-failure.log) records the missing raw catalog before the attachment repair.
- Earlier browser records retain the initial heatmap label defects and failed helper assertions.

One browser attempt reported `net::ERR_NETWORK_CHANGED` for static assets after deployment.
Those assets later returned HTTP 200.
A fresh browser completed the final checks without that error.

The root README retains its original content and adds the dashboard design and setup explanation.
The [condensed AI account](../CHAT_HISTORY.md) groups the dashboard work into three stages.
It does not present those stages as a verbatim transcript.

## Operating limits

- The refresh interval defaults to six hours for all dashboard users.
- Active pipeline runs block another dashboard refresh request.
- The broker lock serializes dashboard requests.
- Manual Airflow triggers do not use this lock.
- Avoid manual pipeline triggers during a dashboard refresh.
- Artwork requires access to external Spotify endpoints and image hosts.
- Missing artwork does not stop chart queries or source refresh.
- The dashboard continues to use the previous validated snapshot until publication succeeds.
