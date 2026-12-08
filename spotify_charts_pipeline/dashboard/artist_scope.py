"""Load verified artist associations for the optional Estonia filter."""

import csv
from functools import lru_cache
from pathlib import Path
import re
from urllib.parse import urlparse


ARTIST_LIST = Path(__file__).with_name("data") / "estonian_artists.csv"
ARTIST_URI = re.compile(r"spotify:artist:[A-Za-z0-9]{22}")


class ArtistScopeUnavailable(RuntimeError):
    """The verified artist list is absent or invalid."""


@lru_cache(maxsize=4)
def estonian_artist_uris(path=ARTIST_LIST):
    """Return exact Spotify identifiers from the verified artist list."""
    try:
        with Path(path).open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            required = {"artist_uri", "artist_name", "source_url"}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError("The artist list lacks required columns.")
            identifiers = set()
            for row in reader:
                identifier = (row.get("artist_uri") or "").strip()
                source = urlparse((row.get("source_url") or "").strip())
                if not ARTIST_URI.fullmatch(identifier) or not (row.get("artist_name") or "").strip():
                    raise ValueError("The artist list contains an invalid artist.")
                if source.scheme != "https" or not source.hostname:
                    raise ValueError("The artist list contains an invalid source.")
                identifiers.add(identifier)
    except (OSError, ValueError, csv.Error) as error:
        raise ArtistScopeUnavailable("The verified Estonian artist list is unavailable.") from error
    if not identifiers:
        raise ArtistScopeUnavailable("The verified Estonian artist list is empty.")
    return tuple(sorted(identifiers))
