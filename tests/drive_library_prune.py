#!/usr/bin/env python3
"""Only Drive originals referenced by published pages reach OVH."""

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

with tempfile.TemporaryDirectory() as directory:
    public = Path(directory)
    library = public / "assets" / "img" / "drive-library" / "Ski"
    library.mkdir(parents=True)
    (library / "Atomic;Bent 110 front.webp").write_bytes(b"a")
    (library / "K2&Co.webp").write_bytes(b"b")
    (library / "unused.webp").write_bytes(b"c")
    (public / "winter").mkdir()
    (public / "winter" / "rider.html").write_text(
        '<img src="../assets/img/drive-library/Ski/Atomic;Bent 110 front.webp">'
        '<img src="../assets/img/drive-library/Ski/K2&amp;Co.webp">',
        encoding="utf-8",
    )
    subprocess.run(
        [sys.executable, str(ROOT / "deploy" / "prune-drive-library.py"), str(public)],
        check=True,
    )
    remaining = sorted(path.name for path in library.iterdir())
    assert remaining == ["Atomic;Bent 110 front.webp", "K2&Co.webp"], remaining

print("Unused Drive originals are not published.")
