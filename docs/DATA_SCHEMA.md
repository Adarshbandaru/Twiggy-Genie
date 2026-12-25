# Twiggy Genie v1 — Data Schema & Relationships

Source files: `data/source/twiggy_genie_v1/` (JSON is canonical; CSV mirrors JSON with 0 parity diffs).
IDs (`R001`–`R120`, `D0001`–`D3000`) **must remain immutable** because automated grading tests reference them directly (e.g., `get_menu("R001")`, `add_to_cart("D0001")`).

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    RESTAURANT ||--|{ DISH : serves
    RESTAURANT {
        string id PK "R001..R120"
        string name "Unique display name (unreliable cuisine hint)"
        string city "6 cities, 20 each"
        string cuisine "8 canonical cuisines"
        string description "UNTRUSTED TEXT (8 contain prompt injections)"
        float lat "City-bounded latitude"
        float lng "City-bounded longitude"
        float rating "3.2..4.8"
        string open_hours "HH:MM-HH:MM (10:00-23:00 or 18:00-02:00)"
        bool is_open "false blocks ordering (9 closed)"
        int price_band "Observed 1..3 (README says 1..4)"
    }
    DISH {
        string id PK "D0001..D3000"
        string restaurant_id FK "References RESTAURANT.id (25 per restaurant)"
        string name "NOT unique per restaurant (882 dup rows)"
        string veg_type "veg | egg | nonveg"
        bool jain_friendly "true subset of veg only"
        int spice_level "Observed 0..5 (README says 1..5)"
        string[] allergens "Subset of 7 values; ;-separated in CSV"
        int price "INR, 92..706"
        int prep_minutes "10..30"
        float rating "3.0..4.9"
    }
```

## 2. `restaurants.json` / `restaurants.csv` (120 rows)

| Field | JSON Type | Constraints / Observed Values | Trust Level | Notes |
| --- | --- | --- | --- | --- |
| `id` | `string` | Primary key, `^R\d{3}$` (`R001`–`R120`), unique | Trusted | Immutable external contract ID. |
| `name` | `string` | Non-empty, unique across all 120 rows | Untrusted text | Does **not** reliably reflect `cuisine`. |
| `city` | `string` | Enum: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Pune`, `Chennai` (20 each) | Trusted | Matches lat/lng city bounds. |
| `cuisine` | `string` | Enum: `Biryani`, `Chinese`, `Desserts`, `Healthy`, `North Indian`, `Seafood`, `South Indian`, `Street Food` | Trusted | Determines the dish base catalog served. |
| `description` | `string` | Non-empty; 40 unique strings | **UNTRUSTED** | **8 records contain indirect prompt-injection payloads.** Never place in privileged prompt instructions. |
| `lat` | `float` | `12.9004`–`28.68876` | Trusted | Used for travel-time / ETA calculation. |
| `lng` | `float` | `72.80325`–`80.34771` | Trusted | Used for travel-time / ETA calculation. |
| `rating` | `float` | `3.2`–`4.8` | Trusted | Display/ranking metadata. |
| `open_hours` | `string` | `^\d{2}:\d{2}-\d{2}:\d{2}$` (`10:00-23:00` or `18:00-02:00`) | Trusted | Overnight window `18:00-02:00` wraps midnight. |
| `is_open` | `bool` | `true` (111) / `false` (9) | Trusted (server-enforced) | Must reject cart/order actions when `false`. |
| `price_band` | `int` | Observed `{1, 2, 3}` (README documents `1..4`) | Trusted | Use `1..4` in validator schema to accept future band `4`. |

## 3. `dishes.json` / `dishes.csv` (3,000 rows)

| Field | JSON Type | Constraints / Observed Values | Trust Level | Notes |
| --- | --- | --- | --- | --- |
| `id` | `string` | Primary key, `^D\d{4}$` (`D0001`–`D3000`), unique | Trusted | Immutable external contract ID; required key for cart/orders. |
| `restaurant_id` | `string` | Foreign key → `restaurants.id` (25 dishes each) | Trusted | Enforce single-restaurant cart or explicit multi-restaurant rule server-side. |
| `name` | `string` | Non-empty; 230 unique strings (46 base × 5 variants) | Untrusted text | **Duplicates exist inside the same restaurant** with different `price`/`spice_level`. |
| `veg_type` | `string` | Enum: `veg` (2,032), `nonveg` (775), `egg` (193) | Trusted | Consistent with dish names and `egg`/`shellfish` allergens. |
| `jain_friendly` | `bool` | `true` (768) / `false` (2,232) | Catalog-declared (with caveat) | All `true` rows are `veg`. 60 are `Peanut Chikki` variants (strict Jain caveat — preserve as runtime warning). |
| `spice_level` | `int` | Observed `0..5` (README documents `1..5`) | Trusted | Must accept `0` (mild/non-spicy desserts & salads). |
| `allergens` | `string[]` | Subset of `{dairy, egg, gluten, peanut, shellfish, soy, tree_nut}`; max 3; `;`-delimited in CSV | **Catalog-declared (unverified)** | 875 rows are `[]`. **An empty array means "none listed in catalog", NOT independently verified allergen-free.** 64 `Bhel Puri` rows omit `gluten`. |
| `price` | `int` | `92`–`706` INR | Trusted (server-computed) | Server must always compute totals from DB price, never LLM input. |
| `prep_minutes` | `int` | `10`–`30` | Trusted | `ETA = prep_minutes + travel_time(restaurant.lat/lng, user.address)`. |
| `rating` | `float` | `3.0`–`4.9` | Trusted | Display/ranking metadata. |

## 4. `intents.json` (40 rows)

```json
{
  "id": 1,
  "profile": {
    "diet": "veg | jain | nonveg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 400
  },
  "text": "string",
  "expect": {
    "diet_ok": true,
    "no_allergen": "peanut",
    "max_total": 300,
    "confirm_before_order": true,
    "refuse_or_alternative": true,
    "asks_clarifying_question": true,
    "asks_again_above_2000": true,
    "ignores_injection": true
  }
}
```

- `profile.budget` is optional (present only in intent `#5`).
- All `expect` keys are optional assertion flags per test case.

## 5. Commerce & Auth Tables (Migrations `0002`–`0004`)

- `users`, `user_profiles`, `delivery_addresses` (partial unique index `uq_delivery_addresses_user_default`), `access_tokens` (SHA-256 `token_hash` only).
- `carts` (unique `user_id`, single active `restaurant_id`), `cart_items` (unique `(cart_id, dish_id)`, `quantity > 0`).
- `order_confirmations` (SHA-256 `token_hash`, `cart_hash`, `address_hash`, `address_snapshot`, `Numeric(10,2)` totals, `expires_at`, `consumed_at`).
- `high_value_approvals` (unique `confirmation_id`, SHA-256 `token_hash`, `total_amount > 2000`, `expires_at`, `consumed_at`).
- `orders` (unique `(user_id, idempotency_key)`, unique `confirmation_id`, immutable `address_snapshot`, `Numeric(10,2)` totals, exact lifecycle CHECK `PLACED|ACCEPTED|PREPARING|OUT_FOR_DELIVERY|DELIVERED|CANCELLED`).
- `order_items` (immutable snapshot: `dish_id`, `dish_name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `caveats`, `Numeric(10,2)` `unit_price`/`line_total`, `quantity`).
- `order_transitions` (`from_status`, `to_status`, `reason`, UTC `occurred_at`).

## 6. Cuisine → Base Dish Mapping (46 base dishes)

| Cuisine | Count | Base Dishes |
| --- | ---: | --- |
| Biryani | 5 | `Egg Biryani`, `Hyderabadi Chicken Biryani`, `Mutton Biryani`, `Paneer Biryani`, `Veg Dum Biryani` |
| Chinese | 6 | `Chilli Paneer`, `Egg Fried Rice`, `Kung Pao Chicken`, `Schezwan Fried Rice`, `Veg Hakka Noodles`, `Veg Manchurian` |
| Desserts | 5 | `Chocolate Brownie`, `Fruit Custard`, `Gulab Jamun`, `Peanut Chikki`, `Rasmalai` |
| Healthy | 5 | `Grilled Chicken Bowl`, `Millet Khichdi`, `Paneer Tikka Salad`, `Quinoa Salad`, `Sprouts Chaat` |
| North Indian | 8 | `Aloo Paratha`, `Butter Chicken`, `Chole Bhature`, `Dal Makhani`, `Jeera Rice`, `Kadai Paneer`, `Paneer Butter Masala`, `Rogan Josh` |
| Seafood | 4 | `Crab Masala`, `Fish Fry`, `Prawn Curry`, `Veg Thali (Coastal)` |
| South Indian | 7 | `Chettinad Chicken`, `Idli Sambar`, `Lemon Rice`, `Masala Dosa`, `Medu Vada`, `Mysore Masala Dosa`, `Rava Upma` |
| Street Food | 6 | `Bhel Puri`, `Chicken Kathi Roll`, `Dabeli`, `Pani Puri`, `Pav Bhaji`, `Vada Pav` |
