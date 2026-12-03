#!/usr/bin/env python3
"""
RidersFanatics static site generator.

Reads data/riders.json and generates:
  - index.html               (rider directory, filterable grid)
  - riders/{slug}.html        (one detail page per rider)

Re-run this script any time data/riders.json is updated (new photos,
affiliate links, bios, results) — it fully regenerates the site.

Photos: drop a file named assets/img/riders/{slug}.jpg (or .png/.webp)
and it will automatically be picked up on next build, replacing the
placeholder initials avatar. No code changes needed.

Affiliate links: fill the "affiliate_link" field on any equipment item
in data/riders.json and rebuild — the "Shop" button will link there
instead of "#".
"""
import base64
import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from urllib.parse import quote

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_SOURCE = os.environ.get("RF_DATA_SOURCE", "google").strip().lower()
if DATA_SOURCE not in {"google", "notion"}:
    raise RuntimeError("RF_DATA_SOURCE must be 'google' or 'notion'")
_configured_data_path = os.environ.get("RF_DATA_PATH", os.path.join("data", "riders.json"))
DATA_PATH = (
    _configured_data_path
    if os.path.isabs(_configured_data_path)
    else os.path.join(ROOT, _configured_data_path)
)
SYNC_METADATA_PATH = os.environ.get(
    "RF_SYNC_METADATA_PATH",
    os.path.join(os.path.dirname(DATA_PATH), "sync-metadata.json"),
)
RIDERS_DIR = os.path.join(ROOT, "riders")
EQUIPMENT_DIR = os.path.join(ROOT, "equipment")
COMPETITIONS_DIR = os.path.join(ROOT, "competitions")
TEAMS_DIR = os.path.join(ROOT, "teams")
IMG_DIR = os.path.join(ROOT, "assets", "img", "riders")
DRIVE_RIDER_IMG_DIR = os.path.join(ROOT, "assets", "img", "riders-drive")
ACTION_IMG_DIR = os.path.join(ROOT, "assets", "img", "riders-action")
EQUIP_IMG_DIR = os.path.join(ROOT, "assets", "img", "equipment")
BRAND_IMG_DIR = os.path.join(ROOT, "assets", "img", "brands")
COMPETITION_IMG_DIR = os.path.join(ROOT, "assets", "img", "competitions")
REVEAL_IMG_DIR = os.path.join(EQUIP_IMG_DIR, "reveal")
CONTRIBUTION_FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSd-knDSwFdeEsrlA8VP9EwVw4HVhla7TMgQzWm55J6RGhb7fg/viewform"
CONTRIBUTION_RIDER_ENTRY = "1833999901"  # Verified against the published form.
with open(os.path.join(ROOT, "data", "contribution-form-riders.json"), encoding="utf-8") as form_riders_file:
    CONTRIBUTION_FORM_RIDERS = json.load(form_riders_file)

SITE_NAME = "RidersFanatics"
RANDOM_RIDER_EQUIPMENT_CHANCE = 0.75
BUILD_ENV = os.environ.get("RF_BUILD_ENV", "production").strip().lower()
if BUILD_ENV not in {"production", "preprod"}:
    raise RuntimeError("RF_BUILD_ENV must be 'production' or 'preprod'")
IS_PREPROD = BUILD_ENV == "preprod"
WINTER_ENABLED = IS_PREPROD or os.environ.get("RF_ENABLE_WINTER", "1") == "1"
SITE_URL = os.environ.get(
    "RF_SITE_URL",
    "https://preprod.ridersfanatics.com" if IS_PREPROD else "https://ridersfanatics.com",
).rstrip("/")
def site_update_values(metadata_path=SYNC_METADATA_PATH):
    """Return ISO, compact and long dates for the validated data snapshot.

    Notion writes ``generated_at`` beside the exported riders. Drive-only
    builds restore that same validated snapshot, so the displayed date remains
    tied to the data rather than to a deployment or a hard-coded release date.
    """
    fallback = ("2026-09-09", "9 Sep 2026", "9 September 2026")
    try:
        with open(metadata_path, encoding="utf-8") as metadata_source:
            generated_at = json.load(metadata_source).get("generated_at")
        if not generated_at:
            return fallback
        parsed = dt.datetime.fromisoformat(str(generated_at).replace("Z", "+00:00"))
        month_short = (
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        )[parsed.month - 1]
        month_long = (
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        )[parsed.month - 1]
        return (
            parsed.date().isoformat(),
            f"{parsed.day} {month_short} {parsed.year}",
            f"{parsed.day} {month_long} {parsed.year}",
        )
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return fallback


SITE_UPDATED, SITE_UPDATED_LABEL, SITE_UPDATED_LONG = site_update_values()
CONTACT_EMAIL = "contact@ridersfanatics.com"
DATA_LICENSE_URL = f"{SITE_URL}/data-license.html"
BUILD_VERSION = str(int(time.time()))  # cache-busting query string, changes every build

# Competitions are deliberately separate from the RidersFanatics brand.  The
# first release contains one series, but navigation and result filters consume
# this catalogue so future series can be added without renaming the whole site.
COMPETITIONS_PATH = os.environ.get(
    "RF_COMPETITIONS_PATH",
    os.path.join(ROOT, "data", "competitions.json"),
)
BRAND_LOGOS_PATH = os.path.join(ROOT, "data", "brand-logos.json")
COMPETITION_LOGOS_PATH = os.path.join(ROOT, "data", "competition-logos.json")
DRIVE_LOGO_MANIFEST_PATH = os.path.join(ROOT, "data", "drive-logo-manifest.json")
with open(COMPETITIONS_PATH, encoding="utf-8") as competition_source:
    COMPETITION_CATALOG = json.load(competition_source)

def visible_status(item):
    return item.get("status") == "published" or IS_PREPROD or item.get("id") in PRODUCTION_COMPETITION_IDS

# New Notion competitions are staged on preproduction first. Production only
# exposes series that have been explicitly promoted through this allowlist.
PRODUCTION_COMPETITION_IDS = {"redbull-2026"} | {
    item.strip() for item in os.environ.get(
        "RF_PRODUCTION_COMPETITION_IDS",
        "uci-mtb-world-cup-dh-2026,redbull-cerroabajo-2026,redbull-hardline-2026,redbull-rampage-2026,project-17,beyondgravity-2027,crankworkx-2027,uci-world-series-cc-2027,uci-world-series-dh-2027,freerideworldtour-2027,kings-queens-of-corbet-s-2027,natural-selection-2027,scandinavian-big-mountain-championships-2027",
    ).split(",") if item.strip()
}
COMPETITIONS = [
    item for item in COMPETITION_CATALOG.get("series", [])
    if visible_status(item) and (IS_PREPROD or item.get("id") in PRODUCTION_COMPETITION_IDS)
]
ORGANIZATIONS = [item for item in COMPETITION_CATALOG.get("organizations", []) if visible_status(item)]
CURRENT_COMPETITION = COMPETITIONS[0]
with open(DATA_PATH, encoding="utf-8") as promo_source:
    PROMO_RIDERS = json.load(promo_source)
RIDER_COUNT = len(PROMO_RIDERS)
PROMO_EQUIPMENT = [
    item for rider in PROMO_RIDERS for item in (rider.get("equipment") or [])
    if item.get("category") and (item.get("brand") or item.get("model_detail"))
]

# Brevo-hosted subscription form. Brevo handles double opt-in, unsubscribe
# records and abuse protection; no API key is exposed in this static site.
NEWSLETTER_FORM_URL = (
    "https://10eaaef6.sibforms.com/v2/serve/"
    "MUIFAIsUlY8fObVL8vrzPGoBLdJ3a4LHKjjbIj6wiB9CecDkd2ERnrjCMrM3IwA9bJh7KPLV3s_b_iB0eKAQa9UnK0_0O7Bz53jlmVnqApR0vKBC9YR2YaZso54oK1CodhG7fcbQL89iGN4capGJoIrxGuEKH-4BQoeTkfEXmN2pG4Qh1K34nhC4x4LFylNox2vFvJnBJwGWfqPhsQ=="
)

# ---------------------------------------------------------------- equipment groups

EQUIP_GROUP_MAP = {
    "Frame": "Chassis", "Fork": "Chassis", "RearShock": "Chassis",
    "Handlebar": "Cockpit", "Saddle": "Cockpit", "DropperPost": "Cockpit", "SeatClamp": "Cockpit", "GRIP": "Cockpit",
    "Stem": "Cockpit", "Spacer": "Cockpit",
    "Crankset": "Drivetrain", "Derailleur": "Drivetrain", "BrakeLever": "Drivetrain",
    "Disk": "Drivetrain", "CHAIN": "Drivetrain",
    "Wheels": "Wheels & Tyres", "Hub": "Wheels & Tyres", "Tires": "Wheels & Tyres", "Pedals": "Wheels & Tyres",
    "Helmet": "Protection", "Protection": "Protection", "Goggles": "Protection", "Shoes": "Protection",
}
EQUIP_GROUP_ORDER = ["Chassis", "Cockpit", "Drivetrain", "Wheels & Tyres", "Protection"]
WINTER_EQUIP_GROUP_MAP = {
    "Skis": "Skis & Snowboards", "Snowboard": "Skis & Snowboards",
    "Bindings": "Bindings", "Ski Boots": "Boots", "Snowboard Boots": "Boots",
    "Boots": "Boots", "Poles": "Accessories", "Avalanche Safety": "Safety",
}
WINTER_EQUIP_GROUP_ORDER = ["Skis & Snowboards", "Bindings", "Boots", "Accessories", "Safety"]
# Winter equipment directory: skis first, then snowboards, then bindings, the rest after.
WINTER_DIRECTORY_CATEGORY_ORDER = ["Skis", "Snowboard", "Bindings", "Ski Boots", "Snowboard Boots", "Boots", "Poles", "Avalanche Safety"]

EQUIP_GROUP_ICONS = {
    "Chassis": '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M6 24 L16 8 L26 24 L16 20 Z"/><circle cx="6" cy="24" r="3"/><circle cx="26" cy="24" r="3"/></svg>',
    "Cockpit": '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M6 10 H26 M6 10 V15 M26 10 V15 M16 10 V26"/></svg>',
    "Drivetrain": '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="16" cy="16" r="10"/><circle cx="16" cy="16" r="3"/><path d="M16 6 V2 M16 30 V26 M6 16 H2 M30 16 H26"/></svg>',
    "Wheels & Tyres": '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="16" cy="16" r="12"/><circle cx="16" cy="16" r="2"/><path d="M16 16 L16 4 M16 16 L25 22 M16 16 L7 22"/></svg>',
    "Protection": '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M16 3 L27 7 V15 C27 22 22 27 16 30 C10 27 5 22 5 15 V7 Z"/></svg>',
}

# ---------------------------------------------------------------- points scales

# Position -> points, keyed by competition. Only a fallback: the sheet records
# the finishing position next to the points, and sync.py stores it as `place`.
# This ladder is the men's scale; the women's field is shorter and diverges from
# 7th place down, so deriving a position from points alone is only safe when the
# sheet left the position blank. Add an entry here when a new series is tracked;
# a competition with no scale simply shows no position.
POINTS_SCALES = {
    CURRENT_COMPETITION["name"]: [
        200, 160, 140, 125, 110, 95, 90, 85, 80, 75, 70, 65, 60, 55, 50, 45,
        44, 43, 42, 41, 40, 39, 38, 37, 36, 35, 34, 33, 32, 31, 30,
    ],
}

def placing_from_points(competition, points):
    """Finishing position implied by a points total, or None if not derivable."""
    scale = POINTS_SCALES.get(competition)
    if not scale or points is None:
        return None
    try:
        return scale.index(points) + 1
    except ValueError:
        return None

def history_place(h):
    """Finishing position for one result row — the sheet's own Classement when
    present, the points ladder only as a fallback."""
    place = h.get("place")
    if place is not None:
        return place
    if h.get("result"):
        return None  # DNS / DNF / DSQ — no position to show
    return placing_from_points(h.get("category") or "Other", h.get("points"))

RESULT_STATUS_ALIASES = {
    "FINISHER": "Finisher", "FINISHED": "Finisher", "FIN": "Finisher",
    "DNF": "DNF", "DNS": "DNS", "DSQ": "DSQ", "DQ": "DSQ",
    "DISQUALIFIED": "DSQ",
}
RESULT_STATUS_ORDER = {"Finisher": 1, "DNF": 2, "DSQ": 3, "DNS": 4}

def result_status(result):
    value = result.get("status")
    if not value:
        label = str(result.get("result") or "").upper()
        value = next((token for token in ("DNF", "DNS", "DSQ", "DQ", "FINISHER")
                      if re.search(rf"\b{token}\b", label)), None)
    normalized = re.sub(r"[^A-Z]+", "", str(value or "").upper())
    return RESULT_STATUS_ALIASES.get(normalized)

def result_counts_as_start(result):
    """DNS is not a start; DNF and DSQ count even without a recorded time."""
    if "participated" in result:
        return bool(result.get("participated"))
    return result_status(result) != "DNS"

def result_is_rankable(result):
    return history_place(result) is not None or (result.get("points") or 0) > 0

def result_has_points(result):
    """True only when a result contains a positive points award."""
    value = result.get("points")
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False

def result_time_value(result):
    """Return a displayable race time without confusing statuses with times."""
    value = result.get("time")
    if value is None:
        return ""
    value = str(value).strip()
    return value if value and result_status({"result": value}) is None else ""

def round_result_sort_key(pair):
    rider, result = pair
    place = history_place(result)
    status = result_status(result)
    bucket = 0 if place is not None else RESULT_STATUS_ORDER.get(status, 5)
    return (bucket, place or 9999, -(result.get("points") or 0),
            rider.get("display_name") or "")

def result_stage(result, stage):
    """Return one event phase while keeping older snapshots buildable.

    Notion snapshots created before phase-level exports only contain the
    combined result. Treat those rows as Final data so a rollback does not
    leave its event pages empty.
    """
    stages = result.get("stages") or {}
    if stage in stages:
        return stages[stage]
    if not stages and stage == "Final":
        return result
    return None

def stage_result_summary(result, stage):
    """Return the published place/status and points for one race session.

    The label always comes from the phase-level Notion record when it exists.
    Older snapshots remain readable through ``result_stage``'s Final fallback.
    """
    phase = result_stage(result, stage)
    if phase is None:
        return "—", None
    place = history_place(phase)
    label = phase.get("result") or ordinal(place) or result_status(phase) or "—"
    return str(label), phase.get("points")

def ordinal(n):
    if n is None:
        return None
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"

# ---------------------------------------------------------------- helpers

def prettify_category(cat):
    """RearShock -> Rear Shock, GRIP -> Grip, BrakeLever -> Brake Lever"""
    if not cat:
        return ""
    if cat == "Disk":
        return "Brake Rotor"
    if cat.isupper():
        return cat.capitalize()
    return re.sub(r'(?<!^)(?=[A-Z])', ' ', cat)

def norm_product_text(value):
    """Comparison key tolerant of accents, punctuation, casing and spacing."""
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    value = value.lower().replace("™", "").replace("®", "")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()

# Explicit aliases only: automatic fuzzy merging can silently combine genuinely
# different race parts (for example SRAM X0 and X01). Add a row here when the
# Sheet uses two wordings for one real product.
EQUIPMENT_ALIASES = {
    ("Frame", "commencal", "supreme dh v5"): ("Commençal", "Supreme DH V5.2"),
    ("Frame", "commencal", "supreme dh v5 2"): ("Commençal", "Supreme DH V5.2"),
    ("Frame", "commencal", "supreme dh v5 mullet 29 27 5"): ("Commençal", "Supreme DH V5.2"),
    ("Fork", "ohlins", "dh38 m2 coil"): ("Öhlins", "DH38"),
    ("RearShock", "fox", "factory"): ("Fox", "Float X2 Factory"),
    ("Handlebar", "burgtec", "ride wide alloy dh"): ("Burgtec", "Ride Wide DH"),
    ("Handlebar", "burgtec", "ride wide alloy downhill riser bar"): ("Burgtec", "Ride Wide DH"),
    ("Handlebar", "burgtec", "ride wide carbondh riser bar"): ("Burgtec", "Ride Wide DH Carbon"),
    ("Wheels", "dt swiss", "fr1500"): ("DT Swiss", "FR 1500"),
    ("Wheels", "dt swiss", "fr 1500"): ("DT Swiss", "FR 1500"),
    ("Wheels", "crankbrothers", "synthesis carbon dh"): ("Crankbrothers", "Synthesis DH Carbon"),
    ("Wheels", "crankbrothers", "synthesis dh carbon"): ("Crankbrothers", "Synthesis DH Carbon"),
    ("Tires", "maxxis", "assegai f dhr2 r"): ("Maxxis", "Assegai (F) + DHR II (R)"),
    ("Tires", "maxxis", "assegai f dhr ii r"): ("Maxxis", "Assegai (F) + DHR II (R)"),
    ("BrakeLever", "sram", "maven ultimate"): ("SRAM", "Maven"),
    ("BrakeLever", "sram", "maven silver"): ("SRAM", "Maven"),
    ("Crankset", "sram", "xo dh"): ("SRAM", "X0 DH"),
    ("Derailleur", "sram", "xo dh"): ("SRAM", "X0 DH"),
    ("Handlebar", "renthal", "fatbar 35mm"): ("Renthal", "Fatbar 35"),
    ("Handlebar", "renthal", "fatbar 35"): ("Renthal", "Fatbar 35"),
    ("Handlebar", "renthal", "fatbar"): ("Renthal", "Fatbar"),
    # Winter catalogue filenames use the shorter trade names below.
    ("Skis", "majesty", "vanguard 108 cti special edition zuza witych"):
        ("Majesty", "Vanguard 108 CTi Zuza Witych"),
    ("Skis", "volkl", "revolte 114 2025"): ("Volkl", "Revolt 114 2025"),
    ("Skis", "volkl", "revolte 114"): ("Volkl", "Revolt 114"),
    ("Snowboard", "headsnowboard", "e b i lyt 2027"): ("Head", "E.B.I LYT"),
}

BRAND_DISPLAY = {
    "5dev": "5DEV", "commencal": "Commençal", "enve": "ENVE",
    "forbiden": "Forbidden", "forbidden": "Forbidden",
    "north shore billet": "North Shore Billet", "northshorebillet": "North Shore Billet",
    "ohlins": "Öhlins", "rockshox": "RockShox", "sram": "SRAM",
}

def canonical_equipment_product(category, brand, main_model):
    """Return one stable display identity for loose Sheet/library wording."""
    brand_key = norm_product_text(brand)
    model_key = norm_product_text(main_model)
    alias = EQUIPMENT_ALIASES.get((category or "", brand_key, model_key))
    if alias:
        return alias
    return BRAND_DISPLAY.get(brand_key, (brand or "").strip()), (main_model or "").strip()

def is_rankable_equipment_product(main_model):
    """Rankings require a product reference, not a brand-only observation."""
    return bool((main_model or "").strip())

def bio_bullets(bio):
    if not bio:
        return []
    parts = [p.strip(" -") for p in bio.split(" - ") if p.strip(" -")]
    return parts

def rider_bio_html(bio, competition_history=None):
    """Render palmares with readable competition/result hierarchy."""
    if not bio:
        return '<p class="rider-bio">No public palmarès on file yet.</p>'
    normalized = str(bio).replace("\\r\\n", "\n").replace("\\n", "\n")
    # Notion rich-text exports can flatten bullet paragraphs into one line.
    # Recreate the known palmarès boundaries before parsing the hierarchy.
    if "\n" not in normalized:
        normalized = re.sub(r"\s+-\s+(?=Top\s+\d)", "\n  - ", normalized)
        normalized = re.sub(r"\s+\*\s+(?=[A-Z])", "\n* ", normalized)
    raw_lines = [line.rstrip() for line in normalized.splitlines()]
    lines = [line for line in raw_lines if line.strip()]
    if not lines:
        return '<p class="rider-bio">No public palmarès on file yet.</p>'

    groups = []
    current = None
    for raw in lines:
        stripped = raw.strip()
        # A Notion heading can carry the first competition on the same line.
        if stripped.casefold().startswith("palmarès"):
            remainder = stripped[len("palmarès"):].lstrip(" :•·-")
            if not remainder:
                continue
            stripped = remainder
            raw = stripped
        indent = len(raw) - len(raw.lstrip())
        marker = re.match(r"^[•●·*\-]\s*", stripped)
        text = re.sub(r"^[•●·*\-]\s*", "", stripped) if marker else stripped
        if not text:
            continue
        nested = indent >= 2 or (marker and marker.group(0).startswith("-" ) and current is not None and indent > 0)
        if nested and current is not None:
            current["items"].append(text)
        elif current is not None and current["items"]:
            groups.append(current)
            current = {"label": text, "items": []}
        else:
            current = {"label": text, "items": []}
    if current is not None:
        groups.append(current)

    # Fill the structured palmarès from recorded results when the editorial bio
    # only contains a short note (a common Notion entry pattern).
    history_groups = {}
    for result in competition_history or []:
        place = result.get("place")
        if not isinstance(place, int) or place not in {1, 2, 3}:
            continue
        category = str(result.get("category") or "").strip()
        event = str(result.get("event") or "").strip()
        if not category or not event:
            continue
        category_label = re.sub(r"^UCI MTB World Cup DH", "UCI WC", category, flags=re.I)
        grouped = history_groups.setdefault(category_label, {})
        grouped.setdefault(place, []).append(event)
    if history_groups:
        generated = []
        for category, places in history_groups.items():
            items = []
            for place in sorted(places):
                events = places[place]
                count = f" × {len(events)}" if len(events) > 1 else ""
                items.append(f"Top {place}{count} • {', '.join(events)}")
            generated.append({"label": category, "items": items})
        # Keep non-result editorial notes (for example a Hardline win) visible.
        generated_text = " ".join(
            item.casefold()
            for group in generated
            for item in [group["label"], *group["items"]]
        )
        for group in groups:
            label = group["label"].casefold()
            # Do not repeat an editorial note when the same event is already
            # represented by an official result in competition_history.
            event_tokens = ("hardline", "rampage", "cerro abajo", "project 17", "beyond gravity")
            if any(token in label and token in generated_text for token in event_tokens):
                continue
            if group["label"] not in {item["label"] for item in generated}:
                generated.append(group)
        groups = generated

    # A flat legacy value stays a simple list; structured input gets nested lists.
    if not any(group["items"] for group in groups):
        items = "".join(f"<li>{esc(group['label'])}</li>" for group in groups)
        return f'<ul class="rider-bio rider-bio-legacy">{items}</ul>'
    markup = []
    for group in groups:
        if group["items"]:
            children = "".join(f"<li>{esc(item)}</li>" for item in group["items"])
            markup.append(f'<li class="palmares-group">{esc(group["label"])}<ul>{children}</ul></li>')
        else:
            markup.append(f'<li>{esc(group["label"])}</li>')
    return ('<div class="rider-bio rider-bio-structured"><h2 class="rider-palmares-title">'
            f'Palmarès</h2><ul class="rider-palmares-list">{"".join(markup)}</ul></div>')

def has_photo(slug):
    """Return the sharpest available portrait instead of a low-res thumbnail."""
    candidates = []
    filenames = [f"{slug}.{ext}" for ext in ("webp", "jpg", "jpeg", "png")]
    filenames += [f"{slug}-drive.{ext}" for ext in ("webp", "jpg", "jpeg", "png")]
    for preference, filename in enumerate(filenames):
        path = os.path.join(IMG_DIR, filename)
        if not os.path.exists(path):
            continue
        try:
            from PIL import Image
            with Image.open(path) as image:
                width, height = image.size
        except Exception:
            width = height = 0
        quality_score = width * height or os.path.getsize(path)
        candidates.append((quality_score, -preference, filename))
    return max(candidates)[2] if candidates else None

def sync_drive_rider_portraits(riders):
    """Match Drive portraits to riders by their stable Instagram handle."""
    if not os.path.isdir(DRIVE_RIDER_IMG_DIR):
        return 0
    sources = {}
    for filename in os.listdir(DRIVE_RIDER_IMG_DIR):
        stem, ext = os.path.splitext(filename)
        if ext.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        sources[stem.casefold()] = os.path.join(DRIVE_RIDER_IMG_DIR, filename)
    matched = 0
    for rider in riders:
        handle = (rider.get("instagram") or "").strip().lstrip("@").casefold()
        source = sources.get(handle)
        if not source:
            continue
        extension = os.path.splitext(source)[1].lower()
        destination = os.path.join(IMG_DIR, f"{rider['slug']}-drive{extension}")
        if not os.path.exists(destination) or os.path.getmtime(destination) < os.path.getmtime(source):
            shutil.copy2(source, destination)
        matched += 1
    return matched

def equip_image_slug(category, brand, main_model):
    """Filename stem for an equipment photo, e.g. 'fork-fox-40-factory'.

    The category prefix is required, not decorative: 28 products in the source
    sheet share a brand+model across different categories (Shimano Saint is a
    brake lever, a crankset, a derailleur and a pedal), so brand+model alone
    would make them collide onto one photo."""
    brand, main_model = canonical_equipment_product(category, brand, main_model)
    s = f"{category} {brand} {main_model}".strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def equipment_model_without_rider(main_model, rider_name=""):
    """Remove an athlete name from a public equipment label."""
    model = re.sub(r"\s+", " ", (main_model or "").replace("\u00a0", " ")).strip()
    name_parts = [part for part in re.split(r"\s+", rider_name or "") if part]
    if not model or not name_parts:
        return model
    for ordered in (name_parts, list(reversed(name_parts))):
        pattern = r"[\s._-]*".join(re.escape(part) for part in ordered)
        model = re.sub(pattern, " ", model, flags=re.I)
    return re.sub(r"\s+", " ", model).strip(" _-.,")


def has_equip_photo(category, brand, main_model, rider_slug="", rider_name=""):
    clean_model = equipment_model_without_rider(main_model, rider_name)
    identities = [(brand, main_model)]
    if clean_model and clean_model != main_model:
        identities.append((brand, clean_model))
    slugs = []
    for identity_brand, identity_model in identities:
        canonical_slug = equip_image_slug(category, identity_brand, identity_model)
        raw_slug = re.sub(
            r"[^a-z0-9]+", "-",
            unicodedata.normalize("NFKD", f"{category} {identity_brand} {identity_model}")
            .encode("ascii", "ignore").decode("ascii").lower(),
        ).strip("-")
        slugs.extend((raw_slug, canonical_slug))

    # Notion stores the commercial reference while Drive filenames can also
    # contain a colour, tune, wheel position or model year. Try both the
    # canonical site identity and the unmodified Notion identity first.
    for slug in dict.fromkeys(slugs):
        if rider_slug:
            for ext in ("webp", "jpg", "jpeg", "png"):
                filename = f"{slug}--{rider_slug}.{ext}"
                if os.path.exists(os.path.join(EQUIP_IMG_DIR, filename)):
                    return filename
        for ext in ("webp", "jpg", "jpeg", "png"):
            if os.path.exists(os.path.join(EQUIP_IMG_DIR, f"{slug}.{ext}")):
                return f"{slug}.{ext}"

    # Resolve safe filename variants imported from Drive. A candidate is only
    # accepted when it has the same category and brand and at least two model
    # tokens overlap. This links e.g. `BoXXer Ultimate Electric Red` to the
    # existing `BoXXer Ultimate` image without confusing neighbouring models.
    comparison_model = clean_model or main_model
    desired = set(equip_image_slug(category, brand, comparison_model).split("-"))
    category_tokens = set(equip_image_slug(category, "", "").split("-"))
    brand_tokens = set(re.sub(r"[^a-z0-9]+", "-", norm_product_text(brand)).split("-")) - {""}
    model_tokens = set(re.sub(r"[^a-z0-9]+", "-", norm_product_text(comparison_model)).split("-")) - {""}
    candidates_by_stem = {}
    if os.path.isdir(EQUIP_IMG_DIR):
        for filename in os.listdir(EQUIP_IMG_DIR):
            stem, ext = os.path.splitext(filename)
            if ext.lower() not in {".webp", ".jpg", ".jpeg", ".png"} or stem.endswith("-480"):
                continue
            tokens = set(stem.split("-"))
            if not category_tokens.issubset(tokens) or not brand_tokens.issubset(tokens):
                continue
            candidate_model = tokens - category_tokens - brand_tokens
            # Suspension variants with opposite spring technologies are not
            # interchangeable product photos.
            if (("air" in model_tokens and "coil" in candidate_model)
                    or ("coil" in model_tokens and "air" in candidate_model)):
                continue
            overlap = candidate_model & model_tokens
            if len(overlap) < min(2, len(model_tokens)):
                continue
            # Prefer the candidate that explains the greatest share of both
            # names; extension preference keeps the modern WebP original.
            coverage = len(overlap) / max(1, min(len(candidate_model), len(model_tokens)))
            union_score = len(tokens & desired) / max(1, len(tokens | desired))
            ext_score = {".webp": 3, ".jpg": 2, ".jpeg": 1, ".png": 0}[ext.lower()]
            candidate = (coverage, union_score, ext_score, filename)
            if stem not in candidates_by_stem or candidate > candidates_by_stem[stem]:
                candidates_by_stem[stem] = candidate
    candidates = list(candidates_by_stem.values())
    if candidates:
        candidates.sort(reverse=True)
        best = candidates[0]
        # Refuse ambiguous matches with an identical semantic score.
        if len(candidates) == 1 or best[:2] != candidates[1][:2]:
            return best[3]
    return None

def tire_component_photos(brand, main_model):
    """Resolve a front/rear tire combo to at most two individual product photos."""
    if "+" not in (main_model or ""):
        return []
    photos = []
    for raw_part in re.split(r"\s*\+\s*", main_model)[:2]:
        model = re.sub(r"\s*\((?:F|R|front|rear|avant|arriere)\)\s*", " ", raw_part,
                       flags=re.I)
        model = re.sub(r"\b(?:29|27[.,]5|26)(?:\s*[\"”]?\s*[x×]\s*[0-9.,]+)?", " ", model)
        model = re.sub(rf"^{re.escape(brand)}\b", "", model, flags=re.I)
        model = re.sub(r"\s+", " ", model).strip(" -/,")
        if norm_product_text(brand) == "maxxis" and norm_product_text(model) in {"dhr ii", "dhr2"}:
            model = "Minion DHR II"
        photo = has_equip_photo("Tires", brand, model)
        if photo:
            photos.append(photo)
    return photos if len(photos) == 2 else []

def equipment_photos(category, brand, main_model):
    combo = tire_component_photos(brand, main_model) if category == "Tires" else []
    if combo:
        return combo
    photo = has_equip_photo(category, brand, main_model)
    return [photo] if photo else []

def has_action_photo(slug):
    for ext in ("webp", "jpg", "jpeg", "png"):
        if os.path.exists(os.path.join(ACTION_IMG_DIR, f"{slug}.{ext}")):
            return f"{slug}.{ext}"
    return None

def initials(r):
    fn = (r.get("first_name") or "").strip()
    ln = (r.get("last_name") or "").strip()
    i = (fn[:1] + ln[:1]).upper()
    return i or "?"

def esc(s):
    if s is None:
        return ""
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def esc_attr(s):
    """Escape a value placed inside a double-quoted HTML attribute."""
    return esc(s).replace('"', "&quot;").replace("'", "&#39;")

def contribution_form_rider(r):
    """Return only a choice verified in the published Google Form."""
    names = [
        f"{r.get('last_name') or ''} {r.get('first_name') or ''}".strip(),
        f"{r.get('first_name') or ''} {r.get('last_name') or ''}".strip(),
        (r.get("display_name") or "").strip(),
    ]
    def normalized(value):
        return " ".join("".join(char for char in unicodedata.normalize("NFKD", value).casefold() if not unicodedata.combining(char)).split())
    for name in names:
        matches = [choice for choice in CONTRIBUTION_FORM_RIDERS if normalized(choice) == normalized(name)]
        if len(matches) == 1:
            return matches[0]
    return ""

def rider_feedback_html(r):
    if not IS_PREPROD:
        return ""
    selected_rider = contribution_form_rider(r)
    rider_prefill = f"&amp;entry.{CONTRIBUTION_RIDER_ENTRY}={quote(selected_rider)}" if selected_rider else ""
    form_url = CONTRIBUTION_FORM_URL + "?embedded=true" + rider_prefill
    external_url = CONTRIBUTION_FORM_URL + "?usp=dialog" + rider_prefill
    return f'''<div class="rider-feedback" data-rider-feedback data-delay="3000">
  <button class="rider-feedback-trigger" type="button" aria-label="Suggest an update for {esc_attr(r['display_name'])}" aria-haspopup="dialog" aria-controls="rider-feedback-dialog" hidden>
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg><span class="rider-feedback-badge" aria-hidden="true"></span>
  </button>
  <div class="rider-feedback-backdrop" hidden></div>
  <section class="rider-feedback-dialog" id="rider-feedback-dialog" role="dialog" aria-modal="true" aria-labelledby="rider-feedback-title" hidden>
    <div class="rider-feedback-header"><div><p>Help improve this profile</p><h2 id="rider-feedback-title">Suggest an update</h2></div><button class="rider-feedback-close" type="button" aria-label="Close form">&times;</button></div>
    <p class="rider-feedback-note">Your suggestion will be reviewed before any change appears on the site.</p>
    <iframe title="RidersFanatics contribution form" data-form-url="{form_url}" referrerpolicy="no-referrer" loading="lazy"></iframe>
    <a class="rider-feedback-external" href="{external_url}" target="_blank" rel="noopener noreferrer">Open the form in a new tab ↗</a>
  </section>
</div>
<script src="../assets/js/rider-feedback.js?v={BUILD_VERSION}" defer></script>
'''

# ---------------------------------------------------------------- shared partials

def absolute_url(path):
    path = path or "/"
    return SITE_URL + (path if path.startswith("/") else "/" + path)

def json_ld(data):
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'

def breadcrumb_schema(items):
    return {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": absolute_url(path)}
            for i, (name, path) in enumerate(items, 1)
        ],
    }

def breadcrumb_html(items):
    return ""

def fit_meta_description(value, limit=160):
    """Keep search copy complete and mobile-friendly without an ellipsis."""
    value = " ".join(str(value or "").split())
    if len(value) <= limit:
        return value
    shortened = value[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.-")
    return shortened + "."


def competition_seo_metadata(page_type, competition, year, event_name="", date="",
                             venue="", city="", country="", discipline="",
                             riders_count=0, results_count=0, ranking_count=0,
                             has_results=False, has_standings=False, status="",
                             category="", url="", events_count=0, dated_events=0):
    """Generate conservative, data-led SEO copy for competition pages.

    This is the Python build equivalent of the supplied Competition SEO
    Generator. It only mentions results, riders, standings and locations when
    those fields are actually present in the source data.
    """
    page_type = (page_type or "").strip().lower()
    competition = " ".join(str(competition or "").split())
    year = str(year or "")
    event_name = " ".join(str(event_name or "").split())
    discipline = " ".join(str(discipline or "").split())
    date = str(date or "")[:10] if str(date or "")[:10] != "9999-12-31" else ""
    venue = " ".join(str(venue or "").split())
    city = " ".join(str(city or "").split())
    country = " ".join(str(country or "").split())
    place = city or venue
    has_results = bool(has_results or results_count)
    has_standings = bool(has_standings or ranking_count)
    full_name = f"{competition} {year}".strip()

    def dated(value):
        try:
            time.strptime(value, "%Y-%m-%d")
            return True
        except (TypeError, ValueError):
            return False

    def format_date(value):
        if not dated(value):
            return ""
        return time.strftime("%d %B %Y", time.strptime(value, "%Y-%m-%d")).lstrip("0")

    def title_with_site(variants):
        variants = [" ".join(str(v).split()) for v in variants if v]
        full = variants[0] if variants else full_name
        for variant in variants:
            candidate = f"{variant} | {SITE_NAME}"
            if len(candidate) <= 75:
                return candidate
        return variants[-1] if variants else SITE_NAME

    if page_type in ("season", "competition", "overview"):
        if has_standings:
            variants = [f"{full_name}: Results & Standings", f"{full_name}: Standings", f"{full_name}: Results"]
        elif has_results:
            variants = [f"{full_name}: Calendar & Results", f"{full_name}: Results", f"{full_name}: Season Overview"]
        elif dated_events and riders_count:
            variants = [f"{full_name}: Calendar & Riders", f"{full_name}: Calendar", f"{full_name}: Season Overview"]
        elif dated_events:
            variants = [f"{full_name}: Calendar & Event Dates", f"{full_name}: Calendar", f"{full_name}: Season Overview"]
        else:
            variants = [f"{full_name}: Season Overview", f"{full_name}: Competition Guide"]
        detail = []
        if dated_events:
            detail.append(f"{dated_events} dated event{'s' if dated_events != 1 else ''}")
        if riders_count:
            detail.append(f"{riders_count} documented riders")
        if has_results:
            detail.append("event results")
        if has_standings:
            detail.append("season standings")
        subtitle = (f"Explore {full_name}: {', '.join(detail)}." if detail
                    else f"Explore {full_name} and follow confirmed season information as it becomes available.")
        description = (f"Explore the {full_name} {('results, ' if has_results else '')}"
                       f"{('standings, ' if has_standings else '')}"
                       f"{('calendar, event dates, ' if dated_events else '')}"
                       f"{('riders and equipment setups' if riders_count else 'competition information')} on {SITE_NAME}.")
        return {"title": title_with_site(variants), "description": fit_meta_description(description),
                "h1": full_name, "subtitle": subtitle}

    if page_type in ("standings", "ranking", "rankings"):
        if has_standings:
            variants = [f"{full_name}: Standings & Rankings", f"{full_name}: Standings", f"{full_name}: Rider Rankings"]
            description = (f"Explore {full_name} standings and rider rankings"
                           f"{f' for {category}' if category else ''}. Compare points, positions and recorded results on {SITE_NAME}.")
            subtitle = f"Explore the {full_name} standings and compare documented rider rankings{f' for {category}' if category else ''}."
        else:
            variants = [f"{full_name}: Standings Pending", f"{full_name}: Season Overview"]
            description = f"{full_name} standings are not available yet. Explore the season and confirmed event information on {SITE_NAME}."
            subtitle = f"Season standings for {full_name} are not yet available in the database."
        return {"title": title_with_site(variants), "description": fit_meta_description(description),
                "h1": f"{full_name} Standings", "subtitle": subtitle}

    # Event / round SEO: location-first when a real city or venue is present.
    stage_label = event_name
    if place and place.casefold() not in event_name.casefold():
        stage_label = f"{event_name} – {place}"
    label = f"{competition} – {stage_label} {year}".strip()
    action = "Results & Rankings" if has_results else ("Date & Riders" if date and riders_count else ("Date & Event Details" if date else "Event Details"))
    variants = [f"{label}: {action}", f"{competition} {place} {year}: {action}".strip(),
                f"{label}: {'Results' if has_results else ('Event Date' if date else 'Event Guide')}"]
    when = format_date(date)
    where = ", ".join(x for x in (venue, city, country) if x) or place
    context = "freeride" if "freeride" in discipline.lower() else ("downhill" if "downhill" in discipline.lower() or discipline.lower() == "dh" else "")
    subtitle = (f"Explore the {competition} {context + ' ' if context else ''}stage {stage_label} {year}"
                f"{f' on {when}' if when else ''}{f' in {where}' if where and where.casefold() not in stage_label.casefold() else ''}. "
                f"{'Find recorded results and rider rankings.' if has_results else 'Find confirmed event information and participating riders as they are announced.'}")
    description = (f"Find {competition} {year} {context + ' ' if context else ''}details for {stage_label}"
                   f"{f' on {when}' if when else ''}. "
                   f"{'Explore results and rankings.' if has_results else 'Explore dates, riders and event information.'}")
    return {"title": title_with_site(variants), "description": fit_meta_description(description),
            "h1": label, "subtitle": subtitle,
            "sports_event": bool(date and url and venue and city and country),
            "sports_event_status": {"cancelled": "EventCancelled", "canceled": "EventCancelled",
                                     "postponed": "EventPostponed", "rescheduled": "EventRescheduled",
                                     "scheduled": "EventScheduled"}.get(str(status).lower())}

def head(title, description, asset_prefix, body_class="", canonical_path="/",
         schemas=None, image_path=None, page_type="website", robots=None):
    body_attr = f' class="{esc(body_class)}"' if body_class else ""
    canonical = absolute_url(canonical_path)
    image = absolute_url(image_path) if image_path else absolute_url("/assets/img/og-default.png")
    image_dimensions = "" if image_path else '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">'
    image_preload = f'<link rel="preload" as="image" href="{image}">' if image_path else ""
    freshness_meta = (
        f'<meta property="article:modified_time" content="{SITE_UPDATED}">\n'
        if page_type == "article" else ""
    )
    schema_html = "\n".join(json_ld(s) for s in (schemas or []))
    # Google Privacy & Messaging must be initialized before footer-ad.js can
    # subscribe to __tcfapi. Keep the CMP completely out of preproduction so
    # previews never contact Google or store advertising choices.
    privacy_messaging = ""
    if not IS_PREPROD:
        privacy_messaging = (
            f'<script src="{asset_prefix}assets/js/google-privacy-messaging.js?v={BUILD_VERSION}"></script>\n'
            '<script async src="https://fundingchoicesmessages.google.com/i/pub-6372404738608947?ers=1"></script>'
        )
    adsense_script = privacy_messaging
    robots_content = robots or ('noindex,nofollow,noarchive' if IS_PREPROD else 'index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1')
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{robots_content}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{page_type}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:updated_time" content="{SITE_UPDATED}">
<meta property="og:image" content="{image}">
<meta property="og:image:alt" content="{esc(title)}">
{image_dimensions}
{freshness_meta}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{image}">
<meta name="theme-color" content="#15161a">
<link rel="icon" href="{asset_prefix}assets/img/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="{asset_prefix}assets/img/brand/freeride-fanatics-summer-180.png">
{image_preload}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Space+Mono:wght@400;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{asset_prefix}assets/css/style.css?v={BUILD_VERSION}&frame-reveal=2">
{adsense_script}
{schema_html}
</head>
<body{body_attr}>
<a class="skip-link" href="#main-content">Skip to main content</a>
"""

def header_html(asset_prefix, active="", seasonal=None, seasonal_counts=None):
    def cls(name):
        return " class=\"active\"" if active == name else ""
    competition_cls = " class=\"active\"" if active in ("competitions", "standings") else ""
    home_href = asset_prefix or "./"
    # Preproduction exposes more than one sport season. Keep the selector in
    # the shared header so a visitor can change context from any generated
    # page, rather than only from the homepage or a winter directory.
    seasonal = WINTER_ENABLED if seasonal is None else seasonal and WINTER_ENABLED
    seasonal_counts = seasonal_counts or {}
    summer_scope = ' data-season-scope="summer"' if seasonal else ''
    winter_hidden = ' data-season-scope="winter" hidden' if seasonal else ''
    preprod_summer_scope = ' data-season-scope="summer"' if WINTER_ENABLED else ''
    seasonal_switch = ('    <button class="season-switch" type="button" role="switch" '
                       'aria-label="Switch to Winter season" aria-checked="false" '
                       'hidden></button>\n' if seasonal else "")
    logo_html = f'<img class="site-brand-logo" src="{asset_prefix}assets/img/brand/freeride-fanatics-summer.png" alt="" width="48" height="48">'
    if seasonal:
        logo_html = (f'<span class="season-logo-pair">{logo_html}'
                     f'<img class="site-brand-logo season-winter-logo" src="{asset_prefix}assets/img/brand/freeride-fanatics-winter.png" alt="" width="48" height="48"></span>')
    # The season switch already communicates the active context. Avoid adding
    # a changing rider total beside it, which makes the compact header noisy.
    rider_counter = "" if seasonal else f'<span class="icon-btn">{RIDER_COUNT} Riders</span>'
    competition_items_by_year = {}
    for competition in COMPETITIONS:
        if competition_is_winter(competition):
            continue
        year = str(competition.get("season", ""))
        competition_items_by_year.setdefault(year, []).append(
            f'<a href="{asset_prefix}competitions/{competition["id"]}.html">'
            f'<strong>{esc(competition_display_name(competition))}</strong>'
            f'<small>{esc(competition["discipline"])}</small></a>'
        )
    competition_groups = [
        f'<div class="competition-menu-year"><button class="competition-menu-year-toggle" type="button" aria-expanded="false">{esc(year)}<span aria-hidden="true">+</span></button><div class="competition-menu-year-items" hidden>{"".join(items)}</div></div>'
        for year, items in sorted(competition_items_by_year.items(), reverse=True)
    ]
    summer_directory_links = (
        f'<a href="{asset_prefix}teams.html"{summer_scope}{cls("teams")}>Teams</a>'
        f'<a href="{asset_prefix}brands.html"{cls("brands")}>Brands</a>'
        if IS_PREPROD else ""
    )
    winter_competition_groups = []
    if seasonal:
        for competition in COMPETITIONS:
            if not competition_is_winter(competition) or not visible_status(competition):
                continue
            winter_competition_groups.append(
                f'<a href="{asset_prefix}winter/competitions/{competition["id"]}.html">'
                f'<strong>{esc(competition_display_name(competition))}</strong>'
                f'<small>{esc(competition["discipline"])} · {competition["season"]}</small></a>'
            )
    return f"""<header>
  <div class="wrap nav-row">
    <a class="logo" href="{home_href}">
      {logo_html}
      RIDERSFANATICS
    </a>
    <nav class="links" id="primary-navigation" aria-label="Primary navigation">
      <div class="nav-item has-dropdown competition-nav">
        <a href="{asset_prefix}competitions.html" data-season-route="competitions"{competition_cls}>Competitions <span class="caret">&#9662;</span></a>
        <div class="dropdown"{preprod_summer_scope}>
          <div class="dropdown-inner">
            {''.join(competition_groups)}
          </div>
        </div>
        {f'''<div class="dropdown"{winter_hidden}>
          <div class="dropdown-inner">
            {''.join(winter_competition_groups)}
          </div>
        </div>''' if seasonal else ''}
      </div>
      <div class="nav-item has-dropdown">
        <a href="{asset_prefix}riders.html#grid" data-season-route="riders"{cls('riders')}>Riders <span class="caret">&#9662;</span></a>
        <div class="dropdown"{preprod_summer_scope}>
          <div class="dropdown-inner">
            <a href="{asset_prefix}riders.html#men">Men</a>
            <a href="{asset_prefix}riders.html#women">Women</a>
          </div>
        </div>
      </div>
      {summer_directory_links}
      <a href="{asset_prefix}equipment.html" data-season-route="equipment"{cls('equipment')}>Equipment</a>
      {'' if IS_PREPROD else f'<a href="{home_href}#faq">FAQ</a>'}
    </nav>
    <div class="nav-icons">
      {seasonal_switch.strip()}
      {rider_counter}
      <button class="nav-toggle" type="button" aria-label="Open navigation menu" aria-expanded="false" aria-controls="primary-navigation"><span></span><span></span><span></span></button>
    </div>
  </div>
</header>
"""

def footer_html(asset_prefix, seasonal=None, include_page_ad=True):
    home_href = asset_prefix or "./"
    seasonal = WINTER_ENABLED if seasonal is None else seasonal and WINTER_ENABLED
    summer_scope = ' data-season-scope="summer"' if seasonal else ''
    winter_hidden = ' data-season-scope="winter" hidden' if seasonal else ''
    footer_logo = f'<img class="site-brand-logo" src="{asset_prefix}assets/img/brand/freeride-fanatics-summer.png" alt="" width="28" height="28">'
    if seasonal:
        footer_logo = (f'<span class="season-logo-pair">{footer_logo}'
                       f'<img class="site-brand-logo season-winter-logo" src="{asset_prefix}assets/img/brand/freeride-fanatics-winter.png" alt="" width="28" height="28"></span>')
    page_ad = page_ad_html() if include_page_ad else ""
    promo = promo_strip_html(asset_prefix)
    if seasonal:
        promo = f'<div data-season-scope="summer">{promo}</div>'
    return f"""{promo}{page_ad}<footer>
  <div class="wrap footer-row">
    <a class="footer-logo" href="{home_href}">{footer_logo}RIDERSFANATICS</a>
    <nav class="footer-links" aria-label="Footer navigation">
      <a href="{asset_prefix}competitions.html" data-season-route="competitions">Competitions</a>
      <a href="{asset_prefix}riders.html#grid" data-season-route="riders">Riders</a>
      {f'<a href="{asset_prefix}teams.html"{summer_scope}>Teams</a>' if IS_PREPROD else ''}
      <a href="{asset_prefix}brands.html"{summer_scope}>Brands</a>
      <a href="{asset_prefix}equipment.html" data-season-route="equipment">Equipment</a>
      <a href="{asset_prefix}contact.html">Contact</a>
      <a href="{asset_prefix}privacy.html">Privacy</a>
    </nav>
    <span class="footer-copy">&copy; 2026 RidersFanatics</span>
  </div>
  <div class="wrap footer-updated">Last updated <time datetime="{SITE_UPDATED}">{SITE_UPDATED_LABEL}</time></div>
</footer>

<script src="{asset_prefix}assets/js/promo-pool.js?v={BUILD_VERSION}"></script>
<script src="{asset_prefix}assets/js/site.js?v={BUILD_VERSION}"></script>
{f'<script src="{asset_prefix}assets/js/french-preview.js?v={BUILD_VERSION}"></script>' if IS_PREPROD else ''}
{f'<script src="{asset_prefix}assets/js/season-routing.js?v={BUILD_VERSION}"></script>' if WINTER_ENABLED else ''}
<script src="{asset_prefix}assets/js/footer-ad.js?v={BUILD_VERSION}" defer></script>
</body>
</html>
"""

def rider_ad_html():
    """Render the single ad placement used immediately before the footer."""
    client = os.environ.get("RF_ADS_CLIENT", "ca-pub-6372404738608947")
    slot = os.environ.get("RF_ADS_SLOT", "7556439197")
    configured = re.fullmatch(r"ca-pub-\d{16}", client) and re.fullmatch(r"\d{10}", slot)
    if IS_PREPROD or os.environ.get("RF_ADS_MODE", "preview") != "live" or not configured:
        return '''<section class="rider-ad rider-ad-preview" aria-label="Advertisement preview"><div class="rider-ad-unit rider-ad-sample"><span class="rider-ad-preview-mark" aria-hidden="true">AD</span><div><strong>Advertising space</strong><p>Google AdSense · Responsive banner</p><small>Preview only — no live ad served.</small></div></div></section>'''
    return f'''<section class="rider-ad" aria-label="Advertisement"><span class="direct-ad-disclosure">Advertisement</span><ins class="adsbygoogle rider-ad-unit" data-ad-client="{client}" data-ad-slot="{slot}" data-ad-format="horizontal" data-full-width-responsive="false"></ins></section>'''


def page_ad_html():
    """Render one ad at the end of pages without a contextual rider placement."""
    return f'''<aside class="page-ad-placement"><div class="wrap">{rider_ad_html()}</div></aside>'''


def promo_strip_html(asset_prefix):
    if not PROMO_RIDERS or not PROMO_EQUIPMENT:
        return ""
    competition_name = CURRENT_COMPETITION["name"]
    events = competition_events(PROMO_RIDERS, competition_name)
    last_event = events[-1] if events else "Latest recorded race"

    def last_race_winner(category):
        entries = []
        for rider in PROMO_RIDERS:
            if rider.get("gender_category") != category:
                continue
            result = next((item for item in rider.get("competition_history") or []
                           if item.get("category") == competition_name and item.get("event") == last_event), None)
            if result:
                entries.append((rider, result))
        entries.sort(key=lambda entry: (
            history_place(entry[1]) is None,
            history_place(entry[1]) or 9999,
            -(entry[1].get("points") or 0),
            entry[0].get("display_name") or "",
        ))
        return entries[0][0] if entries else None

    def rider_card(rider, label):
        if not rider:
            return ""
        photo = has_photo(rider["slug"])
        media = (f'<img src="{asset_prefix}assets/img/riders/{photo}" alt="" loading="lazy" width="180" height="180">'
                 if photo else f'<span class="promo-initials" aria-hidden="true">{esc(initials(rider))}</span>')
        role = "women" if rider.get("gender_category") == "Women Elite" else "men"
        return f'''<article class="promo-card" data-promo-role="{role}" data-current-slug="{esc_attr(rider['slug'])}"><div class="promo-card-media">{media}</div><div class="promo-card-copy"><span class="direct-ad-disclosure">{label} · Last race</span><strong>{esc(rider['display_name'])}</strong><p>{esc(last_event)}</p></div><a class="promo-card-link" href="{asset_prefix}riders/{rider['slug']}.html">View winner <span aria-hidden="true">→</span></a></article>'''

    women_winner = last_race_winner("Women Elite")
    men_winner = last_race_winner("Men Elite")

    def equipment_by_identity(rider):
        products = {}
        for item in (rider or {}).get("equipment") or []:
            category = item.get("category") or ""
            model = (item.get("model_detail") or "").split(";")[0].strip()
            brand, model = canonical_equipment_product(category, item.get("brand") or "", model)
            if category and model:
                products[(category, norm_product_text(brand), norm_product_text(model))] = (category, brand, model)
        return products

    women_equipment = equipment_by_identity(women_winner)
    men_equipment = equipment_by_identity(men_winner)
    common_keys = sorted(set(women_equipment) & set(men_equipment))
    if common_keys:
        category, brand, model = women_equipment[random.choice(common_keys)]
        equipment_note = "Used by both last-race winners."
    else:
        equipment = random.choice(PROMO_EQUIPMENT)
        category = equipment["category"]
        model = (equipment.get("model_detail") or "").split(";")[0].strip()
        brand, model = canonical_equipment_product(category, equipment.get("brand") or "", model)
        equipment_note = "Popular across tracked professional setups."
    equipment_title = " ".join(part for part in (brand, model) if part)
    category_slug = equip_image_slug(category, "", "")
    photo = has_equip_photo(category, brand, model)
    equipment_media = (f'<img src="{asset_prefix}assets/img/equipment/{photo}" alt="" loading="lazy" width="180" height="180">'
                       if photo else '<span class="promo-equipment-icon" aria-hidden="true">+</span>')
    equipment_card = f'''<article class="promo-card" data-promo-role="equipment"><div class="promo-card-media">{equipment_media}</div><div class="promo-card-copy"><span class="direct-ad-disclosure">Common equipment · {esc(category)}</span><strong>{esc(equipment_title)}</strong><p>{equipment_note}</p></div><a class="promo-card-link" href="{asset_prefix}equipment/{category_slug}.html">Explore category <span aria-hidden="true">→</span></a></article>'''
    return f'''<aside class="direct-ad promo-strip" data-promo-prefix="{esc_attr(asset_prefix)}" aria-label="Latest winners and equipment"><div class="wrap"><div class="promo-grid">{rider_card(women_winner, 'Top 1 Women')}{equipment_card}{rider_card(men_winner, 'Top 1 Men')}</div></div></aside>'''

def hero_waves_svg():
    return """<svg class="hero-waves" viewBox="0 0 1240 500" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M-50,40 C120,0 260,70 420,35 C580,0 700,60 880,30 C1000,10 1150,40 1290,25" fill="none" stroke="#15161a" stroke-opacity="0.06" stroke-width="1.2"/>
    <path d="M-50,80 C130,45 270,110 430,80 C590,50 710,105 890,75 C1010,55 1160,80 1290,65" fill="none" stroke="#15161a" stroke-opacity="0.07" stroke-width="1.2"/>
    <path d="M0,150 C160,115 300,175 470,145 C630,120 760,165 930,140 C1060,120 1170,145 1240,135" fill="none" stroke="#15161a" stroke-opacity="0.06" stroke-width="1.3"/>
    <path d="M0,220 C170,190 310,240 480,210 C640,185 770,225 940,205 C1070,190 1170,210 1240,200" fill="none" stroke="#15161a" stroke-opacity="0.06" stroke-width="1.3"/>
    <path d="M0,300 C150,265 290,320 450,295 C610,270 730,310 900,290 C1030,275 1140,295 1240,285" fill="none" stroke="#15161a" stroke-opacity="0.08" stroke-width="1.4"/>
    <path d="M0,340 C155,305 305,355 465,330 C625,305 745,345 915,325 C1045,310 1150,330 1240,320" fill="none" stroke="#15161a" stroke-opacity="0.09" stroke-width="1.4"/>
    <path d="M0,380 C150,340 300,420 460,390 C620,360 720,300 900,330 C1050,355 1150,320 1240,340" fill="none" stroke="#15161a" stroke-opacity="0.10" stroke-width="1.5"/>
    <path d="M0,420 C160,390 320,460 480,430 C640,400 760,350 940,380 C1080,400 1160,370 1240,390" fill="none" stroke="#15161a" stroke-opacity="0.10" stroke-width="1.5"/>
    <path d="M0,460 C170,430 330,490 500,470 C660,450 780,410 960,430 C1100,445 1170,420 1240,435" fill="none" stroke="#15161a" stroke-opacity="0.08" stroke-width="1.5"/>
    <path d="M-50,500 C140,470 300,510 480,485 C650,460 780,495 950,475 C1080,460 1170,480 1240,470" fill="none" stroke="#15161a" stroke-opacity="0.06" stroke-width="1.3"/>
  </svg>"""

def newsletter_form_html(prefix=""):
    """Native-looking signup posted to Brevo without exposing an API key."""
    if IS_PREPROD:
        return f'''<form class="cta-form is-preview" aria-label="Newsletter preview">
      <label class="cta-field-label" for="newsletter-email-preview">Email address</label>
      <div class="cta-field-row">
        <input id="newsletter-email-preview" type="email" placeholder="you@example.com" disabled>
        <button type="button" disabled>Subscribe <span aria-hidden="true">→</span></button>
      </div>
    </form>
    <div class="fineprint"><strong>Preview only.</strong> Signup is disabled in preproduction. ·
      <a href="{prefix}privacy.html">Privacy</a></div>'''
    return f"""<form class="cta-form" action="{esc_attr(NEWSLETTER_FORM_URL)}" method="post"
          target="brevo-newsletter-response" accept-charset="UTF-8" data-brevo-newsletter>
      <label class="cta-field-label" for="newsletter-email">Email address</label>
      <div class="cta-field-row">
        <input id="newsletter-email" name="EMAIL" type="email" autocomplete="email"
               inputmode="email" placeholder="you@example.com" required>
        <button type="submit">Subscribe <span aria-hidden="true">→</span></button>
      </div>
      <span class="nl-trap" aria-hidden="true"><label>Leave this empty
        <input name="email_address_check" type="text" tabindex="-1" autocomplete="off">
      </label></span>
      <input name="locale" type="hidden" value="fr">
    </form>
    <p class="cta-status" data-brevo-newsletter-status aria-live="polite"></p>
    <iframe class="newsletter-response" name="brevo-newsletter-response"
            title="Newsletter subscription response" tabindex="-1" aria-hidden="true"></iframe>
    <div class="fineprint">Free · No spam · Unsubscribe anytime ·
      <a href="{prefix}privacy.html">Privacy</a></div>"""

def cta_waves_svg():
    return """<svg class="waves" viewBox="0 0 1240 420" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M-50,140 C130,105 280,165 450,135 C610,105 740,150 910,120 C1040,100 1160,125 1290,110" fill="none" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1.2"/>
    <path d="M-50,190 C140,155 290,215 460,185 C620,155 750,200 920,170 C1050,150 1170,175 1290,160" fill="none" stroke="#ffffff" stroke-opacity="0.07" stroke-width="1.3"/>
    <path d="M0,240 C150,205 300,265 470,235 C630,205 760,250 930,220 C1060,200 1170,225 1240,215" fill="none" stroke="#ffffff" stroke-opacity="0.08" stroke-width="1.3"/>
    <path d="M0,300 C150,260 300,340 460,310 C620,280 720,220 900,250 C1050,275 1150,240 1240,260" fill="none" stroke="#ffffff" stroke-opacity="0.10" stroke-width="1.5"/>
    <path d="M0,340 C160,310 320,380 480,350 C640,320 760,270 940,300 C1080,320 1160,290 1240,310" fill="none" stroke="#ffffff" stroke-opacity="0.09" stroke-width="1.5"/>
    <path d="M0,380 C170,350 330,410 500,390 C660,370 780,330 960,350 C1100,365 1170,340 1240,355" fill="none" stroke="#ffffff" stroke-opacity="0.07" stroke-width="1.5"/>
    <path d="M-50,410 C160,385 310,420 490,400 C660,380 790,405 960,390 C1090,378 1180,395 1240,388" fill="none" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1.3"/>
  </svg>"""

def build_editorial_page(slug, title, description, label, lead, sections):
    path = f"/{slug}.html"
    body = []
    for heading, paragraphs in sections:
        body.append(f'<section><h2>{esc(heading)}</h2>')
        body.extend(f'<p>{esc(paragraph)}</p>' for paragraph in paragraphs)
        body.append('</section>')
    html = head(
        f"{title} | {SITE_NAME}", description, "", body_class="guide-page",
        canonical_path=path, page_type="article",
        schemas=[
            {"@context": "https://schema.org", "@type": "Article", "headline": title,
             "description": description, "dateModified": SITE_UPDATED,
             "author": {"@type": "Organization", "name": SITE_NAME},
             "publisher": {"@type": "Organization", "name": SITE_NAME},
             "mainEntityOfPage": absolute_url(path)},
            breadcrumb_schema([("Home", "/"), (title, path)]),
        ],
    )
    html += header_html("")
    html += f'''<main><article>
<header class="guide-hero"><div class="wrap"><div class="label">{esc(label)}</div><h1>{esc(title)}</h1><p class="lead">{esc(lead)}</p><div class="guide-meta"><span>{SITE_NAME}</span><time datetime="{SITE_UPDATED}">Updated {SITE_UPDATED_LONG}</time></div></div></header>
<div class="wrap">{breadcrumb_html([("Home", "./"), (title, path.lstrip('/'))])}</div><div class="wrap guide-layout"><div class="guide-content">{"".join(body)}</div>
<aside class="guide-sidebar"><div class="guide-card"><h2>Explore</h2><a href="riders.html#grid">Rider directory</a><a href="equipment.html">Equipment database</a><a href="standings.html">All competition standings</a><a href="guides/en/">Downhill setup guide</a></div></aside></div>
</article></main>'''
    html += footer_html("")
    return html

def build_privacy_page():
    path = "/privacy.html"
    updated = "2026-10-28"
    updated_label = "28 October 2026"
    description = "How RidersFanatics handles public sporting information, visitor data, newsletter subscriptions, technical logs, cookies and privacy requests."

    sections = [
        ("01 — Our Approach", [
            ("p", "RidersFanatics focuses on information connected to public sporting activity."),
            ("p", "Most information displayed on the platform comes from publicly accessible sources such as official competition websites, federations, teams, brands, riders’ public profiles, event organizers and public announcements."),
            ("p", "We aim to collect only information that is relevant to the RidersFanatics database."),
            ("p", "We do not intentionally collect or publish private or confidential information."),
        ]),
        ("02 — Public Information", [
            ("p", "RidersFanatics may display publicly available information about:"),
            ("ul", ["Riders", "Teams", "Brands", "Equipment", "Events", "Competitions", "Results", "Rankings", "Sponsors", "Public partnerships"]),
            ("p", "For Riders, this may include information such as:"),
            ("ul", ["Name", "Nationality", "Discipline", "Competition category", "Team", "Public social media profiles", "Sponsors", "Bike and equipment", "Competition participation", "Results", "Rankings", "Publicly available sporting statistics"]),
            ("p", "For Teams, Brands and Events, RidersFanatics may display publicly available information such as official names, websites, social profiles, riders, partnerships, sponsors, equipment, dates, locations and competition information."),
        ]),
        ("03 — Sources", [
            ("p", "We prioritize reliable and publicly accessible sources, including:"),
            ("ul", ["Official federation and competition websites", "Official event organizers", "Team websites", "Brand websites", "Riders’ public social media profiles", "Official public announcements", "Press releases", "Public competition results and rankings"]),
            ("p", "Information from several sources may be combined to create a structured profile or relationship between a Rider, Team, Brand, Equipment item or Event."),
            ("p", "RidersFanatics does not knowingly use leaked databases, private accounts or unauthorized sources."),
        ]),
        ("04 — What We Do Not Collect", [
            ("p", "RidersFanatics does not intentionally collect information unrelated to a person’s public sporting activity."),
            ("p", "We do not aim to publish:"),
            ("ul", ["Private home addresses", "Private telephone numbers", "Private email addresses", "Private social media content", "Login credentials", "Payment information", "Private conversations", "Information obtained from private databases"]),
            ("p", "For young riders, additional care is taken to avoid unnecessary private information."),
        ]),
        ("05 — Accuracy and Historical Information", [
            ("p", "Information in the riding world changes frequently."),
            ("p", "A rider may change team, sponsors or equipment. Event information and results may also be updated after publication."),
            ("p", "RidersFanatics makes reasonable efforts to keep information accurate and relevant, but we cannot guarantee that every item is always complete or immediately up to date."),
            ("p", "Some information may remain visible as part of the historical record."),
            ("p", "For example:"),
            ("ul", ["Previous teams", "Previous sponsors", "Past competition results", "Historical rankings", "Previous equipment", "Past event participation"]),
            ("p", "Historical information may remain available when it is relevant to understanding a rider, team, brand or competition history."),
        ]),
        ("06 — Corrections and Updates", [
            ("p", "Something wrong or outdated?"),
            ("p", "Riders, Teams, Brands and Event organizers can request a correction or update at any time."),
            ("p", "When contacting us, please provide:"),
            ("ul", ["The page concerned", "The information that should be corrected", "The correct information", "When possible, an official or publicly accessible source confirming the change"]),
            ("p", "This allows us to review updates efficiently and reduce inaccurate edits."),
            ("p", "Privacy and correction requests can be sent to:"),
            ("email", CONTACT_EMAIL),
            ("p", "Each request is reviewed individually."),
        ]),
        ("07 — Visitor and Email Data", [
            ("p", "RidersFanatics does not require visitors to create an account."),
            ("p", "We do not maintain an internal user account database."),
            ("p", "RidersFanatics also does not maintain its own database of visitor email addresses."),
            ("p", "If you contact us through the website, your email address is used only so that we can receive and respond to your message."),
            ("p", "It is not automatically used to create a user profile or added to a marketing database."),
            ("p", "Contact messages may exist in the email systems used to receive and respond to your request."),
            ("p", "RidersFanatics does not sell, rent or commercially distribute visitor email addresses."),
        ]),
        ("08 — Newsletter", [
            ("p", "If you voluntarily subscribe to the RidersFanatics newsletter, your email address may be processed by our newsletter provider, currently Brevo."),
            ("p", "The address is used only for the newsletter you requested."),
            ("p", "You may unsubscribe at any time using the unsubscribe link included in the emails."),
            ("p", "RidersFanatics does not maintain a separate internal copy of the newsletter email database."),
            ("p", "The newsletter provider may retain information necessary to manage subscriptions, consent and unsubscribe requests."),
        ]),
        ("09 — Technical Data and Third Parties", [
            ("p", "When you visit RidersFanatics, limited technical information may be processed automatically by the website infrastructure."),
            ("p", "This may include:"),
            ("ul", ["IP address", "Browser information", "Device information", "Requested URL", "Date and time of access", "Security or technical logs"]),
            ("p", "This information is used for website operation, security and reliability."),
            ("p", "RidersFanatics may also use third-party services for hosting, email delivery, security and other technical functions."),
            ("p", "These providers may process limited information when necessary to provide their services."),
        ]),
        ("10 — Cookies, Advertising, Analytics and Affiliate Links", [
            ("p", "Preproduction displays a local advertising preview with no advertising cookies or external ad requests. Live advertising is disabled by default. When explicitly enabled, Google AdSense supplies advertisements in the footer only after advertising consent from a certified consent platform. Google and its advertising partners may process IP addresses, device information and cookies for ad delivery, measurement and, where you consent, personalization. Google’s consent message lets visitors in the EEA, the UK and Switzerland accept, refuse or manage these choices. You can reopen it using Privacy and cookie settings in the footer on every page. Withdrawing advertising consent reloads the page to stop the advertising scripts. Refusing consent does not restrict access to the site."),
            ("p", "RidersFanatics aims to limit unnecessary tracking."),
            ("p", "Google Analytics 4 is used to understand which rider, equipment and competition pages are useful. Its measurement identifier is G-G82BKEDZ6P."),
            ("p", "Analytics stays disabled until you explicitly accept audience measurement. Advertising personalization signals and Google signals are disabled. Refusing Analytics does not limit access to any content."),
            ("p", "Your choice is stored locally in your browser. You can change it at any time using the Analytics preferences control in the footer. Withdrawing consent stops new Analytics events from that browser."),
            ("p", "Some links on RidersFanatics may be affiliate links."),
            ("p", "When you follow an affiliate link, the external website may use referral identifiers or cookies to determine that the visit originated from RidersFanatics."),
            ("p", "Purchases are completed directly with the third-party retailer."),
            ("p", "RidersFanatics does not receive or store your bank card or payment credentials from those retailers."),
        ]),
        ("11 — No Sale of Personal Data", [
            ("p", "RidersFanatics does not sell personal information."),
            ("p", "We do not sell rider information, visitor information or email addresses to data brokers."),
            ("p", "Our database is designed to organize publicly accessible sporting information, not to create a marketplace for private personal data."),
        ]),
        ("12 — Your Rights", [
            ("p", "Depending on applicable law and the type of information concerned, you may have rights including:"),
            ("ul", ["Access", "Correction", "Deletion in applicable circumstances", "Restriction of processing", "Objection to certain processing", "Withdrawal of consent where consent is used", "Complaint to the competent data protection authority"]),
            ("p", "In France, the competent authority is the CNIL."),
            ("p", "Requests can be sent to:"),
            ("email", CONTACT_EMAIL),
        ]),
        ("13 — Young Riders", [
            ("p", "Some competitions featured on RidersFanatics may include minors."),
            ("p", "For young riders, RidersFanatics aims to display only information relevant to their public sporting activity and already made public through appropriate sporting or official sources."),
            ("p", "We do not intentionally publish private addresses, private contact information, school information or other unnecessary personal information about minors."),
            ("p", "Requests concerning information about a young rider can be sent to:"),
            ("email", CONTACT_EMAIL),
        ]),
        ("14 — Changes to This Policy", [
            ("p", "RidersFanatics may update this Privacy Policy when the website, services or legal requirements change."),
            ("p", "The latest revision date will always appear at the top of this page."),
        ]),
        ("Contact", [
            ("p", "For privacy questions, corrections or data requests:"),
            ("email", CONTACT_EMAIL),
            ("site", SITE_URL),
        ]),
    ]

    body = [
        '<section class="privacy-introduction">',
        '<p>RidersFanatics is a public information platform dedicated to riders, teams, brands, equipment and events.</p>',
        '<p>Our goal is to organize information that is already publicly accessible and make it easier to discover, compare and explore.</p>',
        '<p>We do not build private profiles.</p>',
        '<p class="privacy-principles"><strong>PUBLIC INFORMATION · NO USER ACCOUNTS · NO INTERNAL EMAIL DATABASE · NO DATA SALES</strong></p>',
        '</section>',
    ]
    for heading, entries in sections:
        body.append(f'<section><h2>{esc(heading)}</h2>')
        for kind, value in entries:
            if kind == "p":
                body.append(f'<p>{esc(value)}</p>')
            elif kind == "ul":
                body.append('<ul>' + ''.join(f'<li>{esc(item)}</li>' for item in value) + '</ul>')
            elif kind == "email":
                body.append(f'<p><strong><a href="mailto:{esc_attr(value)}">{esc(value)}</a></strong></p>')
            elif kind == "site":
                body.append(f'<p><strong>{SITE_NAME}</strong><br><a href="{esc_attr(value)}">ridersfanatics.com</a></p>')
        body.append('</section>')

    html = head(
        f"Privacy Policy | {SITE_NAME}", description, "", body_class="guide-page privacy-page",
        canonical_path=path, page_type="article",
        schemas=[
            {"@context": "https://schema.org", "@type": "WebPage", "name": "Privacy Policy",
             "description": description, "dateModified": updated, "url": absolute_url(path),
             "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL}},
            breadcrumb_schema([("Home", "/"), ("Privacy Policy", path)]),
        ],
    )
    html += header_html("")
    html += f'''<main><article>
<header class="guide-hero"><div class="wrap"><div class="label">Public information · Privacy</div><h1>Privacy Policy</h1><p class="lead">How RidersFanatics handles public sporting information and the limited data involved when people visit or contact the platform.</p><div class="guide-meta"><span>{SITE_NAME}</span><time datetime="{updated}">Last updated: {updated_label}</time></div></div></header>
<div class="wrap guide-layout"><div class="guide-content">{"".join(body)}</div>
<aside class="guide-sidebar"><div class="guide-card"><h2>Contact</h2><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a><a href="contact.html">Contact RidersFanatics</a></div></aside></div>
</article></main>'''
    return html + footer_html("")

def build_contact_page():
    path = "/contact.html"
    description = "Contact RidersFanatics to report a correction, share a reliable source, discuss equipment data or ask a partnership question."
    html = head(
        f"Contact {SITE_NAME} | Rider & Equipment Database", description, "",
        body_class="guide-page contact-page", canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "ContactPage",
             "name": f"Contact {SITE_NAME}", "description": description,
             "url": absolute_url(path), "dateModified": SITE_UPDATED,
             "mainEntity": {"@type": "Organization", "name": SITE_NAME,
                            "url": SITE_URL,
                            "email": f"mailto:{CONTACT_EMAIL}",
                            "contactPoint": {"@type": "ContactPoint",
                                             "contactType": "customer support",
                                             "email": CONTACT_EMAIL,
                                             "availableLanguage": ["English", "French"]}}},
            breadcrumb_schema([("Home", "/"), ("Contact", path)]),
        ],
    )
    html += header_html("")
    html += f'''<main><article>
<header class="guide-hero"><div class="wrap"><div class="label">Corrections · Sources · Partnerships</div><h1>Contact RidersFanatics</h1><p class="lead">Found an outdated result or a component we should recheck? Send the source and context that will help us verify it.</p><div class="guide-meta"><span>English or French</span><span>Direct email available</span></div></div></header>
<div class="wrap">{breadcrumb_html([("Home", "./"), ("Contact", "contact.html")])}</div>
<div class="wrap contact-layout">
  <section class="contact-intro" aria-labelledby="contact-intro-title">
    <div class="label">A useful message includes</div>
    <h2 id="contact-intro-title">Enough detail to verify.</h2>
    <ul class="contact-checklist">
      <li><strong>Correction</strong><span>The rider, result or component concerned.</span></li>
      <li><strong>Context</strong><span>The race, run, date or setup involved.</span></li>
      <li><strong>Evidence</strong><span>A public team, rider, brand or event source when possible.</span></li>
    </ul>
    <div class="contact-direct"><span>Prefer your email app?</span><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></div>
  </section>
  <section class="contact-panel" aria-labelledby="contact-form-title">
    <div class="label">Send a message</div>
    <h2 id="contact-form-title">What should we look at?</h2>
    <form class="contact-form" data-contact action="contact-submit.php" method="post">
      <div class="contact-field-row">
        <div class="contact-field"><label for="contact-name">Name <span aria-hidden="true">*</span></label><input id="contact-name" name="name" type="text" autocomplete="name" maxlength="100" required></div>
        <div class="contact-field"><label for="contact-email">Email <span aria-hidden="true">*</span></label><input id="contact-email" name="email" type="email" autocomplete="email" maxlength="254" required></div>
      </div>
      <div class="contact-field"><label for="contact-reason">Reason <span aria-hidden="true">*</span></label><select id="contact-reason" name="reason" required><option value="">Choose one</option><option value="correction">Data correction</option><option value="source">New source or equipment update</option><option value="partnership">Partnership or media</option><option value="technical">Website issue</option><option value="other">Other</option></select></div>
      <div class="contact-field"><label for="contact-page">Relevant page <span>optional</span></label><input id="contact-page" name="page_url" type="url" inputmode="url" maxlength="500" placeholder="https://ridersfanatics.com/..."></div>
      <div class="contact-field"><label for="contact-message">Message <span aria-hidden="true">*</span></label><textarea id="contact-message" name="message" rows="8" minlength="10" maxlength="5000" required></textarea><small>Do not include sensitive personal information.</small></div>
      <label class="contact-consent"><input name="consent" type="checkbox" value="yes" required><span>I agree that RidersFanatics uses these details to answer my request. See the <a href="privacy.html">privacy policy</a>. <span aria-hidden="true">*</span></span></label>
      <div class="contact-trap" aria-hidden="true"><label>Company<input type="text" name="company" tabindex="-1" autocomplete="off"></label></div>
      <input type="hidden" name="form_started" value="">
      <button class="btn btn-solid contact-submit" type="submit">Send message</button>
      <p class="contact-status" data-contact-status role="status" aria-live="polite"></p>
      <p class="contact-required"><span aria-hidden="true">*</span> Required fields</p>
    </form>
  </section>
</div></article></main>'''
    html += footer_html("")
    return html

def build_trust_pages():
    return {
        "about.html": build_editorial_page(
            "about", "About RidersFanatics",
            "Learn how RidersFanatics connects professional riders, competitions, equipment and results in one independent database.",
            "Independent rider and equipment database",
            "RidersFanatics documents professional riders, race equipment and results across competitions and disciplines.",
            [
                ("Our purpose", ["RidersFanatics was created to make professional downhill equipment easier to explore. Rider information, race results and identifiable bike components are connected in one structured database, so fans can move from a rider to a setup, from a component to the riders using it, and from equipment trends to sporting results.", "The site is designed for riders, fans, mechanics and journalists who want a clearer view of the equipment used at the highest level of downhill racing."]),
                ("Independent and unofficial", ["RidersFanatics is an independent editorial project. It is not an official UCI website and is not operated by, endorsed by or affiliated with the riders, teams, race organisers or manufacturers referenced on its pages.", "Brand names, rider names and product names remain the property of their respective owners and are used for identification and editorial reporting."]),
                ("What the database covers", [f"The 2026 database currently connects {RIDER_COUNT} elite riders with teams, public career information, race results and identified equipment across frames, suspension, cockpit, drivetrain, wheels, tires and protection.", "The scope will grow when reliable information adds genuine value. RidersFanatics does not publish speculative specifications simply to fill an empty field."]),
                ("Transparency", ["Equipment can change between practice, qualifying and race runs. Prototypes can also differ from products sold to the public. Every setup should therefore be understood as a documented snapshot based on the best public information available at the time.", "The full collection and ranking principles are explained on the methodology page."]),
            ],
        ),
        "methodology.html": build_editorial_page(
            "methodology", "Data methodology",
            "How RidersFanatics collects, verifies, updates and ranks professional rider, competition, result and equipment data.",
            "Sources, verification and limitations",
            "A transparent explanation of how rider profiles, equipment records and season rankings are assembled and how uncertainty is handled.",
            [
                ("Sources used", ["The database is assembled from publicly available material including official event information, team and rider communications, manufacturer product pages, public sponsor listings, race photography and reputable event coverage.", "A manufacturer link identifies the product family but does not by itself prove every internal tune, prototype part or race-day setting."]),
                ("Equipment identification", ["A component is recorded when its brand or model can be identified with reasonable confidence. Model names are normalised so small differences in punctuation, accents or naming do not fragment the statistics.", "When only a brand is known, the database avoids inventing a model. When a component remains uncertain, it may be omitted until stronger evidence is available."]),
                ("Updates", ["Race results and standings are updated as new season data is imported. Equipment records are updated when a verifiable change is identified; the absence of a new entry does not mean that every component was physically rechecked after every run or every race.", f"The global update date describes the most recent database publication, not a guarantee that all {RIDER_COUNT} setups were independently reconfirmed on that day."]),
                ("Equipment rankings", ["Equipment rankings combine the current season points of tracked riders associated with a product. They describe competitive presence within this dataset; they are not laboratory tests and do not prove that one product is objectively better than another.", "The number and performance of sponsored riders strongly influence these totals. Rankings should be read alongside rider count, category and season context."]),
                ("Corrections", ["Corrections should include the rider, component or result concerned, the proposed change, the relevant race or date and a public source that supports the correction.", f"Send a correction through the contact page or email {CONTACT_EMAIL}. Every proposed change is checked against a reliable public source before publication."]),
            ],
        ),
        "data-license.html": build_editorial_page(
            "data-license", "RidersFanatics Dataset License 1.0",
            "Terms for accessing, citing and reusing the RidersFanatics professional rider, competition and equipment datasets.",
            "Dataset access and reuse",
            "These terms explain which parts of the RidersFanatics datasets may be reused and how attribution must be provided.",
            [
                ("Permitted use", ["The public RidersFanatics datasets may be viewed, linked to and cited for personal, educational, journalistic and research purposes. Short extracts may be reproduced when they are necessary to support commentary or analysis.", "Any reuse must clearly credit RidersFanatics and include a direct link to the relevant dataset page. The data must not be presented as official information from a rider, team, organiser, governing body or manufacturer."]),
                ("Permission required", [f"Bulk republication, systematic redistribution, resale, commercial database use or the creation of a substantially similar competing dataset requires prior written permission from {CONTACT_EMAIL}.", "Automated access must respect the site's technical limits and must not interfere with availability, security or normal operation."]),
                ("Third-party rights", ["This license applies only to the original selection, organisation, normalisation and presentation produced by RidersFanatics. Rider names, brand names, trademarks, photographs, event information and source material may remain subject to rights held by their respective owners."]),
                ("Accuracy and changes", ["The datasets are provided for information without a guarantee of completeness or uninterrupted availability. Equipment can change between runs, and prototypes may differ from retail products.", "RidersFanatics may correct records and update these terms. Dataset pages identify their current publication date, and this page identifies version 1.0 of the reuse terms."]),
            ],
        ),
        "affiliate-disclosure.html": build_editorial_page(
            "affiliate-disclosure", "Affiliate disclosure",
            "How affiliate product links support RidersFanatics and how commercial links are separated from independent equipment data.",
            "Commercial transparency",
            "Some product links may generate a commission, but affiliate availability does not determine which riders, components or results appear in the database.",
            [
                ("How affiliate links work", ["Some external product links are affiliate links. If a visitor follows one of these links and completes a qualifying purchase, RidersFanatics may receive a commission without increasing the visitor's purchase price."]),
                ("Editorial independence", ["Equipment is recorded because it is publicly associated with a tracked rider, not because a retailer offers a commission. A product without an affiliate link can rank above a monetised product, and many tracked components have no commercial link at all."]),
                ("Buying decisions", ["Race equipment may be a prototype, a team-specific tune or a configuration that differs from a retail product. Visitors should verify compatibility, sizing, specification, warranty and local availability with the manufacturer or retailer before buying."]),
            ],
        ),
        "advertise.html": build_editorial_page(
            "advertise", "Advertise with RidersFanatics",
            "Direct advertising and partnership opportunities across RidersFanatics rider, competition and equipment pages.",
            "Direct partnerships",
            "Reach an audience actively exploring professional riders, race results and identifiable equipment through a clear, lightweight placement.",
            [
                ("Available placement", ["The primary partnership placement appears immediately before the footer across core RidersFanatics pages. It is designed for one clearly identified advertiser at a time, with a visual, short message and destination link.", "Campaigns can be scheduled and measured without adding third-party advertising scripts to the site."]),
                ("Suitable partners", ["Relevant campaigns may include mountain-bike equipment, protection, apparel, destinations, events, coaching and services that genuinely fit the RidersFanatics audience.", "Advertising availability never determines rider coverage, competition results or equipment rankings."]),
                ("Campaign requirements", ["Advertisers must provide the campaign name, destination URL, approved visual, start and end dates, target markets and confirmation that they hold the necessary rights to the supplied material.", "Every paid placement is clearly labelled as advertising and outbound commercial links are marked as sponsored."]),
                ("Request a proposal", [f"Contact {CONTACT_EMAIL} with the subject ‘Advertising’ and include your brand, campaign objective, preferred dates and destination markets.", "Audience figures and pricing will be shared from verified traffic data rather than estimated or invented reach."]),
            ],
        ),
        "privacy.html": build_privacy_page(),
    }

# ---------------------------------------------------------------- index page

def rider_card(r, asset_prefix="", rider_prefix=None, sports=None):
    rider_prefix = f"{asset_prefix}riders/" if rider_prefix is None else rider_prefix
    photo = has_photo(r["slug"])
    if photo:
        photo_html = (f'<img src="{asset_prefix}assets/img/riders/{photo}?v={BUILD_VERSION}" '
                      f'alt="{esc(r["display_name"])}" loading="lazy" decoding="async" width="400" height="400">')
    else:
        photo_html = f'<span class="initials">{esc(initials(r))}</span>'
    cat = esc(r.get("gender_category") or "")
    search_blob = " ".join([
        r.get("display_name",""), r.get("country") or "", r.get("team") or "", cat
    ]).lower()
    sport_attr = " ".join(sports or [])
    return f"""<a class="rider-card reveal" href="{rider_prefix}{r['slug']}.html" data-category="{cat}" data-sports="{esc_attr(sport_attr)}" data-search="{esc(search_blob)}">
        <div class="photo">
          {photo_html}
          <span class="badge">{cat}</span>
        </div>
        <div class="info">
          <span class="country">{esc(r.get('country') or '—')}</span>
          <h3>{esc(r['display_name'])}</h3>
          <span class="team">{esc(r.get('team') or 'Privateer')}</span>
        </div>
      </a>"""

def random_rider_button(riders, asset_prefix="", solid=True, label="Random rider"):
    """CTA that opens a different rider each time, favouring documented setups.

    The href points at a real rider page so the button still works without
    JavaScript; site.js picks a random one on load and on every click. The
    fallback target is fixed rather than random so rebuilds stay reproducible."""
    slugs = [r["slug"] for r in riders]
    equipped_slugs = [
        r["slug"]
        for r in riders
        if any(
            isinstance(item, dict)
            and any(str(item.get(field) or "").strip() for field in ("category", "brand", "model_detail"))
            for item in (r.get("equipment") or [])
        )
    ]
    button_class = "btn btn-solid" if solid else "btn"
    if not slugs:
        return f'<a href="{asset_prefix}riders.html" class="{button_class}">Browse riders</a>'
    return (f'<a href="{asset_prefix}riders/{slugs[0]}.html" class="{button_class}" '
            f'data-random-rider="{",".join(slugs)}" '
            f'data-random-rider-priority="{",".join(equipped_slugs)}" '
            f'data-random-rider-priority-chance="{RANDOM_RIDER_EQUIPMENT_CHANCE}" '
            f'data-rider-prefix="{asset_prefix}riders/">{esc(label)}</a>')

def seasonal_panorama_html():
    """Seasonal scenery for the isolated preproduction homepage."""
    trees = ''.join(f'<div class="season-tree" style="--tx:{x}%;--ts:{0.6 + i * 0.12}"></div>'
                    for i, x in enumerate((5, 12, 19, 28, 34)))
    return f'''<div class="season-panorama" aria-hidden="true">
      <div class="season-sun"></div>
      <div class="season-peak back"><div class="season-snow-cover"></div></div>
      <div class="season-peak"><div class="season-snow-cover"></div></div>
      <div class="season-peak front"><div class="season-snow-cover"></div></div>
      <div class="season-ground"></div>{trees}
    </div><div class="season-shine" aria-hidden="true"></div>
    <div class="season-weather" aria-hidden="true"></div>'''


def seasonal_explore_html(winter_counts=None):
    return f'''<section class="season-explore" aria-labelledby="season-explore-title" data-season-scope="winter" hidden>
      <div class="wrap"><div class="season-explore-heading">
        <h2 id="season-explore-title">Explore</h2>
        <span id="season-appearance-status" role="status" aria-live="polite">Winter</span>
      </div><nav class="season-destinations" aria-label="Explore Ski and Snowboard">
        <a href="winter/competitions.html"><span>Competitions</span><span aria-hidden="true">↗</span></a>
        <a href="winter/riders.html#grid"><span>Riders</span><span aria-hidden="true">↗</span></a>
        <a href="winter/equipment.html"><span>Equipment</span><span aria-hidden="true">↗</span></a>
      </nav></div>
    </section>'''


def build_index(riders, women_count, men_count, winter_counts=None, source_rider_count=None,
                winter_riders=None):
    displayed_rider_count = (
        source_rider_count
        if WINTER_ENABLED and source_rider_count is not None
        else len(riders)
    )
    prefix = ""
    faq_schema = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": "Where does this data come from?", "acceptedAnswer": {"@type": "Answer", "text": "Setups and results are tracked from official competition information, team communications, manufacturer material and public sponsor listings."}},
            {"@type": "Question", "name": "Are the shop links affiliate links?", "acceptedAnswer": {"@type": "Answer", "text": "Some product links are affiliate links. RidersFanatics may earn a commission on qualifying purchases at no extra cost to the visitor."}},
            {"@type": "Question", "name": "How often is the equipment data updated?", "acceptedAnswer": {"@type": "Answer", "text": "Results are updated during the season and equipment is updated when a verifiable change is identified."}},
            {"@type": "Question", "name": "How are corrections handled?", "acceptedAnswer": {"@type": "Answer", "text": "Corrections are checked against a public source before publication. The methodology page explains the evidence required and current submission status."}},
            {"@type": "Question", "name": "Is Rider Fanatic the same as RidersFanatics?", "acceptedAnswer": {"@type": "Answer", "text": "Yes. Rider Fanatic, RiderFanatic and Riders Fanatics are common searches for RidersFanatics, the independent rider, equipment and race-results database at ridersfanatics.com."}},
        ],
    }
    html = head(
        f"{SITE_NAME} | Ski, Snowboard & Bike Downhill",
        "RidersFanatics — also searched as Rider Fanatic or RiderFanatic — connects professional ski, snowboard and bike downhill riders with competitions, equipment, setups and race results.",
        prefix,
        body_class="home-page seasonal-home" if WINTER_ENABLED else "home-page",
        canonical_path="/",
        schemas=[
            {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "alternateName": ["RiderFanatic", "Rider Fanatic", "Riders Fanatics"], "url": SITE_URL + "/", "description": "Professional ski, snowboard and bike downhill riders, competitions, equipment, setups and race results."},
            {"@context": "https://schema.org", "@type": "Organization", "name": SITE_NAME, "alternateName": ["RiderFanatic", "Rider Fanatic", "Riders Fanatics"], "url": SITE_URL + "/", "logo": absolute_url("/assets/img/brand/freeride-fanatics-summer.png")},
            faq_schema,
        ],
    )
    if WINTER_ENABLED:
        html = html.replace(
            '</head>',
            (f'<meta name="rf-source-rider-count" content="{displayed_rider_count}">\n' if IS_PREPROD else '') +
            f'<link rel="stylesheet" href="assets/css/seasonal-home.css?v={BUILD_VERSION}">\n</head>',
        )
    winter_counts = winter_counts or {}
    winter_riders = winter_riders or []
    winter_ski_riders = [
        rider for rider in winter_riders
        if rider_has_winter_discipline(rider, "ski")
    ]
    winter_snowboard_riders = [
        rider for rider in winter_riders
        if rider_has_winter_discipline(rider, "snowboard")
    ]
    html += header_html(prefix, active="riders", seasonal=WINTER_ENABLED, seasonal_counts=winter_counts)
    html += f"""
<main id="main-content">
<section class="hero home-hero">
  {seasonal_panorama_html() if WINTER_ENABLED else hero_waves_svg()}
  <div class="wrap hero-inner">
    {('<div data-season-scope="summer">' if WINTER_ENABLED else '')}
    <div class="label">Professional racing · Riders · Equipment · Results</div>
    <h1>Their <em>exact</em> setup. Your next upgrade.</h1>
    <p class="sub">Track {displayed_rider_count} professional riders, explore their race setups and compare the equipment they trust across competitions.</p>
    <div class="hero-ctas">
      {random_rider_button(riders)}
      <a href="competitions.html" class="btn">Explore competitions</a>
    </div>
    <div class="ticker-wrap">
      <div class="ticker-track">
        <a href="riders.html#grid"><b>Rider</b> Profiles</a><span class="dot">·</span><a href="#equipment"><b>Pro</b> Setups</a><span class="dot">·</span><a href="standings.html"><b>All</b> Standings</a><span class="dot">·</span><a href="#rankings"><b>Check</b> Rankings</a><span class="dot">·</span><a href="#equipment"><b>Equipment</b> Details</a><span class="dot">·</span><a href="#equipment"><b>Shop</b> the Gear</a><span class="dot">·</span>
        <a href="riders.html#grid" aria-hidden="true" tabindex="-1"><b>Rider</b> Profiles</a><span class="dot" aria-hidden="true">·</span><a href="#equipment" aria-hidden="true" tabindex="-1"><b>Pro</b> Setups</a><span class="dot" aria-hidden="true">·</span><a href="standings.html" aria-hidden="true" tabindex="-1"><b>All</b> Standings</a><span class="dot" aria-hidden="true">·</span><a href="#rankings" aria-hidden="true" tabindex="-1"><b>Check</b> Rankings</a><span class="dot" aria-hidden="true">·</span><a href="#equipment" aria-hidden="true" tabindex="-1"><b>Equipment</b> Details</a><span class="dot" aria-hidden="true">·</span><a href="#equipment" aria-hidden="true" tabindex="-1"><b>Shop</b> the Gear</a><span class="dot" aria-hidden="true">·</span>
      </div>
    </div>
    {('</div><div class="season-winter-intro" data-season-scope="winter" hidden>'
      '<div class="label">Professional freeride · Riders · Equipment · Results</div>'
      '<h1>Their <em>exact</em> setup. Your next line.</h1>'
      f'<p class="sub">Track {len(winter_riders)} ski and snowboard athletes, explore their competition results and compare their documented equipment.</p>'
      '<div class="hero-ctas">'
      f'{random_rider_button(winter_ski_riders, asset_prefix="winter/", label="Random skier")}'
      f'{random_rider_button(winter_snowboard_riders, asset_prefix="winter/", solid=False, label="Random snowboarder")}'
      '</div></div>' if WINTER_ENABLED else '')}
  </div>
</section>

{seasonal_explore_html(winter_counts) if WINTER_ENABLED else ""}

{('<div data-season-scope="summer">' if WINTER_ENABLED else '')}
{build_rankings_section(riders)}

{build_best_equipment_carousel(riders)}
{('</div>' if WINTER_ENABLED else '')}

<section class="section" id="faq">
  <div class="wrap">
    <div class="section-head">
      <div>
        <div class="label">Questions</div>
        <h2>FAQ</h2>
      </div>
    </div>
    <div class="faq">
      <div class="faq-item">
        <h3><button class="faq-q" type="button" id="faq-question-1" aria-expanded="false" aria-controls="faq-answer-1"><span><span class="faq-num">Q1</span>Where does this data come from?</span><span class="plus" aria-hidden="true">+</span></button></h3>
        <div class="faq-a" id="faq-answer-1" role="region" aria-labelledby="faq-question-1" hidden><p>Every setup is tracked from official competition information, team press releases, manufacturer material and public sponsor listings. Each result remains attached to its competition and season.</p></div>
      </div>
      <div class="faq-item">
        <h3><button class="faq-q" type="button" id="faq-question-2" aria-expanded="false" aria-controls="faq-answer-2"><span><span class="faq-num">Q2</span>Are the "Shop" links affiliate links?</span><span class="plus" aria-hidden="true">+</span></button></h3>
        <div class="faq-a" id="faq-answer-2" role="region" aria-labelledby="faq-question-2" hidden><p>Yes — some product links on this site are affiliate links. We may earn a commission on qualifying purchases at no extra cost to you.</p></div>
      </div>
      <div class="faq-item">
        <h3><button class="faq-q" type="button" id="faq-question-3" aria-expanded="false" aria-controls="faq-answer-3"><span><span class="faq-num">Q3</span>How often is the kit list updated?</span><span class="plus" aria-hidden="true">+</span></button></h3>
        <div class="faq-a" id="faq-answer-3" role="region" aria-labelledby="faq-question-3" hidden><p>Results are updated during the season. Equipment is updated when a verifiable change is identified; the global update date does not mean every setup was independently rescanned after every race.</p></div>
      </div>
      <div class="faq-item">
        <h3><button class="faq-q" type="button" id="faq-question-4" aria-expanded="false" aria-controls="faq-answer-4"><span><span class="faq-num">Q4</span>How are corrections handled?</span><span class="plus" aria-hidden="true">+</span></button></h3>
        <div class="faq-a" id="faq-answer-4" role="region" aria-labelledby="faq-question-4" hidden><p>Corrections are checked against a public source before publication. See our <a href="methodology.html">data methodology</a> for the evidence required and current submission status.</p></div>
      </div>
      <div class="faq-item">
        <h3><button class="faq-q" type="button" id="faq-question-5" aria-expanded="false" aria-controls="faq-answer-5"><span><span class="faq-num">Q5</span>Is Rider Fanatic the same as RidersFanatics?</span><span class="plus" aria-hidden="true">+</span></button></h3>
        <div class="faq-a" id="faq-answer-5" role="region" aria-labelledby="faq-question-5" hidden><p>Yes. Rider Fanatic, RiderFanatic and Riders Fanatics are common ways people search for <strong>RidersFanatics</strong>, our independent professional rider, equipment and race-results database.</p></div>
      </div>
    </div>
  </div>
</section>
"""
    html += f"""
<section class="cta-dark">
  {cta_waves_svg()}
  <div class="wrap cta-inner">
    <div class="cta-copy">
      <div class="label">RidersFanatics newsletter</div>
      <h2>Race updates. No noise.</h2>
      <p class="sub"{(' data-season-scope="summer"' if WINTER_ENABLED else '')}>The useful changes from the downhill paddock, sent only when there is something worth sharing.</p>
      {('<p class="sub" data-season-scope="winter" hidden>The useful changes from ski and snowboard freeride, sent only when there is something worth sharing.</p>' if WINTER_ENABLED else '')}
      <ul class="newsletter-benefits" aria-label="Newsletter content">
        <li>Race results</li><li>Pro setup updates</li><li>New equipment</li>
      </ul>
    </div>
    <div class="cta-signup">
      {newsletter_form_html()}
    </div>
  </div>
</section>
"""
    html += "</main>"
    html += footer_html(prefix, seasonal=WINTER_ENABLED)
    if WINTER_ENABLED:
        html = html.replace('</body>', f'<script src="assets/js/seasonal-home.js?v={BUILD_VERSION}"></script>\n</body>')
    return html

def build_standings(riders):
    """Full season standings: every rider ranked by points, plus a per-round
    breakdown, and a team table. Events come from the data so a new round on the
    sheet adds its column on the next build."""
    prefix = ""
    competition_names = {h.get("category") for r in riders
                         for h in r.get("competition_history") or [] if h.get("category")}
    competitions = sorted(
        competition_names,
        key=lambda comp: (
            -sum(1 for rider in riders for result in rider.get("competition_history") or []
                 if result.get("category") == comp),
            norm_product_text(comp),
        ),
    )

    def events_for(comp):
        """Rounds in season order.

        No rider has scored in every round, so no single history gives the full
        calendar — but each one is a subsequence of it. Topologically sorting the
        'this round came before that one' pairs recovers the true order."""
        succ, indeg, seen = {}, {}, []
        for r in riders:
            seq = [h["event"] for h in r.get("competition_history") or []
                   if h.get("category") == comp]
            for ev in seq:
                if ev not in indeg:
                    indeg[ev], succ[ev] = 0, set()
                    seen.append(ev)
            for a, b in zip(seq, seq[1:]):
                if b not in succ[a]:
                    succ[a].add(b)
                    indeg[b] += 1

        order, ready = [], [e for e in seen if indeg[e] == 0]
        while ready:
            ready.sort(key=seen.index)  # deterministic tie-break
            ev = ready.pop(0)
            order.append(ev)
            for nxt in succ[ev]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    ready.append(nxt)
        # contradictory data would leave a cycle — fall back rather than drop rounds
        return order if len(order) == len(seen) else seen

    def points_map(r, comp):
        return {h["event"]: h.get("points")
                for h in r.get("competition_history") or [] if h.get("category") == comp}

    def result_map(r, comp):
        """event -> label shown in the cell tooltip ('3rd', 'DNF', …)."""
        out = {}
        for h in r.get("competition_history") or []:
            if h.get("category") != comp:
                continue
            out[h["event"]] = h.get("result") or ordinal(history_place(h))
        return out

    def rider_rows(group, comp, events):
        entries = []
        for r in riders:
            if r.get("gender_category") != group:
                continue
            pts = points_map(r, comp)
            results = result_map(r, comp)
            total = sum(v for v in pts.values() if v)
            if not total and not results:
                continue
            entries.append((total, r, pts, results))
        entries.sort(key=lambda e: competition_rank_key(e[1], comp))

        rows = []
        for i, (total, r, pts, res) in enumerate(entries, start=1):
            team = rider_team_for_competition(r, comp) or "Privateer"
            cells = []
            for ev in events:
                p = pts.get(ev)
                label = res.get(ev)
                title = f' title="{esc(label)}"' if label else ""
                cls = " scored" if p else " blank"
                cells.append(f'<td class="rd{cls}"{title}>{p if p else "·"}</td>')
            medal = f" p{i}" if i <= 3 else ""
            search_blob = " ".join([r["display_name"], team,
                                    r.get("country") or "", r.get("country_code") or ""]).lower()
            rows.append(f"""<tr data-standing-row data-search="{esc(search_blob)}">
            <td class="pos{medal}">{i}</td>
            <td class="who"><a href="riders/{r['slug']}.html">{esc(r['display_name'])}</a>
              <span class="sub">{esc(team)}</span>
              <span class="mobile-total">{total} pts</span></td>
            <td class="nat">{esc(r.get('country_code') or '')}</td>
            {"".join(cells)}
            <td class="total">{total}</td>
          </tr>""")
        return rows, len(entries)

    def team_rows(comp, events):
        del events
        participating_entries = []
        for r in riders:
            if competition_has_participation(r, comp):
                pts = points_map(r, comp)
                total = sum(v for v in pts.values() if v)
                participating_entries.append((r, total))
        team_entries = [
            (r, total, team)
            for r, total in participating_entries
            if (team := rider_team_for_competition(r, comp))
        ]
        if not team_entries:
            return [], 0
        totals, members = {}, {}
        for r, total, team in team_entries:
            totals[team] = totals.get(team, 0) + total
            members.setdefault(team, []).append(r["display_name"])
        order = sorted(totals.items(), key=lambda x: (-x[1], x[0]))
        rows = []
        for i, (team, total) in enumerate(order, start=1):
            who = ", ".join(sorted(members[team]))
            medal = f" p{i}" if i <= 3 else ""
            search_blob = f"{team} {who}".lower()
            rows.append(f"""<tr data-standing-row data-search="{esc(search_blob)}">
            <td class="pos{medal}">{i}</td>
            <td class="who">{team_identity_html(team)}<span class="sub">{esc(who)}</span>
              <span class="mobile-total">{total} pts</span></td>
            <td class="total">{total}</td>
          </tr>""")
        return rows, len(order)

    tables = []
    for comp in competitions:
        events = events_for(comp)
        head_cells = "".join(
            f'<th scope="col" class="rd" title="{esc(ev)}"><abbr title="{esc(ev)}">{esc(short_event(ev))}</abbr></th>'
            for ev in events)
        for group, label in (("Men Elite", "Men"), ("Women Elite", "Women")):
            rows, n = rider_rows(group, comp, events)
            if not rows:
                continue
            tables.append(f"""<div class="standings-block" id="standings-{group.lower().replace(' ', '-')}" data-standings="{esc(group)}" data-competition="{esc(comp)}">
        <div class="standings-swipe" aria-hidden="true"><span>Swipe to see every round</span><b>→</b></div>
        <div class="standings-scroll">
          <table class="standings-table">
            <caption>{esc(label)} Elite standings for {esc(comp)} after {len(events)} rounds</caption>
            <thead><tr><th scope="col">#</th><th scope="col">Rider</th><th scope="col">Nat</th>{head_cells}<th scope="col" class="total">Pts</th></tr></thead>
            <tbody>
            {"".join(rows)}
            </tbody>
          </table>
        </div>
        <div class="standings-empty" hidden>No matching rider or team.</div>
        <div class="standings-foot">{n} riders scored · {len(events)} rounds</div>
      </div>""")
        rows, n = team_rows(comp, events)
        if rows:
            tables.append(f"""<div class="standings-block" id="standings-teams" data-standings="Teams" data-competition="{esc(comp)}">
        <div class="standings-scroll">
          <table class="standings-table">
            <caption>Team standings for {esc(comp)}</caption>
            <thead><tr><th scope="col">#</th><th scope="col">Team</th><th scope="col" class="total">Pts</th></tr></thead>
            <tbody>
            {"".join(rows)}
            </tbody>
          </table>
        </div>
        <div class="standings-empty" hidden>No matching rider or team.</div>
        <div class="standings-foot">{n} teams scored</div>
      </div>""")

    group_chips = "".join(
        f'<button class="filter-btn{" active" if i == 0 else ""}" role="tab" '
        f'aria-selected="{"true" if i == 0 else "false"}" aria-controls="standings-{g.lower().replace(" ", "-")}" '
        f'data-standings-group="{g}">{lbl}</button>'
        for i, (g, lbl) in enumerate([("Men Elite", "Men"), ("Women Elite", "Women"), ("Teams", "Teams")]))
    comp_chips = (f'<span class="competition-badge">{esc(competitions[0])}</span>' if len(competitions) == 1 else "".join(
        f'<button class="filter-btn{" active" if i == 0 else ""}" data-standings-comp="{esc(c)}">{esc(c)}</button>'
        for i, c in enumerate(competitions)))

    all_events = {comp: events_for(comp) for comp in competitions}
    recorded_events = sum(len(events) for events in all_events.values())
    scored_riders = [r for r in riders if any(
        (result.get("points") or 0) > 0 for result in r.get("competition_history") or []
    )]

    html = head(f"Mountain Bike Standings 2026 | All Competitions | {SITE_NAME}",
                "Compare 2026 downhill standings and results across every competition tracked by RidersFanatics, including UCI World Series and Red Bull Cerro Abajo.",
                prefix, body_class="standings-page", canonical_path="/standings.html",
                schemas=[
                    {"@context": "https://schema.org", "@type": "CollectionPage", "name": "2026 mountain bike standings across all tracked competitions", "url": absolute_url("/standings.html"), "description": "A competition-by-competition hub for downhill results and standings tracked by RidersFanatics.", "dateModified": SITE_UPDATED},
                    breadcrumb_schema([("Home", "/"), ("Standings", "/standings.html")]),
                ])
    html += header_html(prefix, active="standings")
    html += f"""
<main id="main-content">
<section class="hero standings-hero">
  <div class="wrap hero-inner">
    <div class="label">Season 2026 · {len(competitions)} competitions tracked</div>
    <h1>All competition standings.</h1>
    <p class="sub">Choose a competition, then compare its Men, Women and Team rankings whenever those categories are available.</p>
  </div>
</section>

<section class="section standings-section" id="standings">
  <div class="wrap">
    <div class="standings-overview" aria-label="Season overview">
      <div><strong>{len(competitions)}</strong><span>Competitions tracked</span></div>
      <div><strong>{recorded_events}</strong><span>Events recorded</span></div>
      <div><strong>{len(scored_riders)}</strong><span>Riders scored</span></div>
      <div><strong>Men · Women · Teams</strong><span>Available rankings</span></div>
    </div>
    <div class="standings-toolbar">
      <div>
        <span class="toolbar-label">Competition</span>
    <div class="filters standings-comp" data-standings-comp-filters>
      {comp_chips}
    </div>
      </div>
      <div>
        <span class="toolbar-label">Category</span>
    <div class="filters" role="tablist" aria-label="Standings category" data-standings-filters>
      {group_chips}
    </div>
      </div>
      <label class="standings-search"><span>Search</span>
        <input class="search-input" type="search" placeholder="Rider, team or country…" data-standings-search>
      </label>
    </div>
    {"".join(tables)}
    <div class="standings-legend">
      <span><b>·</b> No points recorded</span>
      <span>Team totals combine every tracked rider's season points.</span>
    </div>
  </div>
</section>
</main>
"""
    html += footer_html(prefix)
    return html

def competition_events(riders, competition_name):
    """Recover round order from every rider's ordered history."""
    successors, indegree, seen = {}, {}, []
    for rider in riders:
        sequence = [h["event"] for h in rider.get("competition_history") or []
                    if h.get("category") == competition_name]
        for event in sequence:
            if event not in indegree:
                indegree[event], successors[event] = 0, set()
                seen.append(event)
        for before, after in zip(sequence, sequence[1:]):
            if after not in successors[before]:
                successors[before].add(after)
                indegree[after] += 1
    order, ready = [], [event for event in seen if indegree[event] == 0]
    while ready:
        ready.sort(key=seen.index)
        event = ready.pop(0)
        order.append(event)
        for following in successors[event]:
            indegree[following] -= 1
            if indegree[following] == 0:
                ready.append(following)
    return order if len(order) == len(seen) else seen

def competition_page_events(riders, competition):
    """Show all scheduled RedBull events, including those without results yet."""
    recorded = competition_events(riders, competition["name"])
    # Calendar cards already link to scheduled events. Generate their pages
    # even before results exist, otherwise those public links lead to 404s.
    scheduled = [event.get("name") for event in competition.get("events", []) if event.get("name")]
    return list(dict.fromkeys(scheduled + recorded))

def competition_calendar_entries(competition, winter=False):
    """Return dated season events ready for an all-day iCalendar feed."""
    entries = []
    route_root = "/winter" if winter else ""
    for event in competition.get("events") or []:
        event_name = str(event.get("name") or "").strip()
        official = red_bull_event_info(event_name)
        start_value = (official or {}).get("start_date") or event.get("date")
        try:
            start_date = dt.date.fromisoformat(str(start_value)[:10])
        except ValueError:
            continue
        end_value = (official or {}).get("end_date") or start_date.isoformat()
        try:
            final_date = dt.date.fromisoformat(str(end_value)[:10])
        except ValueError:
            final_date = start_date
        location = ", ".join(
            item for item in (
                (official or {}).get("city"),
                (official or {}).get("country"),
                event.get("location"),
            ) if item
        )
        event_slug = competition_round_path_slug(competition, event_name)
        entries.append({
            "name": competition_event_label(event_name),
            "start": start_date,
            "end": final_date + dt.timedelta(days=1),
            "location": location,
            "url": absolute_url(
                f'{route_root}/competitions/{competition["id"]}/rounds/{event_slug}.html'
            ),
        })
    return entries

def ical_escape(value):
    return (str(value).replace("\\", "\\\\").replace("\n", "\\n")
            .replace(",", "\\,").replace(";", "\\;"))

def build_competition_calendar(competition, winter=False):
    entries = competition_calendar_entries(competition, winter)
    calendar_name = competition_display_name(competition)
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        "PRODID:-//RidersFanatics//Season Calendar//EN",
        f"X-WR-CALNAME:{ical_escape(calendar_name)}",
    ]
    stamp = SITE_UPDATED.replace("-", "") + "T000000Z"
    for entry in entries:
        lines.extend([
            "BEGIN:VEVENT",
            f'UID:{competition["id"]}-{entry["start"].strftime("%Y%m%d")}-{competition_round_slug(entry["name"])}@ridersfanatics.com',
            f"DTSTAMP:{stamp}",
            f'DTSTART;VALUE=DATE:{entry["start"].strftime("%Y%m%d")}',
            f'DTEND;VALUE=DATE:{entry["end"].strftime("%Y%m%d")}',
            f'SUMMARY:{ical_escape(entry["name"] + " — " + calendar_name)}',
            f'DESCRIPTION:{ical_escape("Season event tracked by RidersFanatics. " + entry["url"])}',
            f'LOCATION:{ical_escape(entry["location"])}',
            f'URL:{entry["url"]}',
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"

def competition_stats(riders, competition):
    name = competition["name"]
    scored = []
    participants = []
    for rider in riders:
        is_participant = (
            name in (rider.get("competition_memberships") or [])
            or
            name in (rider.get("competition_participation") or [])
            or competition_has_participation(rider, name)
        )
        if is_participant:
            participants.append(rider)
        points = sum((h.get("points") or 0) for h in rider.get("competition_history") or []
                     if h.get("category") == name)
        if competition_has_rankable_result(rider, name):
            scored.append((rider, points))
    leaders = {}
    for category in ("Men Elite", "Women Elite"):
        category_riders = [rider for rider, _ in scored if rider.get("gender_category") == category]
        leaders[category] = min(category_riders, key=lambda rider: competition_rank_key(rider, name)) if category_riders else None
    return {
        "events": competition_page_events(riders, competition),
        "scored": scored,
        "participants": participants,
        "teams": {
            team for rider in participants
            if (team := rider_team_for_competition(rider, name))
        },
        "leaders": leaders,
    }

def rider_team_for_competition(rider, competition_name):
    """Return the rider's team for one season without leaking another season.

    Notion stores team membership in season-scoped Team Rider Link rows. A
    legacy snapshot may only contain ``team``; keep that fallback buildable,
    but once team history is present only an exact season match is valid.
    """
    history = rider.get("team_history")
    if history:
        target = norm_product_text(competition_name)
        matches = sorted({
            str(row.get("team") or "").strip()
            for row in history
            if norm_product_text(row.get("season") or "") == target
            and str(row.get("team") or "").strip()
        })
        return matches[0] if len(matches) == 1 else None
    team = str(rider.get("team") or "").strip()
    return team if team and team.lower() != "privateer" else None

def competition_rider_points(rider, competition_name):
    return sum((result.get("points") or 0) for result in rider.get("competition_history") or []
               if result.get("category") == competition_name)

def competition_has_recorded_points(riders, competition_name):
    return any(
        result_has_points(result)
        for rider in riders
        for result in rider.get("competition_history") or []
        if result.get("category") == competition_name
    )

def competition_has_result(rider, competition_name):
    """The event page includes finishers and non-finish statuses alike."""
    return any(
        result.get("category") == competition_name
        for result in rider.get("competition_history") or []
    )

def competition_has_participation(rider, competition_name):
    return any(
        result.get("category") == competition_name and result_counts_as_start(result)
        for result in rider.get("competition_history") or []
    )

def competition_has_rankable_result(rider, competition_name):
    return any(
        result.get("category") == competition_name and result_is_rankable(result)
        for result in rider.get("competition_history") or []
    )

def competition_rank_key(rider, competition_name):
    """Rank a rider using results from one competition only."""
    history = [result for result in rider.get("competition_history") or []
               if result.get("category") == competition_name]
    places = sorted(result["place"] for result in history if result.get("place"))
    last = next((result.get("points") or 0 for result in reversed(history)
                 if result.get("points")), 0)
    return (-competition_rider_points(rider, competition_name), places, -last,
            rider.get("display_name") or "")

def competition_round_slug(event):
    value = unicodedata.normalize("NFKD", event or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "round"

UCI_2026_ROUND_SLUGS = {
    "mona-yongpyong-south-korea-may": "mona-yongpyong",
    "loudenvielle-france-may": "loudenvielle",
    "leogang-austria-june": "leogang",
    "switzerland-june": "lenzerheide",
    "la-thuile-italy-july": "la-thuile",
    "andorra-july": "pal-arinsal",
}

def competition_round_path_slug(competition, event):
    """Keep public round URLs stable when Notion event titles gain a year."""
    slug = competition_round_slug(event)
    if competition.get("id") != "uci-mtb-world-cup-dh-2026":
        return slug
    slug = re.sub(r"-20\d{2}$", "", slug)
    return UCI_2026_ROUND_SLUGS.get(slug, slug)

def is_red_bull_cerro_abajo(competition):
    return competition.get("id") == "red-bull-cerro-abajo-2026"

def competition_logo_key(competition):
    # A series split out of a Notion season (its bike events) keeps the season's logo.
    if competition.get("logo_key"):
        return competition["logo_key"]
    if competition["id"] == "red-bull-cerro-abajo-2026":
        return "red-bull-cerro-abajo-2026"
    return competition["id"]

def redbull_event_logo_key(event):
    slug = competition_round_slug(event)
    year_match = re.search(r"(?:^|-)(20\d{2})$", slug)
    year_suffix = f"-{year_match.group(1)}" if year_match else ""
    identity = re.sub(r"-20\d{2}$", "", slug)
    if identity in {"cerroabajo", "ceroabajo", "cerro-abajo", "cero-abajo"}:
        return f"red-bull-cerro-abajo{year_suffix}"
    if identity in {"rampage", "hardline"}:
        return f"redbull-{identity}{year_suffix}"
    return slug

def logo_identity_and_year(value):
    """Return a stable event identity and optional year for logo matching."""
    slug = competition_round_slug(value)
    year_match = re.search(r"-(20\d{2})$", slug)
    year = int(year_match.group(1)) if year_match else None
    identity = slug[:year_match.start()] if year_match else slug
    # Drive filenames may carry a purely descriptive ``-logo`` suffix, while
    # Notion competition IDs do not.  Apostrophes are also slugged differently
    # depending on whether the source was "Corbet's" (``corbet-s``) or a plain
    # filename such as ``corbets``.  Both forms describe the same identity.
    identity = re.sub(r"-logo$", "", identity)
    # The Notion source historically used "Crankworkx" while the official
    # brand and Drive asset use "Crankworx". Keep the public route stable but
    # normalize the identity used exclusively for logo matching.
    identity = identity.replace("crankworkx", "crankworx")
    identity = identity.replace("kings-queens-of-corbet-s", "kings-queens-of-corbets")
    identity = identity.replace("ceroabajo", "cerro-abajo").replace("cerroabajo", "cerro-abajo")
    identity = re.sub(r"^red-?bull-", "", identity)
    # Notion uses both "UCI MTB World Cup" and "UCI World Series", with a
    # discipline suffix for newer seasons. They share the same UCI series
    # identity and may safely reuse the nearest available official logo.
    if identity.startswith("uci-") and ("world-series" in identity or "world-cup" in identity):
        identity = "uci-world-series"
    return identity or "red-bull", year

def resolve_logo(logo_assets, requested_key):
    """Resolve an exact logo, then the same event from the nearest suitable year.

    A previous edition is preferred over a future edition. Logos from a different
    event are never selected merely because their year is close.
    """
    if not requested_key:
        return None
    exact = logo_assets.get(requested_key)
    if exact:
        return exact
    requested_identity, requested_year = logo_identity_and_year(requested_key)
    candidates = []
    for key, logo in logo_assets.items():
        identity, year = logo_identity_and_year(key)
        if identity != requested_identity:
            continue
        if requested_year is None or year is None:
            priority = (0, -(year or 0))
        elif year <= requested_year:
            priority = (0, requested_year - year)
        else:
            priority = (1, year - requested_year)
        candidates.append((priority, key, logo))
    return min(candidates, default=(None, None, None))[2]

def competition_logo(logo_assets, competition):
    return resolve_logo(logo_assets, competition_logo_key(competition))

def competition_event_logo(logo_assets, competition, event):
    """Resolve an event logo and fall back to its season/competition identity."""
    requested_key = (redbull_event_logo_key(event)
                     if competition.get("id") == "redbull-2026"
                     else competition_round_slug(event))
    return resolve_logo(logo_assets, requested_key) or competition_logo(logo_assets, competition)

def competition_event_label(event):
    label = " ".join(event.split())
    return re.sub(r"\b(?:Cero|Cerro)\s*Abajo\b", "Cerro Abajo", label, flags=re.IGNORECASE)


def competition_round_notice(competition, event):
    """Return a verified event-specific notice without inventing a ranking."""
    if (competition.get("id") == "redbull-2026"
            and competition_round_slug(event) == "rampage-2026"):
        return {
            "category": "Men Elite",
            "label": "Men's ranking",
            "title": "Competition suspended",
            "message": (
                "The men's competition was suspended because of severe weather and high winds. "
                "No official men's final ranking is displayed until an official classification "
                "is published."
            ),
        }
    return None


def priority_round_seo(competition, event, rider_count, category_description,
                       has_points, show_team_ranking, winner_summary=""):
    """Return focused search copy for the event pages with the strongest intent."""
    slug = competition_round_path_slug(competition, event)
    teams = ", team standings" if show_team_ranking else ""
    points = ", points" if has_points else ""
    winners = f" Winners: {winner_summary}." if winner_summary else ""
    rider_profiles = f"{rider_count} linked rider profile{'s' if rider_count != 1 else ''}"
    if competition.get("id") == "uci-mtb-world-cup-dh-2026" and slug == "whistler":
        return {
            "title": "UCI Downhill Whistler 2026 Results: Riders & Rankings",
            "description": (
                f"Whistler UCI Downhill World Cup 2026 results: {category_description} placings"
                f"{points}{teams} and {rider_profiles}.{winners}"
            ),
            "heading": "Whistler UCI Downhill World Cup 2026",
            "copy": (
                f"Explore the Whistler downhill results for the 2026 UCI mountain bike season. "
                f"This event page connects {rider_count} recorded riders with their finishing "
                "positions, points, teams, season profiles and documented bike equipment."
            ),
        }
    if competition.get("id") == "redbull-2026" and "hardline" in slug:
        return {
            "title": "Red Bull Hardline 2026 Results: Riders & Rankings",
            "description": (
                f"Red Bull Hardline 2026 riders and results: {category_description} rankings"
                f"{points}{teams}, event information and {rider_profiles}.{winners}"
            ),
            "heading": "Red Bull Hardline 2026 riders and results",
            "copy": (
                "Follow the Red Bull Hardline 2026 rider field, event status and verified results. "
                "Every recorded athlete links to a RidersFanatics profile with race history and "
                "documented mountain bike equipment."
            ),
        }
    if competition.get("id") == "redbull-2026" and "rampage" in slug:
        return {
            "title": "Red Bull Rampage 2026: Women's Results & Weather Update",
            "description": (
                "Red Bull Rampage 2026 women's results and ranking, with linked rider profiles. "
                "The men's competition was suspended because of high winds."
            ),
            "heading": "Red Bull Rampage 2026 riders and results",
            "copy": (
                "Follow the Red Bull Rampage 2026 rider field, event status and verified results. "
                "Connected rider profiles provide race history and documented freeride bike "
                "equipment as information becomes available."
            ),
        }
    return None

RED_BULL_CERRO_ABAJO_EVENTS = {
    "valparaiso": {
        "display_name": "Valparaíso",
        "start_date": "2026-02-15",
        "end_date": "2026-02-15",
        "city": "Valparaíso",
        "country": "Chile",
        "country_code": "CL",
        "summary": "The Chilean stop raced through the steep streets and stairways of Valparaíso on 15 February 2026.",
        "official_url": "https://www.redbull.com/cl-es/events/red-bull-valparaiso-cerro-abajo-2026",
    },
    "genova": {
        "display_name": "Genova",
        "start_date": "2026-06-27",
        "end_date": "2026-06-28",
        "city": "Genova",
        "country": "Italy",
        "country_code": "IT",
        "summary": "The Italian stop ran through Genova's historic streets on 27–28 June 2026.",
        "official_url": "https://www.redbull.com/gb-en/events/red-bull-genova-cerro-abajo-2026",
    },
    "stuttgart": {
        "display_name": "Stuttgart",
        "start_date": "2026-09-05",
        "end_date": "2026-09-06",
        "city": "Stuttgart",
        "country": "Germany",
        "country_code": "DE",
        "summary": "The first German stop brought the season finale to Stuttgart on 5–6 September 2026.",
        "official_url": "https://www.redbull.com/int-en/events/red-bull-stuttgart-cerro-abajo",
    },
}

def red_bull_event_info(event):
    return RED_BULL_CERRO_ABAJO_EVENTS.get(competition_round_slug(event))

def ranking_share_assets(riders, competition, prefix, event=None):
    """Preview-only sharing: never change or recompute the published ranking."""
    if not IS_PREPROD:
        return ""
    logos = load_competition_logos()
    logo = (competition_event_logo(logos, competition, event) if event
            else competition_logo(logos, competition))
    portraits = {}
    for rider in riders:
        photo = has_photo(rider.get("slug", ""))
        portraits[rider.get("slug", "")] = {
            "photo": f"{prefix}assets/img/riders/{photo}" if photo else "",
            "country": rider.get("country_code") or rider.get("country") or "",
        }
    events = {}
    for entry in competition.get("events") or []:
        name = entry.get("name") or ""
        event_logo = competition_event_logo(logos, competition, name)
        events[competition_round_slug(name)] = {
            "name": name, "instagram": entry.get("instagram") or "",
            "date": entry.get("date") or "", "endDate": entry.get("end_date") or "",
            "location": entry.get("location") or "", "status": entry.get("status") or "",
            "logo": prefix + event_logo["src"] if event_logo else "",
        }
    competition_events = [item for item in (competition.get("events") or []) if item.get("name")]
    entry = next((entry for entry in competition_events
                  if entry.get("name") == event), {})
    today = os.environ.get("RF_TODAY", time.strftime("%Y-%m-%d"))
    dated_events = [item for item in competition_events
                    if item.get("date") and not str(item.get("date")).startswith("9999-")]
    upcoming_events = sorted(
        (item for item in dated_events if str(item.get("date"))[:10] >= today),
        key=lambda item: str(item.get("date")),
    )
    next_event = upcoming_events[0] if upcoming_events else (dated_events[-1] if dated_events else {})
    competition_card = {
        "discipline": competition.get("discipline") or "",
        "eventsCount": len(competition_events),
        "calendar": [
            {
                "name": item.get("name") or "",
                "date": "" if str(item.get("date") or "").startswith("9999-") else item.get("date") or "",
                "location": item.get("location") or "",
                "endDate": item.get("end_date") or "", "status": item.get("status") or "",
                "country": item.get("country_code") or item.get("country") or "",
                "discipline": item.get("discipline") or competition.get("discipline") or "",
            }
            for item in sorted(competition_events, key=lambda current: str(current.get("date") or "9999"))
        ],
        "nextEvent": {
            "name": next_event.get("name") or "",
            "date": next_event.get("date") or "",
            "location": next_event.get("location") or "",
        },
    }
    event_card = {"name": event or "", "date": "", "location": "", "discipline": competition.get("discipline") or "",
                  "status": competition_schedule_status(competition)[0]}
    if event:
        date = entry.get("date") or ""
        if date.startswith("9999-"):
            date = ""
        recorded = any(result.get("event") == event and result.get("category") == competition["name"]
                       for rider in riders for result in rider.get("competition_history") or [])
        status = "Results available" if recorded else "Results pending"
        if date and date[:10] > today:
            status = "Coming soon"
        if str(entry.get("status", "")).lower() in ("cancelled", "canceled"):
            status = "Cancelled"
        event_card = {"name": event or "", "date": date, "endDate": entry.get("end_date") or "", "location": entry.get("location") or "",
                      "discipline": competition.get("discipline") or "",
                      "status": status}
    payload = {
        "title": event or competition["name"], "season": competition.get("season"),
        "instagram": entry.get("instagram") or competition.get("instagram") or "",
        "logo": prefix + logo["src"] if logo else "",
        "riders": portraits, "events": events, "eventCard": event_card,
        "competitionCard": competition_card,
        "shareKind": "event" if event else "competition",
        "brandLogo": f"{prefix}assets/img/brand/freeride-fanatics-{'winter' if competition_is_winter(competition) else 'summer'}.png",
    }
    return (f'<div id="ranking-share-data" hidden data-payload="{esc_attr(json.dumps(payload))}"></div>'
            f'<link rel="stylesheet" href="{prefix}assets/css/ranking-share.css?v=10">'
            f'<script src="{prefix}assets/js/ranking-share.js?v=13" defer></script>')


def build_redbull_legacy_hub(competitions):
    """Keep the former umbrella URL useful after its events became series."""
    children = [c for c in competitions if c.get("id") in {
        "redbull-cerroabajo-2026", "redbull-rampage-2026", "redbull-hardline-2026"}]
    if not children:
        return ""
    html = head("Red Bull 2026 Events | RidersFanatics",
                "Explore Red Bull Cerro Abajo, Rampage and Hardline events, riders and recorded results.",
                "../", canonical_path="/competitions/redbull-2026.html")
    html += header_html("../", active="competitions")
    links = "".join(f'<li><a href="{esc_attr(c["id"])}.html">{esc(c["name"])}</a></li>' for c in children)
    html += f'<main class="section"><div class="wrap"><div class="label">2026 events</div><h1>Red Bull</h1><p>Cerro Abajo, Rampage and Hardline have separate event pages and rankings.</p><ul>{links}</ul></div></main>'
    return html + footer_html("../")


def build_competition_round(riders, competition, event, round_number, events, winter=False):
    """One crawlable page per recorded round or scheduled RedBull event."""
    name = competition["name"]
    cid = competition["id"]
    slug = competition_round_path_slug(competition, event)
    route_root = "/winter" if winter else ""
    path = f"{route_root}/competitions/{cid}/rounds/{slug}.html"
    asset_prefix = "../../../../" if winter else "../../../"
    rider_prefix = f"{asset_prefix}{'winter/' if winter else ''}riders/"
    display_event = competition_event_label(event)
    scheduled_event = next((item for item in competition.get("events", []) if item.get("name") == event), {})
    round_notice = competition_round_notice(competition, event)
    scheduled_date = scheduled_event.get("date") or ""
    if scheduled_date.startswith("9999-"):
        scheduled_date = ""
    official_event = red_bull_event_info(event) if is_red_bull_cerro_abajo(competition) else None

    categories = {}
    all_entries = []
    for category in ("Men Elite", "Women Elite"):
        entries = []
        for rider in riders:
            if rider.get("gender_category") != category:
                continue
            result = next((item for item in rider.get("competition_history") or []
                           if item.get("category") == name and item.get("event") == event), None)
            if result:
                entries.append((rider, result))
        entries.sort(key=round_result_sort_key)
        categories[category] = entries
        all_entries.extend(entries)

    available_stages = [
        stage for stage in ("Qualifier", "Final")
        if any(result_stage(result, stage) is not None for _, result in all_entries)
    ]
    if not available_stages:
        available_stages = ["Final"]

    def stage_entries(category, stage):
        return [
            (rider, stage_result)
            for rider, result in categories[category]
            for stage_result in [result_stage(result, stage)]
            if stage_result is not None
        ]

    def result_table(category, label, stage):
        rows = []
        entries = sorted(stage_entries(category, stage), key=round_result_sort_key)
        show_times = any(result_time_value(result) for _, result in entries)
        show_points = any(result_has_points(result) for _, result in entries)
        for rider, result in entries:
            place = history_place(result)
            result_label = result.get("result") or ordinal(place) or "—"
            team = rider.get("team") or "Privateer"
            nation = rider.get("country_code") or rider.get("country") or "—"
            search = esc_attr(f"{rider['display_name']} {team} {nation}".lower())
            time_cell = (f'<td class="round-time">{esc(result_time_value(result)) or "—"}</td>'
                         if show_times else "")
            points_cell = (f'<td class="round-points">{esc(result.get("points")) if result_has_points(result) else "—"}</td>'
                           if show_points else "")
            rows.append(f'''<tr data-standing-row data-search="{search}"><td class="round-place">{esc(result_label)}</td><th scope="row"><a href="{rider_prefix}{rider['slug']}.html">{esc(rider['display_name'])}</a><small>{esc(team)}</small></th><td>{esc(nation)}</td>{time_cell}{points_cell}</tr>''')
        optional_headers = (("<th scope=\"col\">Time</th>" if show_times else "")
                            + ("<th scope=\"col\">Points</th>" if show_points else ""))
        table = (f'''<div class="round-table-scroll standings-scroll" tabindex="0" role="region" aria-label="{stage} {label} results, horizontally scrollable"><table class="round-results"><caption>{stage} {label} results for {esc(event)}</caption><thead><tr><th scope="col">Result</th><th scope="col">Rider</th><th scope="col">Nation</th>{optional_headers}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>'''
                 if rows else "")
        category_notice = round_notice if round_notice and round_notice.get("category") == category else None
        notice_html = (
            f'''<aside class="round-status-notice" role="note"><span>{esc(category_notice["label"])}</span>'''
            f'''<div><strong>{esc(category_notice["title"])}</strong><p>{esc(category_notice["message"])}</p></div></aside>'''
            if category_notice else ""
        )
        empty_html = ("" if category_notice and not rows else
                      f'''<p class="standings-empty"{'' if not rows else ' hidden'}>No {stage.lower()} {label.lower()} results are recorded for this event.</p>''')
        return f'''<section class="round-category standings-block" data-standings="{category}" data-standing-stage="{stage}" data-competition="{esc_attr(name)}">{notice_html}{table}{empty_html}</section>'''

    team_entries = [
        (rider, result) for rider, result in all_entries
        if result_counts_as_start(result)
        if (rider.get("team") or "").strip().lower() not in {"", "privateer"}
    ]
    show_team_ranking = bool(all_entries) and len(team_entries) * 2 >= len(all_entries)
    def team_table(stage):
        stage_team_entries = [
            (rider, stage_result)
            for rider, result in team_entries
            for stage_result in [result_stage(result, stage)]
            if stage_result is not None and result_counts_as_start(stage_result)
        ]
        event_team_points, event_team_riders = {}, {}
        show_points = any(result_has_points(result) for _, result in stage_team_entries)
        for rider, result in stage_team_entries:
            team = rider["team"].strip()
            event_team_points[team] = event_team_points.get(team, 0) + (result.get("points") or 0)
            event_team_riders.setdefault(team, []).append(rider["display_name"])
        event_teams = sorted(event_team_points, key=lambda team: (-event_team_points[team], team.lower()))
        team_rows = []
        for rank, team in enumerate(event_teams, 1):
            names = ", ".join(event_team_riders[team])
            search = esc_attr(f"{team} {names}".lower())
            points_cell = (f'<td class="round-points">{event_team_points[team]}</td>'
                           if show_points else "")
            team_rows.append(f'''<tr data-standing-row data-search="{search}"><td class="round-place">{rank:02d}</td><th scope="row">{team_identity_html(team, asset_prefix)}<small>{esc(names)}</small></th><td>{len(event_team_riders[team])} riders</td>{points_cell}</tr>''')
        points_header = '<th scope="col">Points</th>' if show_points else ""
        table = (f'''<div class="round-table-scroll standings-scroll" tabindex="0" role="region" aria-label="{stage} team results, horizontally scrollable"><table class="round-results"><caption>{stage} team results for {esc(event)}</caption><thead><tr><th scope="col">Rank</th><th scope="col">Team</th><th scope="col">Riders</th>{points_header}</tr></thead><tbody>{''.join(team_rows)}</tbody></table></div>'''
                 if team_rows else "")
        return f'''<section class="round-category standings-block" data-standings="Teams" data-standing-stage="{stage}" data-competition="{esc_attr(name)}">{table}<p class="standings-empty"{'' if not team_rows else ' hidden'}>No {stage.lower()} team result is recorded for this event.</p></section>'''

    hero_leaders = []
    for category, label in (("Men Elite", "Men winner"), ("Women Elite", "Women winner")):
        placed_results = [entry for entry in categories[category] if history_place(entry[1]) is not None]
        if placed_results:
            rider, result = placed_results[0]
            result_label = result.get("result") or ordinal(history_place(result)) or "1st"
            hero_leaders.append(f'''<a href="{rider_prefix}{rider['slug']}.html"><span>{label}</span><strong>{esc(rider['display_name'])}</strong><small>{esc(result_label)}</small></a>''')
    final_team_entries = [
        (rider, stage_result)
        for rider, result in team_entries
        for stage_result in [result_stage(result, "Final")]
        if stage_result is not None and result_counts_as_start(stage_result)
    ]
    final_team_points = {}
    for rider, result in final_team_entries:
        team = rider["team"].strip()
        final_team_points[team] = final_team_points.get(team, 0) + (result.get("points") or 0)
    final_teams = sorted(final_team_points, key=lambda team: (-final_team_points[team], team.lower()))
    if show_team_ranking and final_teams and final_team_points[final_teams[0]] > 0:
        winning_team = final_teams[0]
        hero_leaders.append(f'''<div><span>Team winner</span><strong>{esc(winning_team)}</strong><small>{final_team_points[winning_team]} pts</small></div>''')

    visible_categories = [
        (category, label) for category, label in (("Men Elite", "Men"), ("Women Elite", "Women"))
        if categories[category] or (round_notice and round_notice.get("category") == category)
    ]
    ranking_filters = list(visible_categories)
    if show_team_ranking:
        ranking_filters.append(("Teams", "Teams"))
    filter_buttons = "".join(
        f'<button class="filter-btn{" active" if index == 0 else ""}" role="tab" '
        f'data-standings-group="{group}" aria-selected="{"true" if index == 0 else "false"}">{label}</button>'
        for index, (group, label) in enumerate(ranking_filters)
    )
    result_tables = "".join(
        result_table(category, label, stage)
        for stage in available_stages
        for category, label in visible_categories
    )
    if show_team_ranking:
        result_tables += "".join(team_table(stage) for stage in available_stages)
    stage_buttons = "".join(
        f'<button class="filter-btn{" active" if index == 0 else ""}" role="tab" '
        f'data-standing-stage="{stage}" aria-selected="{"true" if index == 0 else "false"}">{stage}</button>'
        for index, stage in enumerate(available_stages)
    )

    previous_link = ""
    next_link = ""
    if round_number > 1:
        previous = events[round_number - 2]
        previous_link = f'<a href="{competition_round_path_slug(competition, previous)}.html"><span>Previous round</span><strong>{esc(competition_event_label(previous))}</strong></a>'
    if round_number < len(events):
        following = events[round_number]
        next_link = f'<a href="{competition_round_path_slug(competition, following)}.html"><span>Next round</span><strong>{esc(competition_event_label(following))}</strong></a>'

    item_list = [
        {"@type": "ListItem", "position": position, "name": rider["display_name"],
         "url": absolute_url(f"{'/winter' if winter else ''}/riders/{rider['slug']}.html")}
        for position, (rider, _) in enumerate(all_entries, 1)
    ]
    category_description = " and ".join(label for _, label in visible_categories) or "rider"
    team_description = ", teams" if show_team_ranking else ""
    has_points = any(result_has_points(result) for _, result in all_entries)
    focused_seo = priority_round_seo(
        competition, event, len(all_entries), category_description,
        has_points, show_team_ranking,
        ", ".join(
            f"{label} — {entries[0][0]['display_name']}"
            for category, label in (("Men Elite", "Men"), ("Women Elite", "Women"))
            if (entries := [entry for entry in categories[category]
                            if history_place(entry[1]) is not None])
        ),
    )
    if cid == "redbull-2026" and not all_entries:
        page_title = f"Red Bull {display_event} | 2026 Event & Riders | {SITE_NAME}"
        description = (f"Red Bull {display_event} is scheduled for {scheduled_date or '2026'}. "
                       "Explore the event now; rider results will appear when verified.")
    elif not all_entries:
        page_title = f"{display_event} 2026 | Upcoming UCI Downhill Event"
        description = (f"{display_event} 2026 UCI downhill event preview: date, location and event information. "
                       "Verified riders and results will appear when available.")
    elif is_red_bull_cerro_abajo(competition):
        page_title = f"{event} Red Bull Cerro Abajo 2026 Results | {SITE_NAME}"
        recorded_data = "recorded placings and points" if has_points else "the recorded finishing order"
        description = (f"{event} results from Red Bull Cerro Abajo 2026: {category_description} results with "
                       f"{recorded_data}{team_description}, linked to rider profiles in RidersFanatics.")
    else:
        page_title = f"{display_event} Downhill Results | {competition['season']} {SITE_NAME}"
        points_copy = ", points" if has_points else ""
        description = f"{event} downhill results from the {name}: {category_description} placings{points_copy}{team_description} and linked rider profiles."
    winner_names = ", ".join(
        f"{label} winner {entries[0][0]['display_name']}"
        for category, label in (("Men Elite", "men"), ("Women Elite", "women"))
        if (entries := [entry for entry in categories[category]
                        if history_place(entry[1]) is not None])
    )
    if winner_names and not focused_seo:
        description = description.rstrip(".") + f"; {winner_names}."
    description = fit_meta_description(description)
    if focused_seo:
        page_title = focused_seo["title"]
        description = focused_seo["description"]
    elif not official_event and all_entries:
        generated = competition_seo_metadata(
            "event", name, competition.get("season"), event_name=display_event,
            date=scheduled_date, venue=scheduled_event.get("venue"),
            city=scheduled_event.get("city"), country=scheduled_event.get("country") or scheduled_event.get("country_code"),
            discipline=competition.get("discipline"), riders_count=len(all_entries),
            results_count=len(all_entries), has_results=bool(all_entries),
            status=scheduled_event.get("status"), url=absolute_url(path),
        )
        page_title = generated["title"]
        description = generated["description"]
    schemas = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{display_event} {name} {'results' if all_entries else 'event'}",
         "description": description, "url": absolute_url(path), "dateModified": SITE_UPDATED,
         "isPartOf": {"@type": "CollectionPage", "name": name,
                      "url": absolute_url(f"{route_root}/competitions/{cid}.html")},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(item_list), "itemListElement": item_list}},
        breadcrumb_schema([("Home", "/"), ("Competitions", f"{route_root}/competitions.html"),
                           (name, f"{route_root}/competitions/{cid}.html"), (event, path)]),
    ]
    if official_event:
        schemas.append({
            "@context": "https://schema.org", "@type": "SportsEvent",
            "name": f"Red Bull Cerro Abajo {official_event['display_name']} 2026",
            "description": official_event["summary"],
            "startDate": official_event["start_date"], "endDate": official_event["end_date"],
            "eventStatus": "https://schema.org/EventCompleted",
            "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
            "location": {"@type": "Place", "name": official_event["city"],
                         "address": {"@type": "PostalAddress",
                                     "addressLocality": official_event["city"],
                                     "addressCountry": official_event["country_code"]}},
            "url": absolute_url(path), "sameAs": official_event["official_url"],
        })
    scheduled_location = scheduled_event.get("location")
    if scheduled_date and scheduled_location and not official_event:
        schemas.append({
            "@context": "https://schema.org", "@type": "SportsEvent",
            "name": focused_seo["heading"] if focused_seo else f"{display_event} {competition['season']}",
            "description": focused_seo["copy"] if focused_seo else description,
            "startDate": scheduled_date,
            "eventStatus": ("https://schema.org/EventCompleted" if all_entries
                            else "https://schema.org/EventScheduled"),
            "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
            "location": {"@type": "Place", "name": scheduled_location},
            "url": absolute_url(path),
            "competitor": [
                {"@type": "Person", "name": rider["display_name"],
                 "url": absolute_url(f"{'/winter' if winter else ''}/riders/{rider['slug']}.html")}
                for rider, _ in all_entries[:12]
            ],
        })
    html = head(
        page_title, description, asset_prefix,
        body_class="competition-round-page" + (" seasonal-home season-winter winter-data-page" if winter else ""), canonical_path=path,
        schemas=schemas,
    )
    if winter:
        html = winter_page_assets(html, asset_prefix)
        html += winter_header(asset_prefix, "competitions", len(riders))
    else:
        html += header_html(asset_prefix, active="competitions")
    official_source = (f'''<p class="round-official-source"><a href="{esc_attr(official_event['official_url'])}" rel="nofollow noopener" target="_blank">Official event information <span aria-hidden="true">↗</span></a></p>'''
                       if official_event else "")
    if not all_entries:
        event_date = scheduled_date
        event_location = scheduled_event.get("location") or ""
        date_line = f'<p><time datetime="{esc_attr(event_date)}">{esc(event_date)}</time></p>' if event_date else ""
        location_line = f'<p>{esc(event_location)}</p>' if event_location else ""
        results_section = (f'<section class="section round-results-section"><div class="wrap">'
                           f'<div class="label">Coming soon</div><h2>Event information</h2>{date_line}{location_line}'
                           f'<p>No verified rider results are recorded yet. This page will be updated automatically when Notion receives the participant list or results.</p>'
                           f'<p><a href="../../{cid}.html">Back to the competition calendar →</a></p>'
                           f'</div></section>')
    else:
        results_section = (f'<section class="section round-results-section"><div class="wrap">'
                           f'<div class="standings-toolbar clean-standings-toolbar"><div><span class="toolbar-label">Category</span>'
                           f'<div class="filters" role="tablist" aria-label="Event ranking category" data-standings-filters '
                           f'data-filter-count="{len(ranking_filters)}">{filter_buttons}</div></div>'
                           f'<div><span class="toolbar-label">Session</span><div class="filters" role="tablist" '
                           f'aria-label="Event ranking session" data-standing-stage-filters '
                           f'data-filter-count="{len(available_stages)}">{stage_buttons}</div></div></div>{result_tables}'
                           f'</div></section>')
    event_logo = competition_event_logo(load_competition_logos(), competition, event)
    event_logo_html = (f'<div class="redbull-event-logo"><img src="{asset_prefix}{event_logo["src"]}" '
                       f'alt="{esc_attr(event_logo["name"])}"></div>' if event_logo else "")
    visible_event_name = re.sub(r"\s+20\d{2}$", "", display_event).strip()
    seo_context = ""
    if focused_seo:
        seo_context = f'''<section class="section round-seo-context"><div class="wrap"><div class="competition-note"><strong>{esc(focused_seo['heading'])}</strong><div><p>{esc(focused_seo['copy'])}</p><p><a href="{asset_prefix}{'winter/' if winter else ''}riders.html#grid">Explore the rider directory →</a> · <a href="{asset_prefix}{'winter/' if winter else ''}equipment.html">Compare rider equipment →</a></p></div></div></div></section>'''
    html += f'''<main><section class="round-hero"><div class="wrap"><div class="round-event-identity">{event_logo_html}<div class="round-event-copy"><div class="label">Event {round_number:02d} · {esc(competition['discipline'])} · {competition['season']}</div><h1>{esc(visible_event_name)}</h1></div></div>{official_source}<div class="round-hero-leaders">{''.join(hero_leaders)}</div></div></section>
{results_section}
{seo_context}
<nav class="wrap round-pagination" aria-label="Round pagination">{previous_link}{next_link}</nav>
</main>'''
    html += ranking_share_assets(riders, competition, asset_prefix, event)
    html += footer_html(asset_prefix, seasonal=winter)
    return html

def competition_subnav(competition, active):
    return ""

def competition_participants(riders, competition):
    name = competition["name"]
    return sorted([
        rider for rider in riders
        if name in (rider.get("competition_memberships") or [])
        or name in (rider.get("competition_participation") or [])
        or competition_has_participation(rider, name)
    ], key=lambda rider: (rider.get("display_name") or "").casefold())

def competition_view_selector(competition, active, prefix=""):
    cid = competition["id"]
    athletes_href = f"{prefix}{cid}/riders.html"
    standings_href = f"{prefix}{cid}.html#season-ranking"
    return f'''<nav class="competition-view-switch" aria-label="Competition views"><div class="wrap">
      <a href="{athletes_href}"{' aria-current="page"' if active == 'athletes' else ''}>Athletes</a>
      <a href="{standings_href}"{' aria-current="page"' if active == 'standings' else ''}>Standings</a>
    </div></nav>'''

def build_competition_riders(riders, competition, winter=False):
    participants = competition_participants(riders, competition)
    name = competition["name"]
    display_name = competition_display_name(competition)
    cid = competition["id"]
    route_root = "/winter" if winter else ""
    path = f"{route_root}/competitions/{cid}/riders.html"
    asset_prefix = "../../../" if winter else "../../"
    rider_prefix = f"{asset_prefix}{'winter/' if winter else ''}riders/"
    men = [rider for rider in participants if rider.get("gender_category") == "Men Elite"]
    women = [rider for rider in participants if rider.get("gender_category") == "Women Elite"]
    cards = "\n".join(rider_card(rider, asset_prefix, rider_prefix) for rider in participants)
    description = (f"{display_name} {competition['season']} rider list: athlete profiles, teams, "
                   "countries, bike setups, event results and competition rankings.")
    if cid == "project-17":
        page_title = f"Project 17 {competition['season']} Riders | Coast Gravity Park"
    elif cid == "beyondgravity":
        page_title = f"Beyond Gravity {competition['season']} Riders | Maydena Bike Park"
    else:
        page_title = f"{name} Riders | {SITE_NAME}"
    competition_logos = load_competition_logos()
    season_logo = competition_logo(competition_logos, competition)
    season_logo_html = (
        f'<div class="competition-season-logo"><img src="{asset_prefix}{season_logo["src"]}" '
        f'alt="{esc_attr(season_logo["name"])}"></div>'
        if season_logo else ""
    )
    featured_event = competition_featured_event(competition)
    featured_event_html = ""
    if featured_event:
        featured_event_html = f'''<div class="competition-season-event"><span>{esc(featured_event["label"])}</span><strong>{esc(featured_event["location"])}</strong><time datetime="{esc_attr(featured_event["date"])}">{esc(featured_event["date_label"])}</time></div>'''
    html = head(
        page_title, description, asset_prefix,
        body_class="competition-riders-page" + (" seasonal-home season-winter winter-data-page" if winter else ""), canonical_path=path,
        schemas=[{
            "@context": "https://schema.org", "@type": "CollectionPage",
            "name": f"{display_name} riders", "description": description,
            "url": absolute_url(path), "dateModified": SITE_UPDATED,
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(participants),
                           "itemListElement": [
                               {"@type": "ListItem", "position": position,
                                "name": rider["display_name"],
                                "url": absolute_url(f"{'/winter' if winter else ''}/riders/{rider['slug']}.html")}
                               for position, rider in enumerate(participants, 1)
                           ]},
        }],
    )
    if winter:
        html = winter_page_assets(html, asset_prefix)
        html += winter_header(asset_prefix, "competitions", len(riders))
    else:
        html += header_html(asset_prefix, active="competitions")
    html += f'''<main id="main-content">
<section class="competition-season-hero"><div class="wrap competition-season-hero-grid">{season_logo_html}<div class="competition-season-heading"><div class="label">{esc(competition['sport'])} · {esc(competition['discipline'])} · {competition['season']}</div><h1>{esc(display_name)} riders</h1><p>{len(participants)} athlete{'s' if len(participants) != 1 else ''} connected to this season.</p></div>{featured_event_html}</div></section>
{competition_view_selector(competition, "athletes", "../")}
<section class="section" id="grid"><div class="wrap">
<div class="filters" aria-label="Filter season riders"><button class="filter-btn active" type="button" aria-pressed="true" data-filter="all">All ({len(participants)})</button><button class="filter-btn" type="button" aria-pressed="false" data-filter="Men Elite">Men ({len(men)})</button><button class="filter-btn" type="button" aria-pressed="false" data-filter="Women Elite">Women ({len(women)})</button><label class="search-label"><span class="visually-hidden">Search riders</span><input class="search-input" type="search" placeholder="Search a rider, team, country..." data-search></label></div>
<div class="grid-riders" data-rider-grid>{cards}</div>
</div></section></main>'''
    html += footer_html(asset_prefix, seasonal=winter)
    return html

def build_competition_standings(riders, competition):
    name = competition["name"]
    cid = competition["id"]
    stats = competition_stats(riders, competition)
    path = f"/competitions/{cid}/standings.html"
    has_points = competition_has_recorded_points(riders, name)
    categories = {}
    for category in ("Men Elite", "Women Elite"):
        categories[category] = sorted(
            [rider for rider in riders
             if rider.get("gender_category") == category
             and competition_has_rankable_result(rider, name)],
            key=lambda rider: competition_rank_key(rider, name),
        )

    team_points, team_riders = {}, {}
    for rider in riders:
        if not competition_has_participation(rider, name):
            continue
        team = rider_team_for_competition(rider, name)
        if not team:
            continue
        team_points[team] = team_points.get(team, 0) + competition_rider_points(rider, name)
        team_riders.setdefault(team, []).append(rider)
    teams = sorted(team_points, key=lambda team: (-team_points[team], team.lower()))

    def podium_card(rank, rider):
        points = competition_rider_points(rider, name)
        team = rider_team_for_competition(rider, name) or "Privateer"
        points_html = f'<b>{points}<small>pts</small></b>' if has_points else ""
        return f'''<a class="clean-podium-card podium-{rank}" href="../../riders/{rider['slug']}.html">
          <span class="clean-podium-rank">{rank:02d}</span><div><strong>{esc(rider['display_name'])}</strong><small>{esc(team)} · {esc(rider.get('nationality') or '')}</small></div>{points_html}
        </a>'''

    events = stats["events"]
    has_stage_results = any(
        result.get("stages")
        for rider in categories["Men Elite"] + categories["Women Elite"]
        for result in rider.get("competition_history") or []
        if result.get("category") == name
    )

    def stage_cell(result):
        if not result:
            return '<span class="standing-stage-empty">—</span>'
        lines = []
        for stage, short_label in (("Qualifier", "Q"), ("Final", "F")):
            result_label, points = stage_result_summary(result, stage)
            phase = result_stage(result, stage)
            race_time = result_time_value(phase or {})
            points_html = (f'<small>{esc(points)} pts</small>'
                           if points is not None and result_has_points({"points": points}) else "")
            time_html = f'<small>{esc(race_time)}</small>' if race_time else ""
            lines.append(
                f'<span class="standing-stage-line"><b>{short_label}</b>'
                f'<strong>{esc(result_label)}</strong>{time_html}{points_html}</span>'
            )
        return "".join(lines)

    def stage_breakdown(ranked, label):
        if not has_stage_results or not events:
            return ""
        event_headers = "".join(
            f'<th scope="col"><a href="rounds/{competition_round_path_slug(competition, event)}.html">'
            f'{esc(competition_event_label(event))}</a></th>'
            for event in events
        )
        rows = []
        for rider in ranked:
            event_results = {
                result.get("event"): result
                for result in rider.get("competition_history") or []
                if result.get("category") == name
            }
            team = rider_team_for_competition(rider, name) or "Privateer"
            nation = rider.get("country_code") or rider.get("country") or "—"
            search = esc_attr(f"{rider['display_name']} {team} {nation}".lower())
            cells = "".join(
                f'<td>{stage_cell(event_results.get(event))}</td>'
                for event in events
            )
            rows.append(
                f'<tr data-standing-row data-search="{search}"><th scope="row">'
                f'<a href="../../riders/{rider["slug"]}.html">{esc(rider["display_name"])}</a>'
                f'<small>{esc(team)} · {esc(nation)}</small></th>{cells}</tr>'
            )
        return f'''<div class="standing-stage-breakdown">
          <div class="standing-stage-heading"><strong>Round places</strong><span>Q = Qualifier · F = Final</span></div>
          <div class="standings-scroll standing-stage-scroll" tabindex="0" role="region" aria-label="{esc_attr(label)} qualifier and final places by round">
            <table class="standing-stage-table"><thead><tr><th scope="col">Rider</th>{event_headers}</tr></thead><tbody>{''.join(rows)}</tbody></table>
          </div>
        </div>'''

    def rider_panel(category, label):
        ranked = categories[category]
        podium = "".join(podium_card(rank, rider) for rank, rider in enumerate(ranked[:3], 1))
        rows = []
        for rank, rider in enumerate(ranked, 1):
            team = rider_team_for_competition(rider, name) or "Privateer"
            nation = rider.get("country_code") or rider.get("country") or "—"
            points = competition_rider_points(rider, name)
            search = esc_attr(f"{rider['display_name']} {team} {nation}".lower())
            points_html = f'<b>{points}<small>pts</small></b>' if has_points else ""
            rows.append(f'''<a class="clean-standing-row" href="../../riders/{rider['slug']}.html" data-standing-row data-search="{search}">
              <span class="clean-standing-rank">{rank:02d}</span><span class="clean-standing-name"><strong>{esc(rider['display_name'])}</strong><small>{esc(team)} · {esc(nation)}</small></span><span class="clean-standing-team">{esc(team)}</span><span class="clean-standing-nation">{esc(nation)}</span>{points_html}
            </a>''')
        points_header = "<span>Points</span>" if has_points else ""
        no_points_class = "" if has_points else " no-points"
        return f'''<section class="standings-block clean-standings-panel" data-standings="{category}" data-competition="{esc_attr(name)}">
          <div class="clean-podium">{podium}</div>
          <div class="standings-scroll clean-standing-list{no_points_class}"><div class="clean-standing-head"><span>Rank</span><span>Rider</span><span>Team</span><span>Nation</span>{points_header}</div>{"".join(rows)}</div>
          {stage_breakdown(ranked, label)}
          <p class="standings-empty" hidden>No {label.lower()} rider matches your search.</p>
        </section>'''

    team_podium = "".join(
        f'''<div class="clean-podium-card podium-{rank}"><span class="clean-podium-rank">{rank:02d}</span><div>{team_identity_html(team, "../../")}<small>{len(team_riders[team])} tracked riders</small></div>{f'<b>{team_points[team]}<small>pts</small></b>' if has_points else ''}</div>'''
        for rank, team in enumerate(teams[:3], 1)
    )
    team_rows = []
    for rank, team in enumerate(teams, 1):
        names = ", ".join(rider["display_name"] for rider in team_riders[team])
        search = esc_attr(f"{team} {names}".lower())
        points_html = f'<b>{team_points[team]}<small>pts</small></b>' if has_points else ""
        team_rows.append(f'''<div class="clean-standing-row team-standing-row" data-standing-row data-search="{search}">
          <span class="clean-standing-rank">{rank:02d}</span><span class="clean-standing-name">{team_identity_html(team, "../../")}<small>{esc(names)}</small></span><span class="clean-standing-team">{len(team_riders[team])} riders</span><span class="clean-standing-nation">—</span>{points_html}
        </div>''')
    team_points_header = "<span>Points</span>" if has_points else ""
    team_no_points_class = "" if has_points else " no-points"
    team_method = ("Every team-linked rider in this competition contributes their recorded points to the team total."
                   if has_points else "Teams are listed from the recorded participants; no points are published for this competition.")
    team_panel = (f'''<section class="standings-block clean-standings-panel" data-standings="Teams" data-competition="{esc_attr(name)}">
      <div class="clean-podium">{team_podium}</div><div class="standings-scroll clean-standing-list{team_no_points_class}"><div class="clean-standing-head"><span>Rank</span><span>Team</span><span>Riders</span><span>Nation</span>{team_points_header}</div>{"".join(team_rows)}</div><p class="standings-empty" hidden>No team matches your search.</p>
      <p class="team-ranking-method">{team_method}</p>
    </section>''' if teams else "")

    leaders = categories["Men Elite"][:1] + categories["Women Elite"][:1]
    leader_summary = " · ".join(rider["display_name"] for rider in leaders)
    item_list = [
        {"@type": "ListItem", "position": position,
         "name": rider["display_name"], "url": absolute_url(f"/riders/{rider['slug']}.html")}
        for position, rider in enumerate(categories["Men Elite"] + categories["Women Elite"], 1)
    ]
    ranking_metric = ("current points" if has_points
                      else "recorded places and race times")
    is_uci_downhill = cid == "uci-mtb-world-cup-dh-2026"
    seo_name = "UCI Downhill World Cup 2026" if is_uci_downhill else name
    ranking_groups = [label for key, label in (("Men Elite", "Elite Men"),
                                                ("Women Elite", "Elite Women"))
                      if categories[key]]
    if teams:
        ranking_groups.append("teams")
    description = fit_meta_description(
        f"{seo_name} standings: {ranking_metric} for {', '.join(ranking_groups)}, "
        f"led by {leader_summary or 'the current season leaders'}, with linked rider profiles."
    )
    generated_standings = competition_seo_metadata(
        "standings", seo_name, competition.get("season"),
        discipline=competition.get("discipline"), ranking_count=len(item_list),
        has_standings=bool(item_list), category=" and ".join(ranking_groups),
    )
    description = generated_standings["description"]
    standings_page_title = generated_standings["title"]
    latest_round = stats["events"][-1] if stats["events"] else "Season start"
    latest_round_href = (f"rounds/{competition_round_path_slug(competition, latest_round)}.html"
                         if stats["events"] else "../../competitions.html")
    html = head(
        standings_page_title, description, "../../",
        body_class="competition-standings-page", canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "CollectionPage",
             "name": f"{name} standings", "description": description,
             "url": absolute_url(path), "dateModified": SITE_UPDATED,
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(item_list),
                            "itemListElement": item_list}},
            {"@context": "https://schema.org", "@type": "Dataset",
             "name": f"{name} standings dataset", "description": description,
             "url": absolute_url(path), "dateModified": SITE_UPDATED,
             "creator": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
             "license": DATA_LICENSE_URL, "isAccessibleForFree": True},
            breadcrumb_schema([("Home", "/"), ("Competitions", "/competitions.html"),
                               (name, f"/competitions/{cid}.html"), ("Standings", path)]),
        ],
    )
    html += header_html("../../", active="competitions")
    html += f'''<main>
<section class="competition-standings-hero"><div class="wrap"><div class="label">{esc(competition['sport'])} · {esc(competition['discipline'])} · Updated {SITE_UPDATED_LABEL}</div><h1>{esc(name)} standings.</h1><p>The current season order for Elite Men, Elite Women and teams, updated after {esc(latest_round)}.</p><div class="standings-hero-meta"><span><strong>{len(stats['events'])}</strong> rounds</span><span><strong>{len(stats['scored'])}</strong> riders {'scored' if has_points else 'ranked'}</span><span><strong>{esc(leader_summary)}</strong> category leaders</span></div><div class="hero-ctas"><a class="btn btn-solid" href="{latest_round_href}">Latest round results</a><a class="btn" href="../{cid}.html">Season overview</a></div></div></section>
{competition_subnav(competition, "standings")}
<div class="wrap">{breadcrumb_html([("Home", "../../"), ("Competitions", "../../competitions.html"), (name, f"../{cid}.html"), ("Standings", "standings.html")])}</div>
<section class="section clean-standings-section"><div class="wrap"><div class="clean-standings-heading"><div><div class="label">Championship order</div><h2>Current ranking.</h2></div><a class="see-all" href="../../standings.html">Round-by-round detail →</a></div>
<div class="standings-toolbar clean-standings-toolbar"><div><span class="toolbar-label">Category</span><div class="filters" role="tablist" aria-label="Standings category" data-standings-filters><button class="filter-btn active" data-standings-group="Men Elite" aria-selected="true">Men</button><button class="filter-btn" data-standings-group="Women Elite" aria-selected="false">Women</button>{'<button class="filter-btn" data-standings-group="Teams" aria-selected="false">Teams</button>' if teams else ''}</div></div><label class="standings-search"><span>Search</span><input class="search-input" type="search" placeholder="Rider, team or country…" data-standings-search></label></div>
{rider_panel('Men Elite', 'Men')}{rider_panel('Women Elite', 'Women')}{team_panel}
<div class="clean-standings-note"><strong>How to read this ranking</strong><p>{'Points are attached to this competition only.' if has_points else 'No points are recorded for this competition; rankings use the published finishing order and race times remain available in each event.'} The detailed view keeps every recorded round visible, while this page focuses on the competition order. Dataset updated {SITE_UPDATED_LONG}.</p><div><a href="../../methodology.html">Methodology →</a><br><a href="../../data-license.html">Data license →</a></div></div>
</div></section></main>'''
    html += ranking_share_assets(riders, competition, "../../")
    html += footer_html("../../")
    return html

_DRIVE_LOGO_MANIFEST = None
_TEAM_LOGO_NEGATIVE_CACHE = {}


def load_drive_logo_manifest():
    """Load safe, generated logo paths while keeping embedded logos as fallback."""
    global _DRIVE_LOGO_MANIFEST
    if _DRIVE_LOGO_MANIFEST is not None:
        return _DRIVE_LOGO_MANIFEST
    empty = {"brands": [], "competitions": [], "teams": []}
    if not os.path.exists(DRIVE_LOGO_MANIFEST_PATH):
        _DRIVE_LOGO_MANIFEST = empty
        return empty
    try:
        with open(DRIVE_LOGO_MANIFEST_PATH, encoding="utf-8") as source:
            payload = json.load(source)
    except (OSError, json.JSONDecodeError):
        _DRIVE_LOGO_MANIFEST = empty
        return empty
    logos = payload.get("logos") or {}
    safe = {}
    for section in empty:
        safe[section] = [
            item for item in (logos.get(section) or [])
            if re.fullmatch(r"[a-z0-9-]+", item.get("key") or "")
            and re.fullmatch(
                rf"assets/img/{section}/[a-z0-9-]+\.webp",
                item.get("src") or "",
            )
            and os.path.isfile(os.path.join(ROOT, item["src"]))
        ]
    _DRIVE_LOGO_MANIFEST = safe
    return safe


def team_identity_html(team, prefix=""):
    key = competition_round_slug(team)
    logo = next(
        (item for item in load_drive_logo_manifest()["teams"] if item["key"] == key),
        None,
    )
    negative_on_light = bool(
        logo and (
            logo.get("negative_on_light") is True
            or (
                "negative_on_light" not in logo
                and team_logo_needs_negative_filter(logo["src"])
            )
        )
    )
    logo_class = "team-identity-logo team-identity-logo-negative" if negative_on_light else "team-identity-logo"
    image = (
        f'<img class="{logo_class}" src="{prefix}{logo["src"]}" '
        f'alt="" loading="lazy" width="44" height="44">'
        if logo else ""
    )
    return f'<span class="team-identity">{image}<strong>{esc(team)}</strong></span>'


def team_logo_needs_negative_filter(relative_path):
    """Fallback contrast check for snapshots created before the manifest flag."""
    cached = _TEAM_LOGO_NEGATIVE_CACHE.get(relative_path)
    if cached is not None:
        return cached
    try:
        from PIL import Image

        with Image.open(os.path.join(ROOT, relative_path)) as image:
            pixels = [
                pixel
                for pixel in image.convert("RGBA").getdata()
                if pixel[3] >= 32
            ]
        if not pixels:
            result = False
        else:
            luminance = [
                (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255
                for red, green, blue, _alpha in pixels
            ]
            mean_luminance = sum(luminance) / len(luminance)
            light_ratio = sum(value > 0.82 for value in luminance) / len(luminance)
            dark_ratio = sum(value < 0.25 for value in luminance) / len(luminance)
            result = mean_luminance >= 0.80 and light_ratio >= 0.65 and dark_ratio <= 0.12
    except (OSError, ImportError):
        result = False
    _TEAM_LOGO_NEGATIVE_CACHE[relative_path] = result
    return result


def load_competition_logos():
    with open(COMPETITION_LOGOS_PATH, encoding="utf-8") as logo_source:
        logo_data = json.load(logo_source)
    redbull_logos_path = os.path.join(ROOT, "data", "redbull-logos.json")
    with open(redbull_logos_path, encoding="utf-8") as logo_source:
        logo_data["logos"].extend(json.load(logo_source)["logos"])
    os.makedirs(COMPETITION_IMG_DIR, exist_ok=True)
    logo_assets = {}
    drive_logos = load_drive_logo_manifest()["competitions"]
    drive_logo_keys = {logo["key"] for logo in drive_logos}
    for logo in logo_data.get("logos", []):
        logo_key = logo.get("key", "")
        if not re.fullmatch(r"[a-z0-9-]+", logo_key):
            continue
        # The Drive mirror is authoritative when both sources contain a logo.
        # Never overwrite that file with the older embedded fallback, otherwise
        # the validated manifest and the saved deployment snapshot diverge.
        if logo_key in drive_logo_keys:
            continue
        logo_extension = {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/webp": "webp",
            "image/avif": "avif",
        }.get(logo.get("mime"), "webp")
        logo_bytes = base64.b64decode(logo["data"], validate=True)
        logo_path = os.path.join(COMPETITION_IMG_DIR, f"{logo_key}.{logo_extension}")
        current_logo = None
        if os.path.exists(logo_path):
            with open(logo_path, "rb") as logo_file:
                current_logo = logo_file.read()
        if current_logo != logo_bytes:
            with open(logo_path, "wb") as logo_file:
                logo_file.write(logo_bytes)
        logo_assets[logo_key] = {
            "src": f"assets/img/competitions/{logo_key}.{logo_extension}",
            "name": logo.get("name") or logo_key,
        }
    for logo in drive_logos:
        logo_assets[logo["key"]] = {
            "src": logo["src"],
            "name": logo.get("name") or logo["key"],
        }
    return logo_assets


def competition_latest_race_date(competition):
    """Return the latest known ISO race date; undated competitions sort last."""
    dates = [
        event.get("date", "")[:10]
        for event in competition.get("events", [])
        if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", (event.get("date") or "")[:10])
    ]
    return max(dates) if dates else ""


def competition_schedule_status(competition):
    """Describe the season state from its known race dates."""
    dates = sorted(
        event.get("date", "")[:10]
        for event in competition.get("events", [])
        if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", (event.get("date") or "")[:10])
    )
    if not dates:
        return "On load", "loading"
    today = os.environ.get("RF_TODAY", time.strftime("%Y-%m-%d"))
    if today < dates[0]:
        next_race = time.strftime("%d %b %Y", time.strptime(dates[0], "%Y-%m-%d")).lstrip("0")
        return f"Coming soon · {next_race}", "soon"
    if today > dates[-1]:
        return "Ended", "ended"
    return "Season in progress", "in-progress"


def competition_featured_event(competition):
    """Return the next dated event, or the latest event once the season has ended."""
    dated_events = sorted(
        (
            (
                event.get("date", "")[:10],
                event,
            )
            for event in competition.get("events", [])
            if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", (event.get("date") or "")[:10])
        ),
        key=lambda entry: (
            entry[0],
            str(entry[1].get("name") or entry[1].get("location") or "").casefold(),
        ),
    )
    if not dated_events:
        return None
    today = os.environ.get("RF_TODAY", time.strftime("%Y-%m-%d"))
    upcoming = [entry for entry in dated_events if entry[0] >= today]
    date, event = upcoming[0] if upcoming else dated_events[-1]
    return {
        "label": "Next event" if upcoming else "Last event",
        "date": date,
        "date_label": time.strftime("%d %b %Y", time.strptime(date, "%Y-%m-%d")).lstrip("0"),
        "location": event.get("location") or event.get("name") or "",
    }


def competition_display_name(competition):
    name = {"beyondgravity": "Beyond Gravity", "redbull-2026": "Red Bull"}.get(
        competition["id"], competition["name"]
    )
    # The season selector already carries the year, so avoid repeating it in
    # the visible competition identity. Numeric brand names such as Project 17
    # are unaffected because only four-digit years are removed.
    name = re.sub(r"(?<!\d)20\d{2}(?!\d)", "", str(name))
    name = re.sub(r"\(\s*\)", "", name)
    name = re.sub(r"\s*[/|·-]\s*(?=$)", "", name)
    return " ".join(name.split()).strip() or str(competition["name"])

def competition_season_years(competition):
    """Return every four-digit year attached to a competition season/name."""
    source = " ".join(str(value or "") for value in (
        competition.get("season"), competition.get("name"), competition.get("id"),
    ))
    return tuple(dict.fromkeys(re.findall(r"\b20\d{2}\b", source)))

def competition_date_span(competition, winter=False):
    entries = competition_calendar_entries(competition, winter)
    if not entries:
        return {"start": "", "end": ""}
    return {
        "start": min(entry["start"] for entry in entries).isoformat(),
        "end": (max(entry["end"] for entry in entries) - dt.timedelta(days=1)).isoformat(),
    }

def competition_year_share_payload(year, competitions, prefix="", winter=False, logo_assets=None):
    """Build the share/calendar payload for every dated event in one year."""
    year_competitions = [competition for competition in competitions if year in competition_season_years(competition)]
    logo_assets = logo_assets if logo_assets is not None else load_competition_logos()
    calendar = []
    for competition in year_competitions:
        for entry in competition_calendar_entries(competition, winter):
            calendar.append({
                "name": f'{competition_display_name(competition)} · {entry["name"]}',
                "date": entry["start"].isoformat(),
                "endDate": (entry["end"] - dt.timedelta(days=1)).isoformat(),
                "location": entry["location"],
                "discipline": competition.get("discipline") or "",
                "status": "Scheduled",
            })
    calendar.sort(key=lambda item: (item["date"], item["name"]))
    scope = "Ski & Snowboard" if winter else "All competitions"
    return {
        "title": f"RidersFanatics {year}", "season": year, "instagram": "ridersfanatics",
        "logo": f"{prefix}assets/img/brand/freeride-fanatics-{'winter' if winter else 'summer'}.png",
        "seasonTitles": [competition_display_name(competition) for competition in year_competitions],
        "seasonCompetitions": [
            {
                "title": competition_display_name(competition),
                "logo": (f"{prefix}{logo['src']}" if (logo := competition_logo(logo_assets, competition)) else ""),
                "events": len(competition.get("events") or []),
                # Première et dernière date de la compétition (AAAA-MM-JJ, fin incluse), vides sans date.
                **competition_date_span(competition, winter),
            }
            for competition in year_competitions
        ],
        "riders": {}, "events": {},
        "eventCard": {"date": "", "location": scope, "status": f"{len(year_competitions)} competitions"},
        "competitionCard": {"discipline": scope, "eventsCount": len(calendar), "calendar": calendar},
        "shareKind": "year", "shareUrl": f"#season-{year}",
    }


def build_competitions_hub(riders, competitions=None, winter=False):
    competitions = COMPETITIONS if competitions is None else competitions
    prefix = "../" if winter else ""
    route_root = "/winter" if winter else ""
    cards = []
    cards_by_year = {}
    item_list = []
    competition_logos = load_competition_logos()
    ordered_competitions = sorted(
        competitions,
        key=lambda competition: (
            max((int(year) for year in competition_season_years(competition)), default=0),
            bool(competition_latest_race_date(competition)),
            competition_latest_race_date(competition),
        ),
        reverse=True,
    )
    for position, competition in enumerate(ordered_competitions, 1):
        stats = competition_stats(riders, competition)
        display_name = competition_display_name(competition)
        detail_path = f"{route_root}/competitions/{competition['id']}.html"
        card_description = ""
        logo = competition_logo(competition_logos, competition)
        logo_html = (
            f'<div class="competition-card-logo"><img src="{prefix}{logo["src"]}" alt="{esc_attr(logo["name"])}" '
            'loading="eager" decoding="async"></div>'
            if logo else ""
        )
        card_class = "competition-card has-logo" if logo else "competition-card"
        status_label, status_class = competition_schedule_status(competition)
        if competition["id"] == "redbull-2026" and status_label == "Season in progress":
            status_label = "Events in progress"
        description_html = f'<p>{esc(card_description)}</p>' if card_description else ""
        card_stats = [
            (len(stats["events"]), "event", "events"),
            (len(stats["participants"]), "rider", "riders"),
            (len(stats["teams"]), "team", "teams"),
        ]
        stats_html = "".join(
            f'<span><strong>{value}</strong> {singular if value == 1 else plural}</span>'
            for value, singular, plural in card_stats
            if value > 0 and (singular != "team" or value >= 5)
        )
        competition_years = " ".join(competition_season_years(competition))
        card_html = f'''<article class="{card_class}" data-competition-year="{esc_attr(competition_years)}">
          <div class="competition-card-top"><span class="competition-status competition-status-{status_class}">{esc(status_label)}</span><span>{competition['season']}</span></div>
          {logo_html}
          <div class="competition-sport">{esc(competition['sport'])} · {esc(competition['discipline'])}</div>
          <h2>{esc(display_name)}</h2>
          {description_html}
          {f'<div class="competition-card-stats">{stats_html}</div>' if stats_html else ''}
          <a class="btn btn-solid" href="competitions/{competition['id']}.html">Explore {esc(display_name)} results</a>
        </article>'''
        cards.append(card_html)
        for year in competition_season_years(competition):
            cards_by_year.setdefault(year, []).append(card_html)
        item_list.append({"@type": "ListItem", "position": position,
                          "name": competition["name"], "url": absolute_url(detail_path)})
    hub_organizations = [] if winter else [organization for organization in ORGANIZATIONS if organization.get("show_in_hub", True)]
    for organization in hub_organizations:
        children = [item for item in organization.get("competitions", []) if visible_status(item)]
        status_label = "Draft preview" if organization.get("status") == "draft" else "Published"
        cards.append(f'''<article class="competition-card" data-competition-year="">
          <div class="competition-card-top"><span class="competition-status">{status_label}</span><span>Organisation</span></div>
          <div class="competition-sport">Action sports · Event family</div>
          <h2>{esc(organization['name'])}</h2><p>{esc(organization.get('description'))}</p>
          <div class="competition-card-stats"><span><strong>{len(children)}</strong> competitions</span><span><strong>Draft</strong> workspace</span></div>
          <a class="btn btn-solid" href="competitions/{organization['id']}/">Open organisation</a>
        </article>''')
    description = "Choose a competition tracked by RidersFanatics and explore its riders, standings, results and race equipment."
    html = head(
        f"{'Ski & Snowboard ' if winter else ''}Competitions | Riders, Standings & Equipment | {SITE_NAME}", description, prefix,
        body_class="competitions-page" + (" seasonal-home season-winter winter-data-page" if winter else ""), canonical_path=f"{route_root}/competitions.html",
        schemas=[
            {"@context": "https://schema.org", "@type": "CollectionPage",
             "name": "Competitions tracked by RidersFanatics", "description": description,
             "url": absolute_url(f"{route_root}/competitions.html"), "dateModified": SITE_UPDATED,
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(item_list),
                            "itemListElement": item_list}},
            breadcrumb_schema([("Home", "/"), ("Competitions", f"{route_root}/competitions.html")]),
        ],
    )
    if winter:
        html = winter_page_assets(html, prefix)
        html += winter_header(prefix, "competitions", len(riders))
    else:
        html += header_html(prefix, active="competitions")
    competition_years = sorted(
        {year for competition in competitions for year in competition_season_years(competition)},
        reverse=True,
    )
    year_sections = "".join(
        f'''<section class="competition-year-section" id="season-{year}" aria-labelledby="season-{year}-title">
          <div class="competition-year-heading"><div><span class="label">Season</span><h2 id="season-{year}-title">{year}</h2></div><div class="competition-year-actions"><span>{len(cards_by_year.get(year, []))} competition{'s' if len(cards_by_year.get(year, [])) != 1 else ''}</span>{f'<span data-year-share-payload="{esc_attr(json.dumps(competition_year_share_payload(year, competitions, prefix, winter, competition_logos)))}"></span>' if IS_PREPROD else ''}</div></div>
          <div class="competition-grid">{"".join(cards_by_year.get(year, []))}</div>
        </section>'''
        for year in competition_years
    )
    collection_section = (f'''<section class="competition-year-section competition-collection-section" aria-labelledby="competition-collections-title">
      <div class="competition-year-heading"><div><span class="label">Browse</span><h2 id="competition-collections-title">Competition collections</h2></div></div>
      <div class="competition-grid">{"".join(cards[len(ordered_competitions):])}</div>
    </section>''' if hub_organizations else "")
    html += f'''<main>
<section class="section competitions-list"><div class="wrap"><div class="section-head"><div><span class="label">All competitions</span><h1 class="competition-hub-title">Choose a season.</h1><p class="competition-hub-summary">Browse only competitions and seasons currently recorded in the RidersFanatics database.</p></div><span class="see-all">{len(competitions)} competition series currently tracked here</span></div>{year_sections}{collection_section}</div></section>
</main>'''
    if IS_PREPROD and competition_years:
        empty_share_payload = {"title": "Competitions", "riders": {}, "events": {}, "shareKind": "year"}
        html += (f'<div id="ranking-share-data" hidden data-payload="{esc_attr(json.dumps(empty_share_payload))}"></div>'
                 f'<link rel="stylesheet" href="{prefix}assets/css/ranking-share.css?v=11">'
                 f'<script src="{prefix}assets/js/ranking-share.js?v=14" defer></script>')
    html += footer_html(prefix, seasonal=winter)
    return html

def build_organization_page(organization):
    organization_id = organization["id"]
    children = [item for item in organization.get("competitions", []) if visible_status(item)]
    cards = []
    for item in children:
        item_href = item.get("existing_path") or f"{item['id']}/"
        if item_href.startswith("/"):
            item_href = "../.." + item_href
        status_label = "Published" if item.get("status") == "published" else "Draft preview"
        cards.append(f'''<article class="competition-card"><div class="competition-card-top"><span class="competition-status">{status_label}</span><span>{esc(item.get('discipline'))}</span></div><div class="competition-sport">{esc(item.get('sport'))}</div><h2>{esc(item['name'])}</h2><p>Explore the 2026 competition workspace, verified information and connected RidersFanatics data.</p><a class="btn btn-solid" href="{item_href}">Open competition</a></article>''')
    is_draft = organization.get("status") == "draft"
    page_label = "Protected draft · Independent coverage" if is_draft else "Competition organisation · Independent coverage"
    list_label = "Draft competitions" if is_draft else "Tracked competitions"
    title_suffix = " — Draft" if is_draft else " Competitions 2026"
    description = organization.get("description", "Competition organisation overview.")
    html = head(f"{organization['name']}{title_suffix} | {SITE_NAME}", description, "../../", body_class="competitions-page", canonical_path=f"/competitions/{organization_id}/",
                schemas=[{"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{organization['name']} competitions", "description": description, "url": absolute_url(f"/competitions/{organization_id}/"), "dateModified": SITE_UPDATED}])
    html += header_html("../../", active="competitions")
    html += f'''<main><section class="competition-hero"><div class="wrap"><div class="label">{page_label}</div><h1>{esc(organization['name'])}</h1><p>{esc(description)}</p></div></section><div class="wrap">{breadcrumb_html([("Home", "../../"), ("Competitions", "../../competitions.html"), (organization['name'], "./")])}</div><section class="section competitions-list"><div class="wrap"><div class="section-head"><div><div class="label">{list_label}</div><h2>Choose an event.</h2></div><span class="see-all">{len(children)} competition{'s' if len(children) != 1 else ''}</span></div><div class="competition-grid">{"".join(cards)}</div><div class="competition-note"><strong>Independent database</strong><p>Open a competition to explore its 2026 standings, round results, rider profiles and documented equipment. RidersFanatics is not affiliated with the organiser.</p></div></div></section></main>'''
    return html + footer_html("../../")

def build_organization_competition_page(organization, competition):
    event_cards = []
    for event in competition.get("events", []):
        winners = ""
        if event.get("winners"):
            winners = '<div class="competition-card-stats">' + "".join(
                f'<span><strong>{esc(winner)}</strong></span>' for winner in event["winners"]
            ) + "</div>"
        source = ""
        if event.get("source_url"):
            source = f'<a class="see-all" href="{esc_attr(event["source_url"])}" rel="nofollow noopener" target="_blank">{esc(event.get("source_label", "Official source"))} ↗</a>'
        event_cards.append(f'''<article class="competition-card"><div class="competition-card-top"><span class="competition-status">{esc(event.get('status', 'draft'))}</span><span>{competition.get('season', 2026)}</span></div><div class="competition-sport">{esc(event.get('location'))}</div><h2>{esc(event['name'])}</h2><p><strong>{esc(event.get('dates'))}</strong></p><p>{esc(event.get('format'))}</p><p>{esc(event.get('note'))}</p>{winners}{source}</article>''')
    html = head(f"{competition['name']} — Draft | {SITE_NAME}", f"Protected editorial draft for {competition['name']} on RidersFanatics.", "../../../", body_class="competition-detail-page", canonical_path=f"/competitions/{organization['id']}/{competition['id']}/")
    html += header_html("../../../", active="competitions")
    html += f'''<main><section class="competition-detail-hero"><div class="wrap"><div class="label">Draft · {competition.get('season', 2026)} · {esc(competition.get('sport'))} · {esc(competition.get('discipline'))}</div><h1>{esc(competition['name'])}</h1><p>Protected 2026 editorial workspace. No official affiliation is claimed and no protected brand artwork is used.</p><div class="hero-ctas"><a class="btn" href="../">Back to {esc(organization['name'])}</a></div></div></section><div class="wrap">{breadcrumb_html([("Home", "../../../"), ("Competitions", "../../../competitions.html"), (organization['name'], "../"), (competition['name'], "./")])}</div><section class="section competitions-list"><div class="wrap"><div class="section-head"><div><div class="label">2026 only</div><h2>Events and verified status.</h2></div><span class="see-all">{len(event_cards)} event{'s' if len(event_cards) != 1 else ''}</span></div><div class="competition-grid">{"".join(event_cards)}</div><div class="competition-note"><strong>Draft dataset</strong><p>Dates, results and participants are included only when an official source is available. Unannounced details remain explicitly marked as to be confirmed.</p></div></div></section></main>'''
    return html + footer_html("../../../")

def season_ranking_selector(riders, competition):
    name = competition["name"]
    has_points = competition_has_recorded_points(riders, name)
    categories = {}
    for category in ("Men Elite", "Women Elite"):
        categories[category] = sorted(
            [rider for rider in riders
             if rider.get("gender_category") == category
             and competition_has_rankable_result(rider, name)],
            key=lambda rider: competition_rank_key(rider, name),
        )

    def rider_panel(category, label):
        rows = []
        for rank, rider in enumerate(categories[category], 1):
            team = rider_team_for_competition(rider, name) or "Privateer"
            nation = rider.get("country_code") or rider.get("country") or "—"
            points = competition_rider_points(rider, name)
            search = esc_attr(f"{rider['display_name']} {team} {nation}".lower())
            points_html = f'<b>{points}<small>pts</small></b>' if has_points else ""
            rows.append(f'''<a class="clean-standing-row" href="../riders/{rider['slug']}.html" data-standing-row data-search="{search}"><span class="clean-standing-rank">{rank:02d}</span><span class="clean-standing-name"><strong>{esc(rider['display_name'])}</strong><small>{esc(team)} · {esc(nation)}</small></span><span class="clean-standing-team">{esc(team)}</span><span class="clean-standing-nation">{esc(nation)}</span>{points_html}</a>''')
        points_header = "<span>Points</span>" if has_points else ""
        no_points_class = "" if has_points else " no-points"
        return f'''<section class="standings-block clean-standings-panel" data-standings="{category}" data-competition="{esc_attr(name)}"><div class="standings-scroll clean-standing-list{no_points_class}"><div class="clean-standing-head"><span>Rank</span><span>Rider</span><span>Team</span><span>Nation</span>{points_header}</div>{''.join(rows)}</div><p class="standings-empty" hidden>No {label.lower()} ranking is available.</p></section>'''

    ranked_riders = categories["Men Elite"] + categories["Women Elite"]
    team_riders_with_data = [
        (rider, team) for rider in riders
        if competition_has_participation(rider, name)
        if (team := rider_team_for_competition(rider, name))
    ]
    show_team_ranking = bool(team_riders_with_data)
    team_points, team_riders = {}, {}
    for rider, team in team_riders_with_data:
        team_points[team] = team_points.get(team, 0) + competition_rider_points(rider, name)
        team_riders.setdefault(team, []).append(rider["display_name"])
    teams = sorted(team_points, key=lambda team: (-team_points[team], team.lower()))
    team_rows = []
    for rank, team in enumerate(teams, 1):
        names = ", ".join(team_riders[team])
        search = esc_attr(f"{team} {names}".lower())
        points_html = f'<b>{team_points[team]}<small>pts</small></b>' if has_points else ""
        team_rows.append(f'''<div class="clean-standing-row team-standing-row" data-standing-row data-search="{search}"><span class="clean-standing-rank">{rank:02d}</span><span class="clean-standing-name">{team_identity_html(team, "../")}<small>{esc(names)}</small></span><span class="clean-standing-team">{len(team_riders[team])} riders</span><span class="clean-standing-nation">—</span>{points_html}</div>''')
    team_points_header = "<span>Points</span>" if has_points else ""
    team_no_points_class = "" if has_points else " no-points"
    team_method = ("Every team-linked rider in this competition contributes their recorded points to the team total."
                   if has_points else "Teams are listed from the recorded participants; no points are published for this competition.")
    team_panel = (f'''<section class="standings-block clean-standings-panel" data-standings="Teams" data-competition="{esc_attr(name)}"><div class="standings-scroll clean-standing-list{team_no_points_class}"><div class="clean-standing-head"><span>Rank</span><span>Team</span><span>Riders</span><span>Nation</span>{team_points_header}</div>{''.join(team_rows)}</div><p class="standings-empty" hidden>No team ranking is available.</p><p class="team-ranking-method">{team_method}</p></section>'''
                  if show_team_ranking else "")
    visible_categories = [
        (category, label) for category, label in (("Men Elite", "Men"), ("Women Elite", "Women"))
        if categories[category]
    ]
    ranking_filters = list(visible_categories)
    if show_team_ranking:
        ranking_filters.append(("Teams", "Teams"))
    if not ranking_filters:
        return ""
    filter_buttons = "".join(
        f'<button class="filter-btn{" active" if index == 0 else ""}" role="tab" '
        f'data-standings-group="{group}" aria-selected="{"true" if index == 0 else "false"}">{label}</button>'
        for index, (group, label) in enumerate(ranking_filters)
    )
    rider_panels = "".join(rider_panel(category, label) for category, label in visible_categories)
    return f'''<section class="section clean-standings-section season-ranking-section" id="season-ranking"><div class="wrap"><div class="clean-standings-heading"><div><h2>Season ranking.</h2></div></div><div class="standings-toolbar clean-standings-toolbar"><div><span class="toolbar-label">Ranking</span><div class="filters" role="tablist" aria-label="Season ranking category" data-standings-filters data-filter-count="{len(ranking_filters)}">{filter_buttons}</div></div></div>{rider_panels}{team_panel}</div></section>'''

def redbull_event_ranking_selector(riders, competition):
    """Rank each independent Red Bull event without combining its points."""
    competition_name = competition["name"]
    events = competition_page_events(riders, competition)
    panels = []
    available_groups = set()

    def event_history(rider, event_name):
        return [result for result in rider.get("competition_history") or []
                if result.get("category") == competition_name and result.get("event") == event_name]

    def event_points(rider, event_name):
        return sum((result.get("points") or 0) for result in event_history(rider, event_name))

    def event_time(rider, event_name):
        history = event_history(rider, event_name)
        if not history:
            return ""
        result = history[-1]
        final = result_stage(result, "Final")
        return result_time_value(final or result)

    def event_rank_key(rider, event_name):
        history = event_history(rider, event_name)
        places = sorted(result["place"] for result in history if result.get("place"))
        last = next((result.get("points") or 0 for result in reversed(history)
                     if result.get("points")), 0)
        return (-event_points(rider, event_name), places, -last, rider.get("display_name") or "")

    def rider_panel(event_name, event_key, category, label, category_riders):
        has_points = any(event_points(rider, event_name) > 0 for rider in category_riders)
        show_times = not has_points and any(event_time(rider, event_name) for rider in category_riders)
        rows = []
        for rank, rider in enumerate(category_riders, 1):
            team = rider_team_for_competition(rider, competition_name) or "Privateer"
            nation = rider.get("country_code") or rider.get("country") or "—"
            points = event_points(rider, event_name)
            search = esc_attr(f"{rider['display_name']} {team} {nation}".lower())
            metric_html = (f'<b>{points}<small>pts</small></b>' if has_points else
                           (f'<b class="standing-time">{esc(event_time(rider, event_name)) or "—"}</b>'
                            if show_times else ""))
            rows.append(f'''<a class="clean-standing-row" href="../riders/{rider['slug']}.html" data-standing-row data-search="{search}"><span class="clean-standing-rank">{rank:02d}</span><span class="clean-standing-name"><strong>{esc(rider['display_name'])}</strong><small>{esc(team)} · {esc(nation)}</small></span><span class="clean-standing-team">{esc(team)}</span><span class="clean-standing-nation">{esc(nation)}</span>{metric_html}</a>''')
        metric_header = ("<span>Points</span>" if has_points else
                         ("<span>Time</span>" if show_times else ""))
        no_metric_class = "" if has_points or show_times else " no-points"
        return f'''<section class="standings-block clean-standings-panel" data-standings="{category}" data-competition="{esc_attr(event_key)}"><div class="standings-scroll clean-standing-list{no_metric_class}"><div class="clean-standing-head"><span>Rank</span><span>Rider</span><span>Team</span><span>Nation</span>{metric_header}</div>{''.join(rows)}</div><p class="standings-empty" hidden>No {label.lower()} ranking is recorded for {esc(competition_event_label(event_name))} yet.</p></section>'''

    for event_name in events:
        event_key = competition_round_slug(event_name)
        event_participants = [
            rider for rider in riders
            if any(result_counts_as_start(result)
                   for result in event_history(rider, event_name))
        ]
        event_riders = [rider for rider in riders
                        if any(result_is_rankable(result)
                               for result in event_history(rider, event_name))]
        categories = {
            category: sorted(
                [rider for rider in event_riders if rider.get("gender_category") == category],
                key=lambda rider: event_rank_key(rider, event_name),
            )
            for category in ("Men Elite", "Women Elite")
        }
        visible_categories = [
            (category, label) for category, label in (("Men Elite", "Men"), ("Women Elite", "Women"))
            if categories[category]
        ]
        if not visible_categories:
            visible_categories = [("Men Elite", "Men")]
        for category, label in visible_categories:
            available_groups.add(category)
            panels.append(rider_panel(event_name, event_key, category, label, categories[category]))

        team_riders_with_data = [
            (rider, team) for rider in event_participants
            if (team := rider_team_for_competition(rider, competition_name))
        ]
        show_team_ranking = bool(team_riders_with_data)
        if show_team_ranking:
            available_groups.add("Teams")
            team_points, team_riders = {}, {}
            for rider, team in team_riders_with_data:
                team_points[team] = team_points.get(team, 0) + event_points(rider, event_name)
                team_riders.setdefault(team, []).append(rider["display_name"])
            team_rows = []
            event_has_points = any(points > 0 for points in team_points.values())
            for rank, team in enumerate(sorted(team_points, key=lambda item: (-team_points[item], item.lower())), 1):
                names = ", ".join(team_riders[team])
                search = esc_attr(f"{team} {names}".lower())
                points_html = f'<b>{team_points[team]}<small>pts</small></b>' if event_has_points else ""
                team_rows.append(f'''<div class="clean-standing-row team-standing-row" data-standing-row data-search="{search}"><span class="clean-standing-rank">{rank:02d}</span><span class="clean-standing-name">{team_identity_html(team, "../")}<small>{esc(names)}</small></span><span class="clean-standing-team">{len(team_riders[team])} riders</span><span class="clean-standing-nation">—</span>{points_html}</div>''')
            points_header = "<span>Points</span>" if event_has_points else ""
            no_points_class = "" if event_has_points else " no-points"
            team_method = ("Every team-linked rider in this event contributes their recorded points to the team total."
                           if event_has_points else "Teams are listed from the recorded participants; no team points are published for this event.")
            panels.append(f'''<section class="standings-block clean-standings-panel" data-standings="Teams" data-competition="{esc_attr(event_key)}"><div class="standings-scroll clean-standing-list{no_points_class}"><div class="clean-standing-head"><span>Rank</span><span>Team</span><span>Riders</span><span>Nation</span>{points_header}</div>{''.join(team_rows)}</div><p class="standings-empty" hidden>No team ranking is recorded for {esc(competition_event_label(event_name))} yet.</p><p class="team-ranking-method">{team_method}</p></section>''')

    event_buttons = []
    for index, event_name in enumerate(events):
        event_label = re.sub(r"\s+20\d{2}$", "", competition_event_label(event_name)).strip()
        event_buttons.append(
            f'<button class="filter-btn{" active" if index == 0 else ""}" role="tab" '
            f'data-standings-comp="{esc_attr(competition_round_slug(event_name))}" '
            f'aria-selected="{"true" if index == 0 else "false"}">{esc(event_label)}</button>'
        )
    event_buttons = "".join(event_buttons)
    group_order = (("Men Elite", "Men"), ("Women Elite", "Women"), ("Teams", "Teams"))
    group_buttons = "".join(
        f'<button class="filter-btn{" active" if index == 0 else ""}" role="tab" '
        f'data-standings-group="{group}" aria-selected="{"true" if index == 0 else "false"}">{label}</button>'
        for index, (group, label) in enumerate(
            [(group, label) for group, label in group_order if group in available_groups]
        )
    )
    return f'''<section class="section clean-standings-section season-ranking-section" id="season-ranking"><div class="wrap"><div class="clean-standings-heading"><div><h2>Event ranking.</h2><p>Each event is ranked independently. Points are never combined across Red Bull events.</p></div></div><div class="standings-toolbar clean-standings-toolbar"><div><span class="toolbar-label">Event</span><div class="filters" role="tablist" aria-label="Red Bull event" data-standings-comp-filters>{event_buttons}</div></div><div><span class="toolbar-label">Ranking</span><div class="filters" role="tablist" aria-label="Event ranking category" data-standings-filters data-filter-count="{len(available_groups)}">{group_buttons}</div></div></div>{''.join(panels)}</div></section>'''

def build_competition_detail(riders, competition, winter=False):
    prefix = "../../" if winter else "../"
    stats = competition_stats(riders, competition)
    events = stats["events"]
    name = competition["name"]
    display_name = competition_display_name(competition)
    path = f"{'/winter' if winter else ''}/competitions/{competition['id']}.html"
    is_red_bull = is_red_bull_cerro_abajo(competition)
    seo_context = ""
    if is_red_bull:
        page_title = f"Red Bull Cerro Abajo 2026 Results & Rankings | {SITE_NAME}"
        description = ("Red Bull Cerro Abajo 2026 results, rider rankings and race pages for "
                       "Valparaiso, Genova and Stuttgart, independently tracked by RidersFanatics.")
    elif competition["id"] == "redbull-2026":
        page_title = f"Red Bull 2026 | Cerro Abajo, Rampage & Hardline | {SITE_NAME}"
        description = ("Explore the Red Bull 2026 season: Cerro Abajo results and the upcoming "
                       "Rampage and Hardline events, with connected rider profiles and standings.")
    elif competition["id"] == "uci-mtb-world-cup-dh-2026":
        page_title = "UCI Downhill World Cup 2026 | Events & Standings"
        description = (f"UCI downhill World Cup 2026: explore {len(events)} recorded races, "
                       "riders, schedule, results, standings and season rankings by event.")
    elif competition["id"] == "project-17":
        page_title = f"Project 17 {competition['season']} at Coast Gravity Park | {SITE_NAME}"
        description = (f"Project 17 {competition['season']} at Coast Gravity Park, British Columbia: "
                       "explore the women's rider roster, event schedule and recorded rankings.")
        seo_context = (f'''<section class="section competition-season-context"><div class="wrap"><div class="competition-note"><strong>About Project 17</strong><div><p>Project 17 is a women's mountain bike progression event at Coast Gravity Park on British Columbia's Sunshine Coast. RidersFanatics connects the {competition['season']} event with participating rider profiles and any results recorded in its database.</p><p><a href="project-17/riders.html">Explore Project 17 riders →</a></p></div></div></div></section>''')
    elif competition["id"] == "beyondgravity":
        page_title = f"Beyond Gravity {competition['season']} at Maydena Bike Park | {SITE_NAME}"
        description = (f"Beyond Gravity {competition['season']} at Maydena Bike Park, Tasmania: "
                       "explore the event calendar, participating riders and rankings when available.")
        seo_context = ('''<section class="section competition-season-context"><div class="wrap"><div class="competition-note"><strong>About Beyond Gravity</strong><div><p>Beyond Gravity is a mountain bike event at Maydena Bike Park in Tasmania. Follow the event calendar and connected rider profiles here; results and rankings appear when they are recorded.</p><p><a href="beyondgravity/riders.html">Explore Beyond Gravity riders →</a> · <a href="https://www.maydenabikepark.com/event-calendar/" rel="nofollow noopener" target="_blank">Maydena Bike Park event calendar ↗</a></p></div></div></div></section>''')
    else:
        participants_for_seo = competition_participants(riders, competition)
        dated_events = sum(
            1 for item in competition.get("events", [])
            if item.get("date") and not str(item.get("date")).startswith("9999-")
        )
        generated = competition_seo_metadata(
            "season", name, competition.get("season"), discipline=competition.get("discipline"),
            riders_count=len(participants_for_seo), results_count=len(stats.get("scored", [])),
            ranking_count=len(stats.get("scored", [])),
            has_results=bool(stats.get("scored")), has_standings=bool(stats.get("scored")),
            events_count=len(events), dated_events=dated_events,
        )
        page_title = generated["title"]
        description = generated["description"]
    description = fit_meta_description(description)
    html = head(
        page_title, description, prefix,
        body_class="competition-detail-page" + (" seasonal-home season-winter winter-data-page" if winter else ""), canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": display_name,
             "description": description, "url": absolute_url(path), "dateModified": SITE_UPDATED,
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(events),
                            "itemListElement": [{"@type": "ListItem", "position": i,
                                                 "name": event}
                                                for i, event in enumerate(events, 1)]}},
            breadcrumb_schema([("Home", "/"), ("Competitions", "/winter/competitions.html" if winter else "/competitions.html"), (display_name, path)]),
        ],
    )
    is_uci_dh = competition["id"] == "uci-mtb-world-cup-dh-2026"
    if is_uci_dh:
        html = html.replace('</head>', f'<link rel="stylesheet" href="{prefix}assets/css/uci-tour.css?v=4">\n</head>')
    if winter:
        html = winter_page_assets(html, prefix)
        html += winter_header(prefix, "competitions", len(riders))
    else:
        html += header_html(prefix, active="competitions")
    competition_logos = load_competition_logos()
    season_logo = competition_logo(competition_logos, competition)
    season_logo_html = (
        f'<div class="competition-season-logo"><img src="{prefix}{season_logo["src"]}" '
        f'alt="{esc_attr(season_logo["name"])}"></div>'
        if season_logo else ""
    )
    featured_event = competition_featured_event(competition)
    featured_event_html = ""
    if featured_event:
        featured_event_html = f'''<div class="competition-season-event"><span>{esc(featured_event["label"])}</span><strong>{esc(featured_event["location"])}</strong><time datetime="{esc_attr(featured_event["date"])}">{esc(featured_event["date_label"])}</time></div>'''
    if is_uci_dh:
        season_visual = '<section class="uci-events-banner uci-tour-in-header" id="events" aria-label="2026 UCI Downhill World Cup events"><uci-iconic-tour></uci-iconic-tour></section>'
    else:
        recorded_events = set(competition_events(riders, name))
        event_rows = []
        for position, event in enumerate(competition.get("events", []), 1):
            event_name = event.get("name") or "Event"
            official_event = red_bull_event_info(event_name) if is_red_bull else None
            event_date = official_event["start_date"] if official_event else event.get("date")
            try:
                date_label = time.strftime("%d %b %Y", time.strptime(event_date, "%Y-%m-%d"))
            except (TypeError, ValueError):
                date_label = event_date or str(competition["season"])
            if official_event and official_event["end_date"] != official_event["start_date"]:
                start = time.strptime(official_event["start_date"], "%Y-%m-%d")
                end = time.strptime(official_event["end_date"], "%Y-%m-%d")
                date_label = f"{start.tm_mday}–{end.tm_mday} {time.strftime('%b %Y', end)}"
            has_results = event_name in recorded_events
            status = "Results available" if has_results else "No results recorded"
            event_href = f'{competition["id"]}/rounds/{competition_round_path_slug(competition, event_name)}.html'
            action = (f'<a class="season-race-link" href="{event_href}">'
                      f'{"View results" if has_results else "View event"} <span aria-hidden="true">→</span></a>'
                      if IS_PREPROD or has_results or competition["id"] == "redbull-2026" or winter
                      else '<span class="season-race-pending">Awaiting results</span>')
            event_summary = f'<p>{esc(official_event["summary"])}</p>' if official_event else ""
            event_logo = competition_event_logo(competition_logos, competition, event_name)
            event_logo_html = (f'<img class="season-race-logo" src="{prefix}{event_logo["src"]}" '
                               f'alt="{esc_attr(event_logo["name"])}" loading="lazy">' if event_logo else "")
            visible_event_name = re.sub(r"\s+20\d{2}$", "", competition_event_label(event_name)).strip()
            event_rows.append(f'''<article class="season-race-row"><span class="season-race-index">{position:02d}</span><div class="season-race-main">{event_logo_html}<div class="season-race-copy"><time datetime="{esc_attr(event_date)}">{esc(date_label)}</time><h2>{esc(visible_event_name)}</h2>{event_summary}</div></div><span class="competition-status">{esc(status)}</span><div class="season-race-action">{action}</div></article>''')
        race_count = len(event_rows)
        data_label = "Notion events" if competition["id"] == "redbull-2026" else "Notion season"
        season_visual = f'''<section class="section season-race-calendar" id="events"><div class="wrap"><div class="section-head"><div><div class="label">Event calendar · {competition['season']}</div><h2>{race_count} event{'s' if race_count != 1 else ''}.</h2></div><span class="see-all">{data_label}</span></div><div class="season-race-list">{"".join(event_rows)}</div></div></section>'''
    hero_intro = ("<p>Results and season ranking for Valparaiso, Genova and Stuttgart. "
                  "Each recorded result links directly to the rider profile.</p>"
                  if is_red_bull else "")
    participants = competition_participants(riders, competition)
    season_instagram = (competition.get("instagram") or "").strip().lstrip("@")
    season_meta_items = []
    if season_instagram:
        season_meta_items.append(
            f'<a href="https://instagram.com/{esc_attr(season_instagram)}" rel="noopener" target="_blank">'
            f'Instagram <strong>@{esc(season_instagram)}</strong> <span aria-hidden="true">↗</span></a>'
        )
    season_meta_items.append(f'<span><strong>{len(participants)}</strong> riders</span>')
    edition_count = competition.get("edition_count")
    if edition_count:
        season_meta_items.append(
            f'<span><strong>{int(edition_count)}</strong> edition{"s" if int(edition_count) != 1 else ""}</span>'
        )
    season_meta = f'<div class="competition-season-meta">{"".join(season_meta_items)}</div>'
    calendar_entries = competition_calendar_entries(competition, winter)
    calendar_event_count = len(calendar_entries)
    # Dernier jour couvert par le calendrier (inclus) : le site masque le bouton
    # côté navigateur une fois cette date passée, pour rester juste sans rebuild.
    calendar_last_day = (
        max(entry["end"] for entry in calendar_entries) - dt.timedelta(days=1)
        if calendar_entries else None
    )
    calendar_cta = (
        f'<div class="season-calendar-cta" data-calendar-end="{calendar_last_day.isoformat()}"><a class="btn btn-solid" '
        f'href="{competition["id"]}/season.ics" download>'
        f'Add full season to calendar <span aria-hidden="true">＋</span></a>'
        f'<small>{calendar_event_count} dated event'
        f'{"s" if calendar_event_count != 1 else ""}</small></div>'
        if calendar_event_count else ""
    )
    season_context = (f'''<section class="section competition-season-context"><div class="wrap"><div class="competition-note"><strong>What is Red Bull Cerro Abajo?</strong><div><p>Red Bull Cerro Abajo is an urban downhill mountain bike series contested against the clock on steep city streets, stairways and purpose-built obstacles. The 2026 calendar tracked here connects Valparaíso, Genova and Stuttgart.</p><p>Riders earn championship points through qualifying and finals across the season. RidersFanatics independently connects the {len(events)} recorded races with their finishing orders, season points and rider profiles.</p><p class="competition-source-links"><a href="{RED_BULL_CERRO_ABAJO_EVENTS['valparaiso']['official_url']}" rel="nofollow noopener" target="_blank">Valparaíso official information ↗</a><a href="{RED_BULL_CERRO_ABAJO_EVENTS['genova']['official_url']}" rel="nofollow noopener" target="_blank">Genova official information ↗</a><a href="{RED_BULL_CERRO_ABAJO_EVENTS['stuttgart']['official_url']}" rel="nofollow noopener" target="_blank">Stuttgart official information ↗</a></p></div></div></div></section>'''
                      if is_red_bull else "")
    ranking_section = (redbull_event_ranking_selector(riders, competition)
                       if competition["id"] == "redbull-2026"
                       else season_ranking_selector(riders, competition))
    html += f'''<main>
<section class="competition-season-hero"><div class="wrap competition-season-hero-grid">{season_logo_html}<div class="competition-season-heading"><div class="label">{esc(competition['sport'])} · {esc(competition['discipline'])} · {competition['season']}</div><h1>{esc(display_name)}</h1>{season_meta}{calendar_cta}{hero_intro}</div>{featured_event_html}</div></section>
{competition_view_selector(competition, "standings")}
{season_visual}
{season_context}
{seo_context}
{ranking_section}
</main>'''
    html += ranking_share_assets(riders, competition, prefix)
    html += footer_html(prefix, seasonal=winter)
    if is_uci_dh:
        html = html.replace(
            f'<script src="{prefix}assets/js/site.js',
            f'<script src="{prefix}assets/js/uci-iconic-tour.js?v=9"></script>\n<script src="{prefix}assets/js/site.js',
        )
    return html

def short_event(ev):
    """'South Korea (May)' -> 'KOR MAY'.

    The month is part of the label on purpose: a season can visit the same
    country twice (France in May and again in August), and the place alone
    would give two identical column headers."""
    m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", ev)
    place, month = (m.group(1), m.group(2)) if m else (ev, "")
    place = place.strip()
    # Events read 'Venue, Country'; the country carries the code. A round the
    # sheet lists by country alone has no comma and is its own key.
    country = place.rsplit(",", 1)[-1].strip() if "," in place else place
    event_codes = {
        "South Korea": "KOR", "France": "FRA", "Austria": "AUT",
        "Switzerland": "SUI", "Italy": "ITA", "Andorra": "AND",
    }
    fallback = (country.split()[-1] if country.split() else ev)[:3].upper()
    label = event_codes.get(country, fallback)
    return f"{label} {month[:3].upper()}".strip()

def build_riders_directory(riders, women_count, men_count, winter=False):
    prefix = "../" if winter else ""
    route_root = "/winter" if winter else ""
    ski_count = sum(rider_has_winter_discipline(rider, "ski") for rider in riders) if winter else 0
    snowboard_count = sum(rider_has_winter_discipline(rider, "snowboard") for rider in riders) if winter else 0
    cards = "\n      ".join(
        rider_card(
            rider,
            prefix,
            "riders/" if winter else None,
            sports=[
                sport for sport in ("ski", "snowboard")
                if winter and rider_has_winter_discipline(rider, sport)
            ],
        )
        for rider in riders
    )
    html = head(
        f"{'Ski & Snowboard ' if winter else 'All '}Riders — {SITE_NAME}",
        ("Browse Ski and Snowboard athletes, teams and winter results tracked by RidersFanatics."
         if winter else "Browse professional riders, bike setups, teams and season results across every competition tracked by RidersFanatics."),
        prefix, body_class="riders-page" + (" seasonal-home season-winter winter-data-page" if winter else ""),
        canonical_path=f"{route_root}/riders.html",
        schemas=[
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Professional riders and race setups", "url": absolute_url(f"{route_root}/riders.html"), "dateModified": SITE_UPDATED,
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(riders), "itemListElement": [
                 {"@type": "ListItem", "position": i, "url": absolute_url(f"{route_root}/riders/{r['slug']}.html"), "name": r["display_name"]}
                 for i, r in enumerate(riders, 1)
             ]}},
            breadcrumb_schema([("Home", "/"), ("Riders", f"{route_root}/riders.html")]),
        ]
    )
    if winter:
        html = winter_page_assets(html, prefix)
        html += winter_header(prefix, "riders", len(riders))
    else:
        html += header_html(prefix, active="riders")
    html += f"""
<main id="main-content">
<section class="section" id="grid" style="padding-top:32px;">
  <div class="wrap">
    <div class="directory-intro">
      <div class="label">{'Winter rider database' if winter else '2026 rider database'}</div>
      <h1>{'Professional Ski and Snowboard riders' if winter else 'Professional mountain bike riders and race setups'}</h1>
      <p>{'Browse verified Ski and Snowboard athlete profiles, competition results, teams and documented equipment.' if winter else 'Browse verified rider profiles, competition results, teams and documented equipment. Use the filters to compare the men’s and women’s fields or search directly by rider, team or country.'}</p>
    </div>
    <div class="filters" aria-label="Filter rider directory">
      <button class="filter-btn active" type="button" aria-pressed="true" data-filter="all">All ({len(riders)})</button>
      <button class="filter-btn" type="button" aria-pressed="false" data-filter="Men Elite">Men ({men_count})</button>
      <button class="filter-btn" type="button" aria-pressed="false" data-filter="Women Elite">Women ({women_count})</button>
      {f'<button class="filter-btn" type="button" aria-pressed="false" data-filter="ski">Ski ({ski_count})</button><button class="filter-btn" type="button" aria-pressed="false" data-filter="snowboard">Snowboard ({snowboard_count})</button>' if winter else ''}
      <label class="search-label"><span class="visually-hidden">Search riders</span><input class="search-input" type="search" placeholder="Search a rider, team, country..." data-search></label>
    </div>
    <div class="grid-riders" data-rider-grid>
      {cards}
    </div>
  </div>
</section>
</main>
"""
    html += footer_html(prefix, seasonal=winter)
    return html


def winter_page_assets(html, asset_prefix="../"):
    """Load the season UI only on protected preproduction winter pages."""
    return html.replace(
        "</head>",
        f'<link rel="stylesheet" href="{asset_prefix}assets/css/seasonal-home.css?v={BUILD_VERSION}">\n</head>',
    )


def winter_header(asset_prefix, active, rider_count):
    return (
        header_html(
            asset_prefix,
            active=active,
            seasonal=True,
            seasonal_counts={"winter": rider_count},
        )
        + '<span id="season-appearance-status" hidden>Winter</span>'
    )


def build_winter_riders_directory(riders):
    women = sum(rider.get("gender_category") == "Women Elite" for rider in riders)
    men = sum(rider.get("gender_category") == "Men Elite" for rider in riders)
    return build_riders_directory(riders, women, men, winter=True)


def build_winter_competitions_hub(riders, competitions):
    return build_competitions_hub(riders, competitions, winter=True)


def build_winter_equipment_directory(riders):
    return build_equipment_directory(winter_equipment_riders(riders), winter=True)


def winter_rider_view(rider, winter_competition_names):
    winter_equipment = winter_equipment_riders([rider])[0]["equipment"]
    return {
        **rider,
        "equipment": winter_equipment,
        "competition_history": [
            result for result in rider.get("competition_history") or []
            if result.get("category") in winter_competition_names
        ],
    }


def build_winter_rider_page(rider, winter_competition_names, winter_riders=None):
    view = winter_rider_view(rider, winter_competition_names)
    related_views = [
        winter_rider_view(candidate, winter_competition_names)
        for candidate in (winter_riders or [rider])
    ]
    return build_rider_page(view, related_views, winter=True)


def build_winter_competition_page(riders, competition):
    return build_competition_detail(riders, competition, winter=True)

# ---------------------------------------------------------------- rider page

def equipment_stat_key(item):
    details = [p.strip().casefold() for p in (item.get("model_detail") or "").split(";") if p.strip()]
    return (str(item.get("category") or "").casefold(), str(item.get("brand") or "").casefold(), details[0] if details else "")

def equipment_usage_stats(item, riders):
    key = equipment_stat_key(item)
    users = 0
    podium = {1: 0, 2: 0, 3: 0}
    leaders = []
    for rider in riders or []:
        if not any(equipment_stat_key(candidate) == key for candidate in (rider.get("equipment") or [])):
            continue
        users += 1
        results = rider.get("competition_history") or []
        places = []
        for result in rider.get("competition_history") or []:
            try:
                place = int(result.get("place"))
            except (TypeError, ValueError):
                continue
            if place in podium:
                podium[place] += 1
            places.append(place)
        leaders.append((sum((result.get("points") or 0) for result in results), min(places) if places else 999, rider.get("display_name") or "Rider", rider.get("slug") or ""))
    leaders.sort(key=lambda entry: (-entry[0], entry[1], entry[2]))
    leader = leaders[0] if leaders else (0, 0, "—", "")
    return users, podium, leader

def equip_item_html(item, asset_prefix="../", category_href="../equipment/", rider_slug="", rider_name="", riders=None):
    raw_cat = item.get("category")
    cat = prettify_category(raw_cat)
    brand = item.get("brand") or ""
    detail_parts = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
    raw_model = detail_parts[0] if detail_parts else ""
    main_model = equipment_model_without_rider(raw_model, rider_name)
    extra = " · ".join(detail_parts[1:]) if len(detail_parts) > 1 else ""
    title = " ".join([brand, main_model]).strip() or "—"
    link = item.get("affiliate_link")
    amazon_link = item.get("amazon_link")
    photo = has_equip_photo(item.get("category"), brand, raw_model, rider_slug, rider_name)
    usage_count, podium, leader = equipment_usage_stats(item, riders or [])
    leader_photo = has_photo(leader[3]) if leader[3] else ""
    category_slug = equip_image_slug(raw_cat, '', '')
    category_url = f"{category_href}{category_slug}" if category_href.endswith("#") else f"{category_href}{category_slug}.html"
    photo_html = (f'<button class="equip-thumb equip-thumb-trigger" type="button" '
                  f'data-equipment-image="{asset_prefix}assets/img/equipment/{photo}" '
                  f'data-equipment-title="{esc_attr(title)}" data-equipment-category-url="{esc_attr(category_url)}" '
                  f'data-equipment-users="{usage_count}" data-equipment-total="{len(riders or [])}" data-equipment-leader="{esc_attr(leader[2])}" data-equipment-leader-image="{asset_prefix}assets/img/riders/{leader_photo}" data-equipment-leader-points="{leader[0]}" data-equipment-leader-place="{leader[1] if leader[1] != 999 else 0}" data-equipment-first="{podium[1]}" '
                  f'data-equipment-second="{podium[2]}" data-equipment-third="{podium[3]}" aria-label="Zoom {esc_attr(title)}">'
                  f'<img src="{asset_prefix}assets/img/equipment/{photo}" alt="{esc(title)}" loading="lazy"></button>'
                  if photo else "")
    detail_line = f'          <div class="detail">{esc(extra)}</div>\n' if extra else ""
    actions = []
    if link:
        actions.append(f'<a class="shop-btn" href="{esc(link)}" target="_blank" rel="noopener">Details</a>')
    if amazon_link:
        actions.append(f'<a class="shop-btn amazon-btn" href="{esc(amazon_link)}" target="_blank" rel="noopener sponsored">Amazon</a>')
    actions_html = f'<div class="equip-actions">{"".join(actions)}</div>' if actions else ""
    actions_line = f"        {actions_html}\n" if actions_html else ""
    item_attrs = (f' data-equipment-card="true" tabindex="0" role="button"'
                  f' aria-label="Zoom {esc_attr(title)}"'
                  f' data-equipment-category-url="{esc_attr(category_url)}"') if photo else ""
    return f"""<div class="equip-item reveal"{item_attrs}>
        {photo_html}
        <div>
          <a class="cat" href="{category_url}">{esc(cat)}</a>
          <h4>{esc(title)}</h4>
{detail_line}        </div>
{actions_line}      </div>"""

def find_equip(equipment, category, rider_slug="", rider_name=""):
    """First item of a category, with its photo resolved (or None)."""
    for item in equipment or []:
        if item.get("category") != category:
            continue
        brand = item.get("brand") or ""
        detail = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
        raw_model = detail[0] if detail else ""
        main_model = equipment_model_without_rider(raw_model, rider_name)
        photo = has_equip_photo(category, brand, raw_model, rider_slug, rider_name)
        if photo:
            return {
                "photo": photo,
                "title": " ".join([brand, main_model]).strip() or "—",
                "link": item.get("affiliate_link"),
                "item": item,
            }
    return None

def bike_build_parts(equipment, rider_slug="", rider_name=""):
    """The frame/fork/shock actually shown in the banner, so the kit list below
    can drop exactly those and keep anything the banner couldn't display."""
    frame = find_equip(equipment, "Frame", rider_slug, rider_name)
    if not frame:
        return None
    fork = find_equip(equipment, "Fork", rider_slug, rider_name)
    shock = find_equip(equipment, "RearShock", rider_slug, rider_name)
    return {"frame": frame, "fork": fork, "shock": shock}

def bike_build_html(equipment, rider_slug="", rider_name=""):
    """Hero composition for the rider's chassis: the frame large in the middle,
    the fork laid over the front and the rear shock sitting behind.

    Deliberately an editorial layout, not a photo-realistic assembly: the source
    product shots have inconsistent viewpoints (frames in profile, forks head-on),
    so they can never line up into an actual bike. Rendered only when the frame
    photo exists — with no centrepiece the composition has nothing to hold it."""
    parts = bike_build_parts(equipment, rider_slug, rider_name)
    if not parts:
        return ""
    frame, fork, shock = parts["frame"], parts["fork"], parts["shock"]

    def visual(slot, data):
        """The frame gets the three-layer reveal (self-drawing outline → pencil
        sketch → photo) when its derived layers exist; everything else is a
        plain image."""
        img = (f'<img class="bb-photo" src="../assets/img/equipment/{data["photo"]}" '
               f'alt="{esc(data["title"])}" loading="lazy">')
        if slot != "frame":
            return img
        stem = os.path.splitext(data["photo"])[0]
        sketch = os.path.join(REVEAL_IMG_DIR, f"{stem}-sketch.png")
        draw = os.path.join(REVEAL_IMG_DIR, f"{stem}-draw.svg")
        if not (os.path.exists(sketch) and os.path.exists(draw)):
            return img
        return f"""<span class="bb-reveal" data-frame-reveal>
            {img}
            <img class="bb-sketch" src="../assets/img/equipment/reveal/{stem}-sketch.png" alt="" aria-hidden="true" loading="lazy">
            <img class="bb-draw" src="../assets/img/equipment/reveal/{stem}-draw.svg" alt="" aria-hidden="true" loading="lazy">
          </span>"""

    def part(slot, data, label):
        if not data:
            return ""
        inner = f"""{visual(slot, data)}
          <figcaption>
            <span class="bb-cat">{esc(label)}</span>
            <span class="bb-name">{esc(data['title'])}</span>
          </figcaption>"""
        if data["link"]:
            return f"""<figure class="bb-part bb-{slot}">
          <a href="{esc(data['link'])}" target="_blank" rel="noopener">{inner}</a>
        </figure>"""
        return f'<figure class="bb-part bb-{slot}">{inner}</figure>'

    parts_html = "\n        ".join(filter(None, [
        part("shock", shock, "Rear shock"),
        part("frame", frame, "Frame"),
        part("fork", fork, "Fork"),
    ]))
    return f"""<div class="bike-build reveal">
      <div class="bb-stage">
        {parts_html}
      </div>
    </div>"""

def equipment_groups_html(equipment, hide_items=(), asset_prefix="../", category_href="../equipment/", rider_slug="", rider_name="", riders=None, winter=False):
    """Group equipment items into Chassis/Cockpit/Drivetrain/Wheels & Tyres/Protection
    sections, each with an icon + index number, matching the rest unsorted at the end."""
    # Parts already shown in the banner above are dropped so the page doesn't
    # list them twice. Filtering per item rather than per group matters: when
    # the banner can't show one of them (no photo), it stays in the list.
    hidden = {id(i) for i in hide_items}
    group_map = WINTER_EQUIP_GROUP_MAP if winter else EQUIP_GROUP_MAP
    group_order = WINTER_EQUIP_GROUP_ORDER if winter else EQUIP_GROUP_ORDER
    buckets = {g: [] for g in group_order}
    other = []
    for item in equipment:
        if id(item) in hidden:
            continue
        group = group_map.get(item.get("category"))
        if group:
            buckets[group].append(item)
        else:
            other.append(item)

    shown = [g for g in group_order if buckets[g]]

    sections = []
    for idx, group in enumerate(shown, start=1):
        icon = EQUIP_GROUP_ICONS.get(group, EQUIP_GROUP_ICONS["Protection"] if group == "Safety" else EQUIP_GROUP_ICONS["Chassis"])
        items_html = "\n        ".join(equip_item_html(i, asset_prefix, category_href, rider_slug, rider_name, riders) for i in buckets[group])
        sections.append(f"""<div class="equip-group reveal">
      <div class="equip-group-head">
        <span class="icon">{icon}</span>
        <div>
          <div class="idx">{idx:02d} / {len(shown):02d}</div>
          <h3>{esc(group)}</h3>
        </div>
      </div>
      <div class="equip-grid">
        {items_html}
      </div>
    </div>""")

    if other:
        items_html = "\n        ".join(equip_item_html(i, asset_prefix, category_href, rider_slug, rider_name, riders) for i in other)
        sections.append(f"""<div class="equip-group reveal">
      <div class="equip-group-head">
        <div>
          <div class="idx">Other</div>
          <h3>Additional Kit</h3>
        </div>
      </div>
      <div class="equip-grid">
        {items_html}
      </div>
    </div>""")

    return "\n    ".join(sections)

# ---------------------------------------------------------------- rankings

def rider_total_points(r):
    return sum((h.get("points") or 0) for h in (r.get("competition_history") or []))

def season_rank_key(r):
    """Sort key for a season standing: points first, then the UCI tie-break —
    countback on best finishing positions, then the most recent round. Without
    it two riders on equal points are separated alphabetically, which puts the
    wrong name in the 'leader' slot."""
    history = r.get("competition_history") or []
    places = sorted(h["place"] for h in history if h.get("place"))
    last = next((h.get("points") or 0 for h in reversed(history) if h.get("points")), 0)
    return (-rider_total_points(r), places, -last, r.get("display_name") or "")

def build_rankings_section(riders):
    recorded_categories = {
        result.get("category")
        for rider in riders
        for result in rider.get("competition_history") or []
        if result.get("category")
    }
    uci_competitions = [
        competition for competition in COMPETITIONS
        if "uci" in f'{competition.get("id", "")} {competition.get("name", "")}'.casefold()
        and competition.get("name") in recorded_categories
    ]
    if not uci_competitions:
        return ""
    competition = uci_competitions[0]

    def event_results(rider, competition_name, event_name):
        return [
            result for result in rider.get("competition_history") or []
            if result.get("category") == competition_name
            and result.get("event") == event_name
        ]

    def final_result(rider, competition_name, event_name):
        finals = [
            final for result in event_results(rider, competition_name, event_name)
            if (final := result_stage(result, "Final")) is not None
        ]
        return finals[-1] if finals else None

    def rider_row(rank, rider, competition_name, metric):
        search = esc_attr(f"{rider['display_name']} {rider.get('team') or ''}".lower())
        return f"""<a class="ranking-row" href="riders/{rider['slug']}.html" data-standing-row data-search="{search}">
          <span class="ranking-rank">{rank:02d}</span>
          <div class="id-block">
            <div class="name">{esc(rider['display_name'])}</div>
            <div class="sub">{esc(rider_team_for_competition(rider, competition_name) or 'Privateer')}</div>
          </div>
          <span class="pts">{esc(str(metric))}</span>
        </a>"""

    def team_row(rank, team, points, team_riders):
        riders_on_team = team_riders[team]
        sub = ", ".join(rider['display_name'] for rider in riders_on_team[:3])
        if len(riders_on_team) > 3:
            sub += f" +{len(riders_on_team) - 3}"
        return f"""<div class="ranking-row" data-standing-row data-search="{esc_attr(team.lower())}">
          <span class="ranking-rank">{rank:02d}</span>
          <div class="id-block">
            <div class="name">{esc(team)}</div>
            <div class="sub">{esc(sub)}</div>
          </div>
          <span class="pts">{points} pts</span>
        </div>"""

    def team_rows(competition_name, event_name=None):
        team_points = {}
        team_riders = {}
        for rider in riders:
            if event_name:
                final = final_result(rider, competition_name, event_name)
                if final is None or not result_counts_as_start(final):
                    continue
                points = sum(
                    (result.get("points") or 0)
                    for result in event_results(rider, competition_name, event_name)
                )
            else:
                if not competition_has_participation(rider, competition_name):
                    continue
                points = competition_rider_points(rider, competition_name)
            team = rider_team_for_competition(rider, competition_name)
            if not team:
                continue
            team_points[team] = team_points.get(team, 0) + points
            team_riders.setdefault(team, []).append(rider)
        teams = sorted(team_points, key=lambda team: (-team_points[team], team.casefold()))[:5]
        return "\n".join(
            team_row(rank, team, team_points[team], team_riders)
            for rank, team in enumerate(teams, 1)
        )

    def ranking_panels(competition):
        competition_name = competition["name"]
        uci_label = f'UCI WC {competition.get("season") or "2026"}'
        views = [("global", uci_label, competition, None)]

        # The homepage compares competitions, not the individual UCI rounds.
        # Red Bull is stored as an umbrella competition, so each finished event
        # becomes one view. Other competitions use their own overall order.
        other_competitions = [
            item for item in COMPETITIONS
            if item is not competition
            and item.get("name") in recorded_categories
            and not competition_is_winter(item)
            and "uci" not in f'{item.get("id", "")} {item.get("name", "")}'.casefold()
        ]
        red_bull_priority = {"rampage": 0, "cerro abajo": 1, "hardline": 2}
        for item in other_competitions:
            item_name = item["name"]
            if item.get("id") == "redbull-2026":
                finished_events = [
                    event for event in competition_events(riders, item_name)
                    if any(
                        (final := final_result(rider, item_name, event)) is not None
                        and result_is_rankable(final)
                        for rider in riders
                    )
                ]
                finished_events.sort(key=lambda event: (
                    next((priority for token, priority in red_bull_priority.items()
                          if token in competition_event_label(event).casefold()), 99),
                    competition_event_label(event).casefold(),
                ))
                views.extend(
                    (f'{item["id"]}-{competition_round_slug(event)}',
                     re.sub(r"\s+20\d{2}$", "", competition_event_label(event)), item, event)
                    for event in finished_events
                )
            elif any(competition_has_rankable_result(rider, item_name) for rider in riders):
                views.append((
                    item["id"],
                    item.get("short_name") or competition_display_name(item),
                    item,
                    None,
                ))
        view_buttons = []
        panels = []
        for view_key, view_label, view_competition, event_name in views:
            view_competition_name = view_competition["name"]
            category_rows = {}
            for category in ("Men Elite", "Women Elite"):
                if event_name:
                    entries = [
                        (rider, final)
                        for rider in riders
                        if rider.get("gender_category") == category
                        if (final := final_result(rider, view_competition_name, event_name)) is not None
                        and result_is_rankable(final)
                    ]
                    entries.sort(key=round_result_sort_key)
                    category_rows[category] = "\n".join(
                        rider_row(
                            rank, rider, view_competition_name,
                            final.get("result") or ordinal(history_place(final)) or "—",
                        )
                        for rank, (rider, final) in enumerate(entries[:5], 1)
                    )
                else:
                    entries = [
                        rider for rider in riders
                        if rider.get("gender_category") == category
                        and competition_has_rankable_result(rider, view_competition_name)
                    ]
                    entries.sort(key=lambda rider: competition_rank_key(rider, view_competition_name))
                    category_rows[category] = "\n".join(
                        rider_row(
                            rank, rider, view_competition_name,
                            f"{competition_rider_points(rider, view_competition_name)} pts",
                        )
                        for rank, rider in enumerate(entries[:5], 1)
                    )
            team_ranking_rows = team_rows(view_competition_name, event_name)
            event_notice = (competition_round_notice(view_competition, event_name)
                            if event_name else None)
            men_rows = category_rows["Men Elite"]
            if (not men_rows.strip() and event_notice
                    and event_notice.get("category") == "Men Elite"):
                men_rows = (
                    '<div class="ranking-status-notice" role="note">'
                    '<strong>Event canceled due to weather</strong>'
                    '<span>The men\'s competition was suspended because of high winds. '
                    'No official final ranking is available.</span></div>'
                )
            available_panels = [
                ("Men", men_rows),
                ("Women", category_rows["Women Elite"]),
                ("Team", team_ranking_rows),
            ]
            available_panels = [
                (label, rows) for label, rows in available_panels if rows.strip()
            ]
            if not available_panels:
                continue

            view_index = len(view_buttons)
            view_buttons.append(
                f'<button class="filter-btn{" active" if view_index == 0 else ""}" type="button" '
                f'data-home-ranking-view="{esc_attr(view_key)}" '
                f'aria-selected="{str(view_index == 0).lower()}">{esc(view_label)}</button>'
            )
            shown = " is-shown" if view_index == 0 else ""
            common = f'data-home-ranking-panel data-ranking-view="{esc_attr(view_key)}"'
            heading_prefix = "General " if event_name is None else ""
            panels.extend(
                f'''<div class="ranking-col standings-block{shown}" {common}><div class="ranking-col-head"><h3>{label} {heading_prefix}Ranking</h3><span class="tag">Top 5</span></div>{rows}</div>'''
                for label, rows in available_panels
            )
        view_group = f'<div class="home-event-slider home-ranking-views filters">{"".join(view_buttons)}</div>'
        return view_group, panels

    view_group, all_panels = ranking_panels(competition)

    return f"""<section class="section home-rankings" id="rankings">
  <div class="wrap">
    <div class="section-head">
      <div>
        <h2>DH Rankings</h2>
      </div>
      <a class="see-all" href="standings.html">View all competition standings →</a>
    </div>
    <div data-home-rankings>
      <span class="toolbar-label">Ranking</span>
      {view_group}
      <div class="rankings-grid">{''.join(all_panels)}</div>
    </div>
  </div>
</section>"""

EQUIPMENT_VARIANT_WORDS = {
    "custom", "pure", "white", "black", "raw", "chrome", "gloss", "glossy", "matte", "satin",
    "ltd", "limited", "edition", "signature", "replica", "colorway", "colourway", "livery",
    "red", "blue", "green", "orange", "yellow", "grey", "gray", "silver", "gold", "pink", "purple",
}
YEAR_TOKEN = re.compile(r"(?<![0-9])(?:19|20)[0-9]{2}(?![0-9])")


def equipment_family(category, brand, main_model, rider_name=""):
    """Group custom race variants of one product under a single family.

    Riders often get a personal paint job or a team build of the same frame,
    and Notion records it as its own product ("Supreme DH V5.2 Pure White 2027
    Amaury Pierron", "Supreme DH V5_Mullet 29/27.5"). Rankings must count those
    riders on one product, so the family drops what only describes the variant:
    the rider's name, the "_detail" suffix, a repeated brand prefix, the model
    year, colour and "custom" words, sizes and the minor version (V5.2 -> V5).
    Returns (family model, variant label); the label keeps the year and the
    minor version so the rider's exact build stays visible.
    """
    model = equipment_model_without_rider(main_model, rider_name)
    parts = [part.strip() for part in re.split(r"_", model) if part.strip()]
    if len(parts) > 1 and norm_product_text(parts[0]) == norm_product_text(brand):
        parts = parts[1:]
    head = parts[0] if parts else ""
    tokens = head.split()
    if tokens and norm_product_text(tokens[0]) == norm_product_text(brand) and len(tokens) > 1:
        tokens = tokens[1:]
    head = " ".join(tokens)
    years = YEAR_TOKEN.findall(model)
    versions = re.findall(r"\bV\d+(?:\.\d+)+\b", head, flags=re.I)
    family = YEAR_TOKEN.sub(" ", head)
    family = re.sub(r"\b(V\d+)(?:\.\d+)+\b", r"\1", family, flags=re.I)
    family = re.sub(r"\b\d+(?:\.\d+)?\s?mm\b", " ", family, flags=re.I)
    family = re.sub(r"\brise\b", " ", family, flags=re.I)
    family = " ".join(word for word in family.split() if norm_product_text(word) not in EQUIPMENT_VARIANT_WORDS)
    family = family.strip(" -,.") or head or model
    if family.isupper() and len(family) > 4:
        family = " ".join(word if len(word) <= 3 or any(ch.isdigit() for ch in word) else word.capitalize() for word in family.split())
    variant = " · ".join(dict.fromkeys([*(v.upper() for v in versions), *years]))
    return family, variant


def collect_equipment(riders):
    """Category/product facts used by SEO equipment pages.

    Custom variants are grouped under their product family (see
    equipment_family) so a frame shows the real number of riders on it."""
    by_cat = {}
    for rider in riders:
        seen = set()
        for item in rider.get("equipment") or []:
            cat = item.get("category")
            parts = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
            brand, model = canonical_equipment_product(cat, item.get("brand") or "", parts[0] if parts else "")
            # Keep brand-only observations on rider profiles, but never present
            # them as products in category rankings or their statistics.
            if not cat or not is_rankable_equipment_product(model):
                continue
            family, variant = equipment_family(cat, brand, model, rider.get("name") or rider.get("display_name") or "")
            key = (cat, norm_product_text(brand), norm_product_text(family))
            if key in seen:
                continue
            seen.add(key)
            products = by_cat.setdefault(cat, {})
            product = next((value for (b, m), value in products.items()
                            if norm_product_text(b) == key[1] and norm_product_text(value["model"]) == key[2]), None)
            if product is None:
                product = products.setdefault((brand, family), {
                    "brand": brand, "model": family, "riders": [], "points": 0,
                    "link": None, "amazon_link": None, "source_models": [], "variants": {},
                })
            product["riders"].append(rider)
            product["points"] += rider_total_points(rider)
            if model not in product["source_models"]:
                product["source_models"].append(model)
            if variant:
                product["variants"][rider.get("slug")] = variant
            product["link"] = product["link"] or item.get("affiliate_link")
            product["amazon_link"] = product["amazon_link"] or item.get("amazon_link")
    return by_cat


def product_photos(category, product):
    """Photos of a product family: the family name first, then each variant."""
    for model in [product["model"], *product.get("source_models", [])]:
        photos = equipment_photos(category, product["brand"], model)
        if photos:
            return photos
    return []


def product_photo(category, product):
    photos = product_photos(category, product)
    return photos[0] if photos else None


def product_podiums(product):
    """Podium finishes (top 3) recorded by the riders using this product."""
    return sum(1 for rider in product["riders"] for h in (rider.get("competition_history") or [])
               if isinstance(h.get("place"), int) and 1 <= h["place"] <= 3)


def product_wins(product):
    return sum(1 for rider in product["riders"] for h in (rider.get("competition_history") or []) if h.get("place") == 1)


def equipment_category_path(category):
    return f"/equipment/{equip_image_slug(category, '', '')}.html"

EQUIPMENT_CATEGORY_PLURALS = {
    "Frame": "Frames", "Fork": "Forks", "RearShock": "Rear Shocks",
    "Handlebar": "Handlebars", "Wheels": "Wheels", "Tires": "Tires",
    "BrakeLever": "Brake Levers", "Crankset": "Cranksets",
    "Derailleur": "Derailleurs", "Pedals": "Pedals", "Saddle": "Saddles",
    "DropperPost": "Dropper Posts", "SeatClamp": "Seat Clamps", "Helmet": "Helmets", "Goggles": "Goggles",
    "Protection": "Body Protection", "Shoes": "Shoes", "CHAIN": "Chains",
    "Disk": "Brake Rotors", "GRIP": "Grips", "Stem": "Stems",
    "Hub": "Hubs", "Spacer": "Spacers",
    "Shifter": "Shifters", "BrakeCaliper": "Brake Calipers",
    "Skis": "Skis", "Snowboard": "Snowboards", "Bindings": "Bindings",
    "Ski Boots": "Ski Boots", "Snowboard Boots": "Snowboard Boots", "Boots": "Boots",
    "Poles": "Poles", "Avalanche Safety": "Avalanche Safety",
}

DIRECTORY_GROUP_MAP = {
    "Frame": "Frame & suspension", "Fork": "Frame & suspension", "RearShock": "Frame & suspension",
    "Handlebar": "Cockpit", "DropperPost": "Cockpit", "SeatClamp": "Cockpit", "GRIP": "Cockpit", "Stem": "Cockpit", "Spacer": "Cockpit",
    "BrakeLever": "Cockpit", "BrakeCaliper": "Cockpit", "Disk": "Cockpit",
    "Crankset": "Drivetrain", "Derailleur": "Drivetrain", "CHAIN": "Drivetrain", "Shifter": "Drivetrain",
    "Wheels": "Wheels", "Hub": "Wheels", "Tires": "Wheels",
    "Saddle": "Extention", "Pedals": "Extention",
    "Helmet": "Protection", "Protection": "Protection", "Goggles": "Protection", "Shoes": "Protection",
}
DIRECTORY_GROUP_ORDER = ["Frame & suspension", "Cockpit", "Drivetrain", "Wheels", "Extention", "Protection"]

DIRECTORY_GROUP_ICONS = {
    "Frame & suspension": EQUIP_GROUP_ICONS["Chassis"],
    "Cockpit": EQUIP_GROUP_ICONS["Cockpit"],
    "Drivetrain": EQUIP_GROUP_ICONS["Drivetrain"],
    "Wheels": EQUIP_GROUP_ICONS["Wheels & Tyres"],
    "Extention": '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M8 9 H24 M16 9 V23 M11 23 H21"/><circle cx="16" cy="9" r="3"/></svg>',
    "Protection": EQUIP_GROUP_ICONS["Protection"],
}

DIRECTORY_GROUP_CONTENT = {
    "Frame & suspension": ("Frame & suspension", "Frames and suspension platforms that define the bike's geometry, travel and control."),
    "Cockpit": ("Cockpit", "Handlebars, grips, stems, dropper posts and braking controls used by the tracked riders."),
    "Drivetrain": ("Drivetrain", "Cranksets, derailleurs, chains and shifters that transfer power and manage gear changes."),
    "Wheels": ("Wheels", "Wheels and tires connecting each race setup to the track."),
    "Extention": ("Extention", "Saddles and pedals completing the rider's contact points."),
    "Protection": ("Protection", "Helmets, goggles, body protection and shoes used across the tracked field."),
}

def equipment_category_plural(category):
    return EQUIPMENT_CATEGORY_PLURALS.get(category, prettify_category(category) + "s")

EQUIPMENT_DIRECTORY_LABELS = {
    "Frame": "Frame",
    "Fork": "Fork",
    "RearShock": "Shox",
}

# Winter equipment categories have their own landing pages so each search
# intent can use a focused title, description and heading instead of sharing
# the generic equipment-directory copy.
WINTER_EQUIPMENT_CATEGORY_SEO = {
    "Skis": {
        "slug": "skis",
        "title": "Freeride, Powder & Big Mountain Skis | RidersFanatics",
        "h1": "Freeride & Powder Skis Used by Pro Riders",
        "description": "Discover freeride, powder and big mountain skis used by pro riders. Find their exact ski models, explore professional setups and compare freeride ski gear.",
        "subtitle": "Find the freeride, powder and big mountain skis used by pro riders. Discover their ski setups, compare models and see who's riding what.",
        "h2": "Most Used Freeride & Powder Skis by Pro Riders",
        "paragraph": "Explore our freeride ski gear database and discover the equipment choices of professional athletes. From powder ski setups to big mountain skis, find the models used by top freeriders and see which riders rely on each pair.",
    },
    "Snowboard": {
        "slug": "snowboards",
        "title": "Pro Freeride & Powder Snowboards | RidersFanatics",
        "h1": "Freeride & Powder Snowboards Used by Pro Riders",
        "description": "Discover freeride and powder snowboards used by professional riders. Find their exact boards, explore rider setups and see who's riding what.",
        "subtitle": "Find the freeride and powder snowboards used by pro riders. Discover their setups, compare boards and see who's riding what.",
        "h2": "Most Used Freeride & Powder Snowboards by Pro Riders",
        "paragraph": "Find the freeride and powder snowboards used by pro riders. Discover their setups, compare boards and see who's riding what.",
    },
    "Bindings": {
        "slug": "bindings",
        "title": "Freeride Ski & Snowboard Bindings | RidersFanatics",
        "h1": "Freeride Ski & Snowboard Bindings Used by Pro Riders",
        "description": "Find freeride ski and snowboard bindings used by pro riders. Discover exact models, compare setups and explore bindings for powder and big mountain riding.",
        "subtitle": "Find the freeride bindings used by professional skiers and snowboarders. Discover their setups, compare binding models and see who's riding what.",
        "h2": "Most Used Freeride Bindings by Pro Riders",
        "paragraph": "Explore our freeride binding database and discover the equipment used by professional skiers and snowboarders. From freeride ski bindings to snowboard bindings for deep powder and big mountain riding, find the exact models trusted by top athletes and explore their setups.",
    },
    "Avalanche Safety": {
        "slug": "avalanche-safety",
        "title": "Avalanche Safety Gear & Pro Rider Setups | RidersFanatics",
        "h1": "Avalanche Safety Equipment Used by Pro Freeriders",
        "description": "Discover avalanche safety gear used by pro freeriders. Find airbag backpacks, transceivers, probes and shovels in real ski and snowboard setups.",
        "subtitle": "Find the avalanche safety equipment used by professional skiers and snowboarders. Discover their freeride setups, explore safety gear and see who's using what.",
        "h2": "Most Used Avalanche Safety Gear by Pro Freeriders",
        "paragraph": "Explore our avalanche safety gear database and discover the equipment used by professional freeride skiers and snowboarders. From avalanche airbag backpacks and transceivers to backcountry probes and shovels, find the exact safety gear featured in pro rider setups and explore their equipment choices.",
    },
}

def winter_equipment_category_path(category):
    seo = WINTER_EQUIPMENT_CATEGORY_SEO.get(category)
    return f"/winter/equipment/{seo['slug']}.html" if seo else "/winter/equipment.html"

def equipment_directory_label(category):
    return EQUIPMENT_DIRECTORY_LABELS.get(category, equipment_category_plural(category))

def equipment_product_ranking(category, products, asset_prefix="", category_href=None):
    """Rank the directory by unique rider adoption, then sporting presence."""
    ranked = sorted(
        products.values(),
        key=lambda product: (
            -len({rider["slug"] for rider in product["riders"]}),
            -product["points"],
            norm_product_text(product["brand"]),
            norm_product_text(product["model"]),
        ),
    )
    rows = []
    for position, product in enumerate(ranked, 1):
        title = " ".join([product["brand"], product["model"]]).strip()
        rider_count = len({rider["slug"] for rider in product["riders"]})
        rider_names = sorted({rider["display_name"] for rider in product["riders"]})
        rider_preview = ", ".join(rider_names[:3])
        if len(rider_names) > 3:
            rider_preview += f" +{len(rider_names) - 3}"
        photo = product_photo(category, product)
        media = (
            f'<img src="{asset_prefix}assets/img/equipment/{photo}" alt="{esc_attr(title)}" loading="lazy">'
            if photo else
            f'<span class="equipment-ranking-placeholder" aria-hidden="true">{position:02d}</span>'
        )
        href = category_href or f"equipment/{equip_image_slug(category, '', '')}.html"
        rows.append(f'''<a class="equipment-directory-row" href="{href}">
          <span class="equipment-directory-rank">{position:02d}</span>
          <span class="equipment-directory-media">{media}</span>
          <span class="equipment-directory-product"><strong>{esc(title)}</strong><small>{esc(rider_preview)}</small></span>
          <span class="equipment-directory-usage"><strong>{rider_count}</strong><small>rider{'s' if rider_count != 1 else ''}</small></span>
          <span class="equipment-directory-arrow" aria-hidden="true">↗</span>
        </a>''')
    return "".join(rows)

def equipment_category_card(category, products, index):
    label = equipment_category_plural(category)
    ranked = sorted(products.values(), key=lambda p: (-len(p["riders"]), -p["points"], p["brand"], p["model"]))
    riders = {r["slug"] for p in ranked for r in p["riders"]}
    leader = ranked[0] if ranked else {"brand": "", "model": "", "points": 0, "riders": []}
    leader_name = " ".join([leader["brand"], leader["model"]]).strip()
    photo = product_photo(category, leader) if leader_name else None
    group = DIRECTORY_GROUP_MAP.get(category, "Frame & suspension")
    media = (f'<img src="assets/img/equipment/{photo}" alt="{esc_attr(leader_name)}" loading="lazy">'
             if photo else f'<span class="equipment-category-icon" aria-hidden="true">{DIRECTORY_GROUP_ICONS[group]}</span>')
    return f'''<a class="equipment-category-card" href="equipment/{equip_image_slug(category, '', '')}.html">
      <div class="equipment-category-media">{media}<span class="equipment-category-number">{index:02d}</span><span class="equipment-category-arrow" aria-hidden="true">↗</span></div>
      <div class="equipment-category-body"><span class="label">{esc(label)}</span><h3>{esc(leader_name)}</h3>
      <p>Most used · {len(leader['riders'])} rider{'s' if len(leader['riders']) != 1 else ''}</p>
      <div class="equipment-category-stats"><span><strong>{len(ranked)}</strong> products</span><span><strong>{len(riders)}</strong> riders</span></div></div>
    </a>'''

def equipment_hero_visual(by_cat, asset_prefix=""):
    preferred = ["Frame", "Fork", "RearShock"]
    cards = []
    for slot, category in enumerate(preferred, 1):
        products = by_cat.get(category) or {}
        ranked = sorted(products.values(), key=lambda p: (-len(p["riders"]), -p["points"], p["brand"], p["model"]))
        if not ranked:
            continue
        leader = ranked[0]
        title = " ".join([leader["brand"], leader["model"]]).strip()
        photo = product_photo(category, leader)
        image = (f'<img src="{asset_prefix}assets/img/equipment/{photo}" alt="{esc_attr(title)}">' if photo else
                 f'<span class="equipment-hero-icon">{DIRECTORY_GROUP_ICONS[DIRECTORY_GROUP_MAP.get(category, "Frame & suspension")]}</span>')
        cards.append(f'''<figure class="equipment-hero-product hero-product-{slot}">{image}<figcaption><span>{esc(equipment_category_plural(category))}</span><strong>{esc(title)}</strong></figcaption></figure>''')
    return "".join(cards)

def build_equipment_directory(riders, winter=False):
    prefix = "../" if winter else ""
    by_cat = collect_equipment(riders)
    order = WINTER_DIRECTORY_CATEGORY_ORDER if winter else CAROUSEL_CATEGORY_ORDER
    categories = [c for c in order if c in by_cat]
    categories += sorted(c for c in by_cat if c not in categories)
    category_sections = []
    for category in categories:
        products = by_cat[category]
        ranked_riders = {r["slug"] for p in products.values() for r in p["riders"]}
        category_id = equip_image_slug(category, "", "")
        category_href = f"#{category_id}" if winter else f"equipment/{category_id}.html"
        if winter and category in WINTER_EQUIPMENT_CATEGORY_SEO:
            category_href = f"equipment/{WINTER_EQUIPMENT_CATEGORY_SEO[category]['slug']}.html"
        category_sections.append(f'''<section class="equipment-directory-section" id="{category_id}">
          <div class="equipment-directory-head"><div><span class="label">Most used by riders</span><h2>{esc(equipment_directory_label(category))}</h2></div><a href="{category_href}">View category →</a></div>
          <div class="equipment-directory-scroll" tabindex="0" aria-label="All {esc_attr(equipment_directory_label(category))} references, ranked by rider usage">
            {equipment_product_ranking(category, products, prefix, category_href)}
          </div>
          <p class="equipment-directory-summary">{len(products)} reference{'s' if len(products) != 1 else ''} · {len(ranked_riders)} rider{'s' if len(ranked_riders) != 1 else ''}</p>
        </section>''')
    path = "/winter/equipment.html" if winter else "/equipment.html"
    product_count = sum(len(by_cat[c]) for c in categories)
    group_nav = "".join(
        f'<a href="#{equip_image_slug(category, "", "")}">{esc(equipment_directory_label(category))}</a>'
        for category in categories
    )
    schema_items = [
        {"@type": "ListItem", "position": i, "name": equipment_category_plural(cat), "url": absolute_url(path + f"#{equip_image_slug(cat, '', '')}" if winter else equipment_category_path(cat))}
        for i, cat in enumerate(categories, 1)
    ]
    page_title = (
        "Freeride Ski, Snowboard & Pro Rider Gear | RidersFanatics"
        if winter else f"Professional Downhill Equipment Database | {SITE_NAME}"
    )
    page_description = (
        "Explore the skis, snowboards, bindings and avalanche safety equipment used by professional freeriders. Discover real rider setups and gear choices."
        if winter else f"Explore the frames, forks, shocks, brakes, wheels, tires and protection used by {RIDER_COUNT} tracked professional downhill riders."
    )
    html = head(
        page_title,
        page_description,
        prefix, body_class="equipment-page" + (" seasonal-home season-winter winter-data-page" if winter else ""), canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": ("Freeride Ski & Snowboard Gear Database" if winter else "Professional downhill equipment database"), "url": absolute_url(path), "dateModified": SITE_UPDATED, "mainEntity": {"@type": "ItemList", "itemListElement": schema_items}},
            breadcrumb_schema([("Home", "/"), ("Equipment", path)]),
        ],
    )
    if winter:
        html = winter_page_assets(html, prefix)
        html += winter_header(prefix, "equipment", len(riders))
    else:
        html += header_html(prefix, active="equipment")
    compare_cta = '' if winter else '<a class="btn equipment-compare-cta" href="compare.html">Open comparator</a>'
    compare_banner = '' if winter else '<div class="equipment-compare-banner"><div><span class="label">Product comparator</span><h2>Build a side-by-side shortlist.</h2><p>Select two to four products from the same category and compare their tracked riders, teams and competition presence.</p></div><a class="btn btn-solid" href="compare.html">Start comparing</a></div>'
    methodology_href = f"{prefix}methodology.html"
    hero_label = "Professional freeride equipment · Verified setups" if winter else "Professional race equipment · Verified setups"
    hero_title = "Freeride Ski & Snowboard Gear Database" if winter else "Race equipment, <em>decoded.</em>"
    hero_copy = "Explore the skis, snowboards, bindings and avalanche safety equipment used by professional freeriders." if winter else "Explore what professional riders actually use. Every category connects products to riders, teams and results within the selected competition."
    html += f'''<main><section class="equipment-hero"><div class="wrap equipment-hero-layout"><div class="equipment-hero-copy"><div class="label">{hero_label}</div><h1>{hero_title}</h1><p>{hero_copy}</p><div class="hero-ctas"><a class="btn btn-solid" href="#equipment-catalogue">Browse categories</a>{compare_cta}</div><div class="equipment-hero-stats"><div><strong>{len(categories)}</strong><span>Categories</span></div><div><strong>{product_count}</strong><span>Products</span></div><div><strong>{len(riders)}</strong><span>Riders</span></div></div></div><div class="equipment-hero-visual" aria-label="Leading tracked equipment">{equipment_hero_visual(by_cat, prefix)}</div></div></section>
<div class="wrap">{breadcrumb_html([("Home", prefix), ("Equipment", "equipment.html")])}</div>
<section class="section equipment-catalogue" id="equipment-catalogue"><div class="wrap"><div class="equipment-catalogue-head"><div><div class="label">Equipment catalogue</div><h2>Most used equipment.</h2><p>Each category is ranked by the number of associated riders. The first three references are visible; scroll within a category to see the complete ranking.</p></div><a class="see-all" href="{methodology_href}">How rankings work →</a></div><nav class="equipment-group-nav" aria-label="Equipment categories">{group_nav}</nav>{"".join(category_sections)}
{compare_banner}
<div class="guide-callout"><strong>How to read these rankings</strong><p>Each product is ranked by the number of tracked riders using it. It is not a laboratory comparison: sponsorship and team selection influence every count.</p></div></div></section></main>'''
    html += footer_html(prefix, seasonal=winter)
    html += f'<script src="{prefix}assets/js/equipment-lightbox.js" defer></script>{f"<link rel=\"stylesheet\" href=\"{prefix}assets/css/rider-setup-share.css?v=3\"><script src=\"{prefix}assets/js/rider-setup-share.js?v=4\" defer></script>" if IS_PREPROD else ""}\n'
    return html

def collect_brands(riders):
    """Aggregate the ranked equipment catalogue into one record per brand."""
    brands = {}
    for category, products in collect_equipment(riders).items():
        for product in products.values():
            brand = (product.get("brand") or "").strip()
            if not brand:
                continue
            key = norm_product_text(brand)
            record = brands.setdefault(key, {
                "name": brand, "products": [], "categories": set(), "riders": {},
            })
            record["categories"].add(category)
            record["products"].append({
                "category": category,
                "model": product.get("model") or "",
            })
            for rider in product.get("riders") or []:
                record["riders"][rider["slug"]] = rider
    return brands

def build_brands_directory(riders):
    brand_records = collect_brands(riders)
    with open(BRAND_LOGOS_PATH, encoding="utf-8") as logo_source:
        logo_data = json.load(logo_source)
    logos_by_key = {}
    for logo in logo_data.get("logos", []):
        key = competition_round_slug(logo.get("name") or "")
        if key:
            logos_by_key[key] = dict(logo)
    for logo in load_drive_logo_manifest()["brands"]:
        logos_by_key[logo["key"]] = dict(logo)
    logos = sorted(logos_by_key.values(), key=lambda item: norm_product_text(item.get("name", "")))
    os.makedirs(BRAND_IMG_DIR, exist_ok=True)
    for brand in logos:
        logo_key = unicodedata.normalize("NFKD", brand["name"]).encode("ascii", "ignore").decode("ascii")
        logo_key = re.sub(r"[^a-z0-9]+", "-", logo_key.lower()).strip("-")
        if brand.get("src"):
            continue
        logo_bytes = base64.b64decode(brand["data"], validate=True)
        logo_path = os.path.join(BRAND_IMG_DIR, f"{logo_key}.webp")
        current_logo = None
        if os.path.exists(logo_path):
            with open(logo_path, "rb") as logo_file:
                current_logo = logo_file.read()
        if current_logo != logo_bytes:
            with open(logo_path, "wb") as logo_file:
                logo_file.write(logo_bytes)
        brand["src"] = f"assets/img/brands/{logo_key}.webp"
    cards = "".join(
        f'<div class="brand-logo"><img src="{brand["src"]}" alt="{esc_attr(brand["name"])}" loading="lazy" width="240" height="120"></div>'
        for brand in logos
    )
    path = "/brands.html"
    schema_items = [
        {"@type": "ListItem", "position": index, "name": brand["name"]}
        for index, brand in enumerate(logos, 1)
    ]
    html = head(
        f"Mountain Bike Brands Used by Pro Riders | {SITE_NAME}",
        "Explore the mountain bike brands, products and equipment categories used by professional downhill and urban downhill riders tracked by RidersFanatics.",
        "", body_class="brands-page", canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Mountain bike brands used by professional riders", "url": absolute_url(path), "dateModified": SITE_UPDATED, "mainEntity": {"@type": "ItemList", "numberOfItems": len(logos), "itemListElement": schema_items}},
            breadcrumb_schema([("Home", "/"), ("Brands", path)]),
        ],
    )
    html += header_html("", active="equipment")
    html += f'''<main id="main-content">
<section class="section brand-directory-intro"><div class="wrap"><div class="label">Verified race equipment directory</div><h1>Mountain bike brands used by professional riders</h1><p>This directory brings together the manufacturers identified across RidersFanatics rider profiles and documented 2026 race builds. It covers frames, suspension, brakes, wheels, tires, drivetrains, protection and rider contact points. Brand presence reflects the equipment visible in the tracked dataset; it is not a product test, endorsement or market-share ranking.</p><p>Use the <a href="equipment.html">equipment database</a> to compare product families and open the linked rider profiles to understand each component in the context of a complete race setup. Sponsorship, team supply and prototype availability all influence which brands appear. The <a href="methodology.html">methodology</a> explains how public sources are checked and how corrections can be submitted.</p><dl class="content-stats"><div><dt>{len(logos)}</dt><dd>Brands listed</dd></div><div><dt>{len(brand_records)}</dt><dd>Brands in tracked builds</dd></div><div><dt>{len(riders)}</dt><dd>Rider profiles analysed</dd></div></dl></div></section>
<section class="brand-logo-directory"><div class="wrap"><h2>Brand directory</h2><p class="data-note">Logos help identify manufacturers quickly. Product and rider relationships are available through the equipment categories.</p><div class="brand-logo-grid">{cards}</div></div></section>
</main>'''
    html += footer_html("")
    return html


def collect_team_seasons(riders):
    """Group Notion team memberships by calendar year without crossing seasons."""
    seasons = {}
    for rider in riders:
        memberships = rider.get("team_history") or []
        if not memberships:
            team = str(rider.get("team") or "").strip()
            if team and team.casefold() != "privateer":
                memberships = [{"team": team, "season": str(rider.get("season") or 2026)}]
        for membership in memberships:
            team = str(membership.get("team") or "").strip()
            season_name = str(membership.get("season") or "").strip()
            year_match = re.search(r"\b(20\d{2})\b", season_name)
            if not team or team.casefold() == "privateer" or not year_match:
                continue
            year = year_match.group(1)
            record = seasons.setdefault(year, {}).setdefault(team, {
                "team": team,
                "year": year,
                "riders": {},
                "competitions": set(),
            })
            record["riders"][rider["slug"]] = rider
            if season_name:
                record["competitions"].add(season_name)
    return seasons


def team_directory_card(record, prefix=""):
    team = record["team"]
    year = record["year"]
    rider_count = len(record["riders"])
    competition_count = len(record["competitions"])
    slug = competition_round_slug(team)
    rider_stack = team_rider_stack_html(record["riders"].values(), prefix)
    return f'''<a class="team-directory-card" href="{prefix}teams/{year}/{slug}.html" aria-label="View {esc_attr(team)} {year}">
      <div class="team-directory-card-top"><span>{rider_count} rider{'s' if rider_count != 1 else ''}</span></div>
      <div class="team-directory-card-main">{team_logo_visual_html(team, prefix)}<div><h3>{esc(team)}</h3><p>{competition_count} linked competition season{'s' if competition_count != 1 else ''}</p></div></div>
      <div class="team-directory-card-footer">{rider_stack}<span class="team-directory-card-cta">View team <span aria-hidden="true">→</span></span></div>
    </a>'''


def team_logo_visual_html(team, prefix=""):
    key = competition_round_slug(team)
    logo = next(
        (item for item in load_drive_logo_manifest()["teams"] if item["key"] == key),
        None,
    )
    if logo:
        negative = logo.get("negative_on_light") is True or (
            "negative_on_light" not in logo and team_logo_needs_negative_filter(logo["src"])
        )
        logo_class = " team-logo-visual-negative" if negative else ""
        return f'<span class="team-logo-visual{logo_class}"><img src="{prefix}{logo["src"]}" alt="" loading="lazy" width="120" height="80"></span>'
    return f'<span class="team-logo-visual team-logo-fallback" aria-hidden="true">{esc(initials({"display_name": team}))}</span>'


def team_rider_stack_html(riders, prefix=""):
    ordered = sorted(riders, key=lambda rider: norm_product_text(rider["display_name"]))
    portraits = []
    for rider in ordered[:4]:
        photo = has_photo(rider["slug"])
        content = (
            f'<img src="{prefix}assets/img/riders/{photo}?v={BUILD_VERSION}" alt="" loading="lazy" width="44" height="44">'
            if photo else f'<span>{esc(initials(rider))}</span>'
        )
        portraits.append(f'<span class="team-rider-avatar" title="{esc_attr(rider["display_name"])}">{content}</span>')
    if len(ordered) > 4:
        portraits.append(f'<span class="team-rider-avatar team-rider-more">+{len(ordered) - 4}</span>')
    return f'<div class="team-rider-stack" aria-label="{len(ordered)} recorded riders">{"".join(portraits)}</div>'


def build_teams_directory(riders):
    seasons = collect_team_seasons(riders)
    years = sorted(seasons, reverse=True)
    sections = []
    schema_items = []
    position = 0
    for year in years:
        records = sorted(seasons[year].values(), key=lambda item: norm_product_text(item["team"]))
        cards = []
        for record in records:
            cards.append(team_directory_card(record))
            position += 1
            schema_items.append({
                "@type": "ListItem",
                "position": position,
                "name": f'{record["team"]} {year}',
                "url": absolute_url(f'/teams/{year}/{competition_round_slug(record["team"])}.html'),
            })
        sections.append(f'''<section class="team-season-section" id="teams-{year}" aria-labelledby="teams-{year}-title">
          <div class="competition-year-heading"><div><span class="label">Season</span><h2 id="teams-{year}-title">{year}</h2></div><a href="teams/{year}/">{len(records)} team{'s' if len(records) != 1 else ''} →</a></div>
          <div class="team-directory-grid">{"".join(cards)}</div>
        </section>''')
    path = "/teams.html"
    description = "Explore professional mountain bike teams by season, with their recorded riders, competitions and results on RidersFanatics."
    html = head(
        f"Mountain Bike Teams by Season | {SITE_NAME}", description, "",
        body_class="teams-page", canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Mountain bike teams by season", "url": absolute_url(path), "dateModified": SITE_UPDATED, "mainEntity": {"@type": "ItemList", "numberOfItems": len(schema_items), "itemListElement": schema_items}},
            breadcrumb_schema([("Home", "/"), ("Teams", path)]),
        ],
    )
    html += header_html("", active="teams")
    team_total = sum(len(items) for items in seasons.values())
    rider_total = len({slug for items in seasons.values() for record in items.values() for slug in record["riders"]})
    season_links = "".join(f'<a href="#teams-{year}">{year}</a>' for year in years)
    html += f'''<main id="main-content"><section class="section team-directory-intro"><div class="wrap team-directory-intro-grid"><div><div class="label">Teams · Riders · Seasons</div><h1>The paddock, team by team.</h1><p>Explore every recorded roster without mixing seasons. Transfers remain attached to the correct year, while each team page connects riders, competitions, results and documented equipment.</p><div class="team-season-jumps">{season_links}</div></div><dl class="team-directory-summary"><div><dt>{team_total}</dt><dd>Team seasons</dd></div><div><dt>{rider_total}</dt><dd>Linked riders</dd></div><div><dt>{len(years)}</dt><dd>Seasons</dd></div></dl></div></section><section class="section team-directory"><div class="wrap">{"".join(sections)}</div></section></main>'''
    return html + footer_html("")


def build_team_season_index(year, records):
    ordered = sorted(records, key=lambda item: norm_product_text(item["team"]))
    cards = "".join(team_directory_card(record, "../../") for record in ordered)
    path = f"/teams/{year}/"
    html = head(
        f"Mountain Bike Teams {year} | {SITE_NAME}",
        f"Browse the professional mountain bike teams and recorded rider rosters for the {year} season on RidersFanatics.",
        "../../", body_class="teams-page", canonical_path=path,
        schemas=[breadcrumb_schema([("Home", "/"), ("Teams", "/teams.html"), (year, path)])],
    )
    html += header_html("../../", active="teams")
    html += f'''<main id="main-content"><section class="section team-directory-intro"><div class="wrap"><div class="label">Teams · Season</div><h1>Teams {year}.</h1><p>Only teams connected to at least one recorded rider for this season are listed.</p></div></section><section class="section team-directory"><div class="wrap"><div class="team-directory-grid">{cards}</div></div></section></main>'''
    return html + footer_html("../../")


def build_team_page(record):
    team = record["team"]
    year = record["year"]
    slug = competition_round_slug(team)
    riders = sorted(record["riders"].values(), key=lambda rider: norm_product_text(rider["display_name"]))
    competitions = sorted(record["competitions"], key=norm_product_text)
    results = [
        result for rider in riders for result in (rider.get("competition_history") or [])
        if result.get("category") in record["competitions"]
    ]
    wins = sum((result.get("place") == 1) for result in results)
    brands = sorted({
        str(item.get("brand") or "").strip()
        for rider in riders for item in (rider.get("equipment") or [])
        if str(item.get("brand") or "").strip()
    }, key=norm_product_text)
    rider_cards = "".join(rider_card(rider, "../../", "../../riders/") for rider in riders)
    competition_links = "".join(f'<li>{esc(name)}</li>' for name in competitions)
    brand_links = "".join(f'<span>{esc(brand)}</span>' for brand in brands[:18])
    hero_riders = team_rider_stack_html(riders, "../../")
    path = f"/teams/{year}/{slug}.html"
    description = f"{team} {year}: recorded rider roster, competition seasons, results and documented rider equipment on RidersFanatics."
    html = head(
        f"{team} {year} Riders & Results | {SITE_NAME}", description, "../../",
        body_class="team-page", canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "SportsTeam", "name": team, "url": absolute_url(path), "athlete": [{"@type": "Person", "name": rider["display_name"], "url": absolute_url(f'/riders/{rider["slug"]}.html')} for rider in riders]},
            breadcrumb_schema([("Home", "/"), ("Teams", "/teams.html"), (year, f"/teams/{year}/"), (team, path)]),
        ],
    )
    html += header_html("../../", active="teams")
    html += f'''<main id="main-content"><section class="competition-season-hero team-profile-hero"><div class="wrap team-profile-hero-grid"><div class="team-profile-logo-panel">{team_logo_visual_html(team, "../../")}</div><div class="team-profile-heading"><div class="label">Mountain bike team</div><h1>{esc(team)}</h1><p>{len(riders)} recorded rider{'s' if len(riders) != 1 else ''} in the current roster.</p>{hero_riders}</div><div class="team-profile-stats"><span><strong>{len(riders)}</strong> Riders</span><span><strong>{len(competitions)}</strong> Competitions</span><span><strong>{len(results)}</strong> Results</span><span><strong>{wins}</strong> Wins</span></div></div></section>
<section class="section"><div class="wrap"><div class="section-head"><div><span class="label">Recorded roster</span><h2>Riders.</h2></div></div><div class="rider-grid">{rider_cards}</div></div></section>
<section class="section team-profile-context"><div class="wrap team-profile-context-grid"><article><span class="label">Competition seasons</span><h2>Linked competitions.</h2><ul>{competition_links}</ul></article><article><span class="label">Documented rider equipment</span><h2>Brands observed.</h2><p>These brands come from the linked riders’ documented setups. They are not presented as official team sponsors.</p><div class="team-brand-list">{brand_links}</div></article></div></section></main>'''
    return html + footer_html("../../")

EQUIPMENT_EDITORIAL = {
    "Frame": ("Frames define the chassis platform around which the rest of a downhill build is assembled.", "Compare the number of tracked riders, team representation and the suspension platform before using points as a measure of visibility."),
    "Fork": ("Downhill forks manage front-wheel impacts and help riders maintain control through braking zones and rough terrain.", "Look at rider adoption and team use alongside the model name; race tunes and internal settings are not captured by this table."),
    "RearShock": ("Rear shocks control the frame's rear suspension and are normally tuned to the rider, frame and course.", "Treat each model as a platform rather than an identical setup because springs, damping and prototype internals can vary."),
    "Tires": ("Tires are a direct contact point with the course, and teams may change casing, compound or tread as conditions evolve.", "This ranking records the named product family. It should not be read as a fixed choice for every round or weather condition."),
    "Wheels": ("Wheel systems influence durability, handling and serviceability across a downhill race weekend.", "Compare adoption across riders and teams, while remembering that rims, hubs and spokes can be combined in different builds."),
    "BrakeLever": ("Brake controls are part of a complete braking system designed for repeatable modulation on steep tracks.", "Use the linked rider profiles to see the wider build; lever names alone do not document pads, rotors or individual setup."),
    "Handlebar": ("Handlebars shape a rider's cockpit position and steering interface.", "Model usage shows paddock presence, but width, rise and trimming are rider-specific details that may not be public."),
    "Stem": ("Stems connect the handlebar to the fork and contribute to cockpit fit.", "Compare named platforms and rider adoption without assuming that every rider uses the same length or position."),
    "Spacer": ("Cockpit spacers adjust stack height and help riders fine-tune their position.", "Compare recorded products as setup references; exact spacer combinations remain rider and frame specific."),
    "Hub": ("Hubs connect the wheel build to the frame and fork while carrying bearings and engagement mechanisms.", "Use the linked rider profiles to understand each hub in the context of its complete wheel setup."),
    "GRIP": ("Grips are a small but highly personal contact point between rider and bike.", "Usage totals show which products appear in the tracked field, not which diameter, compound or wear strategy suits every rider."),
    "Crankset": ("Cranksets transfer rider input through the downhill drivetrain and must tolerate repeated impacts.", "Read points as competitive exposure and open the rider profiles for the surrounding drivetrain context."),
    "CHAIN": ("Chains connect the drivetrain components and are selected as part of a complete transmission system.", "The table identifies recorded product families; compatibility, gearing and replacement schedules remain build-specific."),
    "Derailleur": ("Rear derailleurs manage shifting and chain control on downhill race bikes.", "Compare rider and team presence, while recognising that gearing and electronic or mechanical configuration can differ."),
    "Pedals": ("Pedals are a critical rider-to-bike contact point, with choice shaped by feel, retention and confidence.", "Adoption is useful evidence of paddock presence, but it is not a universal recommendation for every riding style."),
    "Saddle": ("Saddles contribute to bike control and rider movement even though downhill riders spend limited time seated.", "The database records named models, not individual position, angle or customisation."),
    "DropperPost": ("Seatposts and dropper posts help define clearance and saddle position on a race bike.", "Use the ranking to compare documented use; travel and setup dimensions may vary by rider and frame size."),
    "SeatClamp": ("Seat clamps secure the seatpost and complete the rider's documented cockpit and contact-point setup.", "Use the linked rider profiles to view each clamp in the context of the complete bike build."),
    "Helmet": ("Full-face helmets are central protective equipment for professional downhill racing.", "Product presence does not replace fit checks, current certification guidance or manufacturer replacement advice."),
    "Goggles": ("Goggles protect vision and help riders manage changing light, dust and mud.", "The recorded brand or model may cover several lens choices used across different race conditions."),
    "Protection": ("Body protection is selected around coverage, mobility and the demands of the course.", "This list documents visible or published equipment only and should not be treated as a complete safety prescription."),
    "Shoes": ("Shoes complete the rider's connection to the pedals and influence fit and feel.", "Compare tracked usage as paddock evidence, then check pedal compatibility and manufacturer sizing independently."),
    "Disk": ("Brake rotors turn lever input into braking force at the wheel and must manage repeated heat cycles on long downhill tracks.", "Compare recorded diameters and product families in the rider profiles; rotor choice remains part of a complete brake setup."),
}

def build_equipment_category_page(category, products, winter=False):
    label = equipment_category_plural(category)
    # Classement par nombre de riders, puis podiums (les points ne sont plus affichés).
    ranked = sorted(products.values(), key=lambda p: (-len(p["riders"]), -product_podiums(p), -p["points"], p["brand"], p["model"]))
    tracked_riders = {r["slug"] for p in ranked for r in p["riders"]}
    seo = WINTER_EQUIPMENT_CATEGORY_SEO.get(category) if winter else None
    path = winter_equipment_category_path(category) if winter else equipment_category_path(category)
    root_prefix = "../../" if winter else "../"
    rider_root = "../../winter/riders" if winter else "../riders"
    rows = []
    schema_items = []
    for position, p in enumerate(ranked, 1):
        title = " ".join([p["brand"], p["model"]]).strip()
        variants = {}
        rider_links = "".join(
            f'<a href="{rider_root}/{r["slug"]}.html">{esc(r["display_name"])}'
            + (f' <small class="equipment-variant">{esc(variants[r["slug"]])}</small>' if variants.get(r["slug"]) else "")
            + '</a>'
            for r in sorted(p["riders"], key=lambda x: season_rank_key(x)))
        podiums = product_podiums(p)
        photos = product_photos(category, p)
        photo = photos[0] if photos else None
        photo_html = (f'<span class="equipment-photo-pair">' + "".join(
            f'<img src="{root_prefix}assets/img/equipment/{item}" alt="{esc_attr(title)}" loading="lazy" width="80" height="120">'
            for item in photos) + '</span>') if len(photos) == 2 else (f'<img src="../assets/img/equipment/{photo}" alt="{esc_attr(title)}" loading="lazy" width="160" height="120">' if photo else '<span class="equipment-placeholder" aria-hidden="true">FF</span>')
        external = ""
        if p["link"]:
            external += f'<a class="shop-btn" href="{esc(p["link"])}" rel="noopener" target="_blank">Product details</a>'
        if p["amazon_link"]:
            external += f'<a class="shop-btn amazon-btn" href="{esc(p["amazon_link"])}" rel="noopener sponsored" target="_blank">Amazon</a>'
        compare_payload = {
            "id": equip_image_slug(category, p["brand"], p["model"]),
            "category": category,
            "categoryLabel": label,
            "brand": p["brand"],
            "model": p["model"],
            "title": title,
            "points": p["points"],
            "riderCount": len(p["riders"]),
            "riders": [
                {"name": r["display_name"], "url": f"/riders/{r['slug']}.html"}
                for r in sorted(p["riders"], key=lambda x: season_rank_key(x))
            ],
            "teams": sorted({r.get("team") or "Privateer" for r in p["riders"]}),
            "podiums": podiums,
            "wins": product_wins(p),
            "image": f"/assets/img/equipment/{photo}" if photo else "",
            "productUrl": p["link"] or p["amazon_link"] or "",
            "competition": CURRENT_COMPETITION["name"],
        }
        compare_json = esc_attr(json.dumps(compare_payload, ensure_ascii=False, separators=(",", ":")))
        compare_button = f'<button class="compare-toggle" type="button" data-compare-product="{compare_json}" aria-pressed="false">Compare</button>'
        rows.append(f'''<article class="equipment-rank-card"><span class="equipment-rank">{position:02d}</span>{photo_html}<div class="equipment-rank-main"><div class="label">{esc(label)}</div><h2>{esc(title)}</h2><p><strong>{len(p['riders'])} tracked rider{'s' if len(p['riders']) != 1 else ''}</strong>{f" · {podiums} podium{'s' if podiums != 1 else ''}" if podiums else ''}</p><div class="equipment-riders">{rider_links}</div><div class="equip-actions">{compare_button}{external}</div></div></article>''')
        schema_items.append({"@type": "ListItem", "position": position, "name": title})
    leader = " ".join([ranked[0]["brand"], ranked[0]["model"]]).strip() if ranked else "—"
    brand_count = len({p["brand"] for p in ranked if p["brand"]})
    total_uses = sum(len(p["riders"]) for p in ranked)
    leader_share = round((len(ranked[0]["riders"]) / total_uses) * 100) if ranked and total_uses else 0
    context, compare_note = EQUIPMENT_EDITORIAL.get(category, (
        f"{label} form part of a complete professional downhill race setup.",
        "Compare documented rider and team adoption, and use points only as a measure of presence in the tracked field.",
    ))
    description = seo["description"] if seo else f"Compare {len(ranked)} {label.lower()} used by {len(tracked_riders)} tracked professional downhill riders. See rider count, podiums and associated profiles."
    page_title = seo["title"] if seo else f"Pro Downhill {label} | {SITE_NAME}"
    page_h1 = seo["h1"] if seo else f"{label} used by professional downhill riders."
    page_subtitle = seo["subtitle"] if seo else f"{description} The most used product in this category is {leader}."
    page_h2 = seo["h2"] if seo else f"{label} leaderboard"
    seo_paragraph = seo["paragraph"] if seo else ""
    html = head(
        page_title, description,
        root_prefix, body_class="equipment-page" + (" seasonal-home season-winter winter-data-page" if winter else ""), canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "Dataset", "name": page_h1, "description": description, "url": absolute_url(path), "dateModified": SITE_UPDATED, "creator": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL}, "license": DATA_LICENSE_URL, "isAccessibleForFree": True, "mainEntity": {"@type": "ItemList", "itemListElement": schema_items}},
            breadcrumb_schema([("Home", "/"), ("Equipment", "/winter/equipment.html" if winter else "/equipment.html"), (label, path)]),
        ],
    )
    html += winter_header(root_prefix, "equipment", len(tracked_riders)) if winter else header_html(root_prefix, active="equipment")
    html += f'''<main><section class="hero equipment-hero"><div class="wrap hero-inner"><div class="label">{'Professional freeride · Winter equipment' if winter else 'Professional downhill · Competition-based data'}</div><h1>{esc(page_h1)}</h1><p class="sub">{esc(page_subtitle)}</p></div></section>
<div class="wrap">{breadcrumb_html([("Home", root_prefix), ("Equipment", "../equipment.html"), (label, (seo["slug"] if seo else equip_image_slug(category, '', '')) + ".html")])}</div>
<section class="section"><div class="wrap"><div class="section-head"><div><div class="label">Ranked by number of riders</div><h2>{esc(page_h2)}</h2></div><a class="see-all" href="{root_prefix}methodology.html">Read the methodology →</a></div>{f'<p class="seo-category-intro">{esc(seo_paragraph)}</p>' if seo_paragraph else ''}<div class="equipment-ranking-list">{"".join(rows)}</div>
<section class="equipment-editorial reveal"><div><div class="label">How to read this category</div><h2>What the {esc(label.lower())} data tells us.</h2><p>{esc(context)} {esc(compare_note)}</p><p>The current RidersFanatics dataset connects {len(ranked)} products from {brand_count} brands to {len(tracked_riders)} rider profiles. {esc(leader)} is the most used, with {leader_share}% of the riders' choices in this category. That figure measures adoption in the tracked field, not technical superiority.</p></div><dl class="content-stats"><div><dt>{len(ranked)}</dt><dd>Products</dd></div><div><dt>{brand_count}</dt><dd>Brands</dd></div><div><dt>{len(tracked_riders)}</dt><dd>Riders</dd></div><div><dt>{leader_share}%</dt><dd>Leader share</dd></div></dl></section>
<div class="guide-callout"><strong>Editorial and data status</strong><p>This table records competitive usage within the RidersFanatics dataset. It does not claim that the first product is universally better, and race prototypes may differ from retail specifications. Counts are recalculated from the rider records at build time, so every category stays connected to its supporting profiles. Page generated from data updated {esc(SITE_UPDATED)}; see the <a href="{root_prefix}methodology.html">methodology</a> or <a href="{root_prefix}contact.html">report a correction</a>.</p></div></div></section></main>'''
    html += footer_html(root_prefix, seasonal=winter)
    return html

def build_compare_page():
    path = "/compare.html"
    html = head(
        f"Compare Professional Downhill Equipment | {SITE_NAME}",
        "Compare up to four professional downhill products by tracked riders, teams and competition points on RidersFanatics.",
        "", body_class="compare-page", canonical_path=path,
        schemas=[
            {"@context": "https://schema.org", "@type": "WebPage", "name": "Professional downhill equipment comparison", "url": absolute_url(path), "dateModified": SITE_UPDATED},
            breadcrumb_schema([("Home", "/"), ("Equipment", "/equipment.html"), ("Compare", path)]),
        ],
    )
    html += header_html("", active="equipment")
    html += f'''<main>
<section class="hero compare-hero"><div class="wrap hero-inner"><div class="label">Simple comparison · Up to 4 products</div><h1>Compare race equipment.</h1><p class="sub">Place products from the same category side by side using verified RidersFanatics data: tracked riders, teams and points in the current competition.</p></div></section>
<div class="wrap">{breadcrumb_html([("Home", "./"), ("Equipment", "equipment.html"), ("Compare", "compare.html")])}</div>
<section class="section"><div class="wrap">
  <div class="compare-notice"><strong>How to read this comparison</strong><p>Competition points describe sporting presence among tracked riders. They are not a laboratory score and do not prove that one product is technically better.</p></div>
  <div data-compare-page aria-live="polite">
    <div class="compare-empty"><h2>No products selected yet.</h2><p>Open an equipment category and select between two and four products marked “Compare”.</p><a class="btn btn-solid" href="equipment.html">Browse equipment</a></div>
  </div>
  <section class="compare-guide" aria-labelledby="compare-guide-title"><div><div class="label">Start with comparable products</div><h2 id="compare-guide-title">Build a useful downhill equipment comparison.</h2><p>Select products from the same component category, then compare the professional riders, teams and 2026 competition points connected to each product. Rider points measure visibility in the tracked field; they do not replace geometry, weight, price or laboratory testing.</p></div><div class="compare-guide-links"><a href="equipment/frame.html">Compare frames</a><a href="equipment/fork.html">Compare forks</a><a href="equipment/rearshock.html">Compare rear shocks</a><a href="equipment/tires.html">Compare tires</a></div></section>
</div></section>
</main>'''
    html += footer_html("")
    return html

# ---------------------------------------------------------------- best equipment carousel

CAROUSEL_CATEGORY_ORDER = [
    "Frame", "Fork", "RearShock", "Handlebar", "Stem", "Spacer", "Wheels", "Hub", "Tires",
    "BrakeLever", "Crankset", "Derailleur", "Pedals", "Saddle",
    "DropperPost", "SeatClamp", "Helmet", "Goggles", "Protection", "Shoes",
]

def build_best_equipment_carousel(riders):
    """Full-bleed carousel: one slide per equipment category, each showing the
    top 3 models of that category ranked by the combined season points of
    every rider running them."""
    # aggregate (category, brand, model) -> combined points + rider count
    by_cat = {}
    for r in riders:
        pts = rider_total_points(r)
        for item in r.get("equipment") or []:
            cat = item.get("category")
            brand = item.get("brand") or ""
            detail_parts = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
            main_model = detail_parts[0] if detail_parts else ""
            brand, main_model = canonical_equipment_product(cat, brand, main_model)
            if not is_rankable_equipment_product(main_model):
                continue
            key = (brand, main_model)
            g = by_cat.setdefault(cat, {}).setdefault(key, {
                "brand": brand, "model": main_model,
                "points": 0, "rider_count": 0, "link": None, "amazon_link": None,
            })
            g["points"] += pts
            g["rider_count"] += 1
            if not g["link"] and item.get("affiliate_link"):
                g["link"] = item["affiliate_link"]
            if not g["amazon_link"] and item.get("amazon_link"):
                g["amazon_link"] = item["amazon_link"]

    # keep categories in preferred order; skip those without enough data for a
    # meaningful podium (needs 3+ distinct models and 8+ riders tracked)
    def has_enough_data(cat):
        models = by_cat.get(cat, {})
        return len(models) >= 3 and sum(g["rider_count"] for g in models.values()) >= 8

    cats = [c for c in CAROUSEL_CATEGORY_ORDER if has_enough_data(c)]
    cats += [c for c in by_cat if c not in cats and has_enough_data(c)]
    if not cats:
        return ""

    total = len(cats)

    def slide_html(idx, cat, hidden=False):
        cat_label = prettify_category(cat)
        hidden_tab = ' tabindex="-1"' if hidden else ""
        top3 = sorted(by_cat[cat].values(), key=lambda g: g["points"], reverse=True)[:3]
        max_pts = top3[0]["points"] or 1

        rows = []
        for rank, g in enumerate(top3, start=1):
            title = " ".join([g["brand"], g["model"]]).strip() or "—"
            amazon_link = g["amazon_link"]
            width = max(6, round(g["points"] / max_pts * 100))
            photos = equipment_photos(cat, g["brand"], g["model"])
            pair_class = " p-thumb-pair" if len(photos) == 2 else ""
            thumb = (f'<span class="p-thumb{pair_class}">' + "".join(
                f'<img src="assets/img/equipment/{photo}" alt="{esc(title)}" loading="lazy">'
                for photo in photos) + '</span>') if photos else ""
            thumb_line = f'\n              {thumb}' if thumb else ""
            shop = (f'<a class="p-shop" href="{esc(amazon_link)}" target="_blank" '
                    f'rel="noopener sponsored">Amazon</a>' if amazon_link
                    else '<span class="p-shop is-muted">Tracked</span>')
            rows.append(f"""<div class="podium-item rank-{rank}">
              <span class="p-rank">{rank}</span>{thumb_line}
              <div class="p-main">
                <h4 title="{esc(title)}">{esc(title)}</h4>
                <div class="p-bar"><span style="width:{width}%"></span></div>
                <div class="p-foot">
                  <span class="p-meta">{g['points']} pts · {g['rider_count']} rider{'s' if g['rider_count'] != 1 else ''}</span>
                  {shop}
                </div>
              </div>
            </div>""")

        aria = ' aria-hidden="true"' if hidden else ""
        return f"""<div class="carousel-slide"{aria}>
          <div class="slide-head">
            <span class="idx">{idx + 1:02d} / {total:02d}</span>
            <h3><a href="equipment/{equip_image_slug(cat, '', '')}.html"{hidden_tab}>{esc(cat_label)}</a></h3>
            <span class="cat-sub">Top 3 · competition points</span>
          </div>
          <div class="podium">
            {"".join(rows)}
          </div>
        </div>"""

    slides = "".join(slide_html(i, c) for i, c in enumerate(cats))
    # duplicated set so the marquee can loop seamlessly
    slides_dup = "".join(slide_html(i, c, hidden=True) for i, c in enumerate(cats))

    return f"""<section class="section eq-carousel-section" id="equipment">
  <div class="wrap">
    <div class="section-head">
      <div>
        <div class="label">Race-proven · Season 2026</div>
        <h2>Best Equipment</h2>
      </div>
      <a class="see-all" href="equipment.html">Explore all {total} categories →</a>
    </div>
  </div>
  <div class="carousel" data-marquee aria-label="Best equipment by category">
    <div class="carousel-track">
      {slides}{slides_dup}
    </div>
  </div>
</section>"""

def results_rows(history):
    rows = []
    for h in history or []:
        points = h.get("points")
        comp = h.get("category") or "Other"
        place = history_place(h)
        podium = f" podium p{place}" if place and place <= 3 else ""
        qualifier_label, qualifier_points = stage_result_summary(h, "Qualifier")
        final_label, final_points = stage_result_summary(h, "Final")

        def stage_cell(label, stage_points):
            points_html = (f'<small>{esc(stage_points)} pts</small>'
                           if stage_points is not None else "")
            return f'<span class="rider-stage-result"><strong>{esc(label)}</strong>{points_html}</span>'

        competition = next((item for item in COMPETITIONS if item.get("name") == comp), None)
        event_label = esc(h.get('event'))
        if competition and h.get("event"):
            event_label = (f'<a href="../competitions/{competition["id"]}/rounds/'
                           f'{competition_round_path_slug(competition, h["event"])}.html">{event_label}</a>')
        rows.append(f"""<tr data-competition="{esc(comp)}">
          <td>{esc(h.get('year'))}</td>
          <td>{event_label}</td>
          <td class="result">{stage_cell(qualifier_label, qualifier_points)}</td>
          <td class="result{podium}">{stage_cell(final_label, final_points)}</td>
          <td class="points">{esc(points) if points is not None else '—'}</td>
        </tr>""")
    return "\n        ".join(rows)

def competition_filters(history):
    """Chips to narrow the results table by competition. Built from the data, so
    adding a second series to the sheet makes its chip appear on its own."""
    counts = {}
    for h in history or []:
        comp = h.get("category") or "Other"
        counts[comp] = counts.get(comp, 0) + 1
    if not counts:
        return ""
    # No "all" chip: the first competition is selected on load and the table is
    # filtered to it, so the chips always reflect what the table is showing.
    chips = []
    for i, comp in enumerate(sorted(counts)):
        active = " active" if i == 0 else ""
        chips.append(f'<button class="filter-btn{active}" data-competition-filter="{esc(comp)}">'
                     f'{esc(comp)} ({counts[comp]})</button>')
    return f'<div class="filters results-filters" data-competition-filters>{"".join(chips)}</div>'

def rider_editorial(r, riders):
    history = r.get("competition_history") or []
    equipment = r.get("equipment") or []
    category = r.get("gender_category") or "tracked category"
    field = sorted([x for x in riders if (x.get("gender_category") or "") == (r.get("gender_category") or "")], key=season_rank_key)
    rank = next((i for i, x in enumerate(field, 1) if x.get("slug") == r.get("slug")), None)
    places = [(history_place(h), h) for h in history if history_place(h)]
    best_place, best_event = min(places, key=lambda x: x[0]) if places else (None, None)
    podiums = sum(1 for place, _ in places if place <= 3)
    top_tens = sum(1 for place, _ in places if place <= 10)
    points = rider_total_points(r)
    rank_text = f"ranked {ordinal(rank)} of {len(field)} riders in the tracked {category} field" if rank else f"listed in the tracked {category} field"
    season = f"{r['display_name']} is currently {rank_text}, with {points} points across {len(history)} recorded start{'s' if len(history) != 1 else ''}."
    if best_event:
        season += f" The strongest recorded finish is {ordinal(best_place)} at {best_event.get('event')}."
    if places:
        season += f" The season sample contains {podiums} podium{'s' if podiums != 1 else ''} and {top_tens} top-ten result{'s' if top_tens != 1 else ''}."
    else:
        season += " No classified finish is currently recorded, so the profile remains a data-monitoring page rather than a performance assessment."

    def product(cat):
        item = next((e for e in equipment if e.get("category") == cat), None)
        if not item:
            return ""
        model = next((p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()), "")
        return " ".join(filter(None, [item.get("brand"), model])).strip()

    frame, fork, shock = product("Frame"), product("Fork"), product("RearShock")
    tires, wheels, brakes = product("Tires"), product("Wheels"), product("BrakeLever")
    setup_bits = []
    if frame: setup_bits.append(f"a {frame} frame")
    if fork: setup_bits.append(f"a {fork} fork")
    if shock: setup_bits.append(f"a {shock} rear shock")
    setup = f"The recorded 2026 build contains {len(equipment)} identified equipment items."
    if setup_bits:
        setup += " Its documented chassis combines " + ", ".join(setup_bits) + "."
    contact_bits = [x for x in (wheels, tires, brakes) if x]
    if contact_bits:
        setup += " Other published components include " + ", ".join(contact_bits) + "."
    setup += " These entries describe the documented race platform; settings, compounds and prototype internals can change by event."
    return rank, season, setup, best_place


def rider_seo_metadata(rider, equipment, history, category_rank, highlight_parts):
    """Build unique, query-led titles and descriptions for every rider profile."""
    name = rider["display_name"]
    team = rider.get("team") or ""
    country = rider.get("country") or ""
    points = rider_total_points(rider)
    frame = highlight_parts[0] if highlight_parts else ""
    if equipment and history:
        title = f"{name} Bike Check 2026: Equipment & DH Results"
    elif history:
        title = f"{name} 2026 Downhill Results & Ranking"
    elif equipment:
        title = f"{name} Bike Check 2026: Frame, Fork & Setup"
    else:
        title = f"{name} Downhill Rider Profile | {SITE_NAME}"

    details = []
    if country:
        details.append(f"{country} rider")
    if team:
        details.append(team)
    if frame:
        details.append(frame)
    if history:
        ranking = f"ranked {ordinal(category_rank)}" if category_rank else "season results"
        details.append(f"{ranking} with {points} tracked points")
        placed_results = [(history_place(result), result) for result in history
                          if history_place(result) is not None]
        if placed_results:
            best_place, best_result = min(placed_results, key=lambda item: item[0])
            if best_result.get("event"):
                details.append(f"best result {ordinal(best_place)} at {best_result['event']}")
    if equipment:
        details.append(f"{len(equipment)} documented bike components")
    if equipment and history:
        intent = "bike check, race setup, equipment, downhill results and ranking"
    elif history:
        intent = "downhill results, ranking and rider profile"
    elif equipment:
        intent = "bike check, race setup and mountain bike equipment"
    else:
        intent = "downhill rider profile, biography and race participation"
    description = f"{name} 2026 {intent}"
    if details:
        description += ": "
        included_details = []
        for detail in details:
            candidate = description + ", ".join(included_details + [detail]) + "."
            if len(candidate) <= 160:
                included_details.append(detail)
        description += ", ".join(included_details)
    description = description.rstrip(" :") + "."

    priority_titles = {
        "valentina-holl": "Valentina Höll Bike Check 2026: Setup & UCI Results",
        "holl-valentina": "Valentina Höll Bike Check 2026: Setup & UCI Results",
        "gracey-hemstreet": "Gracey Hemstreet Bike Check 2026: Frame, Fork & Results",
        "lisa-bouladou": "Lisa Bouladou 2026: DH Results, Ranking & Bike Check",
        "asa-vermette": "Asa Vermette Bike Check 2026: Frameworks DH & Results",
        "amaury-pierron": "Amaury Pierron Bike Check 2026: Setup & UCI Results",
        "max-alran": "Max Alran Bike Check 2026: Setup & UCI Results",
        "jackson-goldstone": "Jackson Goldstone Bike Check 2026: Frame, Fork & Race Setup",
        "jordan-williams": "Jordan Williams Bike Check 2026: Setup & DH Results",
        "anna-newkirk": "Anna Newkirk Bike Check 2026: Setup & DH Results",
        "gloria-scarsi": "Gloria Scarsi Bike Check 2026: Setup & DH Results",
        "sacha-earnest": "Sacha Earnest Bike Check 2026: Setup & DH Results",
    }
    priority_descriptions = {
        "valentina-holl": (
            "Valentina Höll 2026 bike check and downhill results: Commencal Supreme DH V5.2 "
            "frame, documented equipment and current UCI season ranking."
        ),
        "holl-valentina": (
            "Valentina Höll 2026 bike check and downhill results: Commencal Supreme DH V5.2 "
            "frame, documented equipment and current UCI season ranking."
        ),
        "gracey-hemstreet": (
            "Gracey Hemstreet 2026 bike check and downhill results: Norco Torrent DH frame, "
            "documented equipment and current UCI season ranking."
        ),
        "lisa-bouladou": (
            "Lisa Bouladou 2026 downhill results and bike check: UCI race finishes, current "
            "women's ranking and documented mountain bike equipment."
        ),
        "asa-vermette": (
            "Asa Vermette 2026 bike check and downhill results: Frameworks DH frame, documented "
            "equipment, UCI race finishes and current season ranking."
        ),
        "amaury-pierron": (
            "Amaury Pierron 2026 bike check and downhill results: documented race equipment, "
            "UCI World Cup finishes and current season ranking."
        ),
        "max-alran": (
            "Max Alran 2026 bike check and downhill results: documented race equipment, UCI "
            "World Cup finishes and current season ranking."
        ),
        "jordan-williams": (
            "Jordan Williams 2026 downhill results and bike check: UCI race finishes, current "
            "season ranking and documented mountain bike equipment."
        ),
    }
    rider_slug = rider.get("slug")
    return (
        priority_titles.get(rider_slug, title),
        priority_descriptions.get(rider_slug, description),
    )


def winter_rider_seo_metadata(rider, equipment):
    """Apply the supplied ski/snowboard rider SEO generator rules at build time.

    Winter pages keep their existing layout and data source, while their
    metadata and visible heading are generated from the exact models recorded
    in Notion. No product names are invented when a setup field is empty.
    """
    name = rider["display_name"]
    site = SITE_NAME

    def product(item):
        parts = [part.strip() for part in (item.get("model_detail") or "").split(";") if part.strip()]
        model = parts[0] if parts else ""
        brand = (item.get("brand") or "").strip()
        return " ".join(part for part in (brand, model) if part).strip()

    ski = next((item for item in equipment if item.get("category") in {"Skis", "Ski"}), None)
    snowboard = next((item for item in equipment if item.get("category") == "Snowboard"), None)
    bindings = next((item for item in equipment if item.get("category") == "Bindings"), None)
    airbag = next((item for item in equipment if item.get("category") == "Avalanche Safety"), None)
    ski_model = product(ski) if ski else ""
    snowboard_model = product(snowboard) if snowboard else ""
    bindings_model = product(bindings) if bindings else ""
    airbag_model = product(airbag) if airbag else ""

    if snowboard_model:
        title_core = f"{name} – {snowboard_model}{f' + {bindings_model}' if bindings_model else ''}"
        h1 = f"{name} – Freeride Snowboard Setup"
        subtitle = f"Find the snowboard used by {name}. Discover their freeride and powder board setup, bindings and other listed equipment."
        description = f"Find {name}'s snowboard setup: {snowboard_model}{f' with {bindings_model} bindings' if bindings_model else ''}{f' and {airbag_model} airbag' if airbag_model else ''}. Explore the gear on {site}."
    else:
        title_core = f"{name} – {ski_model or 'Freeride Ski Setup'}"
        h1 = f"{name} – Freeride Ski Setup"
        subtitle = f"Find the exact ski model used by {name} and discover the freeride, powder and big mountain equipment listed in this rider's setup."
        description = f"Find {name}'s freeride ski setup: {ski_model or 'Freeride Ski Setup'}{f', {bindings_model} bindings' if bindings_model else ''}{f', {airbag_model} airbag' if airbag_model else ''}. Discover their equipment on {site}."
    if len(title_core) + len(site) + 3 <= 75:
        title = f"{title_core} | {site}"
    else:
        title = f"{name} – {'Freeride Snowboard' if snowboard_model else 'Freeride Ski'} | {site}"
    return title, fit_meta_description(description), h1, subtitle


def winter_primary_equipment(r, prefix):
    """Resolve the winter product views linked to the rider's Notion setup.

    Drive filenames are human-maintained, so separators, accents and optional
    ``front``/``back`` suffixes are not reliable identifiers. Match the full
    brand + model first, then allow a product-name substring match. A single
    product image is still useful and is treated as the front view.
    """
    library = os.path.join(ROOT, "assets", "img", "drive-library")
    # Accept both the normalized view used by the page builder and the raw
    # ``winter_equipment`` field so this resolver remains correct for direct
    # callers and future data snapshots.
    equipment = r.get("equipment") or r.get("winter_equipment") or []
    for item in equipment:
        if item.get("category") not in {"Skis", "Ski", "Snowboard"}:
            continue
        model = (item.get("model_detail") or "").split(";")[0].strip()
        brand = item.get("brand") or ""
        identity = norm_product_text(f"{brand} {model}")
        compact = lambda value: re.sub(r"[^a-z0-9]", "", norm_product_text(value))
        variants = {compact(identity), compact(model)}
        # Reuse the explicit product aliases used by the Drive importer. This
        # covers known wording differences such as Revolte/Revolt and HEAD's
        # Snowboard brand spelling without introducing broad fuzzy matching.
        canonical_brand, canonical_model = canonical_equipment_product(
            item.get("category"), brand, model
        )
        variants.update({compact(f"{canonical_brand} {canonical_model}"), compact(canonical_model)})
        variants = {value for value in variants if len(value) >= 7}
        if not variants:
            continue
        matches = {}
        for directory, _, files in os.walk(library):
            for filename in sorted(files):
                stem, extension = os.path.splitext(filename)
                if extension.lower() not in {".png", ".webp", ".jpg", ".jpeg"}:
                    continue
                match = re.search(r"[_ ;\-](front|back)$", stem, re.I)
                side = match.group(1).lower() if match else "front"
                candidate = compact(stem[:match.start()] if match else stem)
                if not candidate:
                    continue
                scores = [
                    (0, value) for value in variants if candidate == value
                ] or [
                    (1, value) for value in variants if candidate.startswith(value)
                ] or [
                    (2, value) for value in variants if value in candidate
                ]
                if not scores:
                    continue
                score = min(rank for rank, _ in scores)
                current = matches.get(side)
                candidate_value = (score, len(candidate), os.path.join(directory, filename))
                if current is None or candidate_value < current:
                    matches[side] = candidate_value
        if not matches:
            continue
        title = " ".join(filter(None, [item.get("brand"), model]))
        figures = "".join(
            f'<figure data-equipment-view="{side}"><img src="{prefix}{esc_attr(os.path.relpath(matches[side][2], ROOT))}" alt="{esc_attr(title)} — {side}" fetchpriority="high"></figure>'
            for side in ("front", "back") if side in matches
        )
        return f'<div class="winter-primary-equipment" role="group" aria-label="{esc_attr(title)}"><div>{figures}</div></div>'
    return ""


def build_rider_page(r, riders, winter=False):
    prefix = "../../" if winter else "../"
    # The rider page hero prefers the portrait action shot; the square avatar
    # (used on the grid cards) is the fallback, then the initials placeholder.
    action = has_action_photo(r["slug"])
    photo = has_photo(r["slug"])
    portrait_alt = f"{r['display_name']} professional {'Ski and Snowboard athlete' if winter else 'downhill mountain bike rider'}"
    if action:
        photo_html = f'<img src="{prefix}assets/img/riders-action/{action}" alt="{esc(portrait_alt)}" fetchpriority="high">'
    elif photo:
        photo_html = f'<img src="{prefix}assets/img/riders/{photo}" alt="{esc(portrait_alt)}" width="400" height="400" fetchpriority="high">'
    else:
        photo_html = f'<span class="initials">{esc(initials(r))}</span>'

    bullets = bio_bullets(r.get("bio"))
    bio_html = rider_bio_html(r.get("bio"), r.get("competition_history"))

    sponsors = r.get("sponsors") or []
    sponsor_html = ""
    if sponsors:
        chips = "".join(f"<span>{esc(s)}</span>" for s in sponsors)
        sponsor_html = f'<div class="sponsor-row">{chips}</div>'

    equipment = r.get("equipment") or []
    build_html = "" if winter else bike_build_html(
        equipment, r["slug"], r["display_name"]
    )
    setup_head = ""
    banner = {} if winter else (bike_build_parts(
        equipment, r["slug"], r["display_name"]
    ) or {})
    shown_in_banner = [p["item"] for p in banner.values() if p]
    if equipment:
        equip_html = equipment_groups_html(
            equipment, hide_items=shown_in_banner, asset_prefix=prefix,
            category_href="../equipment.html#" if winter else "../equipment/",
            rider_slug=r["slug"], rider_name=r["display_name"],
            riders=riders,
            winter=winter,
        )
    else:
        equip_html = '<p style="color:var(--muted); font-size:14px;">No public equipment spec on file yet for this rider.</p>'

    history = r.get("competition_history") or []
    category_rank, _season_analysis, _setup_analysis, _best_place = rider_editorial(r, riders)
    highlight_parts = []
    for wanted in ("Frame", "Fork", "RearShock"):
        item = next((e for e in equipment if e.get("category") == wanted), None)
        if not item:
            continue
        details = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
        clean_model = equipment_model_without_rider(
            details[0] if details else "", r["display_name"]
        )
        product = " ".join([item.get("brand") or "", clean_model]).strip()
        if product:
            highlight_parts.append(product)
    identity = (f"a {r.get('country')} winter athlete" if r.get("country") else "a professional winter athlete") if winter else (f"a {r.get('country')} downhill rider" if r.get("country") else "a professional downhill rider")
    if r.get("team"):
        identity += f" competing for {r['team']}"
    rider_summary = f"{r['display_name']} is {identity}. RidersFanatics currently tracks {len(equipment)} equipment items for this 2026 race setup"
    if highlight_parts:
        rider_summary += ", including " + ", ".join(highlight_parts)
    rider_summary += f". The season record below contains {len(history)} tracked result{'s' if len(history) != 1 else ''} and {rider_total_points(r)} cumulative points."
    if winter:
        page_title, meta_description, rider_seo_h1, rider_seo_subtitle = winter_rider_seo_metadata(r, equipment)
    else:
        page_title, meta_description = rider_seo_metadata(
            r, equipment, history, category_rank, highlight_parts,
        )
        rider_seo_h1 = r["display_name"]
        rider_seo_subtitle = ""
    if history:
        results_html = f"""{competition_filters(history)}
      <div class="results-scroll" tabindex="0" role="region" aria-label="Race results table, horizontally scrollable on small screens"><table class="results-table" data-results-table>
        <caption>{esc(r['display_name'])} 2026 race results</caption>
        <thead><tr><th scope="col">Year</th><th scope="col">Event</th><th scope="col">Qualifier</th><th scope="col">Final</th><th scope="col">Total points</th></tr></thead>
        <tbody>
        {results_rows(history)}
        </tbody>
      </table></div>"""
    else:
        results_html = '<p style="color:var(--muted); font-size:14px;">No 2026 results recorded yet.</p>'

    # (label, value_html) — value is already-escaped markup so Instagram can be a link
    meta_items = []
    if r.get("country"):
        meta_items.append(("Country", esc(r["country"])))
    if r.get("hometown"):
        meta_items.append(("Hometown", esc(r["hometown"])))
    if r.get("age"):
        meta_items.append(("Age", esc(str(r["age"]))))
    if r.get("date_of_birth"):
        meta_items.append(("Born", esc(r["date_of_birth"])))
    if r.get("instagram"):
        handle = r["instagram"].strip().lstrip("@")
        meta_items.append((
            "Instagram",
            f'<a class="ig-link" href="https://instagram.com/{esc(handle)}" '
            f'target="_blank" rel="noopener">@{esc(handle)}</a>',
        ))
    if r.get("team"):
        meta_items.append(("Team", esc(r["team"])))
    meta_html = "\n      ".join(
        f'<div class="item"><span>{k}</span>{v}</div>' for k, v in meta_items
    )

    rider_url = f"{'/winter' if winter else ''}/riders/{r['slug']}.html"
    rider_image = f"/assets/img/riders-action/{action}" if action else (f"/assets/img/riders/{photo}" if photo else None)
    person_schema = {
        "@context": "https://schema.org", "@type": "Person", "name": r["display_name"],
        "url": absolute_url(rider_url), "nationality": r.get("country") or None,
        "description": rider_summary,
        "jobTitle": "Professional winter athlete" if winter else "Professional mountain bike rider",
        "knowsAbout": ["Ski", "Snowboard", "Winter sports equipment"] if winter else ["Downhill mountain biking", "Mountain bike racing", "Mountain bike equipment"],
    }
    if rider_image:
        person_schema["image"] = absolute_url(rider_image)
    if r.get("team"):
        person_schema["affiliation"] = {"@type": "SportsTeam", "name": r["team"]}
    if r.get("instagram"):
        person_schema["sameAs"] = [f"https://instagram.com/{r['instagram'].strip().lstrip('@')}"]
    has_distinctive_profile_data = bool(bullets or equipment or history)
    rider_robots = None if (IS_PREPROD or has_distinctive_profile_data) else "noindex,follow,noarchive"
    html = head(
        page_title,
        meta_description,
        prefix, body_class=("rider-page seasonal-home season-winter winter-data-page" if winter else "rider-page"),
        canonical_path=rider_url, page_type="article", image_path=rider_image,
        robots=rider_robots, schemas=[
            {"@context": "https://schema.org", "@type": "ProfilePage", "name": f"{r['display_name']} {'winter profile' if winter else 'bike setup and results'}", "description": meta_description, "url": absolute_url(rider_url), "dateModified": SITE_UPDATED, "mainEntity": {"@id": absolute_url(rider_url) + "#rider"}},
            {**person_schema, "@id": absolute_url(rider_url) + "#rider"},
            breadcrumb_schema([("Home", "/"), ("Riders", "/winter/riders.html" if winter else "/riders.html"), (r["display_name"], rider_url)]),
        ]
    )
    if winter:
        html = winter_page_assets(html, prefix)
        html += winter_header(prefix, "riders", len(riders))
    else:
        html += header_html(prefix, active="riders")

    related = [candidate for candidate in sorted(
        riders, key=season_rank_key
    ) if candidate.get("slug") != r.get("slug")
        and candidate.get("gender_category") == r.get("gender_category")][:4]
    related_html = "".join(
        f'<a href="{candidate["slug"]}.html"><strong>{esc(candidate["display_name"])}</strong>'
        f'<span>{esc(candidate.get("team") or "Privateer")} · {rider_total_points(candidate)} pts</span></a>'
        for candidate in related
    )
    html += f"""
<main class="section" style="padding-top:18px;">
  <div class="wrap">
    <div class="rider-hero{' winter-equipment-hero' if winter and WINTER_ENABLED and winter_primary_equipment(r, prefix) else ''}">
      {winter_primary_equipment(r, prefix) if winter and WINTER_ENABLED and winter_primary_equipment(r, prefix) else f'<div class="photo">{photo_html}</div>'}
      <div>
        {f'<div class="photo winter-rider-portrait">{photo_html}</div>' if winter and WINTER_ENABLED and winter_primary_equipment(r, prefix) else ''}
        <h1>{esc(rider_seo_h1)}</h1>
        {f'<p class="rider-seo-subtitle">{esc(rider_seo_subtitle)}</p>' if rider_seo_subtitle else ''}
        <div class="rider-meta">
          {meta_html}
        </div>
        {bio_html}
        {sponsor_html}
      </div>
    </div>

    {f'<div class="rider-setup-share-row"><button class="rider-setup-share-trigger" type="button" data-rider-setup-share>Share setup</button></div>' if IS_PREPROD and equipment and not winter else ''}
    {setup_head}{build_html}
    {equip_html}

    <div class="section-head reveal" style="border-bottom:none; margin:48px 0 24px;">
      <div>
        <div class="label">Season 2026</div>
        <h2>Results</h2>
      </div>
    </div>
    {results_html}
    <section class="rider-related" aria-labelledby="related-riders-title">
      <div class="section-head"><div><div class="label">Continue exploring</div><h2 id="related-riders-title">Related 2026 {'winter athletes' if winter else 'downhill riders'}</h2></div><a class="see-all" href="../riders.html#grid">All riders →</a></div>
      <div class="rider-related-grid">{related_html}</div>
    </section>
  </div>
</main>
"""
    if not winter:
        html += rider_feedback_html(r)
    html += footer_html(prefix, seasonal=winter)
    html += f'<script src="{prefix}assets/js/equipment-lightbox.js" defer></script>{f"<link rel=\"stylesheet\" href=\"{prefix}assets/css/rider-setup-share.css?v=3\"><script src=\"{prefix}assets/js/rider-setup-share.js?v=4\" defer></script>" if IS_PREPROD else ""}\n'
    return html

# ---------------------------------------------------------------- main

def list_missing_images(riders):
    """Print the exact filenames the build is looking for and doesn't have yet."""
    missing_riders = [r["slug"] for r in riders if not has_photo(r["slug"])]
    seen = set()
    missing_equip = []
    for r in riders:
        for item in r.get("equipment") or []:
            brand = item.get("brand") or ""
            detail_parts = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
            main_model = detail_parts[0] if detail_parts else ""
            if not brand and not main_model:
                continue
            slug = equip_image_slug(item.get("category"), brand, main_model)
            if slug in seen:
                continue
            seen.add(slug)
            if not has_equip_photo(item.get("category"), brand, main_model):
                missing_equip.append(slug)

    print(f"— Rider photos missing ({len(missing_riders)}) → assets/img/riders/<name>.jpg")
    for s in missing_riders:
        print(f"  {s}.jpg")
    print(f"\n— Equipment photos missing ({len(missing_equip)}) → assets/img/equipment/<name>.jpg")
    for s in sorted(missing_equip):
        print(f"  {s}.jpg")

def run_image_optimizer():
    if os.environ.get("RF_SKIP_IMAGE_OPTIMIZER") == "1":
        return
    image_optimizer = os.path.join(ROOT, "optimize_images.py")
    if os.path.exists(image_optimizer):
        subprocess.run([sys.executable, image_optimizer], check=True)

def ensure_accessibility_landmarks():
    """Keep the skip link target in the static HTML, including generated pages."""
    for directory, _, filenames in os.walk(ROOT):
        if ".git" in directory.split(os.sep):
            continue
        for filename in filenames:
            if not filename.endswith(".html"):
                continue
            path = os.path.join(directory, filename)
            with open(path, encoding="utf-8") as source:
                markup = source.read()
            if 'id="main-content"' not in markup and "<main" in markup:
                markup = markup.replace("<main", '<main id="main-content"', 1)
                with open(path, "w", encoding="utf-8") as target:
                    target.write(markup)


def ensure_ad_placement():
    """Add the shared placement to complete static pages not rendered by a builder."""
    for directory, _, filenames in os.walk(ROOT):
        if any(part in {".git", "node_modules"} for part in directory.split(os.sep)):
            continue
        for filename in filenames:
            if not filename.endswith(".html"):
                continue
            path = os.path.join(directory, filename)
            with open(path, encoding="utf-8") as source:
                markup = source.read()
            # Sanitize retained static pages too, including previous live builds.
            markup = re.sub(r'<script\b[^>]*src=["\'][^"\']*pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^"\']*["\'][^>]*>\s*</script>', '', markup, flags=re.I)
            markup = re.sub(r'<section class="rider-ad(?: [^"]*)?"[^>]*>.*?</section>', lambda _: rider_ad_html(), markup, flags=re.S)
            with open(path, "w", encoding="utf-8") as target:
                target.write(markup)
            if ("<footer>" not in markup
                    or 'class="rider-ad"' in markup
                    or 'class="rider-ad ' in markup):
                continue
            depth = len(os.path.relpath(directory, ROOT).split(os.sep)) if directory != ROOT else 0
            asset_prefix = "../" * depth
            if not IS_PREPROD and "fundingchoicesmessages.google.com/i/pub-6372404738608947" not in markup:
                cmp_markup = (
                    f'<script src="{asset_prefix}assets/js/google-privacy-messaging.js?v={BUILD_VERSION}"></script>\n'
                    '<script async src="https://fundingchoicesmessages.google.com/i/pub-6372404738608947?ers=1"></script>\n'
                )
                markup = markup.replace("</head>", f"{cmp_markup}</head>", 1)
            markup = markup.replace("<footer>", f"{page_ad_html()}<footer>", 1)
            if "assets/js/footer-ad.js" not in markup:
                markup = markup.replace(
                    "</body>",
                    f'<script src="{asset_prefix}assets/js/footer-ad.js?v={BUILD_VERSION}" defer></script>\n</body>',
                    1,
                )
            with open(path, "w", encoding="utf-8") as target:
                target.write(markup)

def write_promo_pool(riders):
    """Small public dataset used to rotate footer discoveries after the daily first visit."""
    public_riders = []
    for rider in riders:
        equipment = []
        seen = set()
        for item in rider.get("equipment") or []:
            category = item.get("category") or ""
            raw_model = (item.get("model_detail") or "").split(";")[0].strip()
            brand, model = canonical_equipment_product(category, item.get("brand") or "", raw_model)
            if not category or not model:
                continue
            key = "|".join((category, norm_product_text(brand), norm_product_text(model)))
            if key in seen:
                continue
            seen.add(key)
            photo = has_equip_photo(category, brand, model)
            equipment.append({
                "key": key,
                "category": category,
                "brand": brand,
                "model": model,
                "photo": f"/assets/img/equipment/{photo}" if photo else "",
                "href": equipment_category_path(category),
            })
        photo = has_photo(rider["slug"])
        public_riders.append({
            "name": rider["display_name"],
            "slug": rider["slug"],
            "gender": rider.get("gender_category") or "",
            "team": rider.get("team") or "Independent rider",
            "photo": f"/assets/img/riders/{photo}" if photo else "",
            "href": f"/riders/{rider['slug']}.html",
            "equipment": equipment,
        })
    promo_path = os.path.join(ROOT, "assets", "js", "promo-pool.js")
    with open(promo_path, "w", encoding="utf-8") as target:
        payload = json.dumps({"riders": public_riders}, ensure_ascii=False, separators=(",", ":"))
        target.write(f"window.RF_PROMO_POOL={payload};\n")


def rider_disciplines(rider):
    """Return the explicit Notion disciplines with a legacy-fixture fallback."""
    disciplines = rider.get("disciplines")
    if disciplines is not None:
        if isinstance(disciplines, str):
            disciplines = [disciplines]
        return [item.strip() for item in disciplines if isinstance(item, str) and item.strip()]

    # Compatibility for the checked-in legacy fixture used by pull-request
    # validation. Live Notion exports always provide the explicit list above.
    legacy = rider.get("discipline")
    return [legacy.strip()] if isinstance(legacy, str) and legacy.strip() else []


def rider_has_discipline(rider, target="Bike Downhill"):
    """Match the current sport section without discarding multisport riders."""
    disciplines = rider_disciplines(rider)
    if rider.get("disciplines") is not None:
        return any(item.casefold() == target.casefold() for item in disciplines)
    return target == "Bike Downhill" and any("downhill" in item.casefold() for item in disciplines)


def rider_has_winter_discipline(rider, sport):
    """Classify explicit Ski and Snowboard disciplines without mixing Bike pages."""
    sport = sport.casefold()
    if sport not in {"ski", "snowboard"}:
        raise ValueError(f"Unsupported winter discipline: {sport}")
    for discipline in rider_disciplines(rider):
        words = discipline.casefold().replace("-", " ").split()
        if sport in words:
            return True
    return False


def competition_is_winter(competition):
    value = " ".join(str(competition.get(field) or "") for field in ("sport", "discipline", "name")).casefold()
    words = value.replace("-", " ").split()
    return "ski" in words or "snowboard" in words


def competition_is_bike(competition):
    value = " ".join(str(competition.get(field) or "") for field in ("sport", "discipline", "name")).casefold()
    return "bike" in value or "cycling" in value or "downhill" in value


WINTER_EQUIPMENT_CATEGORIES = {
    "ski", "skis", "snowboard", "snowboards", "binding", "bindings",
    "ski boots", "snowboard boots", "boots", "poles", "ski poles",
    "avalanche safety", "avalanche equipment",
}


def winter_equipment_riders(riders):
    """Expose only products whose category is explicitly winter-specific."""
    filtered = []
    for rider in riders:
        if "winter_equipment" in rider:
            winter_equipment = rider.get("winter_equipment") or []
        else:
            winter_equipment = [
                item for item in rider.get("equipment") or []
                if str(item.get("category") or "").strip().casefold() in WINTER_EQUIPMENT_CATEGORIES
            ]
        filtered.append({**rider, "equipment": winter_equipment})
    return filtered


def main():
    with open(DATA_PATH, encoding="utf-8") as f:
        all_riders = json.load(f)
    riders = [rider for rider in all_riders if rider_has_discipline(rider)]
    ski_riders = [rider for rider in all_riders if rider_has_winter_discipline(rider, "ski")]
    snowboard_riders = [rider for rider in all_riders if rider_has_winter_discipline(rider, "snowboard")]
    winter_riders = [
        rider for rider in all_riders
        if rider_has_winter_discipline(rider, "ski")
        or rider_has_winter_discipline(rider, "snowboard")
    ]
    winter_competitions = [competition for competition in COMPETITIONS if competition_is_winter(competition)]
    summer_competitions = [competition for competition in COMPETITIONS if competition_is_bike(competition) and not competition_is_winter(competition)]
    published_riders = list({rider["slug"]: rider for rider in (riders + (winter_riders if WINTER_ENABLED else []))}.values())
    if not riders:
        raise RuntimeError("No Bike Downhill rider is available for the current site section")
    excluded_rider_count = len(all_riders) - len(riders)

    os.makedirs(RIDERS_DIR, exist_ok=True)
    os.makedirs(EQUIPMENT_DIR, exist_ok=True)
    os.makedirs(COMPETITIONS_DIR, exist_ok=True)
    os.makedirs(IMG_DIR, exist_ok=True)
    os.makedirs(EQUIP_IMG_DIR, exist_ok=True)
    drive_portrait_count = sync_drive_rider_portraits(published_riders)

    # Remove generated organization drafts that are not visible in this build.
    # This makes a production build safe even after a previous preprod build.
    visible_organization_ids = {item["id"] for item in ORGANIZATIONS}
    for item in COMPETITION_CATALOG.get("organizations", []):
        if item["id"] not in visible_organization_ids:
            shutil.rmtree(os.path.join(COMPETITIONS_DIR, item["id"]), ignore_errors=True)
            continue
        organization_dir = os.path.join(COMPETITIONS_DIR, item["id"])
        for competition in item.get("competitions", []):
            if not visible_status(competition) or competition.get("existing_path"):
                shutil.rmtree(os.path.join(organization_dir, competition["id"]), ignore_errors=True)

    if "--missing-images" in sys.argv:
        list_missing_images(published_riders)
        return

    women = [r for r in riders if r.get("gender_category") == "Women Elite"]
    men = [r for r in riders if r.get("gender_category") == "Men Elite"]
    write_promo_pool(riders)

    if "--standings-only" in sys.argv:
        with open(os.path.join(ROOT, "standings.html"), "w", encoding="utf-8") as f:
            f.write(build_standings(riders))
        run_image_optimizer()
        print("Built standings.html.")
        return

    index_html = build_index(
        riders,
        len(women),
        len(men),
        winter_counts={
            "ski": len(ski_riders),
            "snowboard": len(snowboard_riders),
            "winter": len(winter_riders),
        },
        source_rider_count=len(all_riders),
        winter_riders=winter_riders,
    )
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)

    if "--index-only" in sys.argv:
        run_image_optimizer()
        print("Built index.html.")
        return

    riders_html = build_riders_directory(riders, len(women), len(men))
    with open(os.path.join(ROOT, "riders.html"), "w", encoding="utf-8") as f:
        f.write(riders_html)

    with open(os.path.join(ROOT, "standings.html"), "w", encoding="utf-8") as f:
        f.write(build_standings(riders))

    with open(os.path.join(ROOT, "equipment.html"), "w", encoding="utf-8") as f:
        f.write(build_equipment_directory(riders))

    with open(os.path.join(ROOT, "brands.html"), "w", encoding="utf-8") as f:
        f.write(build_brands_directory(riders))

    if IS_PREPROD:
        team_seasons = collect_team_seasons(riders)
        os.makedirs(TEAMS_DIR, exist_ok=True)
        with open(os.path.join(ROOT, "teams.html"), "w", encoding="utf-8") as f:
            f.write(build_teams_directory(riders))
        for year, teams in team_seasons.items():
            season_dir = os.path.join(TEAMS_DIR, year)
            os.makedirs(season_dir, exist_ok=True)
            records = list(teams.values())
            with open(os.path.join(season_dir, "index.html"), "w", encoding="utf-8") as f:
                f.write(build_team_season_index(year, records))
            for record in records:
                filename = f'{competition_round_slug(record["team"])}.html'
                with open(os.path.join(season_dir, filename), "w", encoding="utf-8") as f:
                    f.write(build_team_page(record))

    with open(os.path.join(ROOT, "compare.html"), "w", encoding="utf-8") as f:
        f.write(build_compare_page())

    with open(os.path.join(ROOT, "contact.html"), "w", encoding="utf-8") as f:
        f.write(build_contact_page())

    with open(os.path.join(ROOT, "competitions.html"), "w", encoding="utf-8") as f:
        f.write(build_competitions_hub(riders, summer_competitions))
    if WINTER_ENABLED:
        winter_dir = os.path.join(ROOT, "winter")
        winter_riders_dir = os.path.join(winter_dir, "riders")
        winter_competitions_dir = os.path.join(winter_dir, "competitions")
        os.makedirs(winter_dir, exist_ok=True)
        os.makedirs(winter_riders_dir, exist_ok=True)
        os.makedirs(winter_competitions_dir, exist_ok=True)
        with open(os.path.join(winter_dir, "riders.html"), "w", encoding="utf-8") as f:
            f.write(build_winter_riders_directory(winter_riders))
        with open(os.path.join(winter_dir, "competitions.html"), "w", encoding="utf-8") as f:
            f.write(build_winter_competitions_hub(winter_riders, winter_competitions))
        with open(os.path.join(winter_dir, "equipment.html"), "w", encoding="utf-8") as f:
            f.write(build_winter_equipment_directory(winter_riders))
        winter_equipment_data = collect_equipment(winter_equipment_riders(winter_riders))
        winter_equipment_dir = os.path.join(winter_dir, "equipment")
        os.makedirs(winter_equipment_dir, exist_ok=True)
        for category in WINTER_EQUIPMENT_CATEGORY_SEO:
            products = winter_equipment_data.get(category) or {}
            if not products:
                continue
            with open(os.path.join(winter_equipment_dir, f"{WINTER_EQUIPMENT_CATEGORY_SEO[category]['slug']}.html"), "w", encoding="utf-8") as f:
                f.write(build_equipment_category_page(category, products, winter=True))
        winter_competition_names = {competition["name"] for competition in winter_competitions}
        for rider in winter_riders:
            with open(os.path.join(winter_riders_dir, f"{rider['slug']}.html"), "w", encoding="utf-8") as f:
                f.write(build_winter_rider_page(rider, winter_competition_names, winter_riders))
        for competition in winter_competitions:
            with open(os.path.join(winter_competitions_dir, f"{competition['id']}.html"), "w", encoding="utf-8") as f:
                f.write(build_winter_competition_page(winter_riders, competition))
            competition_dir = os.path.join(winter_competitions_dir, competition["id"])
            rounds_dir = os.path.join(competition_dir, "rounds")
            os.makedirs(rounds_dir, exist_ok=True)
            with open(os.path.join(competition_dir, "season.ics"), "w", encoding="utf-8", newline="") as f:
                f.write(build_competition_calendar(competition, winter=True))
            with open(os.path.join(competition_dir, "riders.html"), "w", encoding="utf-8") as f:
                f.write(build_competition_riders(winter_riders, competition, winter=True))
            events = competition_page_events(winter_riders, competition)
            for round_number, event in enumerate(events, 1):
                round_file = os.path.join(
                    rounds_dir,
                    f"{competition_round_path_slug(competition, event)}.html",
                )
                with open(round_file, "w", encoding="utf-8") as f:
                    f.write(build_competition_round(
                        winter_riders, competition, event, round_number, events, winter=True
                    ))

    # Winter has its own route tree. Remove old duplicate Summer-style pages
    # before publishing so they cannot leak into navigation or SEO.
    for competition in winter_competitions:
        legacy_file = os.path.join(COMPETITIONS_DIR, f"{competition['id']}.html")
        if os.path.exists(legacy_file):
            os.remove(legacy_file)
        shutil.rmtree(os.path.join(COMPETITIONS_DIR, competition["id"]), ignore_errors=True)

    for competition in summer_competitions:
        competition_riders = riders
        with open(os.path.join(COMPETITIONS_DIR, f"{competition['id']}.html"), "w", encoding="utf-8") as f:
            f.write(build_competition_detail(competition_riders, competition))
        standings_dir = os.path.join(COMPETITIONS_DIR, competition["id"])
        os.makedirs(standings_dir, exist_ok=True)
        with open(os.path.join(standings_dir, "season.ics"), "w", encoding="utf-8", newline="") as f:
            f.write(build_competition_calendar(competition))
        with open(os.path.join(standings_dir, "riders.html"), "w", encoding="utf-8") as f:
            f.write(build_competition_riders(competition_riders, competition))
        standings_file = os.path.join(standings_dir, "standings.html")
        if is_red_bull_cerro_abajo(competition):
            if os.path.exists(standings_file):
                os.remove(standings_file)
        else:
            with open(standings_file, "w", encoding="utf-8") as f:
                f.write(build_competition_standings(competition_riders, competition))
        events = competition_page_events(competition_riders, competition)
        rounds_dir = os.path.join(standings_dir, "rounds")
        os.makedirs(rounds_dir, exist_ok=True)
        for round_number, event in enumerate(events, 1):
            round_file = os.path.join(rounds_dir, f"{competition_round_path_slug(competition, event)}.html")
            with open(round_file, "w", encoding="utf-8") as f:
                f.write(build_competition_round(competition_riders, competition, event, round_number, events))
    for organization in ORGANIZATIONS:
        organization_dir = os.path.join(COMPETITIONS_DIR, organization["id"])
        os.makedirs(organization_dir, exist_ok=True)
        with open(os.path.join(organization_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_organization_page(organization))
        for competition in organization.get("competitions", []):
            if not visible_status(competition):
                continue
            if competition.get("existing_path"):
                continue
            competition_dir = os.path.join(organization_dir, competition["id"])
            os.makedirs(competition_dir, exist_ok=True)
            with open(os.path.join(competition_dir, "index.html"), "w", encoding="utf-8") as f:
                f.write(build_organization_competition_page(organization, competition))

    equipment_data = collect_equipment(riders)
    for category, products in equipment_data.items():
        filename = f"{equip_image_slug(category, '', '')}.html"
        with open(os.path.join(EQUIPMENT_DIR, filename), "w", encoding="utf-8") as f:
            f.write(build_equipment_category_page(category, products))

    if not any(c.get("id") == "redbull-2026" for c in COMPETITIONS):
        legacy_hub = build_redbull_legacy_hub(COMPETITIONS)
        if legacy_hub:
            with open(os.path.join(COMPETITIONS_DIR, "redbull-2026.html"), "w", encoding="utf-8") as f:
                f.write(legacy_hub)

    for filename, content in build_trust_pages().items():
        with open(os.path.join(ROOT, filename), "w", encoding="utf-8") as f:
            f.write(content)

    for r in riders:
        page = build_rider_page(r, riders)
        with open(os.path.join(RIDERS_DIR, f"{r['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(page)

    seo_builder = os.path.join(ROOT, "build_seo_guides.py")
    if os.path.exists(seo_builder):
        guide_environment = os.environ.copy()
        guide_environment["RF_RIDER_COUNT"] = str(len(riders))
        guide_environment["RF_SITE_UPDATED"] = SITE_UPDATED
        subprocess.run([sys.executable, seo_builder], check=True, env=guide_environment)
    i18n_normalizer = os.path.join(ROOT, "scripts", "normalize_i18n_catalogs.py")
    if os.path.exists(i18n_normalizer):
        subprocess.run([sys.executable, i18n_normalizer], check=True)

    ensure_accessibility_landmarks()
    ensure_ad_placement()
    run_image_optimizer()

    print(f"Built core pages + {len(riders)} rider pages + {len(equipment_data)} equipment category pages ({len(women)} women, {len(men)} men; {drive_portrait_count} Drive portraits matched; {excluded_rider_count} non-Bike Downhill riders excluded).")
    print("newsletter:  Brevo single-opt-in form embedded.")

if __name__ == "__main__":
    main()
