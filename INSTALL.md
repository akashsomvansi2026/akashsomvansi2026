# Installation
Clone https://github.com/akashsomvansi2026/akashsomvansi2026.git and copy the contents of this package into the clone (including .github). Commit and push to main. Run all three workflows from Actions manually once. Repository must allow workflow writes. Scheduled runs are best effort, not exact deadlines. Project data comes from the public API; only allowlisted image hosts are displayed. An unsuccessful response or malformed project leaves README unchanged; a valid empty list removes old projects. Third-party stats and contribution images depend on service availability. SVG animation may render statically on GitHub. Review public project data before publishing. No API credentials needed.

## V4.1 image synchronization

Run Sync Portfolio Projects manually after pushing. It installs Pillow, runs tests, downloads approved project images, optimizes them to WebP (maximum 1000 px per side), and commits README and cached assets. If an image download fails, a previous valid cached image is reused; otherwise no broken image tag is emitted. A missing image URL removes the image. API failure leaves the existing published README unchanged. Only approved HTTPS portfolio hosts are accepted. No API secret is required for the supplied public endpoint.

Local test: `python -m pip install -r requirements.txt` then `python -m unittest discover -s tests`.
Live sync: `python scripts/sync_portfolio.py`.
The initial EduElite cover is linked, not bundled, because the live image could not be retrieved in the build environment. The first successful sync will cache it.
