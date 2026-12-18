# Country map source

`world_countries.geojson` contains country polygons from Natural Earth, version 5.1.2.
The app can read this asset without a network request or API key.
The map uses the 1:50 million scale.
This scale includes Hong Kong and Singapore.

## Source and license

- Dataset: `geojson/ne_50m_admin_0_countries.geojson`
- Repository: <https://github.com/nvkelso/natural-earth-vector>
- Release: `v5.1.2`
- Commit: `f1890d9f152c896d250a77557a5751a93d494776`
- Source file: <https://raw.githubusercontent.com/nvkelso/natural-earth-vector/f1890d9f152c896d250a77557a5751a93d494776/geojson/ne_50m_admin_0_countries.geojson>
- License: public domain
- License record: <https://github.com/nvkelso/natural-earth-vector/blob/f1890d9f152c896d250a77557a5751a93d494776/LICENSE.md>
- Source date: 2026-12-08
- Attribution: Made with Natural Earth.

Source SHA-256:

```text
3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb
```

Local asset SHA-256:

```text
be8997873584bcc698ea556e31c3d8b62ab6348d6ef391df60358010a3f614c7
```

## Local changes and fields

The local asset retains all 242 source geometries and their original coordinates.
It removes unused properties and uses compact JSON.
Each feature retains the source `NE_ID` as its unique `id`.

| Property | Source |
|---|---|
| `iso_alpha2` | Natural Earth `ISO_A2_EH`, with absent codes stored as `null` |
| `iso_alpha3` | Natural Earth `ISO_A3_EH`, with absent codes stored as `null` |
| `name` | Natural Earth `ADMIN` |
| `country_code` | Lowercase alpha-2 code from the existing country seed, matched through alpha-3 |
| `country_name` | Name from the existing country seed, matched through alpha-3 |
| `label_longitude` | Natural Earth `LABEL_X` |
| `label_latitude` | Natural Earth `LABEL_Y` |

When the seed has no matching alpha-3 code, the asset uses the Natural Earth alpha-2 code and name.
The existing seed is `dbt_project/seeds/countries.csv`.
The `country_code` field joins directly to dashboard query results.
It requires no additional fields in a query result.

Natural Earth supplies the label coordinates.
These coordinates locate map labels and can locate small-country symbols.
They do not specify the geographic center of each polygon.
All source label coordinates use valid longitude and latitude ranges.

Several features can represent one country.
For example, Australia and two associated territories share the `au` country code.
Keep each geometry when the map joins country metrics.
Use one canonical country feature if the map draws one label or symbol per country.

## Coverage check

The snapshot `4a9842368c874fd09ab4cafa142db75a` contains 70 markets in the artist presence table.
All 70 market codes match this asset.
The Natural Earth 1:110 million dataset omits Hong Kong and Singapore.
The 1:50 million dataset covers both markets.
The worldwide `global` chart has no country polygon.
