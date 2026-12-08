# Dashboard evidence

These files record pipeline and interface checks from December 8, 2026.
The [pipeline validation](../validation.md) and [interface validation](../validation-ux.md) explain the results and limits.
The [SQL results](source-refresh-queries/README.md) contain compact tables and five complete CSV files.

## Current records

| Record | Purpose |
|---|---|
| [Source run](source-refresh-run.json) and [progress log](source-refresh-progress.log) | Actual ingestion, dbt, source version, and table counts |
| [Availability checks](source-refresh-availability.json) | Dashboard availability during the source update |
| [Unit test output](three-page-unit-tests.txt) | The final run of 102 tests |
| [Warehouse comparisons](three-page-warehouse-parity.json) | Original SQL, parameterized queries, and both artist scopes |
| [Browser checks](three-page-layout-validation.json) | The 37 recorded checks, desktop measurements, controls, and mobile limit |
| [Compose status](three-page-compose.json) | Service state after deployment |
| [Freshness check](publication-freshness-validation.json) | Snapshot date compared with the full daily source |

The browser JSON is a condensed extract of the original record at commit `17ed8d0`.
It retains the original timestamps, checks, measurements, error arrays, and mobile limit.
Its provenance includes the SHA256 checksum of the original record.
The extract uses existing test results.

## Six screenshots

| Screenshot | Purpose |
|---|---|
| [Market overview](three-page-market-overview-1280x720-popover-final.png) | Laptop layout, top song, and artist scope |
| [Discovery and reach](three-page-discovery-and-reach-1280x720-popover-final.png) | Breakouts and artist reach on one page |
| [Labels and lifespan](three-page-labels-and-lifespan-1280x720-popover-final.png) | Label heatmap and chart duration on one page |
| [Data updates](three-page-data-updates-final.png) | Snapshot details and source update controls |
| [Metric guide](three-page-metric-guide-final.png) | Metric definitions below the charts |
| [Mobile heatmap](three-page-mobile-heatmap.png) | The documented limit at a width of 390 pixels |

## Error records

| Record | Purpose |
|---|---|
| [Country filter failure](filter-persistence-attempt-1.txt) | The initial failure before the filter repair |
| [Freshness failure](publication-freshness-initial-failure.log) | The initial failure before the source date repair |
| [Docker access failure](docker-cli-sandbox.txt) | The environment restriction before checks used authorized Docker access |

The validation documents explain each cause and repair.

## Local archive

The original records and intermediate captures remain in `archive/2026-12-08-cleanup/` on the original host.
A SHA256 manifest records the original file contents.
The archive also contains the previous dashboard documentation.
Git ignores this archive.

The allowlist in [.gitignore](.gitignore) limits this directory to the current review evidence.
If a later change needs new evidence, add its filename to the allowlist.
The Docker build excludes the complete evidence directory.
