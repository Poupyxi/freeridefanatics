#!/usr/bin/env python3
"""Incremental Drive sync: unchanged images are not downloaded again; quota errors are retried."""

import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_drive_images", ROOT / "scripts" / "sync_drive_images.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


def record(path, content, drive_id):
    return {
        "path": path, "drive_id": drive_id, "mime_type": "image/jpeg", "modified_time": "2026-01-01T00:00:00Z",
        "drive_md5": hashlib.md5(content).hexdigest(), "size": len(content),
    }


class FakeDrive:
    def __init__(self, files):
        self.files = files  # drive_id -> bytes
        self.calls = []

    def download(self, _service, file_id, destination):
        self.calls.append(file_id)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(self.files[file_id])


class IncrementalSyncTest(unittest.TestCase):
    def test_only_new_and_changed_files_are_downloaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "library"
            files = {"a": b"AAA", "b": b"BBB"}
            inv = [record("PPRiders/a.jpg", files["a"], "a"), record("PPRiders/b.jpg", files["b"], "b")]
            drive = FakeDrive(files)
            _, first = sync.sync_from_inventory(None, inv, out, reuse=True, download=drive.download)
            self.assertEqual((first["downloaded"], first["reused"]), (2, 0))

            # second run: nothing changed -> zero API downloads
            drive.calls.clear()
            _, second = sync.sync_from_inventory(None, inv, out, reuse=True, download=drive.download)
            self.assertEqual((second["downloaded"], second["reused"]), (0, 2))
            self.assertEqual(drive.calls, [])

            # b modified, c added, a removed from Drive
            files["b"], files["c"] = b"BBB2", b"CCC"
            inv = [record("PPRiders/b.jpg", files["b"], "b"), record("PPRiders/c.jpg", files["c"], "c")]
            _, third = sync.sync_from_inventory(None, inv, out, reuse=True, download=drive.download)
            self.assertEqual(sorted(drive.calls), ["b", "c"])
            self.assertEqual((third["downloaded"], third["reused"], third["removed"]), (2, 0, 1))
            self.assertFalse((out / "PPRiders" / "a.jpg").exists())
            self.assertEqual((out / "PPRiders" / "b.jpg").read_bytes(), b"BBB2")

    def test_without_md5_the_file_is_always_downloaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "library"
            inv = [{**record("Equipment/x.jpg", b"X", "x"), "drive_md5": None}]
            drive = FakeDrive({"x": b"X"})
            sync.sync_from_inventory(None, inv, out, reuse=True, download=drive.download)
            sync.sync_from_inventory(None, inv, out, reuse=True, download=drive.download)
            self.assertEqual(drive.calls, ["x", "x"])

    def test_full_mode_downloads_everything(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "library"
            inv = [record("PPRiders/a.jpg", b"A", "a")]
            drive = FakeDrive({"a": b"A"})
            sync.sync_from_inventory(None, inv, out, reuse=False, download=drive.download)
            sync.sync_from_inventory(None, inv, out, reuse=False, download=drive.download)
            self.assertEqual(drive.calls, ["a", "a"])


class Http(Exception):
    def __init__(self, status, text=""):
        super().__init__(text)
        self.resp = type("R", (), {"status": status})()


class BackoffTest(unittest.TestCase):
    def test_retries_rate_limits_then_succeeds(self):
        waits, state = [], {"n": 0}

        def flaky():
            state["n"] += 1
            if state["n"] < 3:
                raise Http(403, "userRateLimitExceeded")
            return "ok"

        self.assertEqual(sync.with_backoff(flaky, sleep=waits.append), "ok")
        self.assertEqual(state["n"], 3)
        self.assertEqual(len(waits), 2)
        self.assertGreater(waits[1], waits[0] - 0.6)  # exponential growth (jitter < 0.5s)

    def test_does_not_retry_permanent_errors(self):
        for exc in (Http(404, "notFound"), Http(403, "downloadQuotaExceeded"), Http(403, "forbidden")):
            state = {"n": 0}

            def failing(exc=exc, state=state):
                state["n"] += 1
                raise exc

            with self.assertRaises(Http):
                sync.with_backoff(failing, sleep=lambda _s: None)
            self.assertEqual(state["n"], 1)

    def test_gives_up_after_the_last_attempt(self):
        state = {"n": 0}

        def always():
            state["n"] += 1
            raise Http(503)

        with self.assertRaises(Http):
            sync.with_backoff(always, attempts=3, sleep=lambda _s: None)
        self.assertEqual(state["n"], 3)


if __name__ == "__main__":
    unittest.main()
