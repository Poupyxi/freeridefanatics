#!/usr/bin/env python3
"""A Drive link set in Notion wins over filename matching."""

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import import_images

spec = importlib.util.spec_from_file_location("sync_notion", ROOT / "scripts" / "sync_notion.py")
sync_notion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_notion)

FILE_ID = "1nP7zR7zhwtFC9UJTu4TnNxmXFYUGe9AB"
for link in (
    f"https://drive.google.com/open?id={FILE_ID}",
    f"https://drive.google.com/file/d/{FILE_ID}/view?usp=sharing",
    f"https://drive.google.com/uc?export=view&id={FILE_ID}",
):
    assert sync_notion.drive_file_id(link) == FILE_ID, link
assert sync_notion.drive_file_id("https://example.com/photo.jpg") is None
assert sync_notion.drive_file_id(None) is None

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    library = root / "library"
    source = library / "PPInstaRiders"
    output = root / "riders"
    source.mkdir(parents=True)
    output.mkdir()
    # The filename matches the rider, but Notion links a different file.
    Image.new("RGB", (60, 60), "red").save(source / "@lisabaumann.jpg")
    Image.new("RGB", (60, 60), "blue").save(source / "unrelated-name.jpg")
    manifest = root / "manifest.json"
    manifest.write_text(json.dumps({"files": [
        {"path": "PPInstaRiders/unrelated-name.jpg", "drive_id": FILE_ID},
    ]}), encoding="utf-8")

    import_images.LIBRARY = str(library)
    import_images.DRIVE_MANIFEST = str(manifest)
    import_images._LINKED_FILES = None
    imported, missing = import_images.import_riders(
        [{
            "slug": "lisa-baumann",
            "display_name": "Lisa Baumann",
            "instagram": "@lisabaumann",
            "photo_profile_drive_id": FILE_ID,
        }],
        str(source), str(output), "avatars", True, True, False,
        prune=True, link_field="photo_profile_drive_id",
    )
    assert imported == ["lisa-baumann"], imported
    assert missing == [], missing
    with Image.open(output / "lisa-baumann.jpg") as image:
        red, green, blue = image.convert("RGB").getpixel((30, 30))
    assert blue > red, "the Notion-linked file must be used, not the filename match"

    # An unknown link falls back to filename matching.
    import_images._LINKED_FILES = None
    imported, _ = import_images.import_riders(
        [{
            "slug": "lisa-baumann",
            "display_name": "Lisa Baumann",
            "instagram": "@lisabaumann",
            "photo_profile_drive_id": "unknown-id-0000000000",
        }],
        str(source), str(output), "avatars", True, True, False,
        prune=True, link_field="photo_profile_drive_id",
    )
    with Image.open(output / "lisa-baumann.jpg") as image:
        red, green, blue = image.convert("RGB").getpixel((30, 30))
    assert red > blue, "without a usable link, filename matching still applies"

print("Notion Drive links take priority over filename matching.")
