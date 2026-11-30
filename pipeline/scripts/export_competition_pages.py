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


def extract(document, page_path):
    """Keep <main> content plus the page title and meta description."""
    main = re.search(r"<main\b[^>]*>(.*)</main>", document, re.S)
    title = re.search(r"<title>(.*?)</title>", document, re.S)
    description = re.search(r'<meta name="description" content="([^"]*)"', document)
    import html as html_lib
    return {
        "title": html_lib.unescape(title.group(1)).strip() if title else "",
        "description": html_lib.unescape(description.group(1)) if description else "",
        "html": clean_html(main.group(1).strip(), page_path) if main else "",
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
    for name, (document, page_path) in static_pages.items():
        with open(os.path.join(static_dir, f"{name}.json"), "w", encoding="utf-8") as handle:
            json.dump(extract(document, page_path), handle, ensure_ascii=False)
    print(f"static pages: {', '.join(static_pages)} -> {static_dir}")


if __name__ == "__main__":
    main()
