#!/usr/bin/env python3
"""
RidersFanatics — image import.

Bridges the photo library on the Desktop into the site's assets, resizing and
renaming along the way. The library keeps its own conventions (files named by
Instagram handle, equipment sorted into category folders); this script maps
them onto the names build.py looks for. Nothing in the library is modified.

  ~/Desktop/freeride/PPInstaRiders/@handle.jpg -> assets/img/riders/{slug}.jpg
                                                  (square avatar, grid cards)
  ~/Desktop/freeride/PictureFaceRiders/@handle.jpg
                                               -> assets/img/riders-action/{slug}.jpg
                                                  (portrait, rider page hero)
  ~/Desktop/freeride/Equipment/{Summer|Winter}/{Cat}/Brand;Model.webp
                                               -> assets/img/equipment/{cat}-{brand}-{model}.jpg

Riders are matched on the Instagram handle already present in riders.json, so
messy filenames (trailing spaces, capitals, a missing "@") still resolve.

Equipment is matched per category against the products actually used in
riders.json — the imported filename is derived from the *product*, not from
the source filename, so build.py's lookup stays exact. Files that can't be
matched are reported at the end rather than silently dropped.

Usage:
  python3 import_images.py                # import everything, then rebuild
  python3 import_images.py --no-build
  python3 import_images.py --force        # re-process files already imported
  python3 import_images.py --report       # match report only, writes nothing
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import defaultdict

from PIL import Image, ImageOps

import build

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

LIBRARY = os.environ.get("RF_IMAGE_LIBRARY", os.path.expanduser("~/Desktop/freeride"))
def portrait_source_folder(library, current, legacy):
    """Use a current Drive folder name, with its legacy name as fallback."""
    for folder_name in (current, legacy):
        candidate = os.path.join(library, folder_name)
        if os.path.isdir(candidate):
            return candidate
    return os.path.join(library, current)


SRC_PP = portrait_source_folder(LIBRARY, "PPInstaRiders", "PPRiders")
SRC_ACTION = portrait_source_folder(
    LIBRARY, "PictureFaceRiders", "PictureRiders"
)
# Drive may expose equipment either under the legacy ``Equipment`` folder or
# directly at the configured root (the current Drive layout uses top-level
# ``Ski``, ``Snowboard`` and binding folders). Prefer the legacy folder when it
# exists, otherwise use the root so Notion-linked winter products are found.
SRC_EQUIP = (os.path.join(LIBRARY, "Equipment")
             if os.path.isdir(os.path.join(LIBRARY, "Equipment"))
             else LIBRARY)

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.environ.get("RF_DATA_PATH", os.path.join(ROOT, "data", "riders.json"))
OUT_PP = os.path.join(ROOT, "assets", "img", "riders")
OUT_ACTION = os.path.join(ROOT, "assets", "img", "riders-action")
OUT_EQUIP = os.path.join(ROOT, "assets", "img", "equipment")
OUT_REVEAL = os.path.join(OUT_EQUIP, "reveal")
OUT_TEAM_BIKES = os.path.join(ROOT, "assets", "img", "team-bikes")
TEAM_BIKE_FOLDERS = {"team bike", "team bikes", "teambike", "teambikes"}

# Output sizes (px). Avatars are square-cropped; the others keep their ratio.
AVATAR_SIZE = 400
ACTION_MAX = 900
EQUIP_MAX = 600
JPEG_QUALITY = 82
# The site is served in WebP: imported photos are written as WebP directly, so no
# separate conversion step is needed after the import.
WEBP_QUALITY = 84
SMALL_WIDTH = 480

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".avif")

# Library folder name -> category key used in riders.json. Keep the historical
# Drive spellings as aliases: changing a folder name in Drive must not be a
# prerequisite for publishing a newly linked component.
FOLDER_TO_CATEGORY = {
    "Frame": "Frame", "Fork": "Fork", "Rear Shock": "RearShock",
    "Handle bar": "Handlebar", "Dropper Post": "DropperPost", "Seatpost": "DropperPost",
    "Seat Clamp": "SeatClamp",
    "Saddle": "Saddle", "Crank": "Crankset", "Crankseat": "Crankset",
    "Derailleur": "Derailleur", "Gearbox": "Derailleur",
    "Hub": "Hub", "Spacer": "Spacer", "Stems": "Stem", "Stem": "Stem",
    "Brake": "BrakeLever", "Brake Lever": "BrakeLever", "Grip": "GRIP", "Chain": "CHAIN", "Disk": "Disk",
    "Wheels": "Wheels", "Tires": "Tires", "Pedals": "Pedals",
    "Shoes": "Shoes", "Helmet": "Helmet", "Protection": "Protection", "Goggles": "Goggles",
    "Ski": "Skis", "Skis": "Skis", "Snowboard": "Snowboard", "Snowboards": "Snowboard",
    "Ski Bindings": "Bindings", "Snowboard Bindings": "Bindings",
    "Bindings": "Bindings", "Binding": "Bindings",
    "Ski Boots": "Ski Boots", "Snowboard Boots": "Snowboard Boots",
    "Boots": "Boots", "Poles": "Poles", "Ski Poles": "Poles",
    "Avalanche Safety": "Avalanche Safety", "Avalanche Equipment": "Avalanche Safety",
    "Avalanche Airbags": "Avalanche Safety",
    "SacAirbag": "Avalanche Safety", "Airbag": "Avalanche Safety",
}

# Photo-library names occasionally describe a production family or use a
# shorter trade name while the sheet keeps the exact race specification.
# Keep these overrides explicit so a loose fuzzy match never shows the wrong
# component (for example alloy wheels for a carbon-wheel specification).
PHOTO_ALIASES = {
    # The clamp image still carries the legacy Burgtech spelling in Drive.
    # Seatpost filenames now use the official Burgtec spelling and therefore
    # resolve through the exact matcher without an override.
    ("SeatClamp", "burgtec", "seat clamp"): ("burgtech", "seat clamp"),
    # Verified Drive catalogue names that differ from the shorter or misspelt
    # Notion references. These mappings are deliberately product-specific so
    # neighbouring models never inherit the wrong photo.
    ("Crankset", "5dev", "r spec titanium rawti"): ("5dev", "r spec"),
    ("Disk", "brembo", "gr pro mtb"): ("brembo gr pro gravity disk", ""),
    ("BrakeLever", "brembo", "gr pro mtb"): ("brembo gr pro gravity", ""),
    ("Pedals", "crankbrother", "mallet dh"):
        ("crankbrothers mallet dh clipless pedals", ""),
    ("Handlebar", "fsa", "gradientaluminium 40mm 25mm l 31 8 800mm 31 8 760mm noir"):
        ("fsa", "gradient aluminium"),
    ("Frame", "gamux", "sego prototype gearbox belt drive"): ("gamux sego", ""),
    ("Frame", "scott", "scott gambler alloy frame blewitt jess"):
        ("scott", "gambler alloy frame"),
    ("Crankset", "nsb", "north shore billet talon crankset"):
        ("north shore billet", "talon crankset"),
    ("Stem", "renthal", "integra 45mm zero rise stm107"):
        ("renthal", "integra 45mm zero rise"),
    ("Wheels", "reservewheels", "30dhcarbon"): ("reserve", "30dhcarbon"),
    ("Tires", "schwable", "magic mary"): ("schwalbe", "magic mary"),
    ("Crankset", "shimano", "saint fc m825"):
        ("shimano", "shimano saint fc m825 single 10 speed crankset"),
    ("RearShock", "sram", "vivid coil ultimate"):
        ("rockshox", "vivid coil ultimate dh"),
    ("Handlebar", "the gravity cartel", "spike 35 vibrocore"):
        ("spank spike 35 vibrocore", ""),
    ("Fork", "sr suntour", "rux"): ("sr suntour", "rux38 evo boost eq rc"),
    ("Fork", "sr suntour", "rux 29"): ("sr suntour", "rux38 evo boost eq rc"),
    ("Fork", "sr suntour", "rux 38"): ("sr suntour", "rux38 evo boost eq rc"),
    ("Frame", "atherton", "a 200 g"): ("atherton", "downhill200"),
    ("Frame", "giant", "glory advanced"): ("giant", "glory 2026"),
    ("Frame", "norco", "aurum hsp"): ("norco", "torrent dh"),
    ("Frame", "norco", "prototype dh"): ("norco", "torrent dh"),
    ("Frame", "norco", "dh prototype"): ("norco", "torrent dh"),
    ("Frame", "specialized", "demo"): ("s works", "demo"),
    ("Frame", "specialized", "demo 11 ltd jordan williams"): ("s works", "demo 11 ltd jordan williams"),
    ("RearShock", "ohlins", "prototype coil"): ("ohlins", "ttx22 m2 coil"),
    ("RearShock", "float x2 factory", ""): ("fox", "float x2 factory 2026"),
    ("Tires", "continental", "kryptotal"): ("continental", "kryptotal r"),
    ("Tires", "continental", "kryptotal dh"): ("continental", "kryptotal r"),
    ("Tires", "continental", "kryptotal f + argotal r"): ("continental", "kryptotal f"),
    ("Tires", "continental", "argotal"): ("continental", "argotal"),
    ("Tires", "continental", "argotal dh"): ("continental", "argotal"),
    ("Tires", "continental", "argotal dh supersoft"): ("continental", "argotal"),
    ("Tires", "continental", "argotal f + kryptotal r"): ("continental", "argotal"),
    ("Handlebar", "cast components", "20mm rise"): ("cast", "sfx"),
    ("Handlebar", "fsa", "gradient aluminum"): ("fsa", "gradient aluminium"),
    ("Handlebar", "burgtec", "alloy 31 8mm"): ("burgtec", "ride wide alloy downhill riser bar"),
    ("Handlebar", "renthal", "fatbar m172"): ("renthal", "fatbar carbon 20mm rise"),
    ("Handlebar", "renthal", "fatbar carbon 31 8mm"): ("renthal", "fatbar carbon 20mm rise"),
    ("Handlebar", "renthal", "fatbar 35"): ("renthal", "fatbar35 30mm rise"),
    ("Crankset", "north shore billet", "155mm"): ("north shore billet", "talon crankset"),
    ("Crankset", "sram", "x0 dh"): ("sram", "x01 dh x sync crankset"),
    ("Crankset", "sram", "x0 dh carbon"): ("sram", "x01 dh x sync crankset"),
    ("Crankset", "shimano", "saint"): ("shimano", "shimano saint fc m825 single 10 speed crankset"),
    ("BrakeLever", "brembo lever", ""): ("brembo gr pro gravity lever", ""),
    ("BrakeLever", "brembo", ""): ("brembo gr pro gravity lever", ""),
    ("BrakeLever", "brembo", "prototype"): ("brembo gr pro gravity", ""),
    ("BrakeLever", "hope", "evo lever"): ("hope tech 4 evo red", ""),
    ("BrakeLever", "shimano", "saint shimano"): ("shimano", "saint 820"),
    ("BrakeLever", "shimano", "saint xtr"): ("shimano", "saint 820"),
    ("BrakeLever", "shimano", "xtr saint"): ("shimano", "saint 820"),
    ("BrakeLever", "shimano", "xtr m9120"): ("shimano", "xtr 9120"),
    ("Derailleur", "sram", "xx dh axs t type"): ("sram", "xx dh t type axs"),
    ("Derailleur", "sram", "axs eagle t type"): ("sram", "xx dh t type axs"),
    ("Derailleur", "sram", "x0 dh"): ("sram", "x01 dh"),
    ("Wheels", "crankbrothers", ""): ("crankbrother", "synthesis dh alloy 2 0 i9"),
    ("Wheels", "crankbrothers", "synthesis dh"): ("crankbrother", "synthesis dh alloy 2 0 i9"),
    ("Wheels", "dt swiss", ""): ("dtswiss", "fanatik"),
    ("Wheels", "dt swiss", "ex471 + dt swiss 240"): ("dtswiss", "fanatik"),
    ("Wheels", "fanatik bike", "ex 471"): ("dtswiss", "fanatik"),
    ("Wheels", "dt swiss", "fr1500 + dt swiss 240"): ("dt swiss", "fr 1500 classic"),
    ("Wheels", "reserve", "30dh carbon"): ("reserve", "30dhcarbon"),
    ("Wheels", "reserve", "carbon dh"): ("reserve", "30dhcarbon"),
    # Notion keeps the complete commercial names; Drive uses short labels on
    # these verified Winter photos. Keep the equivalence product-specific.
    ("Skis", "majesty", "vanguard 108 cti special edition zuza witych"):
        ("majesty", "vanguard 108 cti zuza witych"),
    ("Skis", "volkl", "revolte 114 2025"): ("volkl", "revolt 114 2025"),
    ("Skis", "volkl", "revolte 114"): ("volkl", "revolt 114"),
    ("Snowboard", "headsnowboard", "e b i lyt 2027"): ("head", "e b i lyt"),
}

# ---------------------------------------------------------------- helpers

def norm_handle(s, is_filename=False):
    """Collapse cosmetic handle separators so Sheet and filenames stay compatible.

    Instagram dots and underscores are often swapped in the photo library
    (`@andreas.kolb66` vs `@andreas_kolb66`), but cannot change the underlying
    letter/number identity. Only strip an extension for actual filenames."""
    if is_filename:
        stem, ext = os.path.splitext(s)
        if ext.lower() in IMAGE_EXTS:
            s = stem
    return re.sub(r"[^a-z0-9]", "", s.lower().lstrip("@").strip())


def rider_handle_from_filename(filename):
    """Return the Instagram identity embedded in a portrait filename.

    Drive contributors use both ``@handle.webp`` and the more descriptive
    ``LAST_First__@handle.webp`` convention.  Matching the complete second
    form produced a key containing the rider name as well as the handle, so
    valid Winter portraits were downloaded but never assigned to a profile.
    Instagram handles cannot contain dashes or spaces; extracting the final
    explicit ``@handle`` is therefore deterministic.  Legacy filenames keep
    the previous whole-stem behaviour.
    """
    stem, ext = os.path.splitext(filename)
    if ext.lower() in IMAGE_EXTS:
        filename = stem
    explicit_handles = re.findall(r"@([A-Za-z0-9._]+)", filename)
    return norm_handle(explicit_handles[-1] if explicit_handles else filename)


def rider_name_keys_from_filename(filename):
    """Return exact name keys from ``LAST_First__@handle`` filenames."""
    stem, ext = os.path.splitext(filename)
    if ext.lower() in IMAGE_EXTS:
        filename = stem
    descriptive_name = filename.split("__@", 1)[0]
    if descriptive_name == filename or "_" not in descriptive_name:
        return ()
    parts = [part for part in descriptive_name.split("_") if part]
    if len(parts) < 2:
        return ()
    return tuple({norm_text(" ".join(parts)), norm_text(" ".join(reversed(parts)))})


def one_edit_apart(left, right):
    """Whether two normalized handles differ by exactly one safe typo."""
    if left == right or abs(len(left) - len(right)) > 1:
        return False
    if len(left) > len(right):
        left, right = right, left
    if len(left) == len(right):
        return sum(a != b for a, b in zip(left, right)) == 1
    index_left = index_right = differences = 0
    while index_left < len(left) and index_right < len(right):
        if left[index_left] == right[index_right]:
            index_left += 1
        else:
            differences += 1
            if differences > 1:
                return False
        index_right += 1
    return True

def norm_text(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("™", "").replace("®", "")
    return re.sub(r"[^a-z0-9+]+", " ", s).strip()

def compact_text(s):
    """Comparison key for cosmetic separators only: `RUX 38` == `RUX38`."""
    return re.sub(r"[^a-z0-9]+", "", norm_text(s))

def listdir_images(path):
    if not os.path.isdir(path):
        return []
    images = []
    for f in sorted(os.listdir(path)):
        if f.startswith("."):
            continue
        full = os.path.join(path, f)
        if not os.path.isfile(full):
            continue
        if f.lower().endswith(IMAGE_EXTS):
            images.append(f)
            continue
        # Some library exports are valid JPEG/PNG files with no extension.
        # Pillow inspects the file signature, so accept those without guessing.
        if not os.path.splitext(f)[1]:
            try:
                with Image.open(full) as probe:
                    probe.verify()
                images.append(f)
            except (OSError, ValueError):
                pass
    return images

def open_library_image(path):
    """Open a library image, including AVIF exports carrying a .jpg suffix."""
    try:
        img = Image.open(path)
        img.load()
        return img
    except (OSError, ValueError) as pillow_error:
        # macOS can decode AVIF through ImageIO even when the installed Pillow
        # build cannot. Convert only a temporary copy; never touch the library.
        with tempfile.TemporaryDirectory(prefix="freeride-image-") as temp_dir:
            converted = os.path.join(temp_dir, "converted.png")
            result = subprocess.run(
                ["/usr/bin/sips", "-s", "format", "png", path, "--out", converted],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if result.returncode != 0:
                raise pillow_error
            try:
                with Image.open(converted) as decoded:
                    decoded.load()
                    return decoded.copy()
            except (OSError, ValueError):
                raise pillow_error

def load_image(path):
    img = open_library_image(path)
    img = ImageOps.exif_transpose(img)  # honour phone/camera orientation
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        flat = Image.new("RGB", img.size, (255, 255, 255))
        flat.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
        return flat
    return img.convert("RGB")

def validate_library_image(path):
    """Validate cheaply; only invoke the AVIF fallback when Pillow needs it."""
    try:
        with Image.open(path) as probe:
            probe.verify()
    except (OSError, ValueError):
        open_library_image(path)

def save_square(src, dest, size):
    img = load_image(src)
    ImageOps.fit(img, (size, size), Image.LANCZOS, centering=(0.5, 0.4)).save(
        dest, "WEBP", quality=WEBP_QUALITY, method=4)

def save_fitted(src, dest, max_side, small=False):
    ext = os.path.splitext(dest)[1].lower()
    # Preserve alpha for PNG cut-outs; the generic loader intentionally
    # flattens transparent images for JPEG portraits and legacy equipment.
    img = ImageOps.exif_transpose(open_library_image(src)) if ext == ".png" else load_image(src)
    img.thumbnail((max_side, max_side), Image.LANCZOS)
    if ext == ".png":
        # Keep transparent Drive cut-outs as PNG instead of flattening them
        # into a white JPEG during the import.
        if img.mode not in ("RGBA", "LA"):
            img = img.convert("RGBA")
        img.save(dest, "PNG", optimize=True)
    else:
        img.save(dest, "WEBP", quality=WEBP_QUALITY, method=4)
        if small and img.width > SMALL_WIDTH:
            # Phone-sized variant picked up by the site's srcset (<name>-480.webp).
            resized = img.resize((SMALL_WIDTH, round(img.height * SMALL_WIDTH / img.width)), Image.LANCZOS)
            resized.save(os.path.splitext(dest)[0] + f"-{SMALL_WIDTH}.webp", "WEBP", quality=WEBP_QUALITY, method=4)

def equipment_output_path(slug, source_path, rider_slug="", category=""):
    """Use PNG for all winter skis/snowboards and preserve PNG cut-outs."""
    winter_png = str(category or "").strip().casefold() in {"skis", "snowboard"}
    ext = ".png" if winter_png or os.path.splitext(source_path)[1].lower() == ".png" else ".webp"
    suffix = f"--{rider_slug}" if rider_slug else ""
    return os.path.join(OUT_EQUIP, f"{slug}{suffix}{ext}")

def remove_equipment_format_siblings(path):
    """Prevent an older JPG from winning over a newly imported PNG."""
    stem, current_ext = os.path.splitext(path)
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        candidate = stem + ext
        if ext != current_ext.lower() and os.path.exists(candidate):
            os.remove(candidate)

# ---------------------------------------------------------------- riders

def drive_modified_times(src_dir):
    """Drive ``modifiedTime`` of each file of ``src_dir``, from the sync manifest.

    Keys are file names inside ``src_dir``; empty when no manifest is available
    (local runs), in which case duplicates fall back to file-name order.
    """
    manifest = os.environ.get(
        "RF_DRIVE_MANIFEST", os.path.join(ROOT, "data", "drive", "live-image-manifest.json"))
    try:
        with open(manifest, encoding="utf-8") as handle:
            records = json.load(handle).get("files", [])
    except (OSError, ValueError, AttributeError):
        return {}
    folder = os.path.basename(os.path.normpath(src_dir)).casefold()
    times = {}
    for row in records:
        parts = str(row.get("path", "")).split("/")
        if len(parts) >= 2 and parts[-2].casefold() == folder and row.get("modified_time"):
            times[parts[-1]] = row["modified_time"]
    return times

def import_riders(riders, src_dir, out_dir, kind, square, force, dry, prune=False):
    """Match library files to riders by Instagram handle."""
    by_handle = {norm_handle(r["instagram"]): r for r in riders if r.get("instagram")}
    by_name = defaultdict(list)
    for rider in riders:
        key = norm_text(rider.get("display_name"))
        if key:
            by_name[key].append(rider)
    files = listdir_images(src_dir)
    if not files:
        print(f"{kind}: source folder empty or missing ({src_dir})")
        return [], []

    os.makedirs(out_dir, exist_ok=True)
    done, unmatched = [], []
    matched_slugs = set()
    candidates, riders_by_slug = defaultdict(list), {}

    for f in files:
        file_handle = rider_handle_from_filename(f)
        rider = by_handle.get(file_handle)
        if not rider:
            name_matches = {
                candidate["slug"]: candidate
                for key in rider_name_keys_from_filename(f)
                for candidate in by_name.get(key, [])
            }
            if len(name_matches) == 1:
                rider = next(iter(name_matches.values()))
        if not rider and len(file_handle) >= 8:
            close_handles = [handle for handle in by_handle
                             if one_edit_apart(file_handle, handle)]
            if len(close_handles) == 1:
                rider = by_handle[close_handles[0]]
        if not rider:
            unmatched.append(f)
            continue
        candidates[rider["slug"]].append(f)
        riders_by_slug[rider["slug"]] = rider

    # Several Drive files can match the same rider (studio portrait + podium
    # shot…). Keep exactly one, the most recently modified on Drive, so the
    # result no longer depends on file-name order; list the others.
    drive_times = drive_modified_times(src_dir)
    duplicates = []
    for slug, names in candidates.items():
        if len(names) > 1:
            names.sort(key=lambda name: (drive_times.get(name) or "", name), reverse=True)
            duplicates.append(f"{slug}: garde {names[0]} ; ignore {', '.join(names[1:])}")

    for slug, names in sorted(candidates.items()):
        f = names[0]
        rider = riders_by_slug[slug]
        matched_slugs.add(rider["slug"])
        dest = os.path.join(out_dir, f"{rider['slug']}.webp")
        if os.path.exists(dest) and not force:
            continue
        if dry:
            done.append(rider["slug"])
            continue
        if force:
            # A Drive refresh always writes the canonical WebP. Remove older
            # derived formats first: otherwise build.py can keep selecting a
            # stale WebP/PNG ahead of the freshly imported PictureFaceRiders
            # or PPInstaRiders image.
            for extension in IMAGE_EXTS:
                alternate = os.path.join(out_dir, f"{rider['slug']}{extension}")
                if alternate != dest and os.path.isfile(alternate):
                    os.remove(alternate)
        src = os.path.join(src_dir, f)
        try:
            if square:
                save_square(src, dest, AVATAR_SIZE)
            else:
                save_fitted(src, dest, ACTION_MAX, small=True)
            done.append(rider["slug"])
        except Exception as e:
            print(f"  ! {f}: {e}")
            unmatched.append(f)

    no_photo = sorted(r["slug"] for r in riders if r["slug"] not in matched_slugs)
    if prune and force and not dry:
        for slug in no_photo:
            for extension in IMAGE_EXTS:
                stale = os.path.join(out_dir, f"{slug}{extension}")
                if os.path.isfile(stale):
                    os.remove(stale)
    verb = "would import" if dry else "imported"
    print(f"{kind}: {len(matched_slugs)}/{len(riders)} riders matched, {len(done)} {verb}")
    if duplicates:
        print(f"  doublons ({len(duplicates)}), photo la plus récente du Drive gardée :")
        for line in duplicates:
            print(f"    {line}")
    if unmatched:
        print(f"  unmatched files ({len(unmatched)}): {', '.join(unmatched)}")
    if no_photo:
        print(f"  riders with no photo ({len(no_photo)}): {', '.join(no_photo)}")
    return done, no_photo

# ---------------------------------------------------------------- equipment

def bounded_edit_distance(left, right, limit=2):
    """Return the edit distance up to ``limit`` without fuzzy broad matches."""
    if abs(len(left) - len(right)) > limit:
        return limit + 1
    previous = list(range(len(right) + 1))
    for row, left_char in enumerate(left, 1):
        current = [row]
        row_best = row
        for column, right_char in enumerate(right, 1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (left_char != right_char),
            ))
            row_best = min(row_best, current[-1])
        if row_best > limit:
            return limit + 1
        previous = current
    return previous[-1]


def rider_slug_from_equipment_filename(stem, riders):
    """Find a rider name embedded in a Drive equipment filename.

    Contributors occasionally mistype one or two letters.  Compare only
    complete name-sized word windows so product words cannot accidentally be
    treated as rider names.
    """
    words = norm_text(stem).split()
    matches = []
    for rider in riders or []:
        rider_words = norm_text(rider.get("display_name") or "").split()
        if not rider_words:
            continue
        targets = (rider_words, list(reversed(rider_words)))
        for target_words in targets:
            width = len(target_words)
            target = compact_text(" ".join(target_words))
            if len(target) < 7 or width > len(words):
                continue
            best = min(
                bounded_edit_distance(
                    compact_text(" ".join(words[index:index + width])), target, 2
                )
                for index in range(len(words) - width + 1)
            )
            if best <= 2:
                matches.append((best, rider["slug"]))
    if not matches:
        return ""
    matches.sort()
    return matches[0][1] if len(matches) == 1 or matches[0][0] < matches[1][0] else ""


def index_library_equipment(riders=()):
    """category -> [{'brand','model','full','path'}], parsed from 'Brand;Model;Variant.ext'."""
    index = defaultdict(list)
    skipped_folders = []
    if not os.path.isdir(SRC_EQUIP):
        return index, skipped_folders

    category_folders = []
    for season in ("Summer", "Winter"):
        season_path = os.path.join(SRC_EQUIP, season)
        if os.path.isdir(season_path):
            category_folders.extend(
                (folder, os.path.join(season_path, folder))
                for folder in sorted(os.listdir(season_path))
            )
    # Preserve the previous flat Drive layout while folders are being moved.
    category_folders.extend(
        (folder, os.path.join(SRC_EQUIP, folder))
        for folder in sorted(os.listdir(SRC_EQUIP))
        if folder not in {"Summer", "Winter"}
    )
    for folder, path in category_folders:
        if not os.path.isdir(path):
            continue
        category = FOLDER_TO_CATEGORY.get(folder)
        files = listdir_images(path)
        if category is None:
            if files and norm_text(folder) not in TEAM_BIKE_FOLDERS:
                skipped_folders.append((folder, len(files)))
            continue
        for f in files:
            source_path = os.path.join(path, f)
            try:
                validate_library_image(source_path)
            except (OSError, ValueError):
                continue
            stem = os.path.splitext(f)[0]
            # The documented format is `Brand;Model;Variant`. Older Drive
            # folders use `Brand_Model_Variant`; accept both and deliberately
            # ignore the optional variant when matching a Notion reference.
            separator = ";" if ";" in stem else "_"
            parts = [p.strip() for p in stem.split(separator)]
            # Some bulk catalogue exports put tyre product images in the
            # Wheels folder and mark them with a third `Pneu` field. Route
            # those by their declared product type instead of their folder.
            file_category = ("Tires" if category == "Wheels"
                             and len(parts) > 2 and norm_text(parts[2]) == "pneu"
                             else category)
            raw_brand = parts[0]
            raw_model = parts[1] if len(parts) > 1 else ""
            canonical_brand, canonical_model = build.canonical_equipment_product(
                file_category, raw_brand, raw_model)
            index[file_category].append({
                "brand": norm_text(canonical_brand),
                "model": norm_text(canonical_model),
                "full": norm_text(" ".join(parts[:2])),
                "path": source_path,
                "name": f,
                "rider_slug": rider_slug_from_equipment_filename(stem, riders),
            })
    return index, skipped_folders

def pick_photo(candidates, brand, model, rider_slug=""):
    """Best library file for one product, from strictest to loosest match."""
    if not candidates:
        return None
    rider_candidates = [candidate for candidate in candidates
                        if candidate.get("rider_slug") == rider_slug] if rider_slug else []
    generic_candidates = [candidate for candidate in candidates
                          if not candidate.get("rider_slug")]
    # A named rider photo always wins when it also matches the product. If the
    # named file is unrelated, continue with the generic product library.
    if rider_candidates:
        rider_choice = pick_photo(
            [{**candidate, "rider_slug": ""} for candidate in rider_candidates],
            brand,
            model,
        )
        if rider_choice:
            return next(candidate for candidate in rider_candidates
                        if candidate["path"] == rider_choice["path"])
    candidates = generic_candidates
    if not candidates:
        return None
    target_full = f"{brand} {model}".strip()
    compact_brand = compact_text(brand)
    compact_brand = {
        "headski": "head",
        "headsnowboard": "head",
    }.get(compact_brand, compact_brand)
    compact_model = compact_text(model)
    compact_full = compact_text(target_full)

    # Product titles imported into Notion sometimes repeat both the component
    # kind and the brand (for example ``CADRE COMMENCAL ...``), while Drive
    # stores ``COMMENCAL_...``. Remove only those redundant leading words for
    # matching; the public product title remains untouched.
    match_model = norm_text(model)
    model_words = match_model.split()
    # Notion sometimes records a brake-width code (for example B115) in a
    # binding title while the Drive filename omits it. It does not identify a
    # different binding model, so ignore only this exact standalone token for
    # image matching.
    model_words = [word for word in model_words if not re.fullmatch(r"b\d{3}", word)]
    while model_words and model_words[0] in {"cadre", "frame"}:
        model_words.pop(0)
    brand_words = norm_text(brand).split()
    if brand_words and model_words[:len(brand_words)] == brand_words:
        model_words = model_words[len(brand_words):]
    simplified_compact_model = compact_text(" ".join(model_words))

    # 1. brand and model both match exactly
    for c in candidates:
        if c["brand"] == brand and c["model"] and c["model"] == model:
            return c
    # 2. whole filename equals "brand model" (files that don't use ';')
    for c in candidates:
        if c["full"] == target_full:
            return c
    # 3. Cosmetic separators are ignored globally. This covers spaces, dashes
    # and underscores without fuzzy-merging distinct identities such as X0/X01.
    same_brand = [c for c in candidates if compact_text(c["brand"]) == compact_brand]
    if compact_model:
        compact_exact = [c for c in same_brand
                         if c["model"] and compact_text(c["model"]) == compact_model]
        if compact_exact:
            return min(compact_exact, key=lambda c: len(c["full"]))

        if simplified_compact_model and simplified_compact_model != compact_model:
            simplified_exact = [
                c for c in same_brand
                if c["model"] and compact_text(c["model"]) == simplified_compact_model
            ]
            if simplified_exact:
                return min(simplified_exact, key=lambda c: len(c["full"]))

        # A library filename may append a tune, generation or colour after the
        # actual sheet model (`RUX38-EVO...`). Require a substantial shared
        # identity and a true compact prefix, never a similarity percentage.
        compact_prefixed = []
        if len(compact_model) >= 5:
            for c in same_brand:
                candidate_model = compact_text(c["model"])
                if candidate_model and (candidate_model.startswith(compact_model)
                                        or compact_model.startswith(candidate_model)):
                    compact_prefixed.append(c)
        if compact_prefixed:
            return min(compact_prefixed, key=lambda c: len(compact_text(c["model"])))

        compact_filename = [c for c in candidates
                            if len(compact_full) >= 8
                            and compact_text(c["full"]).startswith(compact_full)]
        if compact_filename:
            return min(compact_filename, key=lambda c: len(compact_text(c["full"])))

    # 4. same brand, model is a word-boundary prefix either way
    # ("Boxxer" vs "Boxxer Ultimate").
    if model:
        prefixed = [c for c in same_brand if c["model"] and
                    (c["model"].startswith(model + " ") or model.startswith(c["model"] + " "))]
        if prefixed:
            return max(prefixed, key=lambda c: len(os.path.commonprefix([c["model"], model])))
        loose = [c for c in same_brand if c["full"].startswith(target_full)]
        if loose:
            return min(loose, key=lambda c: len(c["full"]))
    # 5. brand-only photo, when the sheet gives no model at all
    if not model and same_brand:
        return min(same_brand, key=lambda c: len(c["full"]))
    return None

def rider_equipment_items(rider):
    """Include season-linked Notion equipment without mixing its page views."""
    return (rider.get("equipment") or []) + (rider.get("winter_equipment") or [])


def import_equipment(riders, force, dry):
    index, skipped_folders = index_library_equipment(riders)
    if not index:
        print(f"equipment: source folder empty or missing ({SRC_EQUIP})")
        return [], []

    # every distinct product actually used by a rider
    products = {}
    for r in riders:
        for item in rider_equipment_items(r):
            brand = item.get("brand") or ""
            detail = [p.strip() for p in (item.get("model_detail") or "").split(";") if p.strip()]
            model = detail[0] if detail else ""
            brand, model = build.canonical_equipment_product(item.get("category"), brand, model)
            if not brand and not model:
                continue
            cat = item.get("category")
            products[(cat, brand, model)] = build.equip_image_slug(cat, brand, model)

    os.makedirs(OUT_EQUIP, exist_ok=True)
    imported, missing = [], []
    used_files = set()

    for (cat, brand, model), slug in sorted(products.items()):
        photo_brand, photo_model = PHOTO_ALIASES.get(
            (cat, norm_text(brand), norm_text(model)),
            (norm_text(brand), norm_text(model)),
        )
        choice = pick_photo(index.get(cat, []), photo_brand, photo_model)
        if not choice:
            missing.append(f"{slug}  ({cat}: {brand} {model})".strip())
            continue
        used_files.add(choice["path"])
        dest = equipment_output_path(slug, choice["path"], category=cat)
        remove_equipment_format_siblings(dest)
        if os.path.exists(dest) and not force:
            continue
        if dry:
            imported.append(slug)
            continue
        try:
            save_fitted(choice["path"], dest, EQUIP_MAX)
            imported.append(slug)
        except Exception as e:
            print(f"  ! {choice['name']}: {e}")
            missing.append(slug)

    # Import rider-specific variants next to the generic product image. The
    # public builder resolves ``--<rider-slug>`` first and falls back to the
    # generic filename when no named photo exists.
    for rider in riders:
        for item in rider_equipment_items(rider):
            detail = [part.strip() for part in (item.get("model_detail") or "").split(";") if part.strip()]
            model = detail[0] if detail else ""
            brand, model = build.canonical_equipment_product(
                item.get("category"), item.get("brand") or "", model
            )
            category = item.get("category")
            photo_brand, photo_model = PHOTO_ALIASES.get(
                (category, norm_text(brand), norm_text(model)),
                (norm_text(brand), norm_text(model)),
            )
            choice = pick_photo(index.get(category, []), photo_brand, photo_model, rider["slug"])
            if not choice or choice.get("rider_slug") != rider["slug"]:
                continue
            destination = equipment_output_path(
                build.equip_image_slug(category, brand, model),
                choice["path"],
                rider["slug"],
                category,
            )
            remove_equipment_format_siblings(destination)
            used_files.add(choice["path"])
            if os.path.exists(destination) and not force:
                continue
            if dry:
                imported.append(os.path.splitext(os.path.basename(destination))[0])
                continue
            try:
                save_fitted(choice["path"], destination, EQUIP_MAX)
                imported.append(os.path.splitext(os.path.basename(destination))[0])
            except Exception as error:
                print(f"  ! {choice['name']}: {error}")

    # Tires are a deliberate exception: a rider product can be a front/rear
    # combo, while the library stores one file per tread. Import every tire so
    # the site generator can compose the two matching product photos.
    for choice in index.get("Tires", []):
        slug = build.equip_image_slug("Tires", choice["brand"], choice["model"])
        dest = equipment_output_path(slug, choice["path"], category="Tires")
        remove_equipment_format_siblings(dest)
        if os.path.exists(dest) and not force:
            continue
        if dry:
            imported.append(slug)
            continue
        try:
            save_fitted(choice["path"], dest, EQUIP_MAX)
            imported.append(slug)
            used_files.add(choice["path"])
        except Exception as e:
            print(f"  ! {choice['name']}: {e}")

    total_files = sum(len(v) for v in index.values())
    verb = "would import" if dry else "imported"
    print(f"equipment: {len(products) - len(missing)}/{len(products)} products matched, "
          f"{len(imported)} {verb}")
    print(f"  library: {total_files} files in tracked categories, {len(used_files)} used")
    if skipped_folders:
        detail = ", ".join(f"{n} ({c} files)" for n, c in skipped_folders)
        print(f"  folders not tracked by the site: {detail}")
    return imported, missing

# ---------------------------------------------------------------- frame reveal

def make_sketch(gray, blur_k=9, gamma=0.55, edge_mix=0.55):
    """Pencil-drawing render: classic dodge blend, then darkened and reinforced
    with structural edges so pale frames still read as a drawing."""
    inv = 255 - gray
    blur = cv2.GaussianBlur(inv, (blur_k, blur_k), 0)
    dodge = cv2.divide(gray, 255 - blur, scale=256).astype(np.float32) / 255.0
    dodge = np.power(dodge, 1.0 / gamma)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 30, 90)
    edges = cv2.dilate(edges, np.ones((2, 2), np.uint8))
    edges = cv2.GaussianBlur(edges, (3, 3), 0).astype(np.float32) / 255.0
    return (np.clip(dodge * (1.0 - edges * edge_mix), 0, 1) * 255).astype(np.uint8)

def make_draw_svg(gray, w, h, duration=2.6, eps=1.1, min_len=22, max_paths=140):
    """Self-drawing outline: contours become paths whose stroke-dashoffset
    animates to 0. Delays are staggered by path length so the frame appears to
    be sketched progressively instead of every line landing at once."""
    edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 35, 95)
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    contours = [c for c in contours if cv2.arcLength(c, False) >= min_len]
    contours.sort(key=lambda c: -cv2.arcLength(c, False))
    contours = contours[:max_paths]
    if not contours:
        return None

    total = sum(cv2.arcLength(c, False) for c in contours) or 1
    parts, acc = [], 0.0
    for c in contours:
        pts = cv2.approxPolyDP(c, eps, False).reshape(-1, 2)
        if len(pts) < 2:
            continue
        d = "M " + " L ".join(f"{x} {y}" for x, y in pts)
        delay = duration * 0.55 * (acc / total)
        acc += cv2.arcLength(c, False)
        parts.append(f'<path pathLength="1" d="{d}" style="animation-delay:{delay:.2f}s"/>')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        "<style>path{fill:none;stroke:#15161a;stroke-width:1.1;stroke-linecap:round;"
        "stroke-linejoin:round;stroke-dasharray:1;stroke-dashoffset:1;"
        f"animation:draw {duration * 0.6:.2f}s ease forwards}}"
        "@keyframes draw{to{stroke-dashoffset:0}}</style>" + "".join(parts) + "</svg>"
    )

def build_frame_reveals(force, dry):
    """Derive the two extra layers of the frame reveal from each frame photo."""
    frames = sorted(f for f in os.listdir(OUT_EQUIP)
                    if f.startswith("frame-") and f.lower().endswith(IMAGE_EXTS))
    if not frames:
        return
    if not HAS_CV2:
        print(f"frame reveal: skipped — needs opencv-python ({len(frames)} frames)")
        return

    os.makedirs(OUT_REVEAL, exist_ok=True)
    made = 0
    for f in frames:
        stem = os.path.splitext(f)[0]
        sketch_path = os.path.join(OUT_REVEAL, f"{stem}-sketch.png")
        svg_path = os.path.join(OUT_REVEAL, f"{stem}-draw.svg")
        if os.path.exists(sketch_path) and os.path.exists(svg_path) and not force:
            continue
        if dry:
            made += 1
            continue
        img = cv2.imread(os.path.join(OUT_EQUIP, f))
        if img is None:
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape[:2]
        cv2.imwrite(sketch_path, make_sketch(gray))
        svg = make_draw_svg(gray, w, h)
        if svg:
            with open(svg_path, "w", encoding="utf-8") as fh:
                fh.write(svg)
        made += 1

    verb = "would build" if dry else "built"
    print(f"frame reveal: {len(frames)} frames, {made} {verb} (sketch + self-drawing SVG)")

# ---------------------------------------------------------------- main

def team_bike_folders():
    """Drive « Equipment/(Summer/)Team bike » folders (name compared without case)."""
    roots = [SRC_EQUIP, os.path.join(SRC_EQUIP, "Summer")]
    found = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name)
            if os.path.isdir(path) and norm_text(name) in TEAM_BIKE_FOLDERS:
                found.append(path)
    return found


def import_team_bikes(force, dry):
    """Copy the team bikes of the Drive library for riders without linked equipment.

    Files are named after the team, the bike brand and the season year (for
    example ``Team;Brand;2026``). The site matches them to each rider's team
    history at export time, using ``team-bikes/index.json``.
    """
    files = [(folder, name) for folder in team_bike_folders() for name in listdir_images(folder)]
    if not files:
        print("team bikes: no 'Team bike' folder in the library")
        return []
    os.makedirs(OUT_TEAM_BIKES, exist_ok=True)
    index = []
    for folder, name in files:
        source = os.path.join(folder, name)
        try:
            validate_library_image(source)
        except (OSError, ValueError):
            continue
        stem = os.path.splitext(name)[0]
        slug = re.sub(r"[^a-z0-9]+", "-", norm_text(stem)).strip("-") or "team-bike"
        ext = ".png" if os.path.splitext(name)[1].lower() == ".png" else ".webp"
        dest = os.path.join(OUT_TEAM_BIKES, slug + ext)
        years = re.findall(r"(?<![0-9])(?:19|20)[0-9]{2}(?![0-9])", stem)
        index.append({"file": slug + ext, "label": stem, "year": int(years[-1]) if years else None})
        if dry or (os.path.exists(dest) and not force):
            continue
        try:
            save_fitted(source, dest, EQUIP_MAX * 2, small=True)
        except Exception as error:
            print(f"  ! {name}: {error}")
    if not dry:
        with open(os.path.join(OUT_TEAM_BIKES, "index.json"), "w", encoding="utf-8") as handle:
            json.dump(sorted(index, key=lambda row: row["file"]), handle, ensure_ascii=False, indent=1)
    print(f"team bikes: {len(index)} files")
    for row in index:
        print(f"  {row['label']}  ->  {row['file']}")
    return index


def main():
    args = sys.argv[1:]
    force = "--force" in args
    dry = "--report" in args
    do_build = "--no-build" not in args and not dry

    with open(DATA_PATH, encoding="utf-8") as f:
        riders = json.load(f)

    if dry:
        print("REPORT ONLY — no files written\n")

    import_riders(riders, SRC_PP, OUT_PP, "avatars", True, force, dry, prune=True)
    print()
    import_riders(
        riders, SRC_ACTION, OUT_ACTION, "page portraits", False, force, dry,
        prune=True,
    )
    print()
    _, missing = import_equipment(riders, force, dry)
    print()
    import_team_bikes(force, dry)
    print()
    build_frame_reveals(force, dry)

    if missing:
        print(f"\n— Equipment products still without a photo ({len(missing)}).")
        print("  Add a file named 'Brand;Model.jpg' to the matching category folder:")
        for m in missing[:40]:
            print(f"    {m}")
        if len(missing) > 40:
            print(f"    … and {len(missing) - 40} more (run with --report for the full list)"
                  if not dry else f"    … and {len(missing) - 40} more")

    if do_build:
        print()
        build.main()

if __name__ == "__main__":
    main()
