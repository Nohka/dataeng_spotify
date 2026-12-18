"""Check the provenance requirements for the Estonian artist list."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from artist_scope import ArtistScopeUnavailable, estonian_artist_uris


class ArtistScopeTests(unittest.TestCase):
    def load(self, content):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "artists.csv"
            path.write_text(content, encoding="utf-8")
            estonian_artist_uris.cache_clear()
            return estonian_artist_uris(path)

    def test_verified_identifiers_remain_exact_and_unique(self):
        identifier = "spotify:artist:0123456789ABCDEFGHIJKL"
        row = f"{identifier},Artist,https://example.org/artist\n"
        result = self.load("artist_uri,artist_name,source_url\n" + row + row)
        self.assertEqual(result, (identifier,))

    def test_invalid_identifiers_do_not_enable_an_unverified_scope(self):
        with self.assertRaises(ArtistScopeUnavailable):
            self.load(
                "artist_uri,artist_name,source_url\n"
                "spotify:artist:not-an-identifier,Artist,https://example.org/artist\n"
            )

    def test_missing_provenance_does_not_enable_the_scope(self):
        with self.assertRaises(ArtistScopeUnavailable):
            self.load("artist_uri,artist_name\nspotify:artist:0123456789ABCDEFGHIJKL,Artist\n")
        with self.assertRaises(ArtistScopeUnavailable):
            self.load(
                "artist_uri,artist_name,source_url\n"
                "spotify:artist:0123456789ABCDEFGHIJKL,Artist,\n"
            )

    def test_missing_or_empty_list_does_not_become_all_artists(self):
        with self.assertRaises(ArtistScopeUnavailable):
            self.load("artist_uri,artist_name,source_url\n")
        estonian_artist_uris.cache_clear()
        with self.assertRaises(ArtistScopeUnavailable):
            estonian_artist_uris(Path("/does-not-exist/estonian_artists.csv"))


if __name__ == "__main__":
    unittest.main()
