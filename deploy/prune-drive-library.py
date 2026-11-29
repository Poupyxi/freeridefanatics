#!/usr/bin/env python3
"""Keep only the Drive originals that published pages actually reference.

The full Drive library is a build input (matching, logos, frame reveals). The
public site only needs the few originals that pages link directly, so the
thousands of unused originals are not uploaded to OVH.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from urllib.parse import unquote

LIBRARY = Path("assets/img/drive-library")
TEXT_SUFFIXES = {".html", ".js", ".json", ".css", ".xml", ".txt"}
REFERENCE = re.compile(r"assets/img/drive-library/([^\"'<>()\r\n]+)")


def referenced_paths(public: Path) -> set[str]:
    found: set[str] = set()
    for path in public.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if LIBRARY.as_posix() in path.as_posix():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "drive-library/" not in text:
            continue
        for match in REFERENCE.finditer(text):
            raw = match.group(1).split("?", 1)[0].split("#", 1)[0].strip()
            for candidate in {raw, html.unescape(raw), unquote(html.unescape(raw))}:
                found.add(candidate)
                # srcset lists "url 480w, url2 960w"
                found.add(re.sub(r"\s+\d+[wx]$", "", candidate))
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("public", type=Path)
    args = parser.parse_args()
    library = args.public / LIBRARY
    if not library.is_dir():
        print("No Drive library in the public directory; nothing to prune.")
        return 0
    keep = referenced_paths(args.public)
    kept = removed = 0
    for image in sorted(library.rglob("*")):
        if not image.is_file():
            continue
        if image.relative_to(library).as_posix() in keep:
            kept += 1
        else:
            image.unlink()
            removed += 1
    for directory in sorted((d for d in library.rglob("*") if d.is_dir()), reverse=True):
        if not any(directory.iterdir()):
            directory.rmdir()
    if not any(library.iterdir()):
        library.rmdir()
    print(f"Drive originals: {kept} referenced by pages kept, {removed} unused not published.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
