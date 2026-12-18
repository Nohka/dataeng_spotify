"""Present chart metrics with consistent colors, labels, and units."""

import colorsys
import hashlib

import altair as alt
import pandas as pd
import streamlit as st


LABELS = {
    "market_stream_rank": "Top",
    "track_name": "Track",
    "artist_names": "Artist(s)",
    "artist_name": "Artist",
    "label": "Label",
    "weekly_streams": "Streams",
    "prev_week_streams": "Previous streams",
    "best_rank": "Best daily rank",
    "prev_week_best_rank": "Previous best rank",
    "stream_growth_pct_wow": "Change (%)",
    "stream_gain_wow": "Stream gain",
    "country_name": "Country",
    "avg_rank": "Average rank",
    "charted_weeks": "Charted weeks",
    "available_weeks": "Observed weeks",
    "charted_week_pct": "Week coverage (%)",
    "presence_points": "Presence points",
    "foreign_streams": "Foreign chart streams",
    "estonia_streams": "Estonia chart streams",
    "foreign_share_pct": "Foreign share (%)",
    "country_count": "Chart markets",
    "foreign_country_count": "Foreign markets",
    "song_count": "Charted songs",
    "strongest_foreign_country": "Strongest foreign market",
    "avg_presence_points_per_chart_day": "Points per chart day",
    "label_name": "Label",
    "hit_songs": "New Top-10 hits",
    "months_with_new_hit": "Months with a new hit",
    "pct_months_with_new_hit": "Consistency (%)",
    "artist_examples": "Example artists",
    "songs": "Songs",
    "median_chart_days": "Median chart days",
    "median_days_release_to_exit": "Median release-to-last-observation days",
    "median_days_release_to_entry": "Median release-to-entry days",
    "avg_chart_days": "Average chart days",
    "release_date": "Estimated release",
    "first_chart_date": "First observation",
    "last_chart_date": "Last observation",
    "chart_days": "Chart days",
    "is_still_charting": "Active at last observation",
}


def artist_key(row):
    value = row.get("primary_artist_uri")
    return str(value) if pd.notna(value) and value else str(row.get("primary_artist_name", "Unknown artist"))


def artist_color(key):
    """Return the same color for an artist across views and filters."""
    digest = hashlib.sha256(str(key).encode()).digest()
    hue = int.from_bytes(digest[:4], "big") / (2 ** 32)
    rgb = colorsys.hls_to_rgb(hue, 0.37, 0.57)
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)


def artist_palette(frame):
    """Separate close artist colors within the displayed artist set."""
    keys = sorted({artist_key(row) for _, row in frame.iterrows()})
    minimum_distance = min(1 / 12, 0.7 / max(len(keys), 1))
    palette, assigned = {}, []
    for key in keys:
        color = artist_color(key)
        rgb = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        hue = colorsys.rgb_to_hls(*rgb)[0]

        def distance(candidate):
            return min(
                (min(abs(candidate - prior), 1 - abs(candidate - prior)) for prior in assigned),
                default=1,
            )

        if distance(hue) < minimum_distance:
            candidates = [(hue + step * 0.618033988749895) % 1 for step in range(1, 361)]
            hue = max(candidates, key=distance)
            rgb = colorsys.hls_to_rgb(hue, 0.37, 0.57)
            color = "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)
        palette[key] = color
        assigned.append(hue)
    return palette


def tint(color):
    rgb = [int(color[index:index + 2], 16) for index in (1, 3, 5)]
    return "#" + "".join(f"{round(channel * 0.12 + 255 * 0.88):02x}" for channel in rgb)


def colored_tracks(frame):
    result = frame.copy().reset_index(drop=True)
    result["artist_key"] = result.apply(artist_key, axis=1)
    result["artist_color"] = result.artist_key.map(artist_palette(result))
    result["artist_names"] = result.artist_names.str.replace("|", " · ", regex=False)
    result["display_order"] = range(len(result))
    result["song"] = [
        f"{index + 1}. {row.track_name} · {row.primary_artist_name}"
        for index, row in enumerate(result.itertuples())
    ]
    return result


def change_style(value):
    if pd.isna(value) or value == 0:
        return "color: #52616B"
    color = "#087F5B" if value > 0 else "#B42318"
    return f"color: {color}; font-weight: 700"


def metric_table(frame, columns, filename, artist_rows=False, progress=()):
    """Show readable columns and export the same visible values."""
    raw = frame.reset_index(drop=True)
    visible = raw[[column for column in columns if column in raw]].rename(columns=LABELS)
    if "Artist(s)" in visible:
        visible["Artist(s)"] = visible["Artist(s)"].map(
            lambda value: str(value).replace("|", " · ") if pd.notna(value) else "Unknown artist"
        )
    count_fields = {
        "market_stream_rank", "weekly_streams", "prev_week_streams", "best_rank",
        "prev_week_best_rank", "stream_gain_wow", "charted_weeks", "available_weeks",
        "presence_points", "hit_songs", "months_with_new_hit", "songs", "chart_days",
        "foreign_streams", "estonia_streams", "country_count", "foreign_country_count", "song_count",
    }
    formats = {
        LABELS.get(field, field): "{:,.0f}" for field in count_fields if field in raw and LABELS.get(field, field) in visible
    }
    for field in ("avg_rank", "median_chart_days", "median_days_release_to_entry", "avg_chart_days"):
        if LABELS[field] in visible:
            formats[LABELS[field]] = "{:,.1f}"
    for field in ("release_date", "first_chart_date", "last_chart_date"):
        if LABELS[field] in visible:
            formats[LABELS[field]] = "{:%d %b %Y}"
    styled = visible.style.format(formats, na_rep="—")
    if artist_rows:
        palette = artist_palette(raw)
        shades = raw.apply(lambda row: tint(palette[artist_key(row)]), axis=1)
        styled = styled.apply(
            lambda row: [f"background-color: {shades[row.name]}"] * len(row), axis=1,
        )
        if "Artist(s)" in visible:
            foreground = raw.apply(lambda row: palette[artist_key(row)], axis=1)
            styled = styled.apply(
                lambda column: [
                    f"color: {foreground[index]}; font-weight: 600" for index in column.index
                ],
                subset=["Artist(s)"],
            )
    if "Change (%)" in visible:
        styled = styled.map(change_style, subset=["Change (%)"])
    config = {}
    for field in progress:
        name = LABELS.get(field, field)
        config[name] = st.column_config.ProgressColumn(
            name, min_value=0, max_value=100, format="%.1f%%",
        )
    if "Change (%)" in visible:
        config["Change (%)"] = st.column_config.NumberColumn("Change (%)", format="%+.1f%%")
    st.dataframe(
        styled, hide_index=True, width="stretch", column_config=config,
        height=min(620, 38 + 36 * len(visible)),
    )
    st.download_button(
        "Download visible rows", visible.to_csv(index=False).encode("utf-8"),
        filename, mime="text/csv",
    )


def song_chart(
    frame, value="weekly_streams", title="Chart streams", previous=False,
    compact=False, include_country=False,
):
    data = colored_tracks(frame)
    palette = dict(zip(data.artist_key, data.artist_color))
    data["chart_title"] = [
        f"{index + 1}. {row.track_name}"
        for index, row in enumerate(data.itertuples())
    ]
    data["chart_artist"] = data.artist_names
    if include_country:
        data["chart_artist"] = data.chart_artist + " · " + data.country_name
    data["label_streams"] = (
        data[["weekly_streams", "prev_week_streams"]].max(axis=1)
        if previous else data[value]
    ).clip(lower=0)
    label_width = "max(120, min(270, width * 0.45))"
    scale = alt.Scale(
        zero=True,
        range=[0, alt.ExprRef(expr=f"max(80, width - ({label_width}) - 12)")],
    )
    stream_axis = alt.Axis(
        title=None, domain=False, tickCount=4,
        labelFontSize=10, labelPadding=2, tickSize=2,
    )
    color = alt.Color(
        "artist_key:N",
        scale=alt.Scale(domain=list(palette), range=list(palette.values())),
        legend=None,
    )
    tooltip = [
        alt.Tooltip("track_name:N", title="Track"),
        alt.Tooltip("artist_names:N", title="Artist(s)"),
        alt.Tooltip("weekly_streams:Q", title="Streams", format=","),
        alt.Tooltip("prev_week_streams:Q", title="Previous streams", format=","),
        alt.Tooltip("stream_growth_pct_wow:Q", title="Change (%)", format="+.1f"),
    ]
    if "image" in data:
        tooltip.insert(0, alt.Tooltip("image:N", title="image"))
    if "country_name" in data:
        tooltip.append(alt.Tooltip("country_name:N", title="Country"))
    if value == "stream_gain_wow":
        tooltip.append(alt.Tooltip("stream_gain_wow:Q", title="Stream gain", format=","))
    base = alt.Chart(data).encode(
        y=alt.Y(
            "song:N", sort=data.song.tolist(), title=None,
            axis=None,
        ),
        tooltip=tooltip,
    )
    if previous:
        chart = base.transform_fold(
            ["weekly_streams", "prev_week_streams"], as_=["week_measure", "bar_streams"],
        ).transform_filter(
            "isValid(datum.bar_streams)"
        ).transform_calculate(
            period="datum.week_measure === 'weekly_streams' ? 'This week' : 'Previous week'",
        ).mark_bar(cornerRadiusEnd=2).encode(
            x=alt.X("bar_streams:Q", title=title, scale=scale, axis=stream_axis),
            yOffset=alt.YOffset("period:N", sort=["This week", "Previous week"]),
            color=color,
            opacity=alt.Opacity(
                "period:N",
                scale=alt.Scale(domain=["This week", "Previous week"], range=[1, 0.35]),
                legend=alt.Legend(title=None, orient="top", direction="horizontal", labelFontSize=11),
            ),
            tooltip=[
                alt.Tooltip("period:N", title="Bar"),
                alt.Tooltip("bar_streams:Q", title="Bar streams", format=","),
                *tooltip,
            ],
        )
    else:
        chart = base.mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X(value + ":Q", title=title, scale=scale, axis=stream_axis),
            color=color,
        )
    if "spotify_url" in data:
        chart = chart.encode(href=alt.Href("spotify_url:N"))
        base = base.encode(href=alt.Href("spotify_url:N"))
    labels = base.encode(x=alt.X("label_streams:Q", title=title, scale=scale, axis=stream_axis))
    titles = labels.mark_text(
        align="left", baseline="middle", dx=8, dy=-7,
        fontSize=11, fontWeight=700, color="#172B3A",
        limit=alt.ExprRef(expr=label_width),
    ).encode(text="chart_title:N")
    artists = labels.mark_text(
        align="left", baseline="middle", dx=8, dy=7,
        fontSize=10, color="#52616B", limit=alt.ExprRef(expr=label_width),
    ).encode(text="chart_artist:N")
    return (chart + titles + artists).properties(
        height=max(260, len(data) * (32 if compact else 36)) + (66 if previous else 42),
    )


def country_flag(code):
    if code == "global":
        return "🌐"
    if len(code) == 2 and code.isalpha():
        return "".join(chr(127397 + ord(letter)) for letter in code.upper())
    return "🌍"
