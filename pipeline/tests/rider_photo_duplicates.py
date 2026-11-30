#!/usr/bin/env python3
"""Rider photos: when several Drive files match one rider, the most recently modified one wins."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import import_images  # noqa: E402

RIDERS = [{"slug": "amaury-pierron", "instagram": "@amaurypierron", "display_name": "Amaury Pierron"}]


class RiderPhotoDuplicates(unittest.TestCase):
    def run_import(self, times):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "PictureFaceRiders"); src.mkdir()
            out = Path(tmp, "out")
            Image.new("RGB", (600, 800), "white").save(src / "@amaurypierron.jpg")
            Image.new("RGB", (600, 800), "red").save(src / "PIERRON_Amaury__@amaurypierron.jpg")
            manifest = Path(tmp, "manifest.json")
            manifest.write_text(json.dumps({"files": [
                {"path": f"PictureFaceRiders/{name}", "modified_time": t} for name, t in times.items()]}))
            os.environ["RF_DRIVE_MANIFEST"] = str(manifest)
            try:
                import_images.import_riders(RIDERS, str(src), str(out), "page portraits", False, True, False)
            finally:
                del os.environ["RF_DRIVE_MANIFEST"]
            with Image.open(out / "amaury-pierron.webp") as img:
                return img.convert("RGB").getpixel((10, 10))

    def test_newest_drive_file_wins(self):
        self.assertEqual(self.run_import({"@amaurypierron.jpg": "2026-11-01T00:00:00Z",
                                          "PIERRON_Amaury__@amaurypierron.jpg": "2025-01-01T00:00:00Z"})[0:2], (255, 255))
        red = self.run_import({"@amaurypierron.jpg": "2025-01-01T00:00:00Z",
                               "PIERRON_Amaury__@amaurypierron.jpg": "2026-11-01T00:00:00Z"})
        self.assertGreater(red[0], 200); self.assertLess(red[1], 60)


if __name__ == "__main__":
    unittest.main()
