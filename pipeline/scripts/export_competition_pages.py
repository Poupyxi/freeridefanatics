#!/usr/bin/env python3
"""Export the production competition pages (build.py) for the Next.js site.

The production site renders each competition with build.py: season page (hero,
Athletes / Standings switch, event calendar, season ranking), athletes page,
standings page and one page per event. To keep the Next.js preprod identical,
this script calls the very same builders, keeps only the <main> content of each
page with its title and description, and rewrites every link to the clean URLs
of the Next.js site (/competitions/<id>, /riders/<slug>, /img/...).

Writes data/notion/competition-pages/<competition id>.json:

  {"id", "winter", "ics",
   "pages": {"season": {...}, "riders": {...}, "standings": {...}?,
             "rounds": {"<slug>": {...}}, "roundOrder": [...]}}

where each page is {"title", "description", "html"}.
"""

import json
import os
import re
import sys
from urllib.parse import urljoin, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402

BASE = "https://ridersfanatics.invalid"
URL_ATTRS = re.compile(r'\b(href|src|data-href|poster)="([^"]*)"')
SRCSET = re.compile(r'\bsrcset="([^"]*)"')


def clean_url(value, page_path):
    """Resolve a link of the production page and map it to the Next.js route."""
    if not value or value.startswith(("#", "http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
        return value
    parts = urlsplit(urljoin(BASE + page_path, value))
    path = parts.path
    if path.startswith("/winter/"):
        path = path[len("/winter"):]
    if path.startswith("/assets/img/"):
        path = "/img/" + path[len("/assets/img/"):]
    elif path.endswith("/index.html"):
        path = path[: -len("index.html")]
    elif path.endswith(".html"):
        path = path[: -len(".html")]
    if path == "/index":
        path = "/"
    out = path
    if parts.query:
        out += "?" + parts.query
    if parts.fragment:
        out += "#" + parts.fragment
    return out


def clean_html(html, page_path):
    html = URL_ATTRS.sub(lambda m: f'{m.group(1)}="{clean_url(m.group(2), page_path)}"', html)
    return SRCSET.sub(
        lambda m: 'srcset="' + ", ".join(
            " ".join([clean_url(item.strip().split(" ")[0], page_path)] + item.strip().split(" ")[1:])
            for item in m.group(1).split(",") if item.strip()
        ) + '"',
        html,
    )


COMPARE_PAYLOAD = re.compile(r'data-compare-product="([^"]*)"')


def clean_compare_payloads(html):
    """Map the links stored in the comparator JSON to the Next.js routes."""
    import html as html_lib

    def fix(match):
        payload = json.loads(html_lib.unescape(match.group(1)))
        for rider in payload.get("riders") or []:
            rider["url"] = clean_url(rider.get("url") or "", "/")
        if payload.get("image"):
            payload["image"] = clean_url(payload["image"], "/")
        value = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        return f'data-compare-product="{html_lib.escape(value, quote=True)}"'

    return COMPARE_PAYLOAD.sub(fix, html)


LIBRARY_SRC = re.compile(r'src="/img/drive-library/([^"]+)"')


def copy_library_images(html):
    """Copy the Drive library photos a page uses (ski / snowboard front and back views)
    to assets/img/winter-equipment with URL-safe names: the site does not publish the raw library."""
    import html as html_lib
    import shutil

    target = os.path.join(ROOT, "assets", "img", "winter-equipment")
    os.makedirs(target, exist_ok=True)

    def fix(match):
        relative = html_lib.unescape(match.group(1))
        source = os.path.join(ROOT, "assets", "img", "drive-library", relative)
        stem, extension = os.path.splitext(relative)
        name = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-") + extension.lower()
        if os.path.isfile(source):
            shutil.copyfile(source, os.path.join(target, name))
        return f'src="/img/winter-equipment/{name}"'

    return LIBRARY_SRC.sub(fix, html)


WINTER_PRIMARY = {"Skis", "Ski", "Snowboard"}
WINTER_SETUP_ORDER = ["Bindings", "Ski Boots", "Snowboard Boots", "Boots", "Avalanche Safety", "Poles"]
# Lignes vides affichées quand la catégorie n'est pas encore renseignée dans Notion.
WINTER_EXPECTED = {"ski": ["Bindings", "Ski Boots", "Avalanche Safety", "Poles"],
                   "snowboard": ["Bindings", "Snowboard Boots", "Avalanche Safety"]}
WINTER_LABELS = {"Avalanche Safety": "Avalanche safety · Airbag", "Ski Boots": "Ski boots", "Snowboard Boots": "Snowboard boots"}
FIGURE = re.compile(r'data-equipment-view="(front|back)"><img src="([^"]+)"')


def library_views(item):
    """Front / back photos of a product in the Drive library (winter_primary_equipment of build.py)."""
    markup = build.winter_primary_equipment({"equipment": [{**item, "category": "Skis" if item.get("category") not in WINTER_PRIMARY else item.get("category")}]}, "/")
    markup = copy_library_images(markup.replace('src="/assets/img/', 'src="/img/'))
    return {side: src for side, src in FIGURE.findall(markup)}


def upright(src):
    """Hero copy of a ski / snowboard photo: empty margins cropped, laid flat photos stood up.

    Drive photos often have wide white or transparent margins, or show the ski lying down;
    once scaled to the hero height the product then looks tiny."""
    if not src:
        return src
    try:
        from PIL import Image, ImageChops
    except ImportError:
        return src
    folder = os.path.join(ROOT, "assets", "img", "winter-equipment")
    name = src.rsplit("/", 1)[-1]
    stem, _ = os.path.splitext(name)
    target = f"{stem}-hero.png"
    try:
        with Image.open(os.path.join(folder, name)) as image:
            image = image.convert("RGBA")
            alpha = image.getchannel("A")
            box = alpha.point(lambda v: 255 if v > 16 else 0).getbbox()
            if box is None or box == (0, 0, image.width, image.height):
                # Fond opaque : on retire les marges proches du blanc.
                background = Image.new("RGB", image.size, (255, 255, 255))
                difference = ImageChops.difference(image.convert("RGB"), background).convert("L")
                box = difference.point(lambda v: 255 if v > 24 else 0).getbbox() or box
            if box:
                image = image.crop(box)
            if image.width > image.height * 1.2:
                image = image.rotate(90, expand=True)
            image.thumbnail((900, 1600))
            image.save(os.path.join(folder, target), optimize=True)
    except OSError:
        return src
    return f"/img/winter-equipment/{target}"


def winter_setup(rider, winter_riders):
    """Structured ski / snowboard setup for the Next.js rider page (modèle « vitrine + setup en lignes »)."""
    pool = build.winter_equipment_riders(winter_riders)
    equipment = build.winter_equipment_riders([rider])[0]["equipment"]
    name = rider.get("display_name") or ""
    sport = "snowboard" if build.rider_has_winter_discipline(rider, "snowboard") and not build.rider_has_winter_discipline(rider, "ski") else "ski"
    _, _, h1, subtitle = build.winter_rider_seo_metadata(rider, equipment)

    def card(item):
        parts = [part.strip() for part in (item.get("model_detail") or "").split(";") if part.strip()]
        raw_model = parts[0] if parts else ""
        brand = item.get("brand") or ""
        category = item.get("category") or ""
        seo = build.WINTER_EQUIPMENT_CATEGORY_SEO.get(category)
        users, _, _ = build.equipment_usage_stats(item, pool)
        photo = build.has_equip_photo(category, brand, raw_model, rider.get("slug") or "", name)
        views = library_views(item)
        return {
            "category": category,
            "label": WINTER_LABELS.get(category) or build.prettify_category(category),
            "brand": brand,
            "model": build.equipment_model_without_rider(raw_model, name),
            "title": " ".join(filter(None, [brand, build.equipment_model_without_rider(raw_model, name)])) or "—",
            "detail": " · ".join(parts[1:]),
            "image": f"/img/equipment/{photo}" if photo else views.get("front") or views.get("back"),
            "front": views.get("front"), "back": views.get("back"),
            "users": users, "total": len(pool),
            "href": f"/equipment/{seo['slug']}" if seo else "/equipment",
            "details": item.get("affiliate_link") or None, "amazon": item.get("amazon_link") or None,
        }

    primary_item = next((item for item in equipment if item.get("category") in WINTER_PRIMARY), None)
    primary = card(primary_item) if primary_item else None
    if primary and not primary["front"] and primary["image"]:
        primary["front"] = primary["image"]
    if primary:
        primary["front"], primary["back"] = upright(primary["front"]), upright(primary["back"])
    rank = {category: index for index, category in enumerate(WINTER_SETUP_ORDER)}
    gear = sorted((card(item) for item in equipment if item is not primary_item), key=lambda c: rank.get(c["category"], 99))
    present = {c["category"] for c in gear}
    boots = {"Boots", "Ski Boots", "Snowboard Boots"}
    missing = [WINTER_LABELS.get(c) or c for c in WINTER_EXPECTED[sport]
               if c not in present and not (c in boots and present & boots)]
    same = []
    if primary_item:
        key = build.equipment_stat_key(primary_item)
        for other in pool:
            if other.get("slug") != rider.get("slug") and any(build.equipment_stat_key(e) == key for e in other.get("equipment") or []):
                same.append({"slug": other["slug"], "name": other.get("display_name") or other["slug"]})
    return {"sport": sport, "h1": h1, "subtitle": subtitle, "primary": primary, "gear": gear, "missing": missing, "same": same[:6]}


SHARE_DATA = re.compile(r'<div id="ranking-share-data" hidden data-payload="([^"]*)"></div>')


def share_data(document, page_path):
    """Données du bouton « Share » (ranking_share_assets, préprod seulement).

    build.py les écrit après </main> : on les reprend dans le contenu exporté, avec les
    chemins d'images (logos, portraits) ramenés aux routes du site Next.js."""
    import html as html_lib

    match = SHARE_DATA.search(document)
    if not match:
        return ""
    payload = json.loads(html_lib.unescape(match.group(1)))
    for key in ("logo", "brandLogo"):
        if payload.get(key):
            payload[key] = clean_url(payload[key], page_path)
    for group in ("riders", "events"):
        for item in (payload.get(group) or {}).values():
            for key in ("photo", "logo"):
                if item.get(key):
                    item[key] = clean_url(item[key], page_path)
    value = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return f'<div id="ranking-share-data" hidden data-payload="{html_lib.escape(value, quote=True)}"></div>'


def year_share_payloads():
    """Données des boutons « Share season » / « Share calendar » du hub Compétitions (préprod).

    Une entrée par saison et par année, comme les sections du hub de build.py
    (competition_year_share_payload), avec les chemins d'images ramenés aux routes Next.js."""
    if not build.IS_PREPROD:
        return {}
    logos = build.load_competition_logos()
    groups = {
        "summer": [c for c in build.COMPETITIONS if build.competition_is_bike(c) and not build.competition_is_winter(c)],
        "winter": [c for c in build.COMPETITIONS if build.competition_is_winter(c)],
    }
    out = {}
    for season, competitions in groups.items():
        winter = season == "winter"
        page_path = "/winter/competitions.html" if winter else "/competitions.html"
        prefix = "../" if winter else ""
        years = sorted({y for c in competitions for y in build.competition_season_years(c)}, reverse=True)
        for year in years:
            payload = build.competition_year_share_payload(year, competitions, prefix, winter, logos)
            payload["logo"] = clean_url(payload.get("logo") or "", page_path)
            payload["brandLogo"] = payload["logo"]
            for item in payload.get("seasonCompetitions") or []:
                if item.get("logo"):
                    item["logo"] = clean_url(item["logo"], page_path)
            out.setdefault(season, {})[year] = payload
    return out


def extract(document, page_path):
    """Keep <main> content plus the page title and meta description."""
    main = re.search(r"<main\b[^>]*>(.*)</main>", document, re.S)
    title = re.search(r"<title>(.*?)</title>", document, re.S)
    description = re.search(r'<meta name="description" content="([^"]*)"', document)
    import html as html_lib
    return {
        "title": html_lib.unescape(title.group(1)).strip() if title else "",
        "description": html_lib.unescape(description.group(1)) if description else "",
        "html": (clean_html(main.group(1).strip(), page_path) + share_data(document, page_path)) if main else "",
    }


def main():
    with open(build.DATA_PATH, encoding="utf-8") as source:
        all_riders = json.load(source)
    riders = [rider for rider in all_riders if build.rider_has_discipline(rider)]
    winter_riders = [
        rider for rider in all_riders
        if build.rider_has_winter_discipline(rider, "ski")
        or build.rider_has_winter_discipline(rider, "snowboard")
    ]
    target = os.path.join(os.path.dirname(build.COMPETITIONS_PATH), "competition-pages")
    os.makedirs(target, exist_ok=True)
    count = 0
    for competition in build.COMPETITIONS:
        winter = build.competition_is_winter(competition)
        if not winter and not build.competition_is_bike(competition):
            continue
        cid = competition["id"]
        root = f"{'/winter' if winter else ''}/competitions/{cid}"
        pool = winter_riders if winter else riders
        season = (build.build_winter_competition_page(pool, competition) if winter
                  else build.build_competition_detail(pool, competition))
        pages = {
            "season": extract(season, root + ".html"),
            "riders": extract(build.build_competition_riders(pool, competition, winter=winter), root + "/riders.html"),
            "rounds": {},
            "roundOrder": [],
        }
        if not winter and not build.is_red_bull_cerro_abajo(competition):
            pages["standings"] = extract(build.build_competition_standings(pool, competition), root + "/standings.html")
        events = build.competition_page_events(pool, competition)
        for number, event in enumerate(events, 1):
            slug = build.competition_round_path_slug(competition, event)
            page = build.build_competition_round(pool, competition, event, number, events, winter=winter)
            pages["rounds"][slug] = extract(page, f"{root}/rounds/{slug}.html")
            pages["roundOrder"].append(slug)
        # Carte du hub /competitions, mêmes règles que build_competitions_hub :
        # statut d'après les dates (Coming soon · date / Season in progress / Ended / On load),
        # compteurs non nuls (équipes à partir de 5) et date de la dernière course pour le tri.
        status_label, status_class = build.competition_schedule_status(competition)
        if cid == "redbull-2026" and status_label == "Season in progress":
            status_label = "Events in progress"
        stats = build.competition_stats(pool, competition)
        card_stats = [
            [value, singular if value == 1 else plural]
            for value, singular, plural in (
                (len(stats["events"]), "event", "events"),
                (len(stats["participants"]), "rider", "riders"),
                (len(stats["teams"]), "team", "teams"),
            )
            if value > 0 and (singular != "team" or value >= 5)
        ]
        record = {
            "id": cid,
            "winter": winter,
            "card": {
                "status": status_label,
                "statusClass": status_class,
                "stats": card_stats,
                "latestRaceDate": build.competition_latest_race_date(competition),
                "displayName": build.competition_display_name(competition),
            },
            "ics": build.build_competition_calendar(competition, winter=winter),
            "pages": pages,
        }
        with open(os.path.join(target, f"{cid}.json"), "w", encoding="utf-8") as handle:
            json.dump(record, handle, ensure_ascii=False)
        count += 1
    print(f"competition pages: {count}/{len(build.COMPETITIONS)} competitions -> {target}")

    # build_brands_directory écrit aussi les logos dans assets/img/brands (copiés par data:sync).
    static_dir = os.path.join(os.path.dirname(build.COMPETITIONS_PATH), "static-pages")
    os.makedirs(static_dir, exist_ok=True)
    # Pages reprises telles quelles de la prod : Brands (pied de page), Standings et About.
    static_pages = {
        "brands": (build.build_brands_directory(riders), "/brands.html"),
        "standings": (build.build_standings(riders), "/standings.html"),
        "about": (build.build_trust_pages()["about.html"], "/about.html"),
    }
    # Equipment : annuaire et une page par catégorie, avec les variantes regroupées par famille.
    static_pages["equipment"] = (build.build_equipment_directory(riders), "/equipment.html")
    equipment_dir = os.path.join(static_dir, "equipment")
    os.makedirs(equipment_dir, exist_ok=True)
    for name in os.listdir(equipment_dir):
        os.remove(os.path.join(equipment_dir, name))
    categories = []
    for category, products in build.collect_equipment(riders).items():
        slug = build.equip_image_slug(category, "", "")
        page = extract(build.build_equipment_category_page(category, products), f"/equipment/{slug}.html")
        page["html"] = clean_compare_payloads(page["html"])
        with open(os.path.join(equipment_dir, f"{slug}.json"), "w", encoding="utf-8") as handle:
            json.dump(page, handle, ensure_ascii=False)
        categories.append(slug)
    # Winter (ski, snowboard) : annuaire d'équipement, catégories et fiches riders de la prod
    # (/winter/... dans la prod, mêmes routes que l'été côté Next, affichées en mode hiver).
    winter_count = 0
    if winter_riders:
        static_pages["equipment-winter"] = (build.build_winter_equipment_directory(winter_riders), "/winter/equipment.html")
        winter_equipment = build.collect_equipment(build.winter_equipment_riders(winter_riders))
        for category, seo in build.WINTER_EQUIPMENT_CATEGORY_SEO.items():
            products = winter_equipment.get(category) or {}
            if not products:
                continue
            page = extract(build.build_equipment_category_page(category, products, winter=True), f"/winter/equipment/{seo['slug']}.html")
            page["html"] = clean_compare_payloads(page["html"])
            page["winter"] = True
            with open(os.path.join(equipment_dir, f"{seo['slug']}.json"), "w", encoding="utf-8") as handle:
                json.dump(page, handle, ensure_ascii=False)
            categories.append(seo["slug"])
        riders_dir = os.path.join(static_dir, "winter-riders")
        os.makedirs(riders_dir, exist_ok=True)
        for name in os.listdir(riders_dir):
            os.remove(os.path.join(riders_dir, name))
        winter_names = {c["name"] for c in build.COMPETITIONS if build.competition_is_winter(c)}
        setups = []
        for rider in winter_riders:
            page = extract(build.build_winter_rider_page(rider, winter_names, winter_riders), f"/winter/riders/{rider['slug']}.html")
            page["html"] = copy_library_images(page["html"])
            page["setup"] = winter_setup(rider, winter_riders)
            setups.append((rider.get("display_name") or rider["slug"], page["setup"]))
            with open(os.path.join(riders_dir, f"{rider['slug']}.json"), "w", encoding="utf-8") as handle:
                json.dump(page, handle, ensure_ascii=False)
            winter_count += 1
    if winter_riders:
        # Diagnostic du journal de déploiement : quels riders winter ont leur matériel (et sa photo).
        primary = [n for n, w in setups if w["primary"]]
        gear_only = [n for n, w in setups if not w["primary"] and w["gear"]]
        photo = [n for n, w in setups if w["primary"] and w["primary"]["front"]]
        gear = [n for n, w in setups if w["gear"]]
        print(f"winter setups: {len(primary)}/{len(setups)} riders avec ski ou planche, {len(photo)} avec photo, {len(gear)} avec autre matériel")
        print("winter sans équipement: " + (", ".join(sorted(n for n, w in setups if not w["primary"] and not w["gear"])) or "aucun"))
        print("winter sans ski ni planche mais avec autre matériel: " + (", ".join(sorted(gear_only)) or "aucun"))
        print("winter sans photo du ski ou de la planche: " + (", ".join(sorted(set(primary) - set(photo))) or "aucun"))
    # Titres et descriptions Google des fiches riders VTT de la prod (rider_seo_metadata), repris tels quels.
    rider_seo = {}
    for rider in riders:
        equipment = rider.get("equipment") or []
        history = rider.get("competition_history") or []
        category_rank = build.rider_editorial(rider, riders)[0]
        highlight_parts = []
        for wanted in ("Frame", "Fork", "RearShock"):
            item = next((e for e in equipment if e.get("category") == wanted), None)
            if not item:
                continue
            details = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
            product = " ".join([item.get("brand") or "", build.equipment_model_without_rider(details[0] if details else "", rider["display_name"])]).strip()
            if product:
                highlight_parts.append(product)
        title, description = build.rider_seo_metadata(rider, equipment, history, category_rank, highlight_parts)
        rider_seo[rider["slug"]] = {"title": title, "description": description}
    with open(os.path.join(static_dir, "rider-seo.json"), "w", encoding="utf-8") as handle:
        json.dump(rider_seo, handle, ensure_ascii=False)
    # Partage d'une saison entière depuis le hub Compétitions (vide hors préprod).
    with open(os.path.join(static_dir, "year-share.json"), "w", encoding="utf-8") as handle:
        json.dump(year_share_payloads(), handle, ensure_ascii=False)
    for name, (document, page_path) in static_pages.items():
        with open(os.path.join(static_dir, f"{name}.json"), "w", encoding="utf-8") as handle:
            json.dump(extract(document, page_path), handle, ensure_ascii=False)
    print(f"static pages: {', '.join(static_pages)} + {len(categories)} equipment categories + {winter_count} winter riders -> {static_dir}")


if __name__ == "__main__":
    main()
