# Streamlit dashboard

The dashboard supports the five project questions with the validated gold tables.
It runs as the `dashboard` service in the existing Docker Compose stack.
The [Project 3 submission](../../project3/README.md) focuses on Q2, weekly leaders, and Q4, breakout candidates, for radio hosts.
The other analyses remain available for additional exploration.

| View | Metrics | Filters |
|---|---|---|
| Market overview | Chart streams, distinct songs, top songs, weekly change | Country, complete week, label, artist, trend length |
| Breakouts | Absolute stream gain, percentage growth, previous and current rank | Country or all countries, complete week, minimum streams, result count |
| Artist reach | Country presence points, average rank, week coverage, Estonian song exports | Artist, countries, week range, complete weeks, comparison metric, reach view |
| Label consistency | First observed Top-10 hits, consistency percentage, example artists | First-hit month range, label |
| Chart lifespan | Duration distribution, active share, completed histories, individual songs | Estimated release cohort, countries, minimum cohort size, active histories |

Artist names can identify multiple artists.
The artist selector includes an identifier suffix to distinguish them.
Downloads contain the visible table rows.

## Navigation and filters

Select a main tab.
Each combined page displays both analyses side by side.
Both visible analyses execute their queries.
Inactive pages do not execute their queries.
Each analysis places its main filters above its results.
The country, week, label, artist, and chart controls stay beside the results they affect.
Analysis filters retain their values after a page change.

| Main tab | Analyses | README questions |
|---|---|---|
| Market overview | Market overview | Q2 |
| Discovery & reach | Breakouts, Artist reach | Q4, Q1 |
| Labels & lifespan | Label consistency, Chart lifespan | Q3, Q5 |

These groups retain the five business questions and their separate metric definitions.
The **Reach view** control changes the artist analysis mode.
It does not select another page.

Open **Data updates** beside the page title to request a source refresh.
The first section lists the displayed snapshot's chart date, Kaggle version, dbt build, tests, and analysis start.
The second section shows source update status, the next permitted update, and the update controls.
**Load latest results** appears there when a successful update is newer than the displayed snapshot.
The control disappears after the page loads those results.
GitHub and README links appear beside the page title.

The market view uses two visible filter rows above its summary and charts.
The first row contains country, week, and label.
The second row contains artist search, artist selection, and trend length.
The **Trend scale** selector appears beside the weekly trend chart.
The **Metric guide** appears below the charts with separate metric, chart, and scope definitions.
The country selector includes its flag.
The view does not repeat the country badge beside the filters.
The three market metrics appear in their own card above the trend.
A separate **#1** card appears above the song chart.
The song card groups its cover, title, artist, streams, and Spotify link.
Open **Song details and CSV download** for the complete table.
The other views also keep detailed tables in expandable sections.
The artist comparison chart shows the first ten countries for the selected metric.
Its detail table retains all eligible countries.

The [interface validation](validation-ux.md#desktop-and-mobile-layout) records the tested viewport sizes and screenshots.

The shared header includes a green **🇪🇪 Only Estonian artists** control.
The flag and text share one label.
Its default position includes all artists.
The control retains its value across all five analyses.
When the control is on, the page title and analysis titles identify the Estonian artist scope.
Song views include songs with at least one artist in the verified Estonian artist list.
Collaborations with other artists remain eligible.
Artist reach starts with an Estonian artist overview when the switch is on.
Select **Selected artist** to compare one verified artist across countries.
The country filter still selects the chart market.
Every market total, weekly comparison, trend, top-song row, and cover uses this artist scope.
Breakout candidates, label hits, lifespan cohorts, distributions, and song details use the same song scope.
Artist reach retains all observed country weeks in its coverage denominator.
Label consistency retains all observed months in its month denominator.
The artist scope does not change a song's first-hit date.

The source dataset does not contain artist nationality.
The filter uses a separate [verified list](data/estonian_artists.csv) with source references.
The [reference guide](data/README.md) describes its inclusion rules and coverage.
The list can omit eligible artists.
An absent or invalid list stops the filtered view instead of showing all artists.

## Chart and table controls

The market country selector shows the selected country's flag and name.
The breakout header also identifies the selected country.
Song bars use a distinct color for each first credited artist in the displayed results.
The corresponding table rows use a lighter shade of that color.
The palette adjusts colors that are too similar within the displayed artist set.
The chart and table use the same palette for that set.
A filter can change an artist's color when the displayed set changes.
Full artist credits remain visible.
Positive growth appears in green and negative growth appears in red.
Tables omit the repeated week column and use readable column names.

The market header shows the top song, cover art, and previous-week streams.
Song titles and artist credits appear immediately after each bar pair.
Song titles use bold text.
Artist credits use smaller, lighter text below each title.
Each market song has two adjacent bars with a shared zero baseline.
The darker upper bar shows the selected week.
The lighter lower bar shows the previous week when available.
The comparison key identifies both periods.
The tooltip retains full titles, full credits, artwork, and both stream totals.
Very long titles can remain abbreviated in the label column.
The weekly trend offers focused linear and zero-based scales.
Focused linear is the default.
Its equal axis distances represent equal differences in streams.
The zero-based scale shows the full stream total.
The axis title identifies the selected scale.
Artist reach uses country bars with flags, direct values, and a map.
Its default metric is total presence points for the selected period.
The comparison also offers average rank and observed-week coverage.
The map always shows presence points for the selected artist.
The color scale is logarithmic.
The strongest-country result follows the original Q1 definition.
If only one country contains artist observations, a weekly history replaces the country comparison.

With the Estonian artist scope, the default overview compares credited-song streams inside and outside Estonia.
The overview shows foreign markets, foreign streams, foreign share, and artists with charted songs.
Artist bars identify the artists with foreign chart streams.
If no artist has foreign streams, the bars show Estonia streams.
The map shows streams in each observed song-chart market.
Country and week filters apply to every overview result.

Song charts and artist charts are separate source datasets.
The overview gives each verified credited artist the full streams of each song.
Artist totals therefore overlap for collaborations.
Summary metrics and map totals count each song observation once.
The verified artist list can omit eligible artists.
An absent foreign observation does not establish that an artist has no international audience.

The map uses the local [Natural Earth country asset](assets/world_countries_SOURCE.md).
It requires no external map request or API key.
The asset covers all 70 country codes in the current artist-chart snapshot.
Gray countries have no observations in the selected results.

Label tooltips include artists from actual first-hit songs in the selected period.
The shared month denominator appears once above the chart.
It changes with the selected period and is not always 12.
The consistency column contains a percentage bar.
The heatmap shows new Top-10 hit-song counts for each label and observed month.
Each row label starts with that label's consistency percentage.
The cells show their counts.
A zero means an observed month without a new hit.
Labels use the same rank order as the consistency results.
The summary identifies the most consistent label and its percentage.
Artist examples do not establish current label contracts.

The lifespan view separates completed and active histories.
Its distribution shows short stays and longer runs.
The detail table identifies the songs with the most observed chart days.
Active histories remain incomplete and do not establish final chart lifetimes.
The distribution denominator follows the active-history filter and applies separately to each country.

## Optional Spotify artwork

The source dataset contains track and artist identifiers but no image fields.
The dashboard obtains optional cover art and portraits from Spotify oEmbed.
The [Spotify oEmbed reference](https://developer.spotify.com/documentation/embeds/reference/oembed) describes the thumbnail fields.
The [Spotify design guidelines](https://developer.spotify.com/documentation/design) define artwork, attribution, and link requirements.
The top song and artist header show uncropped images with Spotify links.
Song chart tooltips show cover art when the browser permits the image request.
The app uses the unmodified [official Spotify icon](assets/README.md).

Successful metadata stays in the cache for one day.
Failed requests stay in the cache for one minute.
Requests use a three-second timeout and at most four workers.
Only the displayed tracks receive metadata requests, with a maximum of 50.
An unavailable image does not block chart metrics or downloads.
Artwork requires outbound HTTPS access to Spotify and its image hosts.
The source refresh does not depend on artwork availability.

## Start the dashboard

Execute these commands from `spotify_charts_pipeline/`:

```bash
docker compose up -d --build
docker compose ps -a
```

Open `http://localhost:8501`.
On a remote host, use the host address or forward port 8501 through SSH.
Set `DASHBOARD_PORT` in `.env` to change the host port.
The app displays an empty state until the first validated snapshot exists.

Follow the existing [pipeline instructions](../README.md) to load raw data.
The `dbt_transform` DAG now executes:

```mermaid
flowchart LR
    dbt_build["dbt_build: models, seed, tests"]
    publish_dashboard["publish_dashboard: Parquet snapshot"]
    dashboard["Streamlit: read-only snapshot"]
    dbt_build --> publish_dashboard --> dashboard
```

The publisher executes only after `dbt_build` succeeds.
It verifies the dbt invocation, all six gold models, and successful test results.
It exports one complete generation before it atomically replaces `latest.json`.
A failed build or export preserves the previous snapshot.

For an existing successful warehouse, publish the initial snapshot:

```bash
docker compose exec -T airflow-scheduler \
  python /opt/airflow/scripts/publish_dashboard.py
```

The publisher obtains its paths from the Compose environment.
It reads the existing dbt artifacts before it exports data.
It obtains the latest chart date from the full daily chart relation.
When that relation requires PostgreSQL, the publisher uses the existing Airflow `RAW_DB_*` settings for a read-only attachment.
The dashboard service does not receive those credentials.
This command does not refresh source data or execute dbt.

For a fresh transformation of the existing raw data, use:

```bash
docker compose exec -T airflow-scheduler airflow dags unpause dbt_transform
docker compose exec -T airflow-scheduler airflow dags trigger dbt_transform \
  --conf '{"start_date":"2026-01-01"}'
```

The verified host uses `DUCKDB_MEMORY_LIMIT=8GB`.
Reserve additional memory for Airflow, PostgreSQL, and the dashboard.
The dashboard container has a 1 GB limit.
Its query engine uses two threads and a 512 MB memory limit.

### Environment settings

Set user configuration in the pipeline's local `.env`.
The [example file](../.env.example) also lists database and Airflow settings.

| Variable | Default or required value | Purpose |
|---|---|---|
| `DASHBOARD_PORT` | `8501` | Dashboard port on the host |
| `DASHBOARD_REFRESH_TOKEN` | Blank disables source updates | Shared random secret with at least 32 characters |
| `DASHBOARD_REFRESH_COOLDOWN_SECONDS` | `21600`, minimum `60` | Shared interval between accepted source updates |
| `PIPELINE_START_DATE` | `2025-01-01`; frozen Project 3 results use `2026-01-01` | Earliest chart date for ingestion and dbt |
| `KAGGLE_DATASET_VERSION` | Blank selects latest | Default version for manual ingestion; the dashboard action always requests latest |
| `DUCKDB_MEMORY_LIMIT` | `4GB`; verified host uses `8GB` | Warehouse transformation memory limit |
| `KAGGLE_USERNAME`, `KAGGLE_KEY` | Optional | Credentials if the public download requires authentication |

Compose supplies `DASHBOARD_DATA_DIR=/dashboard-data` and `DASHBOARD_REFRESH_URL=http://dashboard-refresh:8090`.
The publisher receives its separate warehouse, dbt artifact, and destination paths from Compose.
These internal paths do not require local `.env` changes.

## Refresh source data

The **Update from Kaggle** action requests the latest dataset version.
It starts `kaggle_to_raw`, which downloads the source files and checks the raw tables.
The ingestion DAG then starts its associated `dbt_transform` run.
The refresh succeeds only after dbt and snapshot publication succeed.
The dashboard continues to show the previous snapshot during the refresh.

Create a shared secret for the internal refresh service:

```bash
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

Put the generated value in the local `.env` file:

```dotenv
DASHBOARD_REFRESH_TOKEN=<at least 32 random characters>
DASHBOARD_REFRESH_COOLDOWN_SECONDS=21600
```

Keep `.env` outside version control.
A blank token disables source refresh.
The broker also rejects tokens with fewer than 32 characters.
After a token change, recreate both services:

```bash
docker compose up -d --no-deps --force-recreate dashboard-refresh dashboard
```

The refresh uses `PIPELINE_START_DATE` from `.env`.
It requests the latest Kaggle version, regardless of `KAGGLE_DATASET_VERSION`.
The pipeline still requires network access and sufficient disk space for the source files.
If anonymous Kaggle access fails, configure the existing Kaggle credentials in `.env`.
The resolved dataset version appears in the refresh status after the download succeeds.

Each accepted request starts a six-hour interval for all users.
Set `DASHBOARD_REFRESH_COOLDOWN_SECONDS` to change this interval, with a minimum of 60 seconds.
An active run in either pipeline DAG blocks another request.
The broker serializes simultaneous requests with a PostgreSQL transaction lock.
Airflow metadata preserves the interval after a service restart.
Avoid manual Airflow triggers during a dashboard refresh.
Manual triggers do not use the broker lock.
The dashboard checks refresh status every 15 seconds.
A status check never starts a pipeline run.
Only the explicit update action starts a refresh.

The internal `dashboard-refresh` service exposes no host port.
It receives metadata database access and the shared secret.
It accepts only status requests and one predefined source refresh.
The dashboard receives no Docker socket, Airflow administrator credentials, or raw database credentials.
Its data mount remains read-only.
The refresh service uses the existing Airflow image and has a 512 MB memory limit.

## Data access and freshness

The dashboard mounts only `data/dashboard/`, with read-only access.
It does not open `data/warehouse/spotify.duckdb` or connect to PostgreSQL.
Each request uses its own query engine over immutable Parquet files.
This design allows dbt to write its warehouse while dashboard users read a previous snapshot.

The app reads the current snapshot pointer on every page interaction.
Result caches include the snapshot directory and all query parameters.
Cache entries expire after five minutes.
New snapshots appear on the next interaction or page reload.
Cache expiry alone does not refresh an open page.

The header shows the latest chart observation.
**Data updates** shows the successful dbt build time.
Snapshot publication time does not imply recent source data.
The app marks chart observations older than seven days.
Kaggle version appears when the ingestion DAG supplies it.

The publisher retains previous generations under `data/dashboard/versions/`.
This retention permits open sessions to finish with their original snapshot.
Review disk use after repeated publications.

## Metric limits

- Streams cover Top-200 chart observations, not all Spotify streams.
- Weekly comparisons use complete country weeks.
- Breakouts require both adjacent country weeks to be complete.
- Breakout candidates ranked below 20, or did not appear, in the previous week.
- A candidate does not need to enter the Top 20 in the selected week.
- The breakout order uses absolute stream gain and can include negative gains.
- A missing previous observation gives zero baseline streams for absolute gain.
- Percentage growth remains unavailable when its previous baseline is absent.
- Presence points sum `201 - daily rank`.
- Artist average rank uses chart days as weights.
- Artist average rank describes days with chart presence, not days without an observation.
- Artist week coverage includes observed country weeks when the selected artist did not appear.
- The Estonian reach overview uses credited-song charts instead of artist charts.
- Artist stream totals overlap when verified artists share a song credit.
- Overview summary metrics and map totals count each song observation once.
- Foreign reach means chart observations outside Estonia.
- A Top-10 week contains at least one daily rank of 10 or better.
- Label hits use the first observed Top-10 week across the full loaded history.
- The label month filter selects those first-hit cohorts.
- Each week belongs to the month of its Monday, including partial boundary weeks.
- Label consistency divides hit months by all observed months in the selected range.
- Lifespan dates select estimated release cohorts, not chart-activity periods.
- The release estimate uses the earlier source release date or first chart entry.
- Completed histories exclude songs on the country's last observed chart date.
- Chart histories can contain gaps and later returns.
- Completed-history summaries exclude active histories and do not estimate the full cohort's final lifetime.
- The duration distribution does not estimate survival probability.
- The worldwide `global` chart overlaps country charts.

The dashboard extends the example SQL metrics with filters and additional comparisons.
The dbt models and five example SQL files remain unchanged.
The [dashboard queries](queries.py) define the displayed metrics.
The [artist presence model](../dbt_project/models/intermediate/int_artist_country_weekly_presence.sql) defines daily rank totals.
The [chart lifespan model](../dbt_project/models/intermediate/int_song_chart_lifespan.sql) defines release estimates and observed histories.

| Example SQL | Dashboard differences |
|---|---|
| [Q1: Artist presence](../sql/queries/q1_artist_strongest_country.sql) | Q1 orders countries by total presence points over all loaded weeks. The dashboard identifies that strongest country for the selected period. It excludes the worldwide chart and offers a complete-week filter. Its chart also offers weighted average rank and observed-week coverage. |
| [Q2: Estonia songs](../sql/queries/q2_hottest_song_estonia.sql) | Q2 selects five songs from Estonia's latest complete week. The dashboard supports other countries, selected weeks, artist and label filters, and ten songs. |
| [Q3: Label consistency](../sql/queries/q3_labels_consistent_hits.sql) | The dashboard shows monthly first-hit counts and consistency percentages. It selects first-hit month cohorts, adjusts the observed-month denominator, and adds artist examples. The table displays up to 20 labels. |
| [Q4: Breakouts](../sql/queries/q4_breakout_songs.sql) | Q4 compares all countries in the latest eligible week. Select **All countries** and that week for the same comparison. The dashboard also supports one country, artist scope, and percentage growth. |
| [Q5: Chart lifespan](../sql/queries/q5_chart_lifespan_by_country.sql) | The dashboard selects release cohorts and countries. It adds duration bands, active-history counts, and individual song details. The completed summary includes release-to-last-observation duration and retains the Q5 rule. |

The market's **Top** column retains each song's full-market stream rank after artist or label filters.
Those filters select rows and do not recalculate the market rank.
The lifespan minimum count uses all histories in the selected release cohort, including active histories.
The active-history control changes the duration distribution and song details.
The completed-history summary always excludes active histories.

## Checks

Run the filter, publication, and Streamlit view tests:

```bash
docker compose run --rm --no-deps \
  -v "$PWD/scripts:/publisher:ro" \
  dashboard python -m unittest discover -s tests -v
```

The tests cover bound filters, complete weeks, absent growth baselines, cohort dates, first-hit dates, and weighted ranks.
They also check failed publications, immutable snapshots, warehouse write access, all five views, and empty states.
Refresh tests cover authorization, explicit confirmation, concurrent requests, active runs, and the persistent refresh interval.
Test fixtures are synthetic and do not serve as analytical evidence.

After a successful publication, compare the snapshot with the warehouse:

```bash
docker compose run --rm --no-deps \
  -v "$PWD/data/warehouse:/warehouse:ro" \
  -v "$PWD/sql/queries:/queries:ro" \
  dashboard python validate_snapshot.py \
    --warehouse /warehouse/spotify.duckdb \
    --sql-directory /queries --views
```

Run this comparison when no dbt build uses the warehouse.
It executes all five original SQL files and tests all five views with actual data.
It also compares the parameterized queries with the shared columns of Q1–Q5.
The [Project 3 validator](validate_project3.py) additionally checks displayed results and actual filter changes against direct gold SQL.
The [submission guide](../../project3/README.md#reproduce-the-results) provides its command and frozen result version.

To check availability during a transformation, start this monitor in another terminal:

```bash
docker compose exec -T dashboard python - < dashboard/validate_refresh.py
```

Then trigger `dbt_transform` with the earlier command.
The monitor checks HTTP health and reads the previous snapshot until a new snapshot appears.
Its timeout is five minutes.
For a complete source download, set `DASHBOARD_VALIDATION_TIMEOUT_SECONDS` in the monitor process to a larger value.

The Docker health check uses `/_stcore/health`.
It confirms that the web process responds.
The initial empty state can therefore coexist with a healthy web process.

See the [pipeline validation record](validation.md) for the source run, warehouse comparison, and service checks.
The [interface validation record](validation-ux.md) contains the final tests, browser checks, and code audit.
The [analytical result tables](evidence/source-refresh-queries/README.md) show the five original SQL outputs.

## Interface screenshots

The [interface validation record](validation-ux.md) covers the three-page interface and final code audit.
The [browser evidence](evidence/three-page-layout-validation.json) records layout, artist scope, scales, and filter retention.

| Current interface | Screenshot |
|---|---|
| Market overview | [Laptop charts, top song card, and scope control](evidence/three-page-market-overview-1280x720-popover-final.png) |
| Discovery & reach | [Both analyses on one page](evidence/three-page-discovery-and-reach-1280x720-popover-final.png) |
| Labels & lifespan | [Monthly label heatmap and chart duration](evidence/three-page-labels-and-lifespan-1280x720-popover-final.png) |
| Data updates | [Snapshot details and source update controls](evidence/three-page-data-updates-final.png) |
| Metric guide | [Definitions below the market charts](evidence/three-page-metric-guide-final.png) |
| Mobile limit | [Heatmap at a 390-pixel width](evidence/three-page-mobile-heatmap.png) |

At 390 pixels, the heatmap cells become too narrow for reliable comparison.
Use a wider screen or the detail table and CSV.
The [evidence guide](evidence/README.md) lists the retained records.

## Deployment and repository access

The dashboard remains in the existing Compose stack on this host.
Its interface links to the GitHub repository and README.
Public deployment remains a separate decision.

[GitHub Pages does not support server-side Python](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site).
The current Streamlit app therefore requires a Python host.
