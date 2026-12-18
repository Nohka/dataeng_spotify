# Estonian artist reference

[estonian_artists.csv](estonian_artists.csv) contains **148 Spotify artist profiles** with a public Estonia association.
The reference uses data retrieved on **December 8, 2026**.
It supports an optional filter and does not classify every artist.

## Inclusion rules

Each profile requires an exact Spotify artist URI and a separate Estonia claim.
Chart presence, artist names, language, and record labels do not establish origin.
The reference does not infer origin from those fields.

For 147 profiles, the same Wikidata entity supplies:

- `P1902`: the exact Spotify artist ID.
- `P27`, `P495`, or `P17`: Estonia, identified as `Q191`.

These properties mean country of citizenship, country of origin, and country, respectively.
The extraction excludes deprecated claims.
The reference records an Estonia association, rather than a guarantee of current citizenship or residence.
The reference includes people, groups, and orchestras.

The remaining profile is **säm**.
[Wikidata Q136155246](https://www.wikidata.org/wiki/Q136155246) identifies säm and supplies the Estonia citizenship claim.
That entity does not contain a Spotify ID.
The [official Spotify profile](https://open.spotify.com/artist/6kvEy25jX5e1RtdFn1Eo3X) supplies the profile identity.
Spotify oEmbed returned the title `säm` for that exact URI.
The source dataset uses the same artist name and URI.

## Fields and sources

| Field | Meaning |
|---|---|
| `artist_uri` | Exact `spotify:artist:` URI, followed by 22 letters or digits |
| `artist_name` | Source dataset name when available, otherwise the Wikidata label |
| `source_url` | Public source for the Estonia claim |
| `country_basis` | Country property and Estonia identifier |
| `retrieved_on` | Retrieval date |
| `source_revision` | Wikidata entity revision from the public API |
| `identity_source_url` | Source for the exact artist identity |

Each row links to its country source.
For the standard rows, that source also contains the Spotify ID.
The separate identity source applies to säm.
Wikidata provides structured data under [CC0](https://www.wikidata.org/wiki/Wikidata:Licensing).

The extraction used the public Wikidata API.
Structured searches selected `haswbstatement:P1902` with `P27=Q191`, `P495=Q191`, or `P17=Q191`.
The entity API then supplied the actual claims, identifiers, labels, and revision numbers.
Search results alone did not establish inclusion.
The broad SPARQL request timed out, so the extraction used the direct API.

## Coverage and limits

The current Estonia chart history contains 884 distinct credited artist URIs.
The reference matches **46** of those profiles.
That count does not measure completeness because the dataset has no country-of-origin field.
The other 102 reference profiles can match other markets or future source updates.

The reference includes säm, nublu, SADU, triibupasta, villemdrillem, 5MIINUST, ALIKA, Smilers, and Terminaator.
It also includes Kerli, Tommy Cash, Elina Born, NOËP, Trad.Attack!, Curly Strings, AG, and Anne Veski.
The reference contains multiple Spotify profiles for some artists.

Some active Estonian artists remain absent.
Examples include PRODIGYBOYS, LEGEND, TIEF CITY 44, An-Marlen, Shanon, and Clicherik & Mäx.
These absences do not imply foreign origin.
Those artists require a verified Spotify identity and country source before inclusion.
No name-only match or chart-based origin guess fills those gaps.

The filter includes a song when any credited artist appears in this reference.
Collaborations can therefore include artists without a verified Estonia association.
The filter does not assert that every credited artist is Estonian.
The checked-in reference works without an API key or a network request.
