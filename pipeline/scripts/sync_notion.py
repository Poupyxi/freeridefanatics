#!/usr/bin/env python3
"""Export the read-only RidersFanatics Notion model to the site data contract.

The exporter never writes to Notion. It queries the connected data sources,
keeps recorded downhill results (including non-finish statuses), and combines
final and qualifying points for each event. Notion is the only structured-data
source; Google Drive portraits are matched later by ``build.py``.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import traceback
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


API_ROOT = "https://api.notion.com/v1"
NOTION_VERSION = "2026-03-11"
ROOT = Path(__file__).resolve().parents[1]
ROUTE_SLUGS_PATH = ROOT / "data" / "rider-routes.json"
ROUTE_SLUGS_BY_HANDLE = json.loads(ROUTE_SLUGS_PATH.read_text(encoding="utf-8"))
PRIORITY_PUBLIC_NAMES = {
    "valentina-holl": "Valentina Höll",
    "gracey-hemstreet": "Gracey Hemstreet",
    "lisa-bouladou": "Lisa Bouladou",
    "asa-vermette": "Asa Vermette",
    "amaury-pierron": "Amaury Pierron",
    "max-alran": "Max Alran",
}


def season_is_publishable(identifier, name):
    """Keep a named Notion competition even before its stages are linked."""
    return bool(identifier and name)

DATA_SOURCES = {
    "seasons": "3c99cf6b-f148-80f4-a3ad-000b1635fee6",
    "riders": "3c89cf6b-f148-8044-9283-000b552443a8",
    "scoring": "3c99cf6b-f148-80cb-9bb7-000b0e98c714",
    "races": "3c99cf6b-f148-8025-8fd2-000b87843559",
    "events": "3c99cf6b-f148-80df-9d17-000b005efc59",
    "teams": "3c89cf6b-f148-800a-8bc8-000bebe8103a",
    "countries": "3ce9cf6b-f148-8067-98e3-000b66b51feb",
    "equipment": "3c99cf6b-f148-8010-a1c7-000b9ef9ef98",
    "brands": "3cb9cf6b-f148-8090-b481-000b49ff2d90",
    "equipment_links": "3ca9cf6b-f148-8018-9a11-000b4b610ef2",
    "disciplines": "3f79cf6b-f148-807f-80f9-000b14fa7f64",
}
TEAM_RIDER_LINK_DATABASE_ID = "3f59cf6b-f148-80d0-b550-eed862db6874"
PRIMARY_SEASON_PAGE_ID = "3c99cf6b-f148-8077-b23f-e87cec70ad46"

CATEGORY_MAP = {
    "Shox": "RearShock",
    "Frame": "Frame",
    "Fork": "Fork",
    "Wheels": "Wheels",
    "Seatposts": "DropperPost",
    "Dropper Post": "DropperPost",
    "Seat Clamp": "SeatClamp",
    "Handlebar": "Handlebar",
    "Saddle": "Saddle",
    "Crankset": "Crankset",
    "Crankseat": "Crankset",
    "Derailleur": "Derailleur",
    "Gearbox": "Derailleur",
    "GearBox": "Derailleur",
    "Hub": "Hub",
    "Hubs": "Hub",
    "Spacer": "Spacer",
    "Spacers": "Spacer",
    "Stem": "Stem",
    "Stems": "Stem",
    "Brake": "BrakeLever",
    "Grip": "GRIP",
    "Chain": "CHAIN",
    "Disk": "Disk",
    "Tires": "Tires",
    "Pedals": "Pedals",
    "Shoes": "Shoes",
    "Helmet": "Helmet",
    "Protection": "Protection",
    "Goggles": "Goggles",
    "Ski": "Skis",
    "Skis": "Skis",
    "Snowboard": "Snowboard",
    "Snowboards": "Snowboard",
    "Binding": "Bindings",
    "Bindings": "Bindings",
    "Ski Boots": "Ski Boots",
    "Snowboard Boots": "Snowboard Boots",
    "Boots": "Boots",
    "Poles": "Poles",
    "Ski Poles": "Poles",
    "Avalanche Safety": "Avalanche Safety",
    "Avalanche Equipment": "Avalanche Safety",
    "SacAirbag": "Avalanche Safety",
}

WINTER_EQUIPMENT_CATEGORIES = {
    "Skis", "Snowboard", "Bindings", "Ski Boots", "Snowboard Boots",
    "Boots", "Poles", "Avalanche Safety",
}

RESULT_STATUS_ALIASES = {
    "FINISHER": "Finisher",
    "FINISHED": "Finisher",
    "FIN": "Finisher",
    "DNF": "DNF",
    "DNS": "DNS",
    "DSQ": "DSQ",
    "DQ": "DSQ",
    "DISQUALIFIED": "DSQ",
}


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


# Cerro Abajo stores one parent Event page, while each city is represented by
# its own Race rows.  Keep those city stops as first-class public events.
CERRO_ABAJO_STAGES = {
    "valparaiso": {"name": "Valparaíso", "date": "2026-02-15", "end_date": "2026-02-15", "location": "Valparaíso"},
    "genova": {"name": "Genova", "date": "2026-06-27", "end_date": "2026-06-28", "location": "Genova"},
    "stuttgart": {"name": "Stuttgart", "date": "2026-09-05", "end_date": "2026-09-06", "location": "Stuttgart"},
}


def cerro_abajo_stage_name(value):
    """Return the city stop encoded in a Cerro Abajo Race title."""
    tokens = [token for token in re.split(r"\s*[—–-]\s*", value or "") if token]
    if len(tokens) < 2 or "cerro" not in slugify(tokens[0]) or "abajo" not in slugify(tokens[0]):
        return None
    stage_key = slugify(tokens[1])
    return stage_key if stage_key in CERRO_ABAJO_STAGES else None


def rider_name_route_key(value: str) -> str:
    """Match stable public routes even when Notion stores LAST First."""
    return "-".join(sorted(part for part in slugify(value).split("-") if part))


ROUTE_SLUGS_BY_NAME = {
    rider_name_route_key(name): slug for slug, name in PRIORITY_PUBLIC_NAMES.items()
}


def page_id(value: str | None) -> str | None:
    if not value:
        return None
    match = re.search(r"([0-9a-f]{32})", value.replace("-", ""), re.I)
    if not match:
        return None
    raw = match.group(1).lower()
    return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"


class Notion:
    def __init__(self, token: str):
        self.token = token

    def request(self, method: str, path: str, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"{API_ROOT}{path}",
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Notion-Version": NOTION_VERSION,
                "Content-Type": "application/json",
                "User-Agent": "RidersFanatics-Preprod-Sync/1.0",
            },
        )
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=45) as response:
                    return json.load(response)
            except urllib.error.HTTPError as exc:
                if exc.code == 429 or exc.code >= 500:
                    delay = int(exc.headers.get("Retry-After", "0") or 0) or 2 ** attempt
                    time.sleep(min(delay, 30))
                    continue
                detail = exc.read().decode("utf-8", "replace")
                raise RuntimeError(f"Notion API {exc.code} for {path}: {detail}") from exc
            except urllib.error.URLError as exc:
                if attempt == 4:
                    raise RuntimeError(f"Notion API unavailable for {path}: {exc}") from exc
                time.sleep(2 ** attempt)
        raise RuntimeError(f"Notion API failed for {path}")

    def query(self, source_id: str):
        results, cursor = [], None
        while True:
            body = {"page_size": 100, "result_type": "page"}
            if cursor:
                body["start_cursor"] = cursor
            payload = self.request("POST", f"/data_sources/{source_id}/query", body)
            results.extend(item for item in payload.get("results", []) if not item.get("in_trash") and not item.get("archived"))
            if not payload.get("has_more"):
                return results
            cursor = payload.get("next_cursor")

    def retrieve_page(self, identifier: str):
        return self.request("GET", f"/pages/{identifier}")

    def query_database(self, database_id: str):
        """Query the first data source contained in a Notion database page."""
        payload = self.request("GET", f"/databases/{database_id}")
        sources = payload.get("data_sources") or []
        source_id = next((page_id(item.get("id")) for item in sources if page_id(item.get("id"))), None)
        if not source_id:
            raise RuntimeError(f"Notion database {database_id} does not expose a data source")
        return self.query(source_id)


def last_edited(*pages) -> str | None:
    """Latest Notion ``last_edited_time`` (ISO 8601, UTC) among the given pages."""
    stamps = [page.get("last_edited_time") for page in pages if isinstance(page, dict)]
    stamps = [stamp for stamp in stamps if isinstance(stamp, str) and stamp]
    return max(stamps) if stamps else None


def content_dates(pages, event_seasons, race_seasons):
    """Last Notion edit behind each rider page and each season, by Notion page id.

    Only used for the sitemap ``lastmod``: kept out of riders.json and
    competitions.json so that an edit which changes nothing on the site never
    changes the data hash compared by the deploy workflows.
    """
    riders = {}
    seasons = {}

    def bump(target, key, stamp):
        if key and stamp and stamp > target.get(key, ""):
            target[key] = stamp

    for item in pages["riders"]:
        bump(riders, page_id(item.get("id")), last_edited(item))
    equipment_by_id = {page_id(item.get("id")): item for item in pages["equipment"]}
    for item in pages["equipment_links"]:
        products = [equipment_by_id.get(product_id) for product_id in list_value(item, "Equipments")]
        stamp = last_edited(item, *products)
        for rider_id in list_value(item, "🚻 Riders"):
            bump(riders, rider_id, stamp)
    for item in pages.get("team_links") or []:
        for rider_id in list_value(item, "🚻 Riders", "Riders", "Rider"):
            bump(riders, rider_id, last_edited(item))
    for item in pages["seasons"]:
        bump(seasons, page_id(item.get("id")), last_edited(item))
    for item in pages["events"]:
        bump(seasons, event_seasons.get(page_id(item.get("id"))), last_edited(item))
    for item in pages["races"]:
        bump(seasons, race_seasons.get(page_id(item.get("id"))), last_edited(item))
    for item in pages["scoring"]:
        stamp = last_edited(item)
        for race_id in list_value(item, "🏁 Race"):
            bump(seasons, race_seasons.get(race_id), stamp)
        for rider_id in list_value(item, "🚻 Riders"):
            bump(riders, rider_id, stamp)
    return riders, seasons


def prop(page, name):
    return (page.get("properties") or {}).get(name) or {}


def rich_text(items) -> str:
    return "".join(item.get("plain_text") or "" for item in (items or [])).strip()


def property_value(item):
    """Decode a Notion property, including formula and rollup wrappers."""
    kind = item.get("type")
    raw = item.get(kind) if kind else None
    if kind in {"title", "rich_text"}:
        return rich_text(raw)
    if kind in {"number", "url", "email", "phone_number", "checkbox"}:
        return raw
    if kind in {"select", "status"}:
        return (raw or {}).get("name")
    if kind == "multi_select":
        return [entry.get("name") for entry in (raw or []) if entry.get("name")]
    if kind == "date":
        return (raw or {}).get("start")
    if kind == "relation":
        return [page_id(entry.get("id")) for entry in (raw or []) if page_id(entry.get("id"))]
    if kind in {"formula", "rollup"}:
        return property_value(raw or {})
    if kind == "array":
        decoded = []
        for entry in raw or []:
            entry_value = property_value(entry)
            if isinstance(entry_value, list):
                decoded.extend(entry_value)
            elif entry_value is not None:
                decoded.append(entry_value)
        return decoded
    return raw


def value(page, name):
    return property_value(prop(page, name))


def flattened_values(value_):
    """Yield scalar values from relation, multi-select, and rollup arrays."""
    if isinstance(value_, (list, tuple)):
        for entry in value_:
            yield from flattened_values(entry)
    elif value_ is not None:
        yield value_


def scalar_value(page, *names):
    """Return the first populated scalar across current and legacy fields."""
    for name in names:
        for candidate in flattened_values(value(page, name)):
            if candidate != "":
                return candidate
    return None


def list_value(page, *names):
    """Return a flattened list from the first populated matching field."""
    for name in names:
        candidates = [candidate for candidate in flattened_values(value(page, name)) if candidate != ""]
        if candidates:
            return candidates
    return []


def first_value(page, *names):
    """Return the first populated property across current and legacy names."""
    for name in names:
        result = value(page, name)
        if result not in (None, "", []):
            return result
    return None


def page_title(page, *preferred_names):
    """Return a database page title without depending on its visible label.

    Notion lets editors rename a title column at any time.  Relations keep the
    same page identifiers, so the exporter must not lose every team merely
    because ``Nom`` became ``Name`` (or received an emoji prefix).
    """
    for name in preferred_names:
        candidate = value(page, name)
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    for name, item in (page.get("properties") or {}).items():
        if item.get("type") != "title":
            continue
        candidate = value(page, name)
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def title_map(pages, *preferred_names):
    mapped = {}
    for item in pages:
        identifier = page_id(item.get("id"))
        title = page_title(item, *preferred_names)
        if identifier and title:
            mapped[identifier] = title
    return mapped


def season_sport_and_discipline(names):
    """Map the season's explicit Notion disciplines to the public sport fields."""
    cleaned = sorted({str(name).strip() for name in names if str(name).strip()})
    words = " ".join(cleaned).casefold().replace("-", " ").split()
    if "snowboard" in words:
        return "Snowboard", " / ".join(cleaned)
    if "ski" in words:
        return "Ski", " / ".join(cleaned)
    return "Mountain bike", " / ".join(cleaned) or "Downhill"


def equipment_link_scopes(season_ids, category, rider_disciplines,
                          primary_season_id, winter_season_ids,
                          has_primary_participation):
    """Keep untagged winter gear with its rider without leaking it into Summer."""
    if season_ids:
        return (primary_season_id in season_ids, bool(season_ids & winter_season_ids))
    winter_rider = any(
        season_sport_and_discipline([name])[0] in {"Ski", "Snowboard"}
        for name in rider_disciplines
    )
    winter_product = category in WINTER_EQUIPMENT_CATEGORIES
    return (
        has_primary_participation and not winter_product,
        winter_rider and winter_product,
    )


def related_ids(page, targets, *preferred_names):
    """Resolve relations by target page ids, even after a property rename."""
    ordered_names = list(preferred_names)
    ordered_names.extend(
        name for name, item in (page.get("properties") or {}).items()
        if item.get("type") == "relation" and name not in ordered_names
    )
    for name in ordered_names:
        candidate = list_value(page, name)
        matches = [identifier for identifier in candidate if identifier in targets]
        if matches:
            return matches
    return []


def relation_schema_names(pages, targets, *preferred_names):
    """Return rider relation properties that can represent a target database."""
    preferred = {slugify(name) for name in preferred_names}
    names = set()
    for page in pages:
        for name, item in (page.get("properties") or {}).items():
            if item.get("type") != "relation":
                continue
            identifiers = list_value(page, name)
            if slugify(name) in preferred or any(identifier in targets for identifier in identifiers):
                names.add(name)
    return sorted(names)


def team_season_assignments(link_pages, rider_ids, teams, seasons):
    """Expand Team Rider Link rows into season-scoped rider assignments."""
    assignments = {}
    incomplete_rows = 0
    complete_rows = 0
    for item in link_pages:
        team_ids = related_ids(item, teams, "👥 Team", "Team", "Teams")
        linked_riders = related_ids(item, rider_ids, "🚻 Riders", "Riders", "Rider")
        season_ids = related_ids(item, seasons, "☀️ Saison", "Saison", "Season")
        if not team_ids or not linked_riders or not season_ids:
            incomplete_rows += 1
            continue
        complete_rows += 1
        for rider_id in linked_riders:
            for season_id in season_ids:
                assignments.setdefault(rider_id, []).append({
                    "team": teams[team_ids[0]],
                    "season": seasons[season_id]["name"],
                })

    conflicts = 0
    for rows in assignments.values():
        season_teams = {}
        for row in rows:
            season_teams.setdefault(row["season"], set()).add(row["team"])
        conflicts += sum(len(names) > 1 for names in season_teams.values())
    return assignments, {
        "assignment_rows": len(link_pages),
        "complete_rows": complete_rows,
        "incomplete_rows": incomplete_rows,
        "assignments": sum(len(rows) for rows in assignments.values()),
        "riders_with_team": len(assignments),
        "conflicts": conflicts,
    }


def instagram_handle(url: str | None) -> str | None:
    if not url:
        return None
    candidate = url.strip()
    if "://" in candidate or candidate.lower().startswith(("instagram.com/", "www.instagram.com/")):
        parsed = urllib.parse.urlparse(candidate if "://" in candidate else "https://" + candidate)
        if parsed.scheme not in ("http", "https") or parsed.hostname not in ("instagram.com", "www.instagram.com"):
            return None
        parts = parsed.path.strip("/").split("/")
        if len(parts) != 1 or parts[0].lower() in ("p", "reel", "reels", "stories", "explore", "accounts"):
            return None
        candidate = parts[0]
    candidate = candidate.lstrip("@")
    # Instagram usernames contain only letters, numbers, periods and
    # underscores. Reject domains and editorial placeholders instead of
    # publishing a confidently broken instagram.com URL.
    looks_like_domain = candidate.casefold().startswith("www.") or bool(
        re.search(r"\.(?:com|net|org|io|co|fr)$", candidate, re.I)
    )
    if not looks_like_domain and re.fullmatch(r"[A-Za-z0-9._]{1,30}", candidate or ""):
        return "@" + candidate
    return None


def season_short_name(name: str) -> str:
    """Remove a terminal season year and its separator from menu labels."""
    return re.sub(r"\s*(?:[-–—/|·]\s*)?20\d{2}\s*$", "", name or "").strip()


def season_edition_count(page) -> int | None:
    """Read an edition count regardless of the exact French/English label."""
    for name in (page.get("properties") or {}):
        normalized = slugify(name)
        if "edition" not in normalized:
            continue
        count = safe_int(scalar_value(page, name))
        if count is not None and count > 0:
            return count
    return None


def display_rider_name(value_: str | None) -> str:
    """Convert Notion's common ``SURNAME Firstname`` format for public pages.

    The source title remains authoritative and the public route is kept stable;
    this only normalizes the human-readable name used in headings and metadata.
    """
    raw = " ".join((value_ or "").split())
    tokens = raw.split()
    if len(tokens) < 2:
        return raw

    def is_upper_name_token(token):
        letters = "".join(character for character in token if character.isalpha())
        return bool(letters) and letters == letters.upper()

    leading_surname = 0
    for token in tokens:
        if not is_upper_name_token(token):
            break
        leading_surname += 1
    if not leading_surname or leading_surname == len(tokens):
        return raw

    surname = " ".join(token.title() for token in tokens[:leading_surname])
    surname = surname.replace("O' ", "O'")
    given_names = " ".join(tokens[leading_surname:])
    return f"{given_names} {surname}".strip()


def safe_int(value_):
    try:
        return int(float(value_))
    except (TypeError, ValueError):
        return None


def normalize_result_status(value_) -> str | None:
    """Return the canonical race status stored by the public data contract."""
    if value_ is None:
        return None
    normalized = re.sub(r"[^A-Z]+", "", str(value_).upper())
    return RESULT_STATUS_ALIASES.get(normalized)


def scoring_status(item, place: int | None = None) -> str | None:
    """Read an explicit status, or infer a finisher from a place/time value.

    The current Notion database stores statuses in ``Time``. Supporting common
    dedicated property names keeps the exporter compatible with a later schema
    cleanup without requiring a simultaneous site migration.
    """
    explicit = scalar_value(item, "Status", "Result", "Résultat")
    time_value = scalar_value(item, "Time")
    status = normalize_result_status(explicit) or normalize_result_status(time_value)
    if status:
        return status
    if place is not None:
        return "Finisher"
    if isinstance(time_value, str) and re.fullmatch(r"\d{1,2}:\d{2}(?:\.\d+)?", time_value.strip()):
        return "Finisher"
    return None


def scoring_counts_as_participation(phase: str | None, status: str | None) -> bool:
    """DNS is never a participation; DNF and DSQ still count as starts."""
    return status != "DNS"


def ordinal(number: int | None) -> str | None:
    if number is None:
        return None
    suffix = "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def age_from_birth(birth: str | None) -> int | None:
    if not birth:
        return None
    try:
        born = dt.date.fromisoformat(birth[:10])
    except ValueError:
        return None
    today = dt.date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def display_birth(birth: str | None) -> str | None:
    if not birth:
        return None
    try:
        return dt.date.fromisoformat(birth[:10]).strftime("%d %b %Y").lstrip("0")
    except ValueError:
        return birth


def competition_id(name: str) -> str:
    """Keep established season URLs stable when Notion titles gain a year."""
    slug = slugify(name)
    return {
        "uci-world-series-2026": "uci-mtb-world-cup-dh-2026",
        "project-17-2026": "project-17",
        "beyondgravity-2026": "beyondgravity",
    }.get(slug, slug)


def is_bike_event(name: str) -> bool:
    """A bike stage by its name ("Natural selection Bike - 2027") or link (".../nst-bike")."""
    words = re.sub(r"[^a-z0-9]+", " ", (name or "").casefold()).split()
    return bool({"bike", "mtb", "vtt"} & set(words))


def is_downhill_discipline(name) -> bool:
    words = re.sub(r"[^a-z0-9]+", " ", (name or "").casefold()).split()
    return "downhill" in words


def bike_series_name(name: str) -> str:
    """"Natural selection - 2027" -> "Natural selection Bike - 2027"."""
    base, separator, year = name.rpartition(" - ")
    return f"{base} Bike - {year}" if separator else f"{name} Bike"


def competition_year(name: str, event_records: list[dict]) -> int:
    """Use the event year when a Notion season name does not include one."""
    event_years = sorted({
        int(event["date"][:4]) for event in event_records
        if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", (event.get("date") or "")[:10])
    })
    # BeyondGravity's dated race is in 2027 even though its Notion title says
    # 2026. Keep the existing public season label aligned with the event date.
    if slugify(name) == "beyondgravity-2026" and len(event_years) == 1:
        return event_years[0]
    year_match = re.search(r"\b(20\d{2})\b", name)
    if year_match:
        return int(year_match.group(1))
    return event_years[0] if event_years else 2026


def event_location(page) -> str:
    """Read a plain-text event location without exposing relation identifiers."""
    candidate = scalar_value(page, "Location", "Lieu", "location")
    return candidate.strip() if isinstance(candidate, str) else ""


def export(client: Notion):
    pages = {name: client.query(source_id) for name, source_id in DATA_SOURCES.items()}
    team_links_accessible = True
    team_links_unavailable_reason = None
    try:
        pages["team_links"] = client.query_database(TEAM_RIDER_LINK_DATABASE_ID)
    except RuntimeError as exc:
        # A newly-created database is not visible to an integration until the
        # user explicitly shares it. Keep every established Notion source
        # updating while Data Health reports the missing read permission.
        if "404" not in str(exc) and "object_not_found" not in str(exc):
            raise
        pages["team_links"] = []
        team_links_accessible = False
        team_links_unavailable_reason = "database_not_shared_with_integration"
    disciplines = title_map(pages["disciplines"], "Nom", "Name")
    seasons = {}
    event_seasons = {}
    for item in pages["seasons"]:
        identifier = page_id(item.get("id"))
        name = scalar_value(item, "Nom") or ""
        event_ids = list_value(item, "🏆 Event ")
        discipline_names = [
            disciplines[discipline_id]
            for discipline_id in related_ids(item, disciplines, "Discipline", "Disciplines", "Sport")
        ]
        # Keep announced competitions even before their Event relations are
        # populated. Winter series are often created in Notion before their
        # individual stages, and the public competition directory must still
        # expose those series as upcoming entries.
        if not season_is_publishable(identifier, name):
            continue
        seasons[identifier] = {
            "name": name,
            "event_ids": event_ids,
            "instagram": instagram_handle(scalar_value(item, "Instagram")),
            "edition_count": season_edition_count(item),
            "disciplines": discipline_names,
        }
        for event_id in event_ids:
            event_seasons.setdefault(event_id, identifier)
    if not seasons:
        raise RuntimeError("No identifiable Notion season was found")

    teams = title_map(pages["teams"], "Nom", "Name", "Team")
    countries = title_map(pages["countries"], "Name")
    brands = title_map(pages["brands"], "Name")
    if pages["teams"] and not teams:
        raise RuntimeError("The Notion Teams database was queried but no title property could be resolved")
    rider_ids = {page_id(item.get("id")) for item in pages["riders"] if page_id(item.get("id"))}
    team_history_by_rider, team_link_health = team_season_assignments(
        pages["team_links"], rider_ids, teams, seasons
    )
    # A Race can be the only reliable link between a Notion Event and its
    # season (especially for multi-stage Red Bull series). Resolve that link
    # before building the catalog so those stages are not silently dropped.
    for race_page in pages["races"]:
        race_event_ids = list_value(race_page, "🏆 Event ")
        race_season_ids = related_ids(
            race_page, seasons, "Season", "Saison", "Competition", "🏆 Season", "🏆 Competition"
        )
        if not race_season_ids:
            continue
        for event_id in race_event_ids:
            event_seasons.setdefault(event_id, race_season_ids[0])

    events = {
        page_id(item.get("id")): {
            "name": scalar_value(item, "Name competition"),
            "date": scalar_value(item, "Date") or "9999-12-31",
            "end_date": scalar_value(item, "Date end", "End date") or "",
            "location": event_location(item),
            "instagram": instagram_handle(scalar_value(item, "Instagram")),
        }
        for item in pages["events"] if page_id(item.get("id")) in event_seasons
    }

    # Bike stages of a winter season: named "... Bike ..." or linking to a bike page
    # (Natural Selection's Super Session points to naturalselectiontour.com/nst-bike).
    # Each event's sport comes from its own "Discipline" relation (the Discipline
    # table's "Sélectionner": Bike / Ski / Snowboard). Events not yet tagged fall
    # back to their name or link ("... Bike ...", ".../nst-bike").
    discipline_kinds = {
        page_id(item.get("id")): (scalar_value(item, "Sélectionner") or "").strip().casefold()
        for item in pages["disciplines"]
    }

    def event_is_bike(item):
        kinds = {discipline_kinds.get(identifier) for identifier in list_value(item, "Discipline", "Disciplines")}
        kinds.discard(None)
        kinds.discard("")
        if kinds:
            return "bike" in kinds
        return (is_bike_event(scalar_value(item, "Name competition") or "")
                or is_bike_event(scalar_value(item, "Link") or ""))

    bike_event_ids = {
        page_id(item.get("id"))
        for item in pages["events"]
        if page_id(item.get("id")) in events and event_is_bike(item)
    }

    # Cerro Abajo has one parent Event relation for three city stops.  The
    # Race titles are the authoritative stage names, so expose one synthetic
    # event record per city while leaving the Notion source read-only.
    race_stage_ids = {}
    for race_page in pages["races"]:
        race_id = page_id(race_page.get("id"))
        race_name = scalar_value(race_page, "Name") or ""
        stage_key = cerro_abajo_stage_name(race_name)
        if not race_id or not stage_key:
            continue
        base_event_id = next((identifier for identifier in list_value(race_page, "🏆 Event ") if identifier in events), None)
        if not base_event_id or not events[base_event_id]["name"].casefold().startswith("cerroabajo"):
            continue
        stage_id = f"{base_event_id}:{stage_key}"
        race_stage_ids[race_id] = stage_id
        stage = CERRO_ABAJO_STAGES[stage_key]
        events.setdefault(stage_id, {
            "name": stage["name"],
            "date": stage["date"],
            "end_date": stage["end_date"],
            "location": stage["location"],
            "instagram": events[base_event_id].get("instagram"),
        })
        event_seasons.setdefault(stage_id, event_seasons.get(base_event_id))

    competition_catalog = {"organizations": [], "series": []}
    ordered_seasons = sorted(
        seasons.items(),
        key=lambda entry: (not entry[1]["name"].lower().startswith("uci"), entry[1]["name"].lower()),
    )
    for identifier, season in ordered_seasons:
        stage_parent_ids = {
            stage_id.split(":", 1)[0]
            for stage_id in event_seasons
            if event_seasons.get(stage_id) == identifier and ":" in stage_id
        }
        season_event_ids = list(dict.fromkeys(
            list(season["event_ids"])
            + [event_id for event_id, season_id in event_seasons.items() if season_id == identifier]
        ))
        # The parent Event is a Notion bookkeeping row when its races already
        # provide the individual Cerro Abajo city stages.
        season_event_ids = [event_id for event_id in season_event_ids if event_id not in stage_parent_ids]
        event_records = [events[event_id] for event_id in season_event_ids if event_id in events]
        sport, discipline = season_sport_and_discipline(season.get("disciplines") or [])
        # A winter season can also hold a bike event (Natural Selection: Bike, Ski,
        # Snowboard). The site files a competition under Summer or Winter as a whole,
        # so the bike events become their own Summer series next to the winter one.
        bike_ids = [event_id for event_id in season_event_ids if event_id in events and event_id in bike_event_ids]
        bike_records = [events[event_id] for event_id in bike_ids]
        if sport in {"Ski", "Snowboard"} and bike_records:
            event_records = [events[event_id] for event_id in season_event_ids
                             if event_id in events and event_id not in bike_event_ids]
            bike_name = bike_series_name(season["name"])
            competition_catalog["series"].append({
                "id": competition_id(bike_name),
                "name": bike_name,
                "short_name": season_short_name(bike_name),
                "sport": "Mountain bike",
                "discipline": "Freeride",
                "season": competition_year(season["name"], bike_records),
                "status": "published",
                "notion_page_id": identifier,
                "logo_key": competition_id(season["name"]),
                "instagram": season.get("instagram"),
                "edition_count": season.get("edition_count"),
                "events": sorted(bike_records, key=lambda event: (event["date"], event["name"])),
            })
        competition_catalog["series"].append({
            "id": competition_id(season["name"]),
            "name": season["name"],
            "short_name": season_short_name(season["name"]),
            "sport": sport,
            "discipline": discipline,
            "season": competition_year(season["name"], event_records),
            "status": "published",
            "notion_page_id": identifier,
            "instagram": season.get("instagram"),
            "edition_count": season.get("edition_count"),
            "events": sorted(event_records, key=lambda event: (event["date"], event["name"])),
        })

    # The Race table replaced its "Type" select with a "Discipline" relation to
    # the Discipline table ("Bike Downhill"). Accept either, so an older
    # snapshot and the current schema both keep their downhill races.
    def race_is_downhill(item):
        if scalar_value(item, "Type") == "Downhill":
            return True
        return any(
            is_downhill_discipline(disciplines.get(identifier))
            for identifier in list_value(item, "Discipline", "Disciplines")
        )

    races = {}
    for item in pages["races"]:
        race_id = page_id(item.get("id"))
        event_ids = list_value(item, "🏆 Event ")
        base_event_id = next((identifier for identifier in event_ids if identifier in events), None)
        event_id = race_stage_ids.get(race_id, base_event_id)
        season_id = event_seasons.get(event_id) or event_seasons.get(base_event_id)
        # The Race database now exposes explicit English property names. Keep
        # the former names as a fallback so an older snapshot still exports.
        phase = scalar_value(item, "Stage", "Sélectionner")
        if season_id and race_is_downhill(item):
            races[page_id(item.get("id"))] = {
                "event": events[event_id]["name"],
                "date": events[event_id]["date"],
                "gender": scalar_value(item, "Gender", "Sélectionner 1"),
                "phase": phase,
                "competition": seasons[season_id]["name"],
            }

    # Season of every race (downhill or not), for the sitemap lastmod only.
    race_seasons = {}
    for item in pages["races"]:
        race_id = page_id(item.get("id"))
        event_ids = list_value(item, "🏆 Event ")
        base_event_id = next((identifier for identifier in event_ids if identifier in events), None)
        event_id = race_stage_ids.get(race_id, base_event_id)
        season_id = event_seasons.get(event_id) or event_seasons.get(base_event_id)
        if race_id and season_id:
            race_seasons[race_id] = season_id

    # Participation is independent from a timed/point-scoring result. This is
    # especially important for invitational seasons whose entry list can be
    # complete in Notion before timing and placings are published.
    participations_by_rider = {}
    for item in pages["scoring"]:
        rider_ids = list_value(item, "🚻 Riders")
        race_ids = list_value(item, "🏁 Race")
        race = races.get(race_ids[0]) if race_ids else None
        if race is None:
            continue
        place = safe_int(scalar_value(item, "Place"))
        # DNS never counts as participation, including during qualifying.
        # DNF and DSQ remain starts even when no time was recorded.
        if not scoring_counts_as_participation(race["phase"], scoring_status(item, place)):
            continue
        for rider_id in rider_ids:
            participations_by_rider.setdefault(rider_id, set()).add(race["competition"])

    # Notion stores final and qualifying points on separate Scoring rows.  The
    # public site expects one row per rider and event, so combine both point
    # awards while keeping the final placing as the displayed race result.
    combined_results = {}
    for item in pages["scoring"]:
        rider_ids = list_value(item, "🚻 Riders")
        race_ids = list_value(item, "🏁 Race")
        rider_id = rider_ids[0] if rider_ids else None
        race_id = race_ids[0] if race_ids else None
        points = safe_int(scalar_value(item, "points"))
        place = safe_int(scalar_value(item, "Place"))
        status = scoring_status(item, place)
        raw_time = scalar_value(item, "Time")
        race_time = (raw_time.strip() if isinstance(raw_time, str)
                     and normalize_result_status(raw_time) is None and raw_time.strip()
                     else None)
        race = races.get(race_id)
        has_points = points is not None and points >= 1
        # Invitational Red Bull races publish an official finishing order but
        # do not necessarily award championship points. Keep those placings so
        # their event result page is not empty. UCI remains points-gated.
        has_invitational_place = (
            place is not None
            and race is not None
            and not race["competition"].casefold().startswith("uci")
        )
        valid_phase = race is not None and race["phase"] in {"Final", "Qualifier"}
        has_recorded_result = status is not None or place is not None
        if rider_id and valid_phase and (has_points or has_invitational_place or has_recorded_result):
            key = (rider_id, race["competition"], race["event"], race["gender"])
            year_match = re.search(r"\b(20\d{2})\b", race["competition"])
            result = combined_results.setdefault(key, {
                "year": int(year_match.group(1)) if year_match else 2026,
                "event": race["event"],
                "category": race["competition"],
                "result": None,
                "status": None,
                "time": None,
                "participated": False,
                "place": None,
                "points": 0,
                "stages": {},
                "_event_date": race["date"],
                "_has_final": False,
                "_has_points": False,
            })
            if has_points:
                result["points"] += points
                result["_has_points"] = True
            if scoring_counts_as_participation(race["phase"], status):
                result["participated"] = True

            # Keep the two point awards available to event pages. The
            # top-level fields remain the combined event result used by the
            # season standings, while ``stages`` exposes the exact Qualifier
            # and Final allocation without changing the public totals.
            stage = result["stages"].setdefault(race["phase"], {
                "result": None,
                "status": None,
                "time": None,
                "participated": False,
                "place": None,
                "points": None,
            })
            if has_points:
                stage["points"] = (stage.get("points") or 0) + points
            if scoring_counts_as_participation(race["phase"], status):
                stage["participated"] = True
            stage["place"] = place
            stage["status"] = status
            stage["time"] = race_time
            stage["result"] = ordinal(place) if place is not None else status

            if race["phase"] == "Final":
                result["place"] = place
                result["status"] = status
                result["time"] = race_time
                result["result"] = ordinal(place) if place is not None else status
                result["_has_final"] = True
            elif not result["_has_final"]:
                result["place"] = place
                result["status"] = status
                result["time"] = race_time
                qualifier_result = ordinal(place) if place is not None else status
                result["result"] = f"Q1 {qualifier_result}" if qualifier_result else "Q1"

    result_rows = {}
    for (rider_id, _competition, _event, _gender), result in combined_results.items():
        result.pop("_has_final", None)
        if not result.pop("_has_points", False):
            result["points"] = None
        result_rows.setdefault(rider_id, []).append(result)

    equipment = {}
    for item in pages["equipment"]:
        equipment[page_id(item.get("id"))] = {
            "category": CATEGORY_MAP.get(scalar_value(item, "Type")),
            "brand": next((brands.get(identifier) for identifier in list_value(item, "Brand") if brands.get(identifier)), ""),
            "model_detail": scalar_value(item, "Product") or "",
            "affiliate_link": scalar_value(item, "Link"),
            "amazon_link": None,
        }

    equipment_by_rider = {}
    winter_equipment_by_rider = {}
    primary_season_id = page_id(os.environ.get("NOTION_SEASON_PAGE_ID", PRIMARY_SEASON_PAGE_ID))
    winter_season_ids = {
        season_id for season_id, season in seasons.items()
        if season_sport_and_discipline(season.get("disciplines") or [])[0] in {"Ski", "Snowboard"}
    }
    rider_disciplines_by_id = {
        page_id(item.get("id")): [
            disciplines[identifier]
            for identifier in list_value(item, "Discipline")
            if identifier in disciplines
        ]
        for item in pages["riders"]
    }
    for item in pages["equipment_links"]:
        season_ids = set(list_value(item, "☀️ Saison"))
        if season_ids and primary_season_id not in season_ids and not season_ids & winter_season_ids:
            continue
        rider_ids = list_value(item, "🚻 Riders")
        product_ids = list_value(item, "Equipments")
        for rider_id in rider_ids:
            for product_id in product_ids:
                product = equipment.get(product_id)
                if product and product.get("category") and (product.get("brand") or product.get("model_detail")):
                    is_primary_link, is_winter_link = equipment_link_scopes(
                        season_ids,
                        product["category"],
                        rider_disciplines_by_id.get(rider_id, []),
                        primary_season_id,
                        winter_season_ids,
                        rider_id in result_rows or rider_id in participations_by_rider,
                    )
                    normalized = dict(product)
                    normalized["brand_model"] = ";".join(part for part in (normalized["brand"], normalized["model_detail"]) if part)
                    if is_primary_link:
                        equipment_by_rider.setdefault(rider_id, []).append(normalized)
                    if is_winter_link:
                        winter_equipment_by_rider.setdefault(rider_id, []).append(normalized)

    riders = []
    rider_slugs = {}
    for item in pages["riders"]:
        identifier = page_id(item.get("id"))
        name = scalar_value(item, "First Name") or ""
        handle = instagram_handle(scalar_value(item, "Instagram"))
        birth = scalar_value(item, "Date of Birth")
        team_history = team_history_by_rider.get(identifier, [])
        primary_season_name = (seasons.get(primary_season_id) or {}).get("name")
        primary_teams = sorted({
            row["team"] for row in team_history if row.get("season") == primary_season_name
        })
        team = primary_teams[0] if len(primary_teams) == 1 else None
        # The live Notion relation is named ``country``. Keep aliases only for
        # harmless schema renames; every value still comes from Notion.
        country_ids = list_value(item, "country", "Country", "counrty")
        country = next((countries.get(country_id) for country_id in country_ids if countries.get(country_id)), None)
        gender = scalar_value(item, "Gender")
        discipline_ids = list_value(item, "Discipline")
        rider_disciplines = sorted({
            disciplines[discipline_id]
            for discipline_id in discipline_ids
            if disciplines.get(discipline_id)
        })
        season_memberships = sorted({
            seasons[season_id]["name"]
            for season_id in related_ids(
                item, seasons, "☀️ Saison", "Saison", "Season", "Seasons"
            )
            if season_id in seasons
        })
        raw_name = name.strip()
        route_handle = (handle or "").lower().lstrip("@")
        public_slug = (
            ROUTE_SLUGS_BY_HANDLE.get(route_handle)
            or ROUTE_SLUGS_BY_NAME.get(rider_name_route_key(raw_name))
            or slugify(raw_name)
        )
        display_name = PRIORITY_PUBLIC_NAMES.get(public_slug, display_rider_name(raw_name))
        if not display_name:
            continue
        history = sorted(result_rows.get(identifier, []), key=lambda row: (row["_event_date"], row["event"]))
        for result in history:
            result.pop("_event_date", None)
        rider = {
            "name": display_name,
            "first_name": display_name.split()[0] if display_name else "",
            "last_name": " ".join(display_name.split()[1:]) if display_name else "",
            "display_name": display_name,
            # Preserve established public URLs without importing any profile
            # content from the former Google Sheet. New riders still receive a
            # deterministic slug generated exclusively from their Notion name.
            "slug": public_slug,
            "gender_category": "Women Elite" if gender == "Women" else "Men Elite",
            # Keep every Notion discipline in the snapshot. The current site
            # build selects Bike Downhill without discarding future sports.
            "disciplines": rider_disciplines,
            "discipline": rider_disciplines[0] if rider_disciplines else "",
            "country": country,
            "hometown": scalar_value(item, "Hometown"),
            "date_of_birth": display_birth(birth),
            "age": age_from_birth(birth) if birth else None,
            "instagram": handle,
            "team": team,
            "team_history": sorted(team_history, key=lambda row: (row["season"], row["team"])),
            "bio": scalar_value(item, "Biographie et principaux résultats") or "",
            "competition_history": history,
            "competition_participation": sorted(participations_by_rider.get(identifier, set())),
            # A season membership means registered/associated, not started.
            # DNS logic remains exclusively in competition_participation.
            "competition_memberships": season_memberships,
            "equipment": equipment_by_rider.get(identifier, []),
            "winter_equipment": winter_equipment_by_rider.get(identifier, []),
            "season": 2026,
        }
        frame = next((part for part in rider["equipment"] if part.get("category") == "Frame"), None)
        if frame:
            rider["bike"] = {"brand": frame.get("brand") or "", "model": frame.get("model_detail") or ""}
        rider_slugs[identifier] = public_slug
        riders.append(rider)

    # Imports can leave two Notion rider pages for the same athlete (usually an
    # established profile plus a result-import profile sharing the same
    # Instagram handle).  Both resolve to the same public slug, so consolidate
    # their season history instead of either publishing a duplicate profile or
    # aborting the whole preproduction refresh.
    riders_by_slug = {}
    for rider in riders:
        slug = rider.get("slug")
        if slug not in riders_by_slug:
            riders_by_slug[slug] = rider
            continue
        current = riders_by_slug[slug]
        histories = {}
        for row in current.get("competition_history", []) + rider.get("competition_history", []):
            key = (row.get("year"), row.get("category"), row.get("event"))
            previous = histories.get(key)
            if previous is None or (row.get("points") or 0) > (previous.get("points") or 0):
                histories[key] = row
        current["competition_history"] = sorted(
            histories.values(), key=lambda row: (row.get("year") or 0, row.get("event") or "")
        )
        current["competition_participation"] = sorted(set(
            current.get("competition_participation", []) + rider.get("competition_participation", [])
        ))
        current["competition_memberships"] = sorted(set(
            current.get("competition_memberships", []) + rider.get("competition_memberships", [])
        ))
        merged_disciplines = sorted(set(
            (current.get("disciplines") or []) + (rider.get("disciplines") or [])
        ))
        current["disciplines"] = merged_disciplines
        current["discipline"] = merged_disciplines[0] if merged_disciplines else ""
        team_history_rows = {
            (row.get("season"), row.get("team")): row
            for row in current.get("team_history", []) + rider.get("team_history", [])
        }
        current["team_history"] = sorted(
            team_history_rows.values(), key=lambda row: (row.get("season") or "", row.get("team") or "")
        )
        equipment_rows = {}
        for part in current.get("equipment", []) + rider.get("equipment", []):
            key = (part.get("category"), part.get("brand"), part.get("model_detail"))
            equipment_rows.setdefault(key, part)
        current["equipment"] = list(equipment_rows.values())
        winter_equipment_rows = {}
        for part in current.get("winter_equipment", []) + rider.get("winter_equipment", []):
            key = (part.get("category"), part.get("brand"), part.get("model_detail"))
            winter_equipment_rows.setdefault(key, part)
        current["winter_equipment"] = list(winter_equipment_rows.values())
        for field in ("team", "country", "instagram", "hometown", "date_of_birth", "bio"):
            if not current.get(field) and rider.get(field):
                current[field] = rider[field]
    riders = list(riders_by_slug.values())

    if not riders:
        raise RuntimeError("No rider was exported from the Notion Riders database")
    minimum_riders = int(os.environ.get("NOTION_MIN_RIDERS", "40"))
    if len(riders) < minimum_riders:
        raise RuntimeError(f"Only {len(riders)} riders were exported; safety minimum is {minimum_riders}")
    categories = {rider.get("gender_category") for rider in riders}
    if not {"Men Elite", "Women Elite"}.issubset(categories):
        raise RuntimeError("Both Men Elite and Women Elite must be present")
    slugs = [rider.get("slug") for rider in riders]
    if len(slugs) != len(set(slugs)):
        raise RuntimeError("Duplicate rider slugs were generated")
    mapped_team_count = sum(bool(rider.get("team_history")) for rider in riders)
    riders.sort(key=lambda rider: (
        rider.get("gender_category") or "",
        -sum((row.get("points") or 0) for row in rider["competition_history"]),
        rider["display_name"],
    ))
    team_assignments = {
        "teams_catalogued": len(teams),
        "riders_with_team": mapped_team_count,
        "relation_available": team_links_accessible,
        "relation_properties": ["👥 Team", "🚻 Riders", "☀️ Saison"],
        "unavailable_reason": team_links_unavailable_reason,
        **team_link_health,
    }
    rider_edits, season_edits = content_dates(pages, event_seasons, race_seasons)
    updated_at = {"riders": {}, "competitions": {}}
    for identifier, slug in rider_slugs.items():
        stamp = rider_edits.get(identifier)
        if stamp and stamp > updated_at["riders"].get(slug, ""):
            updated_at["riders"][slug] = stamp
    for series in competition_catalog["series"]:
        stamp = season_edits.get(series.get("notion_page_id"))
        if stamp:
            updated_at["competitions"][series["id"]] = stamp
    return (
        riders,
        competition_catalog,
        {name: len(items) for name, items in pages.items()},
        team_assignments,
        updated_at,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "notion" / "riders.json")
    parser.add_argument("--competitions-output", type=Path, default=ROOT / "data" / "notion" / "competitions.json")
    parser.add_argument("--metadata", type=Path, default=ROOT / "data" / "notion" / "sync-metadata.json")
    # Last Notion edit per rider and competition (sitemap lastmod). A separate file:
    # riders.json and competitions.json stay byte-identical when nothing visible changed.
    parser.add_argument("--updated-at", type=Path, default=ROOT / "data" / "notion" / "updated-at.json")
    args = parser.parse_args()
    token = os.environ.get("NOTION_TOKEN", "").strip()
    if not token:
        raise SystemExit("NOTION_TOKEN is required")

    riders, competitions, counts, team_assignments, updated_at = export(Notion(token))
    serialized = json.dumps(riders, ensure_ascii=False, indent=2) + "\n"
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.competitions_output.parent.mkdir(parents=True, exist_ok=True)
    args.metadata.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(serialized, encoding="utf-8")
    args.competitions_output.write_text(
        json.dumps(competitions, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    args.updated_at.parent.mkdir(parents=True, exist_ok=True)
    args.updated_at.write_text(json.dumps(updated_at, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.metadata.write_text(json.dumps({
        "source": "notion-read-only",
        "profile_data_source": "notion-only",
        "image_source": "google-drive-only",
        "notion_api_version": NOTION_VERSION,
        "season_data_source_id": DATA_SOURCES["seasons"],
        "seasons": len(competitions["series"]),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "sha256": digest,
        "riders": len(riders),
        "queried_pages": counts,
        "team_assignments": team_assignments,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Notion snapshot ready: {len(riders)} riders, {len(competitions['series'])} seasons, sha256={digest}")
    print(
        "Notion team links: "
        f"available={team_assignments.get('relation_available')} "
        f"rows={team_assignments.get('assignment_rows', 0)} "
        f"complete={team_assignments.get('complete_rows', 0)} "
        f"riders_with_team={team_assignments.get('riders_with_team', 0)} "
        f"conflicts={team_assignments.get('conflicts', 0)}"
    )
    if not team_assignments.get("relation_available"):
        print("::warning::Notion Team Rider Link database is not shared with the integration: riders have no team.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        traceback.print_exc()
        print(f"Notion export failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
