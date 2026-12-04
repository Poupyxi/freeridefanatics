#!/usr/bin/env python3
"""A winter season's bike events become their own Summer series (Natural Selection)."""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("sync_notion", ROOT / "scripts" / "sync_notion.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

assert sync.is_bike_event("Natural selection Bike - 2027")
assert not sync.is_bike_event("Natural selection Ski - 2027")
assert not sync.is_bike_event("Natural selection Super Session - 2027")
assert sync.is_bike_event("https://www.naturalselectiontour.com/nst-bike")
assert not sync.is_bike_event("https://www.naturalselectiontour.com/nst-snow")
assert sync.bike_series_name("Natural selection - 2027") == "Natural selection Bike - 2027"
assert sync.competition_id("Natural selection Bike - 2027") == "natural-selection-bike-2027"
assert sync.season_sport_and_discipline(["Ski", "Snowboard"])[0] in {"Ski", "Snowboard"}
assert sync.is_downhill_discipline("Bike Downhill")
assert not sync.is_downhill_discipline("Bike Urban DH")
assert not sync.is_downhill_discipline("Bike Enduro")
assert not sync.is_downhill_discipline(None)
import build  # noqa: E402
assert build.competition_logo_key({"id": "natural-selection-bike-2027", "logo_key": "natural-selection-2027"}) == "natural-selection-2027"
assert build.competition_logo_key({"id": "natural-selection-2027"}) == "natural-selection-2027"
print("season split: bike events of a winter season form a Summer series with the season logo")
