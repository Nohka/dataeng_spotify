"""Show country reach with local map data and direct value labels."""

import json
from functools import lru_cache
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import artwork
import queries
from presentation import country_flag


@lru_cache(maxsize=1)
def map_features():
    path = Path(__file__).with_name("assets") / "world_countries.geojson"
    return json.loads(path.read_text())["features"]


def country_name(code, name):
    aliases = {
        "us": "United States", "gb": "United Kingdom",
        "kr": "South Korea", "tw": "Taiwan",
    }
    return f"{country_flag(code)} {aliases.get(code, name)}"


def country_bars(frame, measure, title, ascending=False):
    shown = frame.sort_values([measure, "country_name"], ascending=[ascending, True]).head(10).copy()
    shown["country_label"] = [
        country_name(row.country_code, row.country_name) for row in shown.itertuples()
    ]
    base = alt.Chart(shown).encode(
        y=alt.Y(
            "country_label:N", title=None, sort=shown.country_label.tolist(),
            axis=alt.Axis(labelLimit=190, labelOverlap=False),
        ),
        x=alt.X(
            measure + ":Q", title=title,
            scale=alt.Scale(domain=[0, max(float(shown[measure].max()) * 1.22, 1)]),
        ),
        tooltip=[
            alt.Tooltip("country_name:N", title="Country"),
            alt.Tooltip("presence_points:Q", title="Presence points", format=","),
            alt.Tooltip("avg_rank:Q", title="Average rank", format=".1f"),
            alt.Tooltip("charted_week_pct:Q", title="Observed-week coverage (%)", format=".1f"),
        ],
    )
    bars = base.mark_bar(color="#087F5B", cornerRadiusEnd=3, size=15)
    labels = base.mark_text(
        align="left", dx=5, fontSize=11, color="#172B3A",
    ).encode(text=alt.Text(measure + ":Q", format=",.1f" if measure != "presence_points" else ","))
    return (bars + labels).properties(height=max(110, len(shown) * 24 + 30))


def country_map(frame, measure, title):
    features = map_features()
    observed = set(frame.country_code)
    selected = [feature for feature in features if feature["properties"]["country_code"] in observed]
    available = {feature["properties"]["country_code"] for feature in selected}
    missing = sorted(observed - available)
    numeric = frame.copy()
    fields = ["country_name", measure]
    background = alt.Chart(alt.Data(values=[
        feature for feature in features
        if feature["properties"]["country_code"] not in observed
    ])).mark_geoshape(
        fill="#e0e7e4", stroke="#ffffff", strokeWidth=0.5, clip=True,
    ).encode(
        tooltip=[alt.Tooltip("properties.country_name:N", title="Country")],
    )
    filled = alt.Chart(alt.Data(values=selected)).transform_lookup(
        lookup="properties.country_code",
        from_=alt.LookupData(numeric, "country_code", fields),
    ).mark_geoshape(
        stroke="#ffffff", strokeWidth=0.5, clip=True,
    ).encode(
        color=alt.Color(
            measure + ":Q", title=title,
            scale=alt.Scale(type="log", scheme="greens"),
            legend=alt.Legend(orient="bottom", format="~s", tickCount=3),
        ),
        tooltip=[
            alt.Tooltip("properties.country_name:N", title="Country"),
            alt.Tooltip(measure + ":Q", title=title, format=","),
        ],
    )
    shapes = background + filled
    locations = pd.DataFrame([
        {
            "country_code": feature["properties"]["country_code"],
            "longitude": feature["properties"]["label_longitude"],
            "latitude": feature["properties"]["label_latitude"],
        }
        for feature in selected
    ])
    if not locations.empty:
        points = numeric.merge(locations.drop_duplicates("country_code"), on="country_code")
        markers = alt.Chart(points).mark_circle(
            color="#065f46", stroke="#ffffff", strokeWidth=0.6, size=35, clip=True,
        ).encode(
            longitude="longitude:Q", latitude="latitude:Q",
            tooltip=[
                alt.Tooltip("country_name:N", title="Country"),
                alt.Tooltip(measure + ":Q", title=title, format=","),
            ],
        )
        shapes = shapes + markers
    projection = {"type": "equalEarth"}
    if selected:
        projection["fit"] = {"type": "FeatureCollection", "features": selected}
    return shapes.project(**projection).properties(height=260), missing


def export_bars(frame):
    foreign = frame[frame.foreign_streams > 0]
    shown = (foreign if not foreign.empty else frame).sort_values(
        ["foreign_streams", "streams", "artist_name"], ascending=[False, False, True],
    ).head(10).copy()
    measure = "foreign_streams" if not foreign.empty else "estonia_streams"
    title = "Chart streams outside Estonia" if not foreign.empty else "Chart streams in Estonia"
    shown["artist_label"] = shown.artist_name
    base = alt.Chart(shown).encode(
        y=alt.Y(
            "artist_label:N", sort=shown.artist_label.tolist(), title=None,
            axis=alt.Axis(labelLimit=150, labelOverlap=False),
        ),
        x=alt.X(
            measure + ":Q", title=title,
            scale=alt.Scale(domain=[0, max(float(shown[measure].max()) * 1.25, 1)]),
        ),
        tooltip=[
            alt.Tooltip("artist_name:N", title="Artist"),
            alt.Tooltip("foreign_streams:Q", title="Foreign chart streams", format=","),
            alt.Tooltip("estonia_streams:Q", title="Estonia chart streams", format=","),
            alt.Tooltip("foreign_share_pct:Q", title="Foreign share (%)", format=".2f"),
            alt.Tooltip("foreign_country_count:Q", title="Foreign markets"),
            alt.Tooltip("strongest_foreign_country:N", title="Strongest foreign market"),
        ],
    )
    return (
        base.mark_bar(color="#087F5B", size=18, cornerRadiusEnd=3)
        + base.mark_text(align="left", dx=5, fontSize=11).encode(text=alt.Text(measure + ":Q", format=","))
    ).properties(height=max(150, len(shown) * 32 + 45))


def render_artist_reach(
    fetch, countries, artist_origin, artist_picker, detail_table, spotify_credit, filter_key, compact=False,
):
    suffix = " · Estonian artists" if artist_origin is not None and not compact else ""
    names = dict(zip(countries.country_code, countries.country_name))
    mode = "Selected artist"
    if artist_origin is not None:
        mode = st.segmented_control(
            "Reach view", ["Estonian overview", "Selected artist"],
            default="Estonian overview", key=filter_key("mode"), label_visibility="collapsed",
        ) or "Estonian overview"
    filters = st.container(border=True, key="reach-filters")
    row = filters.columns([1, 1.2, 2])
    if mode == "Selected artist":
        artist = artist_picker(target=row[0], choice_target=row[1])
    else:
        row[0].markdown("**Estonian artist overview**")
        row[1].caption("Credited-song charts · collaborations included")
    options = [
        pd.Timestamp(value).date() for value in fetch(
            "SELECT DISTINCT week_start FROM mart_artist_country_weekly_presence ORDER BY week_start"
        ).week_start
    ]
    start, end = row[2].select_slider(
        "Week range", options=options, value=(options[0], options[-1]),
        format_func=lambda value: value.strftime("%d %b %Y"),
        key=filter_key("weeks"),
    )
    second = filters.columns([1.7, 1.6, 1.3])
    selected = second[0].multiselect(
        "Countries", [code for code in names if code != "global"],
        format_func=lambda value: country_name(value, names[value]),
        placeholder="All countries",
        key=filter_key("countries"),
    )
    complete = second[1].checkbox(
        "Complete weeks", value=True,
        help="Use only country weeks with seven chart observation days.",
        key=filter_key("complete"),
    )
    if mode == "Selected artist":
        comparison = second[2].selectbox(
            "Compare countries by", ["Presence points", "Average rank", "Week coverage"],
            key=filter_key("comparison"),
        )
    else:
        second[2].caption("Foreign means outside Estonia. Country filters apply to every metric.")
    if mode == "Estonian overview":
        overview = fetch(queries.estonian_song_reach(
            start, end, artist_origin, tuple(selected), complete,
        ))
        markets = fetch(queries.song_reach_countries(
            start, end, artist_origin, tuple(selected), complete,
        ))
        if overview.empty or markets.empty:
            st.info("No credited-song observations match these filters.")
            return
        foreign = markets[markets.country_code != "ee"]
        total = int(markets.streams.sum())
        foreign_total = int(foreign.streams.sum())
        stats = st.columns(4)
        stats[0].metric("Artists with charted songs", len(overview))
        stats[1].metric("Foreign chart markets", len(foreign))
        stats[2].metric("Foreign chart streams", f"{foreign_total:,}")
        stats[3].metric("Foreign share of chart streams", f"{100 * foreign_total / total:.2f}%")
        left, right = st.columns([1, 1.1])
        with left:
            st.write(
                "**Estonian artists outside Estonia**"
                if not foreign.empty else "**Estonian artists in Estonia**"
            )
            st.altair_chart(export_bars(overview), width="stretch")
            domestic_only = int((overview.foreign_streams == 0).sum())
            st.caption(f"{domestic_only} of {len(overview)} artists have no observed foreign song-chart streams in this selection.")
        with right:
            st.write("**Where their songs chart**")
            chart, missing = country_map(markets, "streams", "Chart streams")
            st.altair_chart(chart, width="stretch")
            if missing:
                st.caption("Map shapes unavailable for: " + ", ".join(missing))
        st.caption(
            "This overview uses song charts. Each credited artist receives the full song streams. "
            "Artist totals overlap for collaborations. The market totals count each song observation once."
        )
        detail_table(overview, [
            "artist_name", "foreign_streams", "estonia_streams", "foreign_share_pct",
            "country_count", "foreign_country_count", "song_count", "strongest_foreign_country",
        ], "estonian_artist_reach.csv", progress=["foreign_share_pct"])
    else:
        frame = fetch(queries.artist_reach(
            artist, start, end, tuple(selected), complete, estonian_artist_uris=artist_origin,
        ))
        if frame.empty:
            st.info("No artist observations match these filters.")
            return
        portrait = artwork.lookup(artist)
        picture, identity, strongest_metric, markets_metric = st.columns(
            [0.45, 1.5, 1.4, 1], vertical_alignment="center",
        )
        if portrait["image"]:
            picture.image(portrait["image"], width=56)
        identity.markdown(f"**{portrait['title'] or 'Selected artist'}**")
        if portrait["spotify_url"]:
            identity.caption(f"[Artist on Spotify ↗]({portrait['spotify_url']})")
        strongest = frame.sort_values(["presence_points", "country_name"], ascending=[False, True]).iloc[0]
        strongest_metric.metric("Strongest country", country_name(strongest.country_code, strongest.country_name))
        strongest_metric.caption(f"{int(strongest.presence_points):,} presence points")
        markets_metric.metric(
            "Chart markets", len(frame),
            help="Countries with artist-chart observations in the selected period.",
        )
        measure, title, ascending = {
            "Average rank": ("avg_rank", "Average daily rank · lower is better", True),
            "Week coverage": ("charted_week_pct", "Observed-week coverage (%)", False),
            "Presence points": ("presence_points", "Presence points", False),
        }[comparison]
        left, right = st.columns([1, 1.1])
        with left:
            if len(frame) == 1:
                st.write(f"**Weekly artist-chart presence{suffix}**")
                trend = fetch(queries.artist_reach_trend(
                    artist, start, end, tuple(selected), complete, estonian_artist_uris=artist_origin,
                ))
                history = alt.Chart(trend).mark_bar(color="#087F5B").encode(
                    x=alt.X("week_start:T", title=None),
                    y=alt.Y("presence_points:Q", title="Presence points"),
                    tooltip=[
                        alt.Tooltip("week_start:T", title="Week"),
                        alt.Tooltip("presence_points:Q", title="Presence points", format=","),
                        alt.Tooltip("avg_rank:Q", title="Average rank", format=".1f"),
                    ],
                ).properties(height=260)
                st.altair_chart(history, width="stretch")
                st.caption("Only one country has artist-chart observations in this selection. The bars show changes across weeks.")
            else:
                st.write(f"**Country comparison{suffix}**")
                st.altair_chart(country_bars(frame, measure, title, ascending), width="stretch")
                st.caption("The chart shows ten countries. Direct labels show each value. The detail table includes every selected country.")
        with right:
            st.write(f"**Artist-chart reach{suffix}**")
            chart, missing = country_map(frame, "presence_points", "Presence points")
            st.altair_chart(chart, width="stretch")
            if missing:
                st.caption("Map shapes unavailable for: " + ", ".join(missing))
        st.caption(
            "This view uses artist charts. Presence points answer the strongest-country business question. "
            "The map uses a logarithmic color scale. Gray countries have no observations in this selection."
        )
        spotify_credit()
        detail_table(frame.sort_values([measure, "country_name"], ascending=[ascending, True]), [
            "country_name", "avg_rank", "charted_week_pct", "charted_weeks", "available_weeks", "presence_points",
        ], "artist_reach.csv", progress=["charted_week_pct"])
    with st.expander("Reach definitions and data limits"):
        st.write(
            "Presence points sum 201 minus daily rank. Average rank divides the sum of daily ranks by chart days. "
            "Coverage uses all observed country weeks in the selected period."
        )
        st.write(
            "Song-chart reach and artist-chart reach use separate source charts. "
            "Neither measure establishes total Spotify listening or an artist's nationality. "
            "The verified artist list can omit eligible artists."
        )
