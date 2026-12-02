# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

RidersFanatics (ridersfanatics.com): a static site tracking pro riders' equipment setups, results and standings (UCI MTB World Cup DH and other bike competitions, plus a winter ski/snowboard section), with affiliate "Shop" links. There is no framework and no package.json: Python generators write committed HTML into the repo root, and vanilla JS in `assets/js/` adds interactivity. Docs and many UI strings are in French.

## Commands

```bash
python3 build.py                 # full build: core, rider, competition, equipment, team pages, then runs build_seo_guides.py last
python3 build_seo_guides.py      # only localized guides (guides/<lang>/), sitemap.xml, robots.txt
python3 optimize_images.py       # responsive WebP variants + intrinsic image dimensions
python3 import_images.py --report|--force|--no-build   # match/resize a local copy of the Drive image library
python3 -m http.server 8123      # preview locally (see .claude/launch.json)
```

Tests are standalone scripts (mostly `unittest` run via `__main__`), not a pytest suite. Run one at a time:

```bash
python3 tests/result_status_logic.py
node tests/footer-ad.test.js                 # pure Node (vm sandbox), no deps
RF_TEST_URL=http://127.0.0.1:8786 node tests/ranking-share-browser.test.js   # Playwright; needs a preprod build being served
```

Some tests (e.g. `tests/ad_preview.py`, `tests/environment_visibility.py`, `tests/seo_ctr_contract.py`) inspect generated output and must run *after* `python3 build.py`, and some expect a preprod build. The authoritative list and order of checks is in `.github/workflows/deploy-preprod-ovh.yml` and `deploy-ovh.yml`; mirror those when validating a change. Test files import `build.py` / `scripts/*.py` via `importlib` from the repo root.

## Build configuration (env vars read by build.py)

- `RF_BUILD_ENV=production|preprod` (default production). Preprod also includes `draft` competitions from `data/competitions.json`, adds `noindex`, writes a blocking `robots.txt`, disables Brevo signup, omits the PHP contact endpoint, and forces the ad *preview* slot.
- `RF_DATA_SOURCE=google|notion` and `RF_DATA_PATH` (default `data/riders.json`); `RF_COMPETITIONS_PATH`. Deployments use `notion` with `data/notion/riders.json` and `data/notion/competitions.json` (produced by `scripts/sync_notion.py`, which needs `NOTION_TOKEN`).
- `RF_SITE_URL`, `RF_ENABLE_WINTER`, `RF_ADS_MODE=live` (+ `RF_ADS_CLIENT`, `RF_ADS_SLOT`), `RF_SKIP_IMAGE_OPTIMIZER=1`, `RF_TODAY` (pin "today" for season logic).

## Architecture

- **Data sources (both read-only):** Notion is the only source of structured rider, result, competition and equipment data (`scripts/sync_notion.py`; the public API queries data sources, so UI-view filters are re-implemented there). Google Drive is the only source of images (`scripts/sync_drive_images.py`, `scripts/sync_drive_logos.py`, then `import_images.py`). `sync.py` (Google Sheets) is a legacy local utility, never used by deployments.
- **Generator:** `build.py` (~6k lines, entry `main()`) holds all page builders (`build_rider_page`, `build_competition_*`, `build_standings`, `build_equipment_*`, `build_team_*`, winter variants…). Generated outputs are committed: `index.html`, `riders.html`, `riders/`, `equipment*`, `competitions*`, `standings.html`, `guides/`, `sitemap.xml`. Never hand-edit them; change `build.py` / data and rebuild.
- **Validation:** `validate.py` holds the scoring ladders; men and women use **different points ladders** diverging below 6th, so always derive positions/points with the right one. `scripts/validate_rider_snapshot.py` and `scripts/validate_notion_snapshot.py` gate a snapshot before publication. Participation status is explicit: DNS is not a participation; DNF and DSQ are, even with no time.
- **Matching keys:** riders' equipment and photos are keyed on the Instagram handle in the rider data; equipment images are named from the product (`assets/img/equipment/{cat}-{brand}-{model}.jpg`). `normalization.py` normalizes names.
- **i18n:** `assets/i18n/*.json` catalogs (built/normalized by `scripts/build_i18n_catalogs.py`, `scripts/normalize_i18n_catalogs.py`); localized guides under `guides/<lang>/`.
- **Ads:** single manual responsive slot (`assets/js/footer-ad.js`), consent-gated via a certified TCF CMP; never loads AdSense without explicit consent. See `ADVERTISING.md` before touching ads.

## Deployment (OVH shared hosting via SFTP)

- Pushes to the `preprod` branch, a weekly schedule (Monday 05:00 UTC) and manual "Run workflow" dispatches of `deploy-preprod.yml` rebuild the protected preview at `https://preprod.ridersfanatics.com` (Basic Auth, `deploy/preprod.htaccess`). Each updater restores the other source from the last complete validated snapshot; an invalid source never replaces the last good preview.
- Production (`/home/ridersi/www`) is **never** deployed by push or timer: `deploy-ovh.yml` ("Preprod to Prod") is manual `workflow_dispatch` that promotes the exact validated preprod revision + data + image snapshot, or restores a checksum-verified snapshot. On PRs to `main` it only runs validation. The preprod remote dir must never be the production path.
- `deploy/` VPS/systemd/nginx files are legacy and not part of the active architecture.
