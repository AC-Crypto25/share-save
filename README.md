# ShareSave v4

A media-saving web app for files you own, have permission to download, or that are in the public domain. Original downloads preserve the bytes and do not add or remove watermarks; conversion creates a separate file and may change quality.

## Install on your devices

Open [ShareSave](https://ac-crypto25.github.io/share-save/) over HTTPS. On Android, Chromebook, or desktop Chrome, use the install prompt or browser menu when available. On iPhone/iPad, use Safari's Share → Add to Home Screen. Mac users can use a compatible browser or the website. The manifest, app icons and service worker enable an installable app shell; native app installation depends on the browser. The service worker caches only app-shell assets, never downloaded media or API requests. New downloads and server conversion require a network connection.

The app detects link platform/type and shows available conversion formats after preview. For MP4 conversion, choose original dimensions or an available smaller short-edge resolution. When supported, the device's share sheet can save an authorized file directly. This is a web app, not a native Android package; it does not capture platform account cookies or perform protected/social stream extraction.

## Download workspace

- Add up to 20 links at a time (one per line) and process each in order. Review and save each result before moving to the next.
- Live transfer size, speed, percentage and approximate time remaining when the host supplies a content length. Cancel and retry as needed; partial downloads are not retained.
- Preview resolution, duration and file size when available.
- Session-only activity history records download requests, not confirmed disk writes, with a clear button. No links or files are persisted.

## Supported links

| Source | Support |
| --- | --- |
| Direct HTTPS media links | Original download and preview if the source allows browser fetching |
| Wikimedia Commons File: pages | Resolves explicitly public-domain or CC0 media with the official MediaWiki API; includes original source/license link |
| Dropbox shared file | Opens the official Dropbox download link, which remains subject to the owner's controls |
| YouTube, Spotify, Instagram, TikTok, X, Reddit, Facebook, Vimeo, SoundCloud, Google Drive, OneDrive | Recognizes share links and opens their official page; no stream ripping, DRM bypass, or scraping |
| Local file | Original file preview; convert an authorized copy with the optional backend |

More about the official integrations: [MediaWiki Imageinfo API](https://www.mediawiki.org/wiki/API:Imageinfo) and [Dropbox download links](https://help.dropbox.com/share/force-download).

## Frontend

GitHub Pages serves index.html. Original downloads do not require a ShareSave backend. This is a static frontend; Pages cannot run the Python/FFmpeg server.

## Optional converter backend

The converter accepts actual media bytes, not arbitrary remote URLs. It uses FFmpeg to create MP4, MP3, WAV, PNG or JPEG copies as applicable. Original files remain untouched. No conversion removes watermarks. Files are processed in temporary directories and cleaned up after each request. Only connect to a server you trust.

### Run locally

Install Python 3.12+ and FFmpeg. In the repo:

```sh
python server.py
```

Open http://127.0.0.1:8000 and use the built-in converter. Local mode does not require a token.

### Deploy separately from GitHub Pages

The Dockerfile builds a non-root Python + FFmpeg service. A Docker-capable host needs to supply HTTPS, an access token via a secret environment variable, and resource limits. No hosting service is provisioned by this repo.

Set these environment variables in the hosting service:
- HOST=0.0.0.0
- PORT=8000 (or the host's assigned port)
- SHARESAVE_TOKEN: a strong random private token; never commit it.
- SHARESAVE_ORIGIN=https://ac-crypto25.github.io (allowed frontend origin; adjust for a custom domain).

On the Pages website, expand **Converter connection**, enter the HTTPS origin of your deployed server and the private token, and click **Check connection**. Tokens are kept only in the current browser page, not in storage or URLs.

Deploy behind HTTPS and access controls, with a memory/CPU limit and request-rate limits. This is a personal-use starter service, not a hardened public multi-tenant platform. It limits uploads to 64 MB, outputs to 128 MB, concurrency to two conversions, and FFmpeg runtime to 60 seconds. In-browser original downloads are limited to 150 MB. The service never fetches user-provided URLs.

## Tests

```sh
python -m unittest -v test_server
```

The suite generates original local audio/video fixtures and tests successful conversion, permission confirmation, corrupted input, and unsupported formats.
