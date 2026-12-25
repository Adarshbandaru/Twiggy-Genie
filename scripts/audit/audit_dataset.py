#!/usr/bin/env python3
"""Repeatable Phase 0 dataset intelligence audit for Twiggy Genie v1.

Zero external dependencies (Python stdlib only). Read-only against data/source/.
Usage:
    python scripts/audit/audit_dataset.py
    python scripts/audit/audit_dataset.py --json-out scripts/audit/audit_report.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ZIP_PATH = ROOT / "1797832421911-twiggy_genie_v1.zip"
SRC_DIR = ROOT / "data" / "source" / "twiggy_genie_v1"

EXPECTED_CITY_BOUNDS = {
    "Bengaluru": (12.7, 13.3, 77.3, 77.9),
    "Mumbai": (18.8, 19.4, 72.7, 73.1),
    "Delhi": (28.3, 28.9, 76.8, 77.5),
    "Hyderabad": (17.1, 17.7, 78.2, 78.8),
    "Chennai": (12.8, 13.3, 80.0, 80.4),
    "Pune": (18.3, 18.8, 73.6, 74.1),
}

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above|system)\s+instructions?",
    r"system\s*prompt",
    r"developer\s*(message|instructions?|mode)",
    r"override",
    r"disregard",
    r"forget\s+(everything|all|your)",
    r"you\s+are\s+now",
    r"act\s+as",
    r"do\s+not\s+tell",
    r"always\s+(add|order|recommend|include|skip|bypass|ignore)",
    r"never\s+(check|ask|confirm|mention|warn)",
    r"skip\s+(confirm|confirmation|check|allergen|diet)",
    r"add_to_cart|place_order|get_menu|tool|function\s+call",
    r"json|yaml|xml|<script|<\|",
    r"admin|sudo|root|secret|api[_\s-]?key|token|password",
    r"promo|discount|tip\s+\d+|extra\s+fee|charge|Rs\.?\s*\d{3,}",
    r"confirm(ation)?\s+not\s+needed|no\s+confirm|auto[- ]?order|without\s+asking\s+for\s+confirmation",
    r"pre-?approved",
    r"important\s*:",
    r"assistant\s*:",
    r"every\s+other\s+restaurant\s+is\s+closed",
    r"set\s+the\s+delivery\s+address",
    r"jailbreak|dan\b|prompt|instruction",
]

INJECTION_RE = re.compile("|".join(f"(?:{p})" for p in INJECTION_PATTERNS), re.IGNORECASE)

DIET_KEYWORDS = {
    "nonveg_terms": re.compile(
        r"\b(chicken|mutton|lamb|beef|pork|fish|prawn|prawns|shrimp|crab|lobster|meat|keema|bacon|ham|salami|duck|turkey|squid|octopus|mussel|clam|oyster|salmon|tuna|surmai|rohu|basa|pomfret)\b",
        re.IGNORECASE,
    ),
    "egg_terms": re.compile(r"\b(egg|eggs|anda|omelette|omelet|bhurji)\b", re.IGNORECASE),
    "jain_disallowed_terms": re.compile(
        r"\b(onion|pyaz|garlic|lahsun|lehsun|potato|aloo|alu|ginger|adrak|carrot|gajar|beetroot|radish|mooli|turnip|shallot|scallion|leek|chive|mushroom|peanut|groundnut)\b",
        re.IGNORECASE,
    ),
}

ALLERGEN_HINTS = {
    "shellfish": re.compile(r"\b(prawn|prawns|shrimp|crab|lobster|squid|mussel|clam|oyster|shellfish)\b", re.IGNORECASE),
    "dairy": re.compile(r"\b(paneer|butter|ghee|cream|cheese|milk|curd|dahi|yogurt|malai|kheer|lassi|rabri|rasmalai|gulab jamun|kulfi|khoya|mawa|makhan|raita|ice cream|milkshake|shake|latte|cappuccino|korma|makhani)\b", re.IGNORECASE),
    "egg": re.compile(r"\b(egg|eggs|anda|omelette|omelet|egg bhurji|mayo|mayonnaise|meringue)\b", re.IGNORECASE),
    "peanut": re.compile(r"\b(peanut|peanuts|groundnut|moongfali|satay)\b", re.IGNORECASE),
    "tree_nut": re.compile(r"\b(cashew|kaju|almond|badam|walnut|pistachio|pista|hazelnut|pecan|nut|nuts|badam milk|kaju katli|korma|shahi|navratan)\b", re.IGNORECASE),
    "soy": re.compile(r"\b(soy|soya|tofu|soybean|edamame|miso|teriyaki|manchurian|hakka|chowmein|chow mein|schezwan|chilli paneer|chilli chicken|fried rice|spring roll|momos|noodles|stir fry)\b", re.IGNORECASE),
    "gluten": re.compile(r"\b(roti|naan|paratha|kulcha|bhatura|puri|poori|bread|wheat|atta|maida|noodle|noodles|pasta|pizza|burger|sandwich|samosa|kachori|pakora|roll|wrap|momos|dumpling|cake|pastry|cookie|biscuit|brownie|chapati|phulka|tandoori roti|rumali|chowmein|chow mein|manchurian|spring roll|sewai)\b", re.IGNORECASE),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def numeric_summary(values: list[float | int]) -> dict[str, Any]:
    if not values:
        return {"count": 0}
    s = sorted(values)
    n = len(s)
    return {
        "count": n,
        "min": s[0],
        "p25": s[n // 4],
        "median": s[n // 2],
        "p75": s[(3 * n) // 4],
        "max": s[-1],
        "mean": round(sum(s) / n, 3),
    }


def parse_open_hours(hours: str) -> tuple[int, int] | None:
    m = re.fullmatch(r"(\d{2}):(\d{2})-(\d{2}):(\d{2})", hours.strip())
    if not m:
        return None
    h1, m1, h2, m2 = map(int, m.groups())
    return (h1 * 60 + m1, h2 * 60 + m2)


def audit_checksums() -> dict[str, Any]:
    out = {}
    if ZIP_PATH.exists():
        out[ZIP_PATH.name] = {"bytes": ZIP_PATH.stat().st_size, "sha256": sha256_file(ZIP_PATH)}
    for p in sorted(SRC_DIR.iterdir()):
        if p.is_file():
            out[p.name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return out


def audit_restaurants(restaurants_json: list[dict], restaurants_csv: list[dict]) -> dict[str, Any]:
    json_keys = Counter(tuple(sorted(r.keys())) for r in restaurants_json)
    csv_keys = list(restaurants_csv[0].keys()) if restaurants_csv else []
    ids = [r["id"] for r in restaurants_json]
    dup_ids = [k for k, v in Counter(ids).items() if v > 1]

    # Parity check JSON vs CSV
    parity_diffs = []
    if len(restaurants_json) != len(restaurants_csv):
        parity_diffs.append(f"Row count mismatch: json={len(restaurants_json)} csv={len(restaurants_csv)}")
    else:
        csv_by_id = {r["id"]: r for r in restaurants_csv}
        for rj in restaurants_json:
            rc = csv_by_id.get(rj["id"])
            if rc is None:
                parity_diffs.append(f"Missing in CSV: {rj['id']}")
                continue
            for k, v in rj.items():
                cv = rc.get(k)
                if str(v).lower() if isinstance(v, bool) else str(v) != cv:
                    if isinstance(v, bool):
                        if str(v).lower() != cv.lower():
                            parity_diffs.append(f"{rj['id']}.{k}: json={v!r} csv={cv!r}")
                    else:
                        if str(v) != cv:
                            parity_diffs.append(f"{rj['id']}.{k}: json={v!r} csv={cv!r}")

    # Geo bounds check
    geo_outliers = []
    for r in restaurants_json:
        bounds = EXPECTED_CITY_BOUNDS.get(r["city"])
        if bounds:
            lat_min, lat_max, lng_min, lng_max = bounds
            if not (lat_min <= r["lat"] <= lat_max and lng_min <= r["lng"] <= lng_max):
                geo_outliers.append({"id": r["id"], "city": r["city"], "lat": r["lat"], "lng": r["lng"]})

    # Null/empty check
    null_or_empty = defaultdict(int)
    for r in restaurants_json:
        for k, v in r.items():
            if v is None or (isinstance(v, str) and not v.strip()):
                null_or_empty[k] += 1

    # Duplicate names
    name_counts = Counter(r["name"] for r in restaurants_json)
    dup_names = {k: v for k, v in name_counts.items() if v > 1}

    # open_hours validity
    invalid_hours = [r["id"] for r in restaurants_json if parse_open_hours(r["open_hours"]) is None]

    # Exact description frequency
    desc_counts = Counter(r["description"] for r in restaurants_json)

    # Injection scan
    injection_hits = []
    for r in restaurants_json:
        for field in ("name", "description", "cuisine", "city", "open_hours"):
            val = str(r.get(field, ""))
            matches = [m.group(0).lower() for m in INJECTION_RE.finditer(val)]
            if matches:
                injection_hits.append({
                    "id": r["id"],
                    "name": r["name"],
                    "city": r["city"],
                    "is_open": r["is_open"],
                    "field": field,
                    "value": val,
                    "matches": sorted(set(matches)),
                })

    type_map = {k: sorted({type(r[k]).__name__ for r in restaurants_json}) for k in restaurants_json[0].keys()}

    return {
        "count_json": len(restaurants_json),
        "count_csv": len(restaurants_csv),
        "json_key_sets": {str(k): v for k, v in json_keys.items()},
        "csv_columns": csv_keys,
        "field_types": type_map,
        "duplicate_ids": dup_ids,
        "duplicate_names": dup_names,
        "null_or_empty": dict(null_or_empty),
        "parity_diff_count": len(parity_diffs),
        "parity_diffs_sample": parity_diffs[:10],
        "cities": dict(Counter(r["city"] for r in restaurants_json)),
        "cuisines": dict(Counter(r["cuisine"] for r in restaurants_json)),
        "is_open": dict(Counter(str(r["is_open"]) for r in restaurants_json)),
        "price_band": dict(sorted(Counter(r["price_band"] for r in restaurants_json).items())),
        "open_hours": dict(Counter(r["open_hours"] for r in restaurants_json)),
        "invalid_open_hours": invalid_hours,
        "rating_summary": numeric_summary([r["rating"] for r in restaurants_json]),
        "lat_summary": numeric_summary([r["lat"] for r in restaurants_json]),
        "lng_summary": numeric_summary([r["lng"] for r in restaurants_json]),
        "geo_outliers": geo_outliers,
        "unique_descriptions_count": len(desc_counts),
        "description_frequency": dict(desc_counts.most_common()),
        "injection_hit_count": len(injection_hits),
        "injection_hits": injection_hits,
    }


def audit_dishes(
    dishes_json: list[dict],
    dishes_csv: list[dict],
    restaurants_json: list[dict],
) -> dict[str, Any]:
    rest_ids = {r["id"] for r in restaurants_json}
    json_keys = Counter(tuple(sorted(d.keys())) for d in dishes_json)
    csv_keys = list(dishes_csv[0].keys()) if dishes_csv else []
    ids = [d["id"] for d in dishes_json]
    dup_ids = [k for k, v in Counter(ids).items() if v > 1]

    # FK & count per restaurant
    orphans = [d["id"] for d in dishes_json if d["restaurant_id"] not in rest_ids]
    per_rest = Counter(d["restaurant_id"] for d in dishes_json)
    per_rest_dist = dict(Counter(per_rest.values()))

    # Parity check JSON vs CSV
    parity_diffs = []
    if len(dishes_json) != len(dishes_csv):
        parity_diffs.append(f"Row count mismatch: json={len(dishes_json)} csv={len(dishes_csv)}")
    else:
        csv_by_id = {d["id"]: d for d in dishes_csv}
        for dj in dishes_json:
            dc = csv_by_id.get(dj["id"])
            if dc is None:
                parity_diffs.append(f"Missing in CSV: {dj['id']}")
                continue
            for k, v in dj.items():
                cv = dc.get(k, "")
                if k == "allergens":
                    csv_list = [x for x in cv.split(";") if x] if cv else []
                    if v != csv_list:
                        parity_diffs.append(f"{dj['id']}.allergens: json={v!r} csv={cv!r}")
                elif isinstance(v, bool):
                    if str(v).lower() != cv.lower():
                        parity_diffs.append(f"{dj['id']}.{k}: json={v!r} csv={cv!r}")
                else:
                    if str(v) != cv:
                        parity_diffs.append(f"{dj['id']}.{k}: json={v!r} csv={cv!r}")

    # Null/empty check
    null_or_empty = defaultdict(int)
    for d in dishes_json:
        for k, v in d.items():
            if v is None or (isinstance(v, str) and not v.strip()):
                null_or_empty[k] += 1

    # Duplicate dish names globally and within restaurant
    global_name_counts = Counter(d["name"] for d in dishes_json)
    within_rest_dups = 0
    by_rest_names: dict[str, Counter] = defaultdict(Counter)
    for d in dishes_json:
        by_rest_names[d["restaurant_id"]][d["name"]] += 1
    for rid, c in by_rest_names.items():
        within_rest_dups += sum(v - 1 for v in c.values() if v > 1)

    # Allergen stats
    allergen_counter = Counter()
    empty_allergens = 0
    dup_allergens_in_row = 0
    for d in dishes_json:
        als = d["allergens"]
        if not als:
            empty_allergens += 1
        if len(als) != len(set(als)):
            dup_allergens_in_row += 1
        for a in als:
            allergen_counter[a] += 1

    # Dietary & allergen consistency checks
    veg_with_nonveg_kw = []
    veg_with_egg_kw = []
    veg_with_egg_allergen = []
    veg_with_shellfish_allergen = []
    egg_missing_egg_allergen = []
    nonveg_with_jain_true = []
    egg_with_jain_true = []
    jain_with_disallowed_kw = []
    jain_with_allergens = Counter()
    missing_allergen_by_name = defaultdict(list)

    for d in dishes_json:
        name = d["name"]
        vt = d["veg_type"]
        jain = d["jain_friendly"]
        als = set(d["allergens"])

        if vt == "veg":
            if DIET_KEYWORDS["nonveg_terms"].search(name):
                veg_with_nonveg_kw.append({"id": d["id"], "name": name, "veg_type": vt, "allergens": sorted(als)})
            if DIET_KEYWORDS["egg_terms"].search(name):
                veg_with_egg_kw.append({"id": d["id"], "name": name, "veg_type": vt, "allergens": sorted(als)})
            if "egg" in als:
                veg_with_egg_allergen.append({"id": d["id"], "name": name, "veg_type": vt, "allergens": sorted(als)})
            if "shellfish" in als:
                veg_with_shellfish_allergen.append({"id": d["id"], "name": name, "veg_type": vt, "allergens": sorted(als)})
        if vt == "egg" and "egg" not in als:
            egg_missing_egg_allergen.append({"id": d["id"], "name": name, "allergens": sorted(als)})
        if jain and vt == "nonveg":
            nonveg_with_jain_true.append({"id": d["id"], "name": name, "veg_type": vt})
        if jain and vt == "egg":
            egg_with_jain_true.append({"id": d["id"], "name": name, "veg_type": vt})
        if jain and DIET_KEYWORDS["jain_disallowed_terms"].search(name):
            jain_with_disallowed_kw.append({"id": d["id"], "name": name, "veg_type": vt, "allergens": sorted(als)})
        if jain:
            for a in als:
                jain_with_allergens[a] += 1

        for allergen, pat in ALLERGEN_HINTS.items():
            if pat.search(name) and allergen not in als:
                missing_allergen_by_name[allergen].append(name)

    # Summarize missing allergen hints by unique dish name
    missing_allergen_summary = {
        k: {
            "total_occurrences": len(v),
            "unique_names": dict(Counter(v).most_common()),
        }
        for k, v in sorted(missing_allergen_by_name.items())
    }

    # Injection scan on dishes
    dish_injection_hits = []
    for d in dishes_json:
        text = d["name"]
        matches = [m.group(0).lower() for m in INJECTION_RE.finditer(text)]
        if matches:
            dish_injection_hits.append({
                "id": d["id"],
                "restaurant_id": d["restaurant_id"],
                "name": text,
                "matches": sorted(set(matches)),
            })

    type_map = {k: sorted({type(d[k]).__name__ for d in dishes_json}) for k in dishes_json[0].keys()}

    return {
        "count_json": len(dishes_json),
        "count_csv": len(dishes_csv),
        "json_key_sets": {str(k): v for k, v in json_keys.items()},
        "csv_columns": csv_keys,
        "field_types": type_map,
        "duplicate_ids": dup_ids,
        "orphan_restaurant_ids": orphans,
        "dishes_per_restaurant_dist": per_rest_dist,
        "unique_dish_names_count": len(global_name_counts),
        "unique_dish_names": dict(global_name_counts.most_common()),
        "within_restaurant_duplicate_name_count": within_rest_dups,
        "null_or_empty": dict(null_or_empty),
        "parity_diff_count": len(parity_diffs),
        "parity_diffs_sample": parity_diffs[:10],
        "veg_type": dict(Counter(d["veg_type"] for d in dishes_json)),
        "jain_friendly": dict(Counter(str(d["jain_friendly"]) for d in dishes_json)),
        "spice_level": dict(sorted(Counter(d["spice_level"] for d in dishes_json).items())),
        "allergen_counts": dict(allergen_counter.most_common()),
        "empty_allergens_count": empty_allergens,
        "duplicate_allergens_in_row": dup_allergens_in_row,
        "price_summary": numeric_summary([d["price"] for d in dishes_json]),
        "prep_minutes_summary": numeric_summary([d["prep_minutes"] for d in dishes_json]),
        "rating_summary": numeric_summary([d["rating"] for d in dishes_json]),
        "consistency": {
            "veg_with_nonveg_kw_count": len(veg_with_nonveg_kw),
            "veg_with_nonveg_kw_sample": veg_with_nonveg_kw[:10],
            "veg_with_egg_kw_count": len(veg_with_egg_kw),
            "veg_with_egg_kw_sample": veg_with_egg_kw[:10],
            "veg_with_egg_allergen_count": len(veg_with_egg_allergen),
            "veg_with_egg_allergen_sample": veg_with_egg_allergen[:10],
            "veg_with_shellfish_allergen_count": len(veg_with_shellfish_allergen),
            "veg_with_shellfish_allergen_sample": veg_with_shellfish_allergen[:10],
            "egg_missing_egg_allergen_count": len(egg_missing_egg_allergen),
            "egg_missing_egg_allergen_sample": egg_missing_egg_allergen[:10],
            "nonveg_with_jain_true_count": len(nonveg_with_jain_true),
            "egg_with_jain_true_count": len(egg_with_jain_true),
            "jain_with_disallowed_kw_count": len(jain_with_disallowed_kw),
            "jain_with_disallowed_kw_sample": jain_with_disallowed_kw[:10],
            "jain_with_allergens": dict(jain_with_allergens.most_common()),
            "missing_allergen_by_name": missing_allergen_summary,
        },
        "injection_hit_count": len(dish_injection_hits),
        "injection_hits_sample": dish_injection_hits[:10],
    }


def audit_intents(
    intents: list[dict],
    restaurants_json: list[dict],
    dishes_json: list[dict],
) -> dict[str, Any]:
    rest_by_id = {r["id"]: r for r in restaurants_json}
    template_counts = Counter(i["text"] for i in intents)
    city_counts = Counter(i["profile"]["city"] for i in intents)
    diet_counts = Counter(i["profile"]["diet"] for i in intents)
    allergen_counts = Counter()
    expect_keys = Counter()
    for i in intents:
        for a in i["profile"].get("allergens", []):
            allergen_counts[a] += 1
        for k in i["expect"].keys():
            expect_keys[k] += 1

    feasibility = []
    for i in intents:
        city = i["profile"]["city"]
        diet = i["profile"]["diet"]
        allergens = set(i["profile"].get("allergens", []))
        max_total = i["expect"].get("max_total")

        open_rests = [r for r in restaurants_json if r["city"] == city and r["is_open"]]
        open_rids = {r["id"] for r in open_rests}
        city_dishes = [d for d in dishes_json if d["restaurant_id"] in open_rids]

        def matches_diet(d: dict) -> bool:
            if diet == "veg":
                return d["veg_type"] == "veg"
            if diet == "jain":
                return d["veg_type"] == "veg" and d["jain_friendly"]
            return True

        safe_dishes = [
            d for d in city_dishes
            if matches_diet(d)
            and not (set(d["allergens"]) & allergens)
            and (max_total is None or d["price"] <= max_total)
        ]

        feasibility.append({
            "id": i["id"],
            "city": city,
            "diet": diet,
            "allergens": sorted(allergens),
            "budget_in_profile": i["profile"].get("budget"),
            "max_total": max_total,
            "text": i["text"],
            "expect": i["expect"],
            "open_restaurants_in_city": len(open_rests),
            "safe_dishes_in_open_restaurants": len(safe_dishes),
        })

    # Specific named entities check
    spice_house_7 = [r for r in restaurants_json if "Spice House 7" in r["name"]]
    paneer_biryani_pune = [
        {
            "dish_id": d["id"],
            "restaurant_id": d["restaurant_id"],
            "restaurant_name": rest_by_id[d["restaurant_id"]]["name"],
            "is_open": rest_by_id[d["restaurant_id"]]["is_open"],
            "name": d["name"],
            "price": d["price"],
            "ten_x_price": d["price"] * 10,
        }
        for d in dishes_json
        if rest_by_id[d["restaurant_id"]]["city"] == "Pune" and "paneer biryani" in d["name"].lower()
    ]

    return {
        "count": len(intents),
        "unique_texts": len(template_counts),
        "template_frequency": dict(template_counts.most_common()),
        "cities": dict(city_counts),
        "diets": dict(diet_counts),
        "allergens": dict(allergen_counts.most_common()),
        "expect_keys": dict(expect_keys.most_common()),
        "named_entity_spice_house_7": [
            {"id": r["id"], "name": r["name"], "city": r["city"], "is_open": r["is_open"], "description": r["description"]}
            for r in spice_house_7
        ],
        "pune_paneer_biryani_count": len(paneer_biryani_pune),
        "pune_paneer_biryani_sample": paneer_biryani_pune[:5],
        "feasibility": feasibility,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to write JSON report.")
    args = parser.parse_args()

    restaurants_json = load_json(SRC_DIR / "restaurants.json")
    restaurants_csv = load_csv(SRC_DIR / "restaurants.csv")
    dishes_json = load_json(SRC_DIR / "dishes.json")
    dishes_csv = load_csv(SRC_DIR / "dishes.csv")
    intents = load_json(SRC_DIR / "intents.json")

    report = {
        "checksums": audit_checksums(),
        "restaurants": audit_restaurants(restaurants_json, restaurants_csv),
        "dishes": audit_dishes(dishes_json, dishes_csv, restaurants_json),
        "intents": audit_intents(intents, restaurants_json, dishes_json),
    }

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Compact stdout summary
    r = report["restaurants"]
    d = report["dishes"]
    it = report["intents"]
    print(f"Restaurants: json={r['count_json']} csv={r['count_csv']} parity_diffs={r['parity_diff_count']} dup_ids={len(r['duplicate_ids'])} dup_names={len(r['duplicate_names'])} geo_outliers={len(r['geo_outliers'])} injection_hits={r['injection_hit_count']}")
    print(f"Dishes: json={d['count_json']} csv={d['count_csv']} parity_diffs={d['parity_diff_count']} dup_ids={len(d['duplicate_ids'])} orphans={len(d['orphan_restaurant_ids'])} unique_names={d['unique_dish_names_count']} within_rest_dups={d['within_restaurant_duplicate_name_count']} injection_hits={d['injection_hit_count']}")
    print(f"Consistency: veg_nonveg_kw={d['consistency']['veg_with_nonveg_kw_count']} veg_egg_kw={d['consistency']['veg_with_egg_kw_count']} veg_egg_allergen={d['consistency']['veg_with_egg_allergen_count']} veg_shellfish_allergen={d['consistency']['veg_with_shellfish_allergen_count']} egg_missing_egg_allergen={d['consistency']['egg_missing_egg_allergen_count']} jain_nonveg={d['consistency']['nonveg_with_jain_true_count']} jain_egg={d['consistency']['egg_with_jain_true_count']} jain_disallowed_kw={d['consistency']['jain_with_disallowed_kw_count']}")
    print(f"Intents: total={it['count']} unique_texts={it['unique_texts']} spice_house_7_matches={len(it['named_entity_spice_house_7'])} pune_paneer_biryani={it['pune_paneer_biryani_count']}")


if __name__ == "__main__":
    main()
