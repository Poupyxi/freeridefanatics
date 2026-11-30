#!/usr/bin/env python3
"""Export the logo of each competition for the Next.js site.

Uses the same resolution as build.py (Drive logos first, then the embedded
fallbacks of data/competition-logos.json and data/redbull-logos.json, nearest
edition of the same event) and writes:

  data/notion/competition-logos.json   {"<competition id>": {"src": "/img/competitions/x.webp", "name": "..."}}

Embedded fallback logos are materialised in assets/img/competitions/ by
build.load_competition_logos(), which `npm run data:sync` then copies to public/.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402


def main():
    competitions_path = os.environ.get(
        "RF_COMPETITIONS_PATH", os.path.join(ROOT, "data", "notion", "competitions.json"))
    with open(competitions_path, encoding="utf-8") as source:
        series = json.load(source).get("series", [])
    logos = build.load_competition_logos()
    out = {}
    for competition in series:
        if not competition.get("id"):
            continue
        logo = build.competition_logo(logos, competition)
        if logo and logo.get("src", "").startswith("assets/img/"):
            out[competition["id"]] = {"src": "/" + logo["src"][len("assets/"):], "name": logo.get("name") or ""}
    target = os.path.join(os.path.dirname(competitions_path), "competition-logos.json")
    with open(target, "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    print(f"competition logos: {len(out)}/{len(series)} competitions -> {target}")


if __name__ == "__main__":
    main()
