# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.
`README.md` (in French) has the full details; this is the short version.

## What this is

RidersFanatics (ridersfanatics.com): tracks pro riders' equipment setups, results and standings (UCI MTB World Cup DH and other bike competitions, plus a winter ski/snowboard section), with affiliate "Shop" links. Since 2 Dec 2026 the site is a **Next.js** app (App Router, TypeScript) exported as static HTML (`out/`) and uploaded by SFTP to OVH shared hosting, plus a few PHP files. A Python pipeline (`pipeline/`) syncs the data and images. Docs and many UI strings are in French.

## Commands

```bash
npm ci
npm run dev           # development server
npm run build         # next build + data:export + scripts/postbuild.mjs -> out/
npm run lint && npm run typecheck && npm test   # what CI runs (vitest, tests/*.test.ts)
npm run serve         # serve out/ with PHP (rider.php / competition.php need it)
npm run data:sync     # copy pipeline/ outputs to data/notion + public/img
```

Python pipeline (Python 3.12, run from `pipeline/`): `python3 scripts/sync_notion.py` (needs `NOTION_TOKEN`), `scripts/sync_drive_images.py`, `scripts/sync_drive_logos.py`, `import_images.py --force --no-build`. Its tests are standalone scripts run by CI: `python3 tests/<name>.py`.

## Architecture

- **Data sources (both read-only):** Notion is the only source of structured rider, result, competition and equipment data; Google Drive is the only source of images. Snapshots land in `pipeline/data/notion` and `pipeline/assets/img` (gitignored), then `npm run data:sync` copies them. Without a snapshot the site falls back to the committed `data/riders.json` / `data/competitions.json`.
- **Pages:** `app/` (routes), `components/` (UI), `lib/domain/` (ladders, results, standings, equipment), `lib/view/` (serialisable data for client components).
- **Dynamic pages are not generated:** `/riders/<slug>` and `/competitions/<id>…` are served by `public/rider.php` / `competition.php` (shared logic in `_rf.php`), which fill `riders/template.html` / `competitions/template.html` from the JSON written by `scripts/export-data.ts`. CI asserts no per-rider or per-competition HTML is exported.
- **Scoring:** `lib/domain/ladders.ts` (port of `pipeline/validate.py`). Men and women use **different points ladders** diverging below 6th. Participation is explicit: DNS is not a participation; DNF and DSQ are, even with no time. Results logic (Qualifier/Final phases) is in `lib/domain/results.ts`.
- **Matching keys:** riders' equipment and photos are keyed on the Instagram handle; equipment image slugs come from `pipeline/build.py` (`canonical_equipment_product`, `equip_image_slug`), which is kept only for these helpers used by `import_images.py`. It is no longer a page generator.
- **Anti-scraping:** per-IP limits on rider pages/JSON and equipment pages (`public/_guard.php`, `guard.php`), verified search engines exempt, honeypot `/hp/`, AI bots kept out by `robots.ts` and `.htaccess`. Competitions are not limited. See README.
- **Ads:** single manual responsive slot (`components/FooterAd.tsx`, `lib/ads.ts`), consent-gated via a certified TCF CMP; never loads AdSense without explicit consent. Read `ADVERTISING.md` before touching ads.
- **Build env vars:** `RF_BUILD_ENV=production|preprod` (preprod adds noindex, a blocking robots.txt, Basic Auth in `.htaccess`, no contact PHP), `RF_SITE_URL`, `RF_DATA_PATH`, `RF_COMPETITIONS_PATH`, `RF_ADS_MODE=live` (+ `RF_ADS_CLIENT`, `RF_ADS_SLOT`), `RF_REQUIRE_RECEIPTS=1`.

## Branches and deployment

- Changes go through a PR to `preprod`, then an "Align main with preprod" PR to `main`. Branch protection requires the CI check (`Validate preproduction change` / `Validate production change`).
- `deploy-preprod.yml` ("Update Preprod"): push to `preprod`, weekly (Monday 05:00 UTC) or "Run workflow". Rebuilds the protected preview `https://preprod.ridersfanatics.com`. Never touches production.
- `deploy-production.yml` ("Preprod to Prod"): manual only. `promote` publishes the exact revision and data snapshot validated on preprod to `/home/ridersi/www`; `restore` re-publishes a retained rollback build. Production is never deployed by a push or a timer.
