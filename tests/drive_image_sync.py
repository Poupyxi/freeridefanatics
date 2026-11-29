#!/usr/bin/env python3
"""Offline safety checks for the read-only Drive image synchronizer."""

import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("sync_drive_images", ROOT / "scripts" / "sync_drive_images.py")
sync_drive_images = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync_drive_images)


class DriveImageSyncTests(unittest.TestCase):
    def test_filename_separators_are_neutralized(self):
        self.assertEqual(sync_drive_images.safe_name("../rider.jpg"), ".._rider.jpg")
        self.assertEqual(sync_drive_images.safe_name("folder/image.webp"), "folder_image.webp")

    def test_empty_and_dot_names_are_rejected(self):
        for name in ("", ".", ".."):
            with self.subTest(name=name), self.assertRaises(ValueError):
                sync_drive_images.safe_name(name)

    def test_temporary_child_is_a_safe_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "drive-library"
            self.assertEqual(sync_drive_images.safe_output(target), target.resolve())

    def test_broad_targets_are_rejected(self):
        for target in (Path("/"), Path.home(), Path.cwd()):
            with self.subTest(target=target), self.assertRaises(ValueError):
                sync_drive_images.safe_output(target)

    def test_public_mirror_requires_the_exact_generated_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            accepted = root / "assets" / "img" / "drive-library"
            self.assertEqual(sync_drive_images.safe_public_mirror(accepted), accepted.resolve())
            for rejected in (root / "assets", root / "assets" / "img", root / "drive-library"):
                with self.subTest(rejected=rejected), self.assertRaises(ValueError):
                    sync_drive_images.safe_public_mirror(rejected)

    def test_source_version_is_stable_and_changes_with_drive_metadata(self):
        first = {
            "path": "PPInstaRiders/rider.webp",
            "drive_id": "drive-1",
            "mime_type": "image/webp",
            "modified_time": "2026-10-01T00:00:00Z",
            "drive_md5": "abc",
            "size": 42,
        }
        second = {**first, "path": "Equipment/Frame/frame.webp", "drive_id": "drive-2"}
        baseline = sync_drive_images.source_version([first, second])
        self.assertEqual(baseline, sync_drive_images.source_version([second, first]))
        self.assertNotEqual(
            baseline,
            sync_drive_images.source_version([first, {**second, "drive_md5": "changed"}]),
        )

    def test_inventory_reads_metadata_without_downloading_files(self):
        original = sync_drive_images.list_children
        tree = {
            "root": [
                {"id": "folder-1", "name": "PPInstaRiders", "mimeType": sync_drive_images.FOLDER_MIME},
                {"id": "ignored", "name": "notes.txt", "mimeType": "text/plain"},
            ],
            "folder-1": [{
                "id": "image-1",
                "name": "Rider.webp",
                "mimeType": "image/webp",
                "modifiedTime": "2026-10-01T00:00:00Z",
                "md5Checksum": "abc",
                "size": "123",
            }],
        }
        try:
            sync_drive_images.list_children = lambda _service, folder_id: iter(tree[folder_id])
            records = sync_drive_images.inventory_folder(object(), "root")
        finally:
            sync_drive_images.list_children = original
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["path"], "PPInstaRiders/Rider.webp")
        self.assertEqual(records[0]["size"], 123)

    def test_incremental_sync_downloads_only_changed_files(self):
        import hashlib
        import json

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cache = root / "cache"
            (cache / "PPInstaRiders").mkdir(parents=True)
            (cache / "PPInstaRiders" / "same.webp").write_bytes(b"same")
            (cache / "PPInstaRiders" / "old.webp").write_bytes(b"old")
            manifest = root / "previous.json"
            manifest.write_text(json.dumps({"files": [
                {"path": "PPInstaRiders/same.webp", "drive_id": "same", "drive_md5": "m1",
                 "sha256": hashlib.sha256(b"same").hexdigest(), "size": 4},
                {"path": "PPInstaRiders/old.webp", "drive_id": "old", "drive_md5": "m2", "size": 3},
            ]}), encoding="utf-8")
            inventory = [
                {"path": "PPInstaRiders/same.webp", "drive_id": "same", "mime_type": "image/webp",
                 "modified_time": "t", "drive_md5": "m1", "size": 4},
                {"path": "PPInstaRiders/old.webp", "drive_id": "old", "mime_type": "image/webp",
                 "modified_time": "t", "drive_md5": "changed", "size": 3},
                {"path": "Equipment/new.webp", "drive_id": "new", "mime_type": "image/webp",
                 "modified_time": "t", "drive_md5": "m3", "size": 3},
            ]
            downloaded = []
            original = sync_drive_images.download_file

            def fake_download(_service, file_id, destination):
                downloaded.append(file_id)
                destination.write_bytes(file_id.encode("utf-8")[:3])

            try:
                sync_drive_images.download_file = fake_download
                records, reused = sync_drive_images.sync_records(
                    lambda: object(),
                    inventory,
                    root / "output",
                    sync_drive_images.load_cache_index(cache, manifest),
                    workers=2,
                )
            finally:
                sync_drive_images.download_file = original
            self.assertEqual(sorted(downloaded), ["new", "old"])
            self.assertEqual(reused, 1)
            self.assertEqual((root / "output" / "PPInstaRiders" / "same.webp").read_bytes(), b"same")
            self.assertEqual([row["path"] for row in records], [row["path"] for row in inventory])
            self.assertTrue(all(row["sha256"] for row in records))

    def test_missing_cache_means_full_download(self):
        self.assertEqual(sync_drive_images.load_cache_index(None, None), {})
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(
                sync_drive_images.load_cache_index(Path(temporary) / "x", Path(temporary) / "y.json"),
                {},
            )


if __name__ == "__main__":
    unittest.main()
