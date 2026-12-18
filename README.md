# RidersFanatics — Next.js (export statique)

Refonte du site en Next.js (App Router, TypeScript). Le site est exporté en HTML statique (`out/`)
et déposé en SFTP sur l'hébergement mutualisé OVH ; la navigation entre pages est côté client.

```bash
npm run dev          # développement
npm run build        # next build + data:export + postbuild -> out/ (54 pages ; aucune page par rider)
npm run data:export  # un JSON par rider -> out/data/riders/ (lu par les pages à l'exécution)
npm test             # parité classements/équipements, consentement pub, chargeur Notion
npm run images       # facultatif : variantes WebP pour des JPG/PNG ajoutés à la main (le déploiement ne le lance plus, l'import écrit déjà du WebP)
npm run data:sync    # pipeline/ -> data/notion + public/img (après sync Notion/Drive)
```

## Données
- `data/notion/riders.json` + `competitions.json` (snapshot Notion) si présents, sinon `data/riders.json`
  / `data/competitions.json` (format legacy, dev local). Le chargeur calcule `slug` / `display_name` si absents.
- `data/guides.json`, `pages.json`, `equipment-tables.json`, `favorites.json` : contenu extrait de l'ancien générateur.
- Variables : `RF_BUILD_ENV=preprod|production`, `RF_SITE_URL`, `RF_DATA_PATH`, `RF_ADS_MODE=live`,
  `RF_ADS_CLIENT`, `RF_ADS_SLOT`, `RF_REQUIRE_RECEIPTS=1`.

## Pipeline Python (`pipeline/`, Python 3.12)
Conservé de l'ancien site : `scripts/sync_notion.py`, `sync_drive_images.py`, `sync_drive_logos.py`,
`import_images.py`, validations et `deploy/prepare-delta.py`. `build.py` n'est plus un générateur de pages :
il ne sert qu'aux helpers importés par `import_images.py` (slugs d'équipement). Sorties : `pipeline/data/notion`,
`pipeline/assets/img`, copiées vers le site par `npm run data:sync`.

## Structure
- `lib/domain/` : barèmes, classements, équipements (ports de `validate.py` / `build.py`).
- `lib/view/` : données sérialisables passées aux composants client.
- `components/` : UI (filtres, tableau de classement, comparateur, partage canvas, consentement, pub…).
- `public/.htaccess` : URLs propres, 301 des anciennes `.html`, en-têtes, cache. `scripts/postbuild.mjs`
  l'adapte pour la préproduction (Basic Auth, X-Robots-Tag, sans PHP) et écrit les reçus de version.

## Déploiement (`.github/workflows/`)
- `ci.yml` : lint, typecheck, tests, export.
- `deploy-preprod.yml` : chaque lundi 05:00 UTC, à la demande (« Run workflow ») ou push `preprod` — sync Notion + Drive, build, delta SFTP vers la préproduction.
- `deploy-production.yml` : manuel — `promote` (snapshot validé en préprod -> prod) ou `restore` (copie de secours).

## Pages dynamiques (riders et compétitions)
`/riders/<slug>` et `/competitions/<id>[/standings|/rounds/<manche>]` ne sont **pas** des pages générées : `.htaccess` les envoie à
`rider.php` / `competition.php`, qui lisent `data/riders/<slug>.json` / `data/competitions/<id>.json`, remplissent la coquille
(`riders/template.html`, `competitions/template.html` : titre, description, canonical, Open Graph, JSON-LD) et injectent les données.
Logique commune dans `_rf.php` (inaccessible directement). `/riders`, `/competitions` et `/standings` lisent les index JSON.
Ajouter un rider dans Notion = un JSON de plus après la synchro, sans rebuild du site. Un rider inconnu renvoie un vrai 404.

## Protection anti-scraping (riders et équipement)
Sans Cloudflare : tout se joue dans `.htaccess` et en PHP (`_guard.php`, inaccessible directement).
- **Limite par IP** (par /64 en IPv6) sur les fiches riders (`rider.php`), leurs JSON `data/riders/<slug>.json` et les pages
  équipement (`/equipment…`, HTML et fragments `.txt` de Next, servis par `guard.php`) : 40 points par minute, 300 par heure,
  800 par jour, puis 429 avec `Retry-After`. Une page ouverte par un navigateur coûte 1 point, un préchargement du routeur Next
  0,1, une requête sans en-têtes de navigateur (script, outil) 4. Les compétitions et `data/riders/index.json` ne sont pas limités.
- **Moteurs de recherche exemptés** seulement après vérification DNS inverse puis directe (Googlebot, Bingbot, Applebot) :
  un user-agent « Googlebot » seul ne suffit pas.
- **Lien piège** `/hp/…` (caché dans le pied de page, interdit dans robots.txt) : l'IP qui l'ouvre est bannie 24 h (403).
- **robots.txt** interdit le site aux robots d'entraînement d'IA, et fiches riders / équipement aux robots de réponse IA ;
  `.htaccess` renvoie 403 aux bibliothèques de scraping et navigateurs headless connus (curl et wget restent permis).
- Compteurs : `/home/<compte>/rf-guard/<hôte>/` (hors du dossier publié ; sinon dossier temporaire). Si le stockage échoue, la
  garde laisse passer. Les scripts Playwright du dépôt envoient un user-agent ordinaire, `url-scan.mjs` attend sur un 429.

## Sitemaps
`/sitemap.xml` est un **index** : un sitemap par type de page (`/sitemap-pages.xml`, `-riders`, `-competitions`, `-equipment`,
`-guides`), servis par `sitemap.php` depuis `data/sitemap-paths.json` (écrit par `scripts/export-data.ts`, même export que les
JSON des pages). Chaque URL porte sa `lastmod` réelle : la dernière édition Notion derrière la page (fiche rider, résultats,
liens d'équipement et de team ; saison, événements, manches et résultats d'une compétition), que `sync_notion.py` écrit dans
`data/notion/updated-at.json`, **à part** de `riders.json` / `competitions.json` pour ne pas changer l'empreinte des données
comparée par les déploiements. Les hubs (`/`, `/riders`, `/competitions`…) prennent la date la plus récente de leurs données ;
les pages éditoriales n'ont pas de date. Images déclarées : photos des riders, logos des compétitions. Dans Search Console,
soumettre seulement `/sitemap.xml` : la couverture s'affiche ensuite par sitemap, donc par type de page.

## Navigation, cache et mesure
- Riders : la liste et la fiche partagent `components/riders/RidersApp.tsx` ; un clic simple ouvre la fiche sans rechargement
  (`lib/spa-nav.ts`, vrais `<a href>` conservés), le JSON est préchargé au survol, titre et balises sont mis à jour.
- Images : URLs versionnées (`?v=<hash du contenu>`, `lib/images.ts`) donc `Cache-Control: immutable` (voir `.htaccess`).
- Mesure du poids de première visite : `node scripts/measure.mjs http://localhost:8127` (Brotli, cache vide).
- Disciplines : `lib/domain/disciplines.ts` ; seule la fiche **bike** existe (`/riders/<slug>`). Ski et snowboard auront leur
  propre gabarit sous `/winter/riders/<slug>` ; `getRiders()` ne renvoie que les riders bike.
- Compétitions : `components/competitions/CompetitionsApp.tsx` (liste, aperçu, classements, manche) et `RoundByRound.tsx` (/standings) ;
  mêmes principes que les riders (gabarit unique, JSON, navigation sans rechargement, métadonnées injectées par `competition.php`).
- Résultats : `lib/domain/results.ts` porte les règles d'origine (phases Qualifier / Final, DNS ≠ départ, position = place saisie sinon barème).
  Les données Notion (phases) et les anciennes (sans phases = Final) sont toutes deux gérées ; `tests/stages.test.ts` + `tests/fixtures/notion-stages-*.json`
  vérifient le cas Notion (temps, DNF, DNS, équipes, points Q+F). Pour tester le site avec ces données :
  `RF_DATA_PATH=tests/fixtures/notion-stages-riders.json RF_COMPETITIONS_PATH=tests/fixtures/notion-stages-competitions.json npm run build`.
- Fiche rider mobile (≤ 1024 px) : menu flottant « liquid glass » en bas (`components/riders/RiderGlassMenu.tsx`, style d'origine `.rider-glass-menu`). Le verre fonctionne en CSS pur ; le rendu WebGL (`public/vendor/liquidglass`, MIT) est chargé en plus sur mobile seulement. Pas d'onglets collants (retirés à la demande). Le bureau reste identique à l'original.
