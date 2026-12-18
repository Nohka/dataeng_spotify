# AI disclosure

## Project 1 · Dimensional design

Laura Jõgi used Claude in Cowork on October 7, 2026 to draft the data dictionary and schema diagram.
Inputs included the source table list, column definitions, and planned architecture.
The draft described PostgreSQL model types and grains. It reflected the design at that stage.
The team retained the [original design](archive/project1/README.md) and [data dictionary](archive/project1/DATA_DICTIONARY.md) for comparison with the implementation.
The team has no share link for this Cowork session.
The [recorded exchange in Git history](https://github.com/Nohka/dataeng_spotify/blob/93fef036df30e171c1e75e1b5b5c9972f0822ffe/spotify_charts_outline/CHAT_HISTORY.md) is available for reference.

## Project 2 · Implemented pipeline

On November 29, 2026, Claude compared the Airflow DAGs, dbt models and tests, seeds, and raw SQL with the earlier dictionary.
It updated the [pipeline data dictionary](spotify_charts_pipeline/DATA_DICTIONARY.md) to describe the implemented country dimension and model grains.
The session inspected files. It did not run Airflow, dbt, or warehouse SQL.
It inferred SQL types from the source and reused discovery counts from the project notebook.
[Claude session](https://claude.ai/chat/7b9b0f7c-f9a3-4278-90af-daf5e3ace175)

## Project 3 · Dashboard and submission

Tarvo Metspalu supplied the business requirements, chose the existing Docker Compose deployment, and reviewed the interface.
OpenAI Codex assisted with implementation, gold extracts, filters, SQL validation, documentation, and the poster and retrospective.
The team reviewed song labels, scale choices, artist scope, and the data update menu.
Codex helped remove the logarithmic option and correct lost filter state, freshness metadata, and menu overlap.

Direct gold SQL and warehouse comparisons checked the selected results and filter effects.
Synthetic tests covered edge cases. Browser checks assessed the layout. [Validation evidence](project3/README.md#validation)
The verified artist list has limited coverage. The project draws conclusions about observed chart activity.

The team used Claude and Codex to review the PR, consolidate the documentation, and clarify the version of the reported data.
The Codex work and this review took place in the project's private workspace conversation.
The team did not publish a share link for that conversation. This section records the scope and checks.
