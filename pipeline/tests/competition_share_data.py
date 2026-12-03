#!/usr/bin/env python3
"""The preprod « Share » payload, written by build.py after </main>, is kept in the exported page
with its image paths mapped to the Next.js routes."""
import html
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("export_pages", ROOT / "scripts" / "export_competition_pages.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)

payload = {"title": "Cup 2026", "shareKind": "competition", "logo": "../assets/img/competitions/cup.png",
           "brandLogo": "../assets/img/brand/freeride-fanatics-summer.png",
           "riders": {"max": {"photo": "../assets/img/riders/max.jpg", "country": "FRA"}, "lee": {"photo": "", "country": ""}},
           "events": {"one": {"name": "One", "logo": "../assets/img/competitions/one.png"}}}
document = ("<html><title>Cup</title><main><h1>Cup</h1></main>"
            f'<div id="ranking-share-data" hidden data-payload="{html.escape(json.dumps(payload), quote=True)}"></div>'
            "<footer></footer></html>")
page = export.extract(document, "/competitions/cup.html")
assert page["html"].startswith("<h1>Cup</h1>"), page["html"]
exported = json.loads(html.unescape(page["html"].split('data-payload="')[1].split('"')[0]))
assert exported["logo"] == "/img/competitions/cup.png"
assert exported["brandLogo"] == "/img/brand/freeride-fanatics-summer.png"
assert exported["riders"]["max"]["photo"] == "/img/riders/max.jpg"
assert exported["riders"]["lee"]["photo"] == ""
assert exported["events"]["one"]["logo"] == "/img/competitions/one.png"
# Production build: no payload, nothing added.
assert export.extract("<main><h1>Cup</h1></main>", "/competitions/cup.html")["html"] == "<h1>Cup</h1>"
print("ok")

# Hub Compétitions : partage d'une saison entière (préprod), logos ramenés aux routes Next.js.
export.build.IS_PREPROD = True
export.build.COMPETITIONS = [{"id": "cup-2027", "name": "Cup 2027", "season": 2027, "sport": "Mountain Bike",
                              "discipline": "Downhill", "events": [{"name": "One", "date": "2027-05-02"}]}]
export.build.load_competition_logos = lambda: {}
shares = export.year_share_payloads()
assert list(shares) == ["summer"], shares
season = shares["summer"]["2027"]
assert season["shareKind"] == "year" and season["season"] == "2027", season
assert season["logo"] == "/img/brand/freeride-fanatics-summer.png", season["logo"]
assert [item["date"] for item in season["competitionCard"]["calendar"]] == ["2027-05-02"]
export.build.IS_PREPROD = False
assert export.year_share_payloads() == {}
print("competition share data: ok")

export.build.IS_PREPROD = True
export.build.COMPETITIONS[0]["events"] = [{"name": "One", "date": "2027-05-02"}, {"name": "Two", "date": "2027-07-05"}]
item = export.year_share_payloads()["summer"]["2027"]["seasonCompetitions"][0]
assert (item["start"], item["end"]) == ("2027-05-02", "2027-07-05"), item
print("season competition dates: ok")
