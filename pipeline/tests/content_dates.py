#!/usr/bin/env python3
"""Sitemap lastmod: the last Notion edit behind each rider page and each season."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_notion", ROOT / "scripts" / "sync_notion.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

R1, R2 = "11111111111111111111111111111111", "22222222222222222222222222222222"
S1, E1, RACE, EQ = "33333333333333333333333333333333", "44444444444444444444444444444444", "55555555555555555555555555555555", "66666666666666666666666666666666"


def rel(*ids):
    return {"type": "relation", "relation": [{"id": i} for i in ids]}


def page(identifier, edited, **props):
    return {"id": identifier, "last_edited_time": edited, "properties": props}


pages = {
    "riders": [page(R1, "2026-10-01T10:00:00.000Z"), page(R2, "2026-09-01T10:00:00.000Z")],
    "equipment": [page(EQ, "2026-11-20T08:00:00.000Z")],
    # The product page was edited after the link row: the rider's setup changed on that date.
    "equipment_links": [page("77", "2026-11-01T08:00:00.000Z", **{"🚻 Riders": rel(R1), "Equipments": rel(EQ)})],
    "team_links": [],
    "seasons": [page(S1, "2026-05-01T00:00:00.000Z")],
    "events": [page(E1, "2026-06-01T00:00:00.000Z")],
    "races": [page(RACE, "2026-06-02T00:00:00.000Z")],
    "scoring": [page("88", "2026-12-01T12:00:00.000Z", **{"🚻 Riders": rel(R2), "🏁 Race": rel(RACE)})],
}
S1, E1, RACE = map(sync.page_id, (S1, E1, RACE))
riders, seasons = sync.content_dates(pages, {E1: S1}, {RACE: S1})
R1, R2 = map(sync.page_id, (R1, R2))
assert riders[R1] == "2026-11-20T08:00:00.000Z", riders
assert riders[R2] == "2026-12-01T12:00:00.000Z", riders  # a new result dates the rider page
assert seasons[S1] == "2026-12-01T12:00:00.000Z", seasons  # and the competition page
assert sync.last_edited({}, None) is None
print("content dates: rider and season lastmod follow the latest Notion edit behind the page")
