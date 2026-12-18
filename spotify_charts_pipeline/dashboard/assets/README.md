# Spotify artwork and attribution

The Kaggle source has no cover images or artist portraits.
The dashboard requests optional thumbnails from Spotify oEmbed.
Track and artist identifiers come from the existing song and artist dimensions.

The dashboard accepts Spotify HTTPS image hosts only.
Each request uses a three-second timeout.
Successful responses remain in the cache for one day.
Unavailable images remain in the cache for one minute.
The dashboard requests artwork for at most 50 displayed tracks with four workers.
The browser loads each image from Spotify.
The application does not store image files.

Display original cover images without crops or overlays.
Put a Spotify item link and Spotify logo beside the artwork.
If Spotify cannot supply an image, preserve the item link and show the text.

`spotify-icon.svg` is the unmodified `Primary_Logo_Green_RGB.svg` from Spotify's official icon package.
The asset was retrieved on December 8, 2026.

Sources:

- [Spotify oEmbed API](https://developer.spotify.com/documentation/embeds/reference/oembed)
- [Spotify design guidelines](https://developer.spotify.com/documentation/design)
- [Official Spotify icon package](https://developer.spotify.com/images/guidelines/design/2024-spotify-logo-icon.zip)

The asset remains subject to Spotify's brand guidelines and terms.
