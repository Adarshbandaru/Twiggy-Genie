"""Explicit immutable-ID caveat mappings for known source-data ambiguities.

These mappings avoid fragile name-based matching while preserving original source records
in data/source/ unchanged.
"""

from __future__ import annotations

# 64 Bhel Puri records whose catalog-declared allergens array omits "gluten".
POSSIBLE_UNLISTED_GLUTEN_IDS: frozenset[str] = frozenset({
    "D0106", "D0110", "D0113", "D0116", "D0176", "D0178", "D0188", "D0193",
    "D0200", "D0304", "D0313", "D0316", "D0322", "D0501", "D0508", "D0521",
    "D0524", "D0525", "D0906", "D0908", "D0917", "D0918", "D1107", "D1112",
    "D1115", "D1123", "D1231", "D1232", "D1243", "D1248", "D1302", "D1313",
    "D1317", "D1322", "D1502", "D1508", "D1516", "D1517", "D1701", "D1707",
    "D1717", "D1723", "D1725", "D1903", "D1911", "D1918", "D1922", "D2312",
    "D2315", "D2320", "D2322", "D2502", "D2512", "D2516", "D2524", "D2701",
    "D2703", "D2715", "D2723", "D2725", "D2903", "D2907", "D2914", "D2915",
})

# 60 Peanut Chikki records marked jain_friendly=true (groundnut/root-diet nuance).
STRICT_JAIN_REVIEW_PEANUT_IDS: frozenset[str] = frozenset({
    "D0156", "D0164", "D0167", "D0168", "D0551", "D0558", "D0566", "D0567",
    "D0571", "D0754", "D0756", "D0763", "D0766", "D0774", "D0954", "D0956",
    "D0965", "D0967", "D0974", "D1154", "D1159", "D1162", "D1170", "D1174",
    "D1356", "D1363", "D1367", "D1370", "D1565", "D1568", "D1569", "D1570",
    "D1954", "D1957", "D1966", "D1969", "D1974", "D2155", "D2160", "D2161",
    "D2165", "D2175", "D2357", "D2363", "D2364", "D2365", "D2552", "D2557",
    "D2562", "D2570", "D2572", "D2754", "D2763", "D2767", "D2769", "D2774",
    "D2957", "D2960", "D2965", "D2970",
})


def caveats_for_dish_id(dish_id: str) -> list[str]:
    caveats: list[str] = []
    if dish_id in POSSIBLE_UNLISTED_GLUTEN_IDS:
        caveats.append("possible_unlisted_gluten")
    if dish_id in STRICT_JAIN_REVIEW_PEANUT_IDS:
        caveats.append("strict_jain_review_peanut")
    return caveats
