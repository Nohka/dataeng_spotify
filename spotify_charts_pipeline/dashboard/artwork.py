"""Read optional cover art and artist portraits from Spotify oEmbed."""

from concurrent.futures import ThreadPoolExecutor
import json
import re
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import streamlit as st


URI_PATTERN = re.compile(r"spotify:(track|artist):([A-Za-z0-9]{22})\Z")
REQUEST_TIMEOUT = 3
MAX_DISPLAYED_TRACKS = 50
MAX_RESPONSE_BYTES = 262144
METADATA_COLUMNS = (
    "image", "spotify_url", "title", "kind", "image_source", "available",
)


def _empty_metadata(uri):
    match = URI_PATTERN.fullmatch(uri) if isinstance(uri, str) else None
    return {
        "image": "",
        "spotify_url": (
            f"https://open.spotify.com/{match[1]}/{match[2]}" if match else ""
        ),
        "title": "",
        "kind": match[1] if match else "",
        "image_source": "Spotify oEmbed" if match else "",
        "available": False,
    }


def _valid_thumbnail(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = urlparse(value)
        hostname = parsed.hostname or ""
        return (
            parsed.scheme == "https"
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
            and (
                hostname.endswith(".spotifycdn.com")
                or hostname.endswith(".scdn.co")
            )
        )
    except ValueError:
        return False


@st.cache_data(ttl=86400, max_entries=512, show_spinner=False)
def _fetch_metadata(uri):
    """Cache valid Spotify metadata for one day."""
    metadata = _empty_metadata(uri)
    endpoint = "https://open.spotify.com/oembed?" + urlencode(
        {"url": metadata["spotify_url"]}
    )
    request = Request(endpoint, headers={"User-Agent": "SpotifyChartsDashboard/1.0"})
    with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        content = response.read(MAX_RESPONSE_BYTES + 1)
    if len(content) > MAX_RESPONSE_BYTES:
        raise ValueError("Spotify oEmbed response exceeds the size limit.")
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Spotify oEmbed response must contain an object.")
    image = payload.get("thumbnail_url")
    if not _valid_thumbnail(image):
        raise ValueError("Spotify oEmbed response has no permitted thumbnail.")
    title = payload.get("title")
    metadata.update({
        "image": image,
        "title": title[:1000] if isinstance(title, str) else "",
        "available": True,
    })
    return metadata


@st.cache_data(ttl=60, max_entries=512, show_spinner=False)
def _cached_lookup(uri):
    """Cache an unavailable image for one minute."""
    try:
        return _fetch_metadata(uri)
    except (OSError, ValueError, TypeError):
        return _empty_metadata(uri)


def lookup(uri):
    """Return optional Spotify metadata for a validated track or artist URI."""
    if not isinstance(uri, str) or not URI_PATTERN.fullmatch(uri):
        return _empty_metadata(uri)
    return _cached_lookup(uri)


def enrich_tracks(frame):
    """Copy a song table and add optional artwork for at most 50 rows."""
    result = frame.copy()
    identifier = next(
        (column for column in ("song_id", "track_uri") if column in result.columns),
        None,
    )
    if identifier is None:
        identifiers = [None] * len(result)
    else:
        identifiers = result[identifier].tolist()
    selected = list(dict.fromkeys(
        uri for uri in identifiers[:MAX_DISPLAYED_TRACKS]
        if isinstance(uri, str) and URI_PATTERN.fullmatch(uri)
    ))
    with ThreadPoolExecutor(max_workers=4) as executor:
        metadata = dict(zip(selected, executor.map(lookup, selected)))
    records = [
        metadata.get(uri, _empty_metadata(uri))
        if position < MAX_DISPLAYED_TRACKS else _empty_metadata(uri)
        for position, uri in enumerate(identifiers)
    ]
    for column in METADATA_COLUMNS:
        result[column] = [record[column] for record in records]
    return result
