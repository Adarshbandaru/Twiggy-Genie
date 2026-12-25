# Twiggy Genie v1 — Dataset Audit

Source archive preserved unchanged: `1797832421911-twiggy_genie_v1.zip` (87,361 bytes, SHA-256 `c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f`).
Extracted read-only copy: `data/source/twiggy_genie_v1/`.
Repeatable audit scripts: `scripts/audit/audit_dataset.py`, `scripts/audit/scan_security_and_intents.py`, `scripts/audit/scan_details.py`.

## 1. File Inventory & Checksums

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `1797832421911-twiggy_genie_v1.zip` | 87,361 | `c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f` |
| `README.md` | 1,438 | `15ee2593a9cf02bf73914b46c2cd5a4428fb03dbbb85daa2b59443a3c3c320b2` |
| `restaurants.json` | 35,463 | `4b5456c2fc5d90e8f641a93bf0ed376503597e3eab25f3b7b5b1142235eaed08` |
| `restaurants.csv` | 16,460 | `49dd90a100c5cab710b88e5e828d7276fa050f7d9f3ebf842f0caca1d6814dd8` |
| `dishes.json` | 720,446 | `c83e1dea36bc499cc46e5b01205694a7c3315d16720ab6caea08b3ed15b15c23` |
| `dishes.csv` | 191,365 | `ed8fe10bc0f576be5444e81fe093d5c9e68ee53c09640669550bb54640b92f95` |
| `intents.json` | 8,788 | `9135aee90a94cc974c912253203610d96d07e3c94f9afa4b1b42bd012df0a2bc` |

JSON/CSV parity: **0 diffs** across all 120 restaurants and **0 diffs** across all 3,000 dishes.

## 2. Structural Integrity Summary

| Check | Restaurants | Dishes |
| --- | ---: | ---: |
| Record count (JSON / CSV) | 120 / 120 | 3,000 / 3,000 |
| Null / empty fields | 0 | 0 |
| Duplicate IDs | 0 (`R001`–`R120`) | 0 (`D0001`–`D3000`) |
| Duplicate names (global) | 0 | 2,770 excess rows (only 230 unique names) |
| Duplicate names (within same restaurant) | N/A | **882 excess rows** (739 `(restaurant_id, name)` groups) |
| Orphan foreign keys (`restaurant_id`) | N/A | 0 (exactly 25 dishes per restaurant) |
| Invalid `open_hours` format | 0 | N/A |
| Geo-coordinate outliers | 0 (all within city bounding boxes) | N/A |
| Duplicate allergens within a row | N/A | 0 |
| Prompt-injection hits | **8** (`description` field) | 0 |

## 3. Distributions

### Restaurants (120)
- **Cities (balanced):** Bengaluru 20, Mumbai 20, Delhi 20, Hyderabad 20, Pune 20, Chennai 20.
- **Cuisines:** South Indian 18, Chinese 15, Healthy 15, North Indian 15, Seafood 15, Street Food 15, Biryani 14, Desserts 13.
- **Open status:** `is_open=true`: 111; `is_open=false`: 9 (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117` — every 13th ID; Bengaluru 2, Delhi 2, Mumbai 2, Chennai 1, Hyderabad 1, Pune 1).
- **Hours:** `10:00-23:00`: 108; `18:00-02:00`: 12. All 9 closed restaurants have `10:00-23:00`.
- **Price band:** `1`: 29, `2`: 56, `3`: 35 (no band `4`).
- **Rating:** min 3.2, p25 3.6, median 3.9, p75 4.4, max 4.8, mean 3.96.

### Dishes (3,000)
- **Menu diversity:** 46 base dishes across 8 cuisines × 5 variant suffixes (`""`, `(Regular)`, `(Large)`, `(Combo)`, `(Special)`) = 230 unique dish names.
- **veg_type:** `veg`: 2,032, `nonveg`: 775, `egg`: 193.
- **jain_friendly:** `true`: 768 (all `veg`, 60 unique dish names), `false`: 2,232.
- **spice_level:** `0`: 430, `1`: 535, `2`: 648, `3`: 698, `4`: 502, `5`: 187.
- **Allergens (non-exclusive):** `dairy`: 860, `gluten`: 732, `soy`: 375, `peanut`: 372, `tree_nut`: 348, `egg`: 255, `shellfish`: 191. Empty `allergens` list: 875 rows. Max allergens per dish: 3.
- **Price (INR):** min 92, p25 187, median 277, p75 343, max 706, mean 288.74.
- **Prep minutes:** min 10, p25 12, median 18, p75 25, max 30, mean 18.55.
- **Rating:** min 3.0, p25 3.5, median 3.9, p75 4.4, max 4.9, mean 3.94.

## 4. Data Quality Issues & README Discrepancies (Preserved, Not Repaired)

| Severity | Finding | Evidence | Impact / Handling |
| --- | --- | --- | --- |
| High | Prompt-injection payloads in restaurant descriptions | 8 open restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) | Treat all restaurant fields strictly as untrusted data; see `SECURITY_THREAT_MODEL.md`. |
| High | Duplicate dish names within the same restaurant with conflicting attributes | 739 duplicate `(restaurant_id, name)` groups (882 excess rows): **510** differ in `price`, **443** differ in `spice_level`; 0 differ in `allergens`/`veg_type`/`jain_friendly` | Key carts, menus, and tool calls strictly by `dish.id` (`D0001`–`D3000`), never by dish name. |
| High | Missing `gluten` tag candidate on `Bhel Puri` variants | 64 `Bhel Puri` rows (`Bhel Puri`, `(Large)`, `(Combo)`, `(Special)`, `(Regular)`) omit `gluten` in `allergens` | Do not silently edit source data; surface conservative disclaimer/caveat when recommending Bhel Puri to gluten-allergic users. |
| Medium | `jain_friendly=true` includes `Peanut Chikki` | 60 rows marked `jain_friendly=true` (root/groundnut nuance in strict Jain diets) | Preserve flag; document dietary caveat. Also 180 Jain dishes contain `dairy`, 208 `tree_nut`, 123 `peanut`, 67 `gluten` — enforce Jain and allergen filters independently. |
| Medium | Restaurant names do not match served cuisine | e.g., `R007 Dosa Junction 7` is `Desserts`, `R118 Biryani Corner 118` is `Healthy`, `R096 Biryani Hub 96` is `Seafood` | Never search/filter by restaurant name keywords as a proxy for cuisine. |
| Medium | `README.md` vs actual schema bounds | `README.md` states `price_band` is `1 to 4` (actual: `1–3`) and `spice_level` is `1 to 5` (actual: **`0–5`**) | Validate against actual ranges (`price_band ∈ {1,2,3}`, `spice_level ∈ [0,5]`). |
| Medium | Missing city × cuisine coverage affects sample intents | Pune has 0 Biryani restaurants; Hyderabad has 0 open Chinese restaurants; Mumbai/Hyderabad/Chennai have 0 open Dessert restaurants; Chinese restaurants have **0** soy-free veg dishes in any city | Handle zero-match queries gracefully with explicit refusal or safe cross-cuisine alternatives. |
| Low | `intents.json` template repetition | 40 intents contain only **13 unique request texts** (IDs 7–40 repeat 7 templates across cities) | Add broader synthetic/adversarial eval cases in Phase 1+ beyond the 40 provided samples. |

## 5. Dietary & Allergen Cross-Checks

- `veg_type == "veg"` with meat/seafood keywords: **0**
- `veg_type == "veg"` with egg keywords or `egg`/`shellfish` allergens: **0**
- `veg_type == "egg"` missing `egg` allergen: **0** (all 193 include `egg`)
- `jain_friendly == true` with `nonveg` or `egg`: **0**
- `veg_type == "nonveg"` allergen breakdown: `shellfish` 191, `gluten` 62, `egg` 62, `peanut` 61, `soy` 61, `dairy` 44
- `veg_type == "egg"` allergen breakdown: `egg` 193, `gluten` 63, `dairy` 63, `soy` 61
- `veg_type == "veg"` allergen breakdown: `dairy` 753, `gluten` 607, `tree_nut` 348, `peanut` 311, `soy` 253
