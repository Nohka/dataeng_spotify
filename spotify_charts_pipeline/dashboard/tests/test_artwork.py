"""Check optional Spotify artwork without external network access."""

from concurrent.futures import ThreadPoolExecutor as RealExecutor
from io import BytesIO
import json
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import pandas as pd

import artwork


TRACK = "spotify:track:5egspxTv2n1RX7etEQqXul"
ARTIST = "spotify:artist:4z9NtIRj7d5cohzOjprqxW"
IMAGE = "https://image-cdn-fa.spotifycdn.com/image/verified-cover"


class ArtworkTests(unittest.TestCase):
    def setUp(self):
        artwork._fetch_metadata.clear()
        artwork._cached_lookup.clear()

    def response(self, payload):
        return BytesIO(json.dumps(payload).encode())

    def test_track_metadata_uses_a_fixed_endpoint_and_short_timeout(self):
        with patch.object(
            artwork, "urlopen",
            return_value=self.response({"thumbnail_url": IMAGE, "title": "A song"}),
        ) as request:
            result = artwork.lookup(TRACK)
        self.assertEqual(result["image"], IMAGE)
        self.assertEqual(result["spotify_url"], "https://open.spotify.com/track/5egspxTv2n1RX7etEQqXul")
        self.assertTrue(result["available"])
        self.assertEqual(result["kind"], "track")
        self.assertEqual(request.call_args.kwargs["timeout"], 3)
        self.assertTrue(request.call_args.args[0].full_url.startswith("https://open.spotify.com/oembed?"))

    def test_artist_metadata_returns_a_portrait_and_artist_link(self):
        with patch.object(
            artwork, "urlopen",
            return_value=self.response({
                "thumbnail_url": "https://i.scdn.co/image/artist-portrait",
                "title": "An artist",
            }),
        ):
            result = artwork.lookup(ARTIST)
        self.assertEqual(result["kind"], "artist")
        self.assertIn("/artist/", result["spotify_url"])
        self.assertEqual(result["title"], "An artist")

    def test_invalid_identifiers_never_open_a_network_connection(self):
        invalid = [
            None, 1, "", "https://open.spotify.com/track/5egspxTv2n1RX7etEQqXul",
            "spotify:album:5egspxTv2n1RX7etEQqXul",
            "spotify:track:5egspxTv2n1RX7etEQqXul\n",
            "spotify:track:../../private",
        ]
        with patch.object(artwork, "urlopen") as request:
            for uri in invalid:
                self.assertEqual(artwork.lookup(uri)["spotify_url"], "")
        request.assert_not_called()

    def test_errors_use_an_empty_image_and_preserve_a_safe_spotify_link(self):
        error = HTTPError("https://open.spotify.com/oembed", 404, "Not found", {}, None)
        with patch.object(artwork, "urlopen", side_effect=error) as request:
            first = artwork.lookup(TRACK)
            second = artwork.lookup(TRACK)
        self.assertEqual(first["image"], "")
        self.assertFalse(first["available"])
        self.assertEqual(first, second)
        self.assertIn("/track/", first["spotify_url"])
        self.assertEqual(request.call_count, 1)

    def test_successful_metadata_remains_cached_after_short_cache_expires(self):
        with patch.object(
            artwork, "urlopen",
            return_value=self.response({"thumbnail_url": IMAGE}),
        ) as request:
            artwork.lookup(TRACK)
            artwork._cached_lookup.clear()
            artwork.lookup(TRACK)
        self.assertEqual(request.call_count, 1)

    def test_untrusted_thumbnail_urls_are_rejected(self):
        invalid = [
            "http://i.scdn.co/image/a",
            "https://i.scdn.co.evil.example/image/a",
            "https://user@i.scdn.co/image/a",
            "https://i.scdn.co:1234/image/a",
            "data:image/png;base64,AAAA",
            None,
        ]
        for image in invalid:
            artwork._cached_lookup.clear()
            artwork._fetch_metadata.clear()
            with self.subTest(image=image), patch.object(
                artwork, "urlopen", return_value=self.response({"thumbnail_url": image}),
            ):
                self.assertFalse(artwork.lookup(TRACK)["available"])

    def test_invalid_json_and_large_responses_use_the_fallback(self):
        for content in (b"invalid JSON", b" " * (artwork.MAX_RESPONSE_BYTES + 1)):
            artwork._cached_lookup.clear()
            artwork._fetch_metadata.clear()
            with self.subTest(size=len(content)), patch.object(
                artwork, "urlopen", return_value=BytesIO(content),
            ):
                self.assertEqual(artwork.lookup(TRACK)["image"], "")

    def test_enrichment_preserves_input_and_deduplicates_displayed_tracks(self):
        frame = pd.DataFrame({"song_id": [TRACK, TRACK, "invalid"], "streams": [3, 2, 1]})
        with patch.object(artwork, "lookup", return_value={
            **artwork._empty_metadata(TRACK), "image": IMAGE, "available": True,
        }) as lookup:
            result = artwork.enrich_tracks(frame)
        self.assertEqual(lookup.call_count, 1)
        self.assertNotIn("image", frame.columns)
        self.assertEqual(result.streams.tolist(), [3, 2, 1])
        self.assertEqual(result.image.tolist(), [IMAGE, IMAGE, ""])

    def test_enrichment_limits_requests_to_50_rows_and_four_workers(self):
        identifiers = [f"spotify:track:{number:022d}" for number in range(55)]
        frame = pd.DataFrame({"track_uri": identifiers})
        lock = threading.Lock()
        workers = []

        def executor(max_workers):
            with lock:
                workers.append(max_workers)
            return RealExecutor(max_workers=max_workers)

        with patch.object(artwork, "lookup", side_effect=artwork._empty_metadata) as lookup, patch.object(
            artwork, "ThreadPoolExecutor", side_effect=executor,
        ):
            result = artwork.enrich_tracks(frame)
        self.assertEqual(lookup.call_count, 50)
        self.assertEqual(workers, [4])
        self.assertEqual(len(result), 55)
        self.assertEqual(result.iloc[54].spotify_url, "https://open.spotify.com/track/0000000000000000000054")

    def test_empty_tables_keep_their_schema(self):
        result = artwork.enrich_tracks(pd.DataFrame({"song_id": []}))
        self.assertEqual(len(result), 0)
        self.assertIn("image", result.columns)


if __name__ == "__main__":
    unittest.main()
