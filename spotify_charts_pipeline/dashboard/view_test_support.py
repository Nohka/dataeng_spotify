"""Select dashboard pages and find each analysis for interface checks."""


def select_view(app, view):
    sections = {
        "Market overview": "Market overview",
        "Breakouts": "Discovery & reach",
        "Artist reach": "Discovery & reach",
        "Label consistency": "Labels & lifespan",
        "Chart lifespan": "Labels & lifespan",
    }
    app.session_state["section"] = sections[view]
    return app.run()


def analysis_view(app, view):
    key = "analysis-" + view.lower().replace(" ", "-")
    matches = [
        block for block in app.get("container")
        if block.proto.id.endswith("-" + key)
    ]
    if len(matches) != 1:
        raise AssertionError(f"Expected one visible container for {view}, found {len(matches)}.")
    return matches[0]
