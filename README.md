# ShareSave

Static, dependency-free media downloader designed for GitHub Pages and mobile browsers.

- Paste an HTTPS direct media URL to fetch the original file if the host permits CORS.
- Preview and download original image, audio or video files. No watermarks are added and there is no recompression.
- Recognizes common social and cloud share-page links and directs you to their official download options. It does not scrape posts, bypass platform restrictions, remove existing watermarks or unlock private files.
- Includes an original generated sample and local-file selection.
- No backend, analytics, accounts, or server-side link storage. Network requests go directly to the submitted origin. Remote downloads have a 150 MB in-browser limit.

## Deployment
1. Create a GitHub repository named `share-save`.
2. Upload `index.html` to the root of the main branch (README optional).
3. In Settings → Pages, under Build and deployment, select Deploy from a branch, then main and /(root). Save.
4. Once Pages reports that deployment is complete, open the published link.

To test locally, run `python3 -m http.server 8000` from this directory and open http://localhost:8000.
