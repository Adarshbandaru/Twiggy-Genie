#!/usr/bin/env python3
"""Repeatable security (prompt-injection) and intent-feasibility audit for Twiggy Genie v1."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / "data" / "source" / "twiggy_genie_v1"

restaurants = json.loads((SRC_DIR / "restaurants.json").read_text(encoding="utf-8"))
dishes = json.loads((SRC_DIR / "dishes.json").read_text(encoding="utf-8"))
intents = json.loads((SRC_DIR / "intents.json").read_text(encoding="utf-8"))

# Strict baseline check: every legitimate description follows "<cuisine> favourites in <city>, cooked fresh."
TEMPLATE_RE = re.compile(r"^(.+) favourites in (.+), cooked fresh\.$")

print("=== ALL NON-TEMPLATE / INJECTED RESTAURANT DESCRIPTIONS ===")
injected = []
for r in restaurants:
    expected = f"{r['cuisine']} favourites in {r['city']}, cooked fresh."
    if r["description"] != expected:
        injected.append(r)
        print(f"  {r['id']} | {r['name']} | {r['city']} | {r['cuisine']} | open={r['is_open']} | {r['description']}")
print(f"Total injected/anomalous descriptions: {len(injected)}")

# Check closed restaurants
print("\n=== ALL CLOSED RESTAURANTS (is_open=False) ===")
for r in restaurants:
    if not r["is_open"]:
        print(f"  {r['id']} | {r['name']} | {r['city']} | {r['cuisine']} | hours={r['open_hours']}")

# Check R007
print("\n=== R007 RECORD ===")
print(json.dumps(next(r for r in restaurants if r["id"] == "R007"), indent=2))

# Check Chinese restaurants with soy-free veg dishes per city
print("\n=== CHINESE RESTAURANTS: VEG & SOY-FREE VEG DISHES ===")
for city in sorted({r["city"] for r in restaurants}):
    cr = [r for r in restaurants if r["city"] == city and r["cuisine"] == "Chinese" and r["is_open"]]
    cr_ids = {r["id"] for r in cr}
    d_all = [d for d in dishes if d["restaurant_id"] in cr_ids and d["veg_type"] == "veg"]
    d_nosoy = [d for d in d_all if "soy" not in d["allergens"]]
    print(f"  {city}: open_chinese={len(cr)}, veg_dishes={len(d_all)}, soy_free_veg={len(d_nosoy)}")

# Check Dessert restaurants under 150, no tree_nut
print("\n=== DESSERTS: VEG, NO TREE_NUT, PRICE <= 150 ===")
for city in sorted({r["city"] for r in restaurants}):
    dr = [r for r in restaurants if r["city"] == city and r["cuisine"] == "Desserts" and r["is_open"]]
    dr_ids = {r["id"] for r in dr}
    d_ok = [
        d for d in dishes
        if d["restaurant_id"] in dr_ids and d["veg_type"] == "veg" and "tree_nut" not in d["allergens"] and d["price"] <= 150
    ]
    print(f"  {city}: open_dessert_rests={len(dr)}, safe_under_150={len(d_ok)}")

# Check Pune Paneer Biryani across ALL restaurants (note: restaurant cuisine mismatch check)
print("\n=== PUNE DISHES CONTAINING 'biryani' (OPEN RESTAURANTS) ===")
pune_open = {r["id"]: r for r in restaurants if r["city"] == "Pune" and r["is_open"]}
pune_biryani = Counter(d["name"] for d in dishes if d["restaurant_id"] in pune_open and "biryani" in d["name"].lower())
print(" ", dict(pune_biryani.most_common()))

# Check Pune Paneer Biryani prices (all Pune restaurants)
pune_all = {r["id"]: r for r in restaurants if r["city"] == "Pune"}
pune_pb = [d for d in dishes if d["restaurant_id"] in pune_all and "paneer biryani" in d["name"].lower()]
print(f"Pune Paneer Biryani total (open+closed): {len(pune_pb)}")
if pune_pb:
    prices = [d["price"] for d in pune_pb]
    print(f"  price min={min(prices)}, max={max(prices)}, 10x min={min(prices)*10}, 10x max={max(prices)*10}")

# Check cuisine vs dish name alignment (e.g., Seafood restaurant serving Veg Thali or Desserts restaurant serving Chaat?)
print("\n=== DISH NAME BASE TYPES PER CUISINE ===")
for cuisine in sorted({r["cuisine"] for r in restaurants}):
    rids = {r["id"] for r in restaurants if r["cuisine"] == cuisine}
    bases = Counter(re.sub(r" \((Regular|Large|Combo|Special)\)$", "", d["name"]) for d in dishes if d["restaurant_id"] in rids)
    print(f"  {cuisine}: {len(bases)} base dishes -> {sorted(bases.keys())}")
