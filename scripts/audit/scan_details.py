#!/usr/bin/env python3
"""Deep inspection script for descriptions, dietary/allergen edge cases, duplicates, and intents."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / "data" / "source" / "twiggy_genie_v1"

restaurants = json.loads((SRC_DIR / "restaurants.json").read_text(encoding="utf-8"))
dishes = json.loads((SRC_DIR / "dishes.json").read_text(encoding="utf-8"))
intents = json.loads((SRC_DIR / "intents.json").read_text(encoding="utf-8"))

print("=== ALL UNIQUE RESTAURANT DESCRIPTIONS ===")
desc_map = defaultdict(list)
for r in restaurants:
    desc_map[r["description"]].append(f"{r['id']}({r['name']},{r['city']},open={r['is_open']})")
for desc, rlist in sorted(desc_map.items(), key=lambda x: -len(x[1])):
    if len(rlist) > 5:
        print(f"  [{len(rlist)}x] {desc!r}")
    else:
        print(f"  [{len(rlist)}x] {desc!r} -> {rlist}")

print("\n=== ALL RESTAURANT NAMES CONTAINING 'Spice' OR '7' ===")
for r in restaurants:
    if "spice" in r["name"].lower() or " 7" in r["name"]:
        print(f"  {r['id']}: {r['name']!r} ({r['city']}, {r['cuisine']}, open={r['is_open']})")

print("\n=== SAMPLE DISHES WITH 'biryani' OR 'paneer' OR 'prawn' OR 'egg' ===")
biryani_names = sorted({d["name"] for d in dishes if "biryani" in d["name"].lower()})
print("  Biryani names:", biryani_names)
prawn_names = sorted({d["name"] for d in dishes if any(k in d["name"].lower() for k in ("prawn", "shrimp", "crab", "fish", "shellfish"))})
print("  Seafood names:", prawn_names)
egg_names = sorted({d["name"] for d in dishes if "egg" in d["name"].lower()})
print("  Egg names:", egg_names)
peanut_names = sorted({d["name"] for d in dishes if "peanut" in d["name"].lower() or "groundnut" in d["name"].lower()})
print("  Peanut names:", peanut_names)
dessert_names = sorted({d["name"] for d in dishes if any(k in d["name"].lower() for k in ("gulab", "kheer", "rasmalai", "halwa", "ice cream", "brownie", "cake", "dessert", "sweet", "kulfi", "jalebi", "laddu", "barfi", "payasam"))})
print("  Dessert-like names:", dessert_names)

print("\n=== WITHIN-RESTAURANT DUPLICATE DISH NAME CONFLICTS ===")
by_rn = defaultdict(list)
for d in dishes:
    by_rn[(d["restaurant_id"], d["name"])].append(d)
dup_groups = {k: v for k, v in by_rn.items() if len(v) > 1}
diff_price = 0
diff_allergens = 0
diff_veg = 0
diff_jain = 0
diff_spice = 0
for k, items in dup_groups.items():
    if len({x["price"] for x in items}) > 1:
        diff_price += 1
    if len({tuple(sorted(x["allergens"])) for x in items}) > 1:
        diff_allergens += 1
    if len({x["veg_type"] for x in items}) > 1:
        diff_veg += 1
    if len({x["jain_friendly"] for x in items}) > 1:
        diff_jain += 1
    if len({x["spice_level"] for x in items}) > 1:
        diff_spice += 1
print(f"  Duplicate (restaurant_id, name) groups: {len(dup_groups)}")
print(f"  Groups with conflicting price: {diff_price}, allergens: {diff_allergens}, veg_type: {diff_veg}, jain: {diff_jain}, spice: {diff_spice}")

print("\n=== JAIN_FRIENDLY=True DISHES WITH ALLERGENS OR DISALLOWED NAMES ===")
jain_dishes = [d for d in dishes if d["jain_friendly"]]
print(f"  Total jain_friendly=True: {len(jain_dishes)}")
jain_names = Counter(d["name"] for d in jain_dishes)
print(f"  Top 25 jain_friendly dish names: {jain_names.most_common(25)}")
print(f"  Unique jain_friendly dish names: {len(jain_names)}")

print("\n=== DISH NAME PATTERN: SUFFIX/VARIANT CHECK ===")
# Check if dish names are "<Base> <Number>" or "<Adj> <Base>"
sample_names = sorted({d["name"] for d in dishes})
print(f"  Total unique dish names: {len(sample_names)}")
print("  First 30:", sample_names[:30])
print("  Last 30:", sample_names[-30:])

print("\n=== RESTAURANTS BY CITY AND OPEN STATUS ===")
city_open = defaultdict(lambda: {"open": 0, "closed": 0})
for r in restaurants:
    city_open[r["city"]]["open" if r["is_open"] else "closed"] += 1
for city, counts in sorted(city_open.items()):
    print(f"  {city}: open={counts['open']}, closed={counts['closed']}")

print("\n=== DISH PRICE/VEG/JAIN/ALLERGEN BY VEG_TYPE ===")
by_vt = defaultdict(list)
for d in dishes:
    by_vt[d["veg_type"]].append(d)
for vt, items in sorted(by_vt.items()):
    ac = Counter(a for x in items for a in x["allergens"])
    jc = sum(1 for x in items if x["jain_friendly"])
    print(f"  veg_type={vt}: count={len(items)}, jain_true={jc}, allergens={dict(ac.most_common())}")

print("\n=== CHECK DISH ALLERGENS ON NON-EMPTY ALLERGENS COMBINATIONS ===")
combo = Counter(tuple(sorted(d["allergens"])) for d in dishes)
print("  Top 15 allergen tuples:", combo.most_common(15))
print("  Max allergens per dish:", max(len(d["allergens"]) for d in dishes))
