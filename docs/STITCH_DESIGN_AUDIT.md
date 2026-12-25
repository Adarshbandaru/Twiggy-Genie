# Twiggy Genie — Stitch Design Audit

**Project:** Twiggy Genie UI/UX Design  
**Project ID:** `11918298817387768012`  
**Design System Instance:** `node_12668550438794656221` (*Twiggy Genie Editorial*)  
**Retrieval Method:** Official `StitchMCP` server (`get_project`, `list_screens`, `list_design_systems`, `get_screen`, `download_file`). Note: standalone `@google/stitch` CLI is not installed locally (`Get-Command stitch` returned empty; Node `v22.19.0`, npm `11.11.1`), so retrieval used the authenticated official Stitch MCP server directly with no `curl`, browser scraping, or manual downloads.

> **Screen ID Verification Note:** The requested ID for *Order Preview* (`node_2236634215543219122`, 19 digits) does not exist in the project. The verified matching ID in the project is **`node_223663421554321912`** (18 digits, title `"Order Preview"`). All other 7 IDs match verbatim.

## 1. Retrieval Status Table

| # | Screen | Verified Screen ID | Dimensions | Assets | Status |
|---|--------|--------------------|------------|--------|--------|
| 1 | Order Tracking | `node_7949502939420612814` | 1280 × 1024 | 0 images | Retrieved |
| 2 | Active Cart | `node_14130004243289065506` | 1280 × 1024 | 3 embedded photos | Retrieved |
| 3 | Order Preview | `node_223663421554321912` *(corrected from `...19122`)* | 1280 × 1024 | 0 images | Retrieved |
| 4 | Restaurant Menu (Burma Burma) | `node_14891113861537094864` | 1280 × 1024 | 3 embedded photos | Retrieved |
| 5 | High-Value Approval (>₹2,000) | `node_7472591301567097428` | 1280 × 1024 | 0 images | Retrieved |
| 6 | Welcome & Discovery | `node_6520403716604299043` | 1280 × 1149 | 3 embedded photos | Retrieved |
| 7 | Active Genie Conversation | `node_15685566407076421725` | 1280 × 1130 | 3 embedded photos | Retrieved |
| 8 | Restaurant Discovery & Comparison | `node_13584998354665118652` | 1280 × 1024 | 4 embedded photos | Retrieved |

## 2. Design System Tokens (*Twiggy Genie Editorial*)

**Style:** Crisp Editorial Minimalism — flat tonal layering, 1px hairline borders, 8px card radii, pill buttons, zero drop shadows, zero glassmorphism/backdrop blur, zero blue/purple gradients, zero sparkles/emojis.

### Colors (32 exact hex tokens shared across all 8 screens)
| Role | Hex | Usage |
|------|-----|-------|
| `surface` | `#FDF9F3` | Primary warm linen page canvas |
| `surface-container-lowest` | `#FFFFFF` | Interactive cards, inputs, modals |
| `surface-container-low` | `#F7F3ED` | Tonal panels, secondary buttons, aside cards |
| `surface-container` | `#F1EDE7` | Recessed containers |
| `surface-container-high` | `#EBE8E2` | Disabled/muted surfaces |
| `surface-container-highest` | `#E6E2DC` | Subtle dividers |
| `surface-dim` | `#DDD9D4` | Dimmed backdrops |
| `on-surface` | `#1C1C18` | Primary ink |
| `on-surface-variant` | `#554243` | Secondary ink / descriptions |
| `primary` | `#4F0518` | Deep espresso burgundy (brand & primary CTAs) |
| `primary-container` | `#6D1D2C` | Hover/container state for primary |
| `on-primary-container` | `#FFECED` | Text on primary container |
| `secondary` | `#954A02` | Toasted saffron (accents, high-value warnings, cart count badge) |
| `secondary-container` | `#FFDCC6` | Input chips, subtle accent fills |
| `on-secondary-container` | `#502400` | Text on secondary container |
| `tertiary` / container | `#002C1B` / `#C1FEDB` | High-contrast green accents |
| `success` / container | `#1F5E3B` / `#D9F0E1` | Live status, in-cart badges, verified states |
| `warning` / container | `#8F4F00` / `#FFE8CC` | Approval required, allergen caveats |
| `error` / container | `#BA1A1A` / `#FFDAD6` | Cancellation, validation/security errors |
| `outline` / `outline-variant` | `#887273` / `#DAC0C2` | 1px hairline borders |
| `inverse-surface` / text | `#31302D` / `#F4F0EA` | Dark callout/footer accents |

### Typography
- **Display & Headlines:** `Yrsa` (serif, weights 400/500/600) — `display-lg` 48/54, `display-md` 36/42, `headline-lg` 30/36, `headline-md` 24/30 (mobile: 32/38 and 28/34).
- **UI & Body:** `Lato` (sans, weights 400/700) — `title-lg` 20/28, `title-md` 16/22, `body-lg` 16/24, `body-md` 14/20, `body-sm` 13/18, `label-lg` 14/20, `label-md` 12/16, `label-sm` 12/14.
- **Tabular Numbers / IDs / MCP Activity:** `Red Hat Mono` (weights 400/500) — `mono-md` 14/20, `mono-sm` 12/16 with `tabular-nums`.
- **Icons:** `Material Symbols Outlined`.

### Layout, Spacing, Radii, Motion
- **Grid:** Centered `1200px` desktop container, 12-column CSS grid, `24px` gutters, `32px` outer page margin; mobile (`390px`) fluid single column with `16px` horizontal padding.
- **Base unit:** `4px` (`gutter-xs` 4, `sm` 8, `md` 16, `lg` 24, `xl` 32, `section` 48).
- **Radii:** Cards/panels `8px`, thumbnails `6px`, inputs `8px`, buttons/chips/status badges `9999px` (pill).
- **Motion:** `120ms ease-out` state changes, `240ms cubic-bezier(0.2, 0, 0, 1)` surface enter (`transform`, `opacity`, color only).

## 3. Embedded Image Assets (6 Unique Photos)
Extracted from Stitch MCP responses as inline base64 data:
1. `burma_khow_suey.jpg` — Welcome, Genie Conversation, Discovery, Menu, Cart
2. `burma_truffle_buns.jpg` — Genie Conversation, Menu, Cart
3. `burma_tea_salad.jpg` — Genie Conversation, Menu, Cart
4. `sourdough_pizza.jpg` — Welcome, Discovery
5. `masala_dosa.jpg` — Welcome, Discovery
6. `sesame_ramen.jpg` — Discovery

During implementation, these 6 real images will be decoded cleanly into `frontend/public/images/` (no external hotlinks, no fabricated placeholders).

## 4. Per-Screen Structure & Functional Mapping

1. **Welcome & Discovery (`node_6520403716604299043`)**
   - Layout: Sticky top editorial header (`Twiggy Genie`, nav: `Genie`, `Explore`, `Orders`, `Account`, location pill, avatar, `Cart N` pill) → centered hero serif greeting + natural-language `Ask Genie` search input + 3 quick-prompt pills → 3-column open restaurant grid → continue session strip.
   - Backend wiring: Real restaurant discovery via `GET /api/restaurants` (filtered by authenticated user's city/diet), user profile greeting & location from session/profile, submitting prompt routes to **Active Genie Conversation** and starts real SSE chat.

2. **Active Genie Conversation (`node_15685566407076421725`)**
   - Layout: Sticky top header → 2-column split (main scrollable editorial conversation thread with `New conversation`, user prompt, structured dish suggestion cards clearly tagged `Suggested by Genie` vs `In your cart`, inline `Add to cart` / `Browse menu` actions, pinned bottom composer + right sticky `Current cart` aside with subtotal & `Review cart`).
   - Backend wiring: Existing `POST /api/chat/stream` SSE agent, real MCP tool event display (`Red Hat Mono`), live cart sync via `view_cart` / cart refresh, `Add to cart` wired to real server-side cart tool/action.

3. **Restaurant Discovery & Comparison (`node_13584998354665118652`)**
   - Layout: Sticky top header → filter chip bar (`Vegetarian`, `Nut-aware notes`, `Under 30 min`, `Under ₹1,000 for two`) → editorial `Genie comparison` band → 2/4-card open kitchen grid with ratings, ETA, cost-for-two, `View menu` action.
   - Backend wiring: Real `GET /api/restaurants` catalog search & filtering; respects authenticated diet/allergen profile restrictions (never weakens server policy).

4. **Restaurant Menu (`node_14891113861537094864`)**
   - Layout: Minimal back header (`Back to Genie`, `Cart · N · ₹total`) → restaurant editorial header → category filter chips (`All dishes`, etc.) → main dish list (thumbnail, serif/title, description marked untrusted catalog data, allergen caveat notice, tabular ₹ price, in-cart badge / add controls) + right sticky `Your selection` aside with `Open full cart`.
   - Backend wiring: Real `GET /api/restaurants/{id}/menu` using immutable `R001`–`R120` / `D0001`–`D3000` IDs; preserves `allergens_verified=false` and `Bhel Puri` / `Peanut Chikki` caveats verbatim (never claims allergen-free).

5. **Active Cart (`node_14130004243289065506`)**
   - Layout: Back header (`Back to <Restaurant>`) → 2-column split (left itemized list with thumbnail, dietary/allergen notes, `-`/`+` quantity controls, `Add more items` + right sticky `Order summary` aside with server-calculated subtotal, fees, GST, total, `> ₹2,000` high-value notice, `Preview order` primary pill button).
   - Backend wiring: Real cart contents & server-calculated totals (`Decimal` formatted tabular ₹), quantity mutations via backend/MCP cart operations (respecting `MAX_QUANTITY_PER_DISH = 25`), `Preview order` calls real `preview_order`.

6. **Order Preview (`node_223663421554321912`)**
   - Layout: Back header (`Back to cart`) → centered single-column editorial review (`Review your <Restaurant> order`, delivery address card, payment summary, `Items & kitchen notes` with allergen/caveat disclosures, fee breakdown, `Edit cart` secondary pill + `Place order` / `Proceed to high-value approval` primary pill).
   - Backend wiring: Real server-generated `OrderPreview` (`confirmation_id`, `cart_hash`, `expires_at`, server-calculated fees/total). Never shows an order as placed until backend confirms.

7. **High-Value Approval (>₹2,000) (`node_7472591301567097428`)**
   - Layout: Back header (`Back to preview`) → focused centered single-column verification panel (`Confirm ₹X,XXX.XX order`, immutable snapshot items, delivery address, exact total, `cart_hash`/expiry metadata, explicit human verification step, `Cancel` + `Approve and place order (₹X,XXX.XX)`).
   - Backend wiring: Existing real **Phase 6 WebAuthn ceremony** (`GET .../review` → `POST .../review-nonce` → `POST /api/webauthn/approval/options` → `navigator.credentials.get()` → `POST /api/orders/high-value-approval` → `place_order`). Zero mock fallbacks; fails closed if browser lacks WebAuthn or user cancels.

8. **Order Tracking (`node_7949502939420612814`)**
   - Layout: Sticky top header → 2-column split (main live status headline + vertical `Order status timeline` + courier summary + right sticky `Order receipt` aside with `Start new Genie request` and `Cancel order` button + accessible `<dialog role="alertdialog">` cancellation confirmation).
   - Backend wiring: Real `OrderView` (`status`, `transitions`, `eta_minutes`, `total_amount`). **Contract alignment note:** The Stitch mockup shows `Cancel order` alongside `"preparing your dinner"`, whereas the backend contract strictly allows cancellation **only in `PLACED` and `ACCEPTED`** and rejects from `PREPARING` onwards with `INVALID_STATE`. The implemented UI will enable cancellation only when `status` is `PLACED` or `ACCEPTED` and explain why once `PREPARING`.

## 5. Shared Component Architecture
- `frontend/src/components/ShellHeader.tsx` — Sticky editorial top bar (brand, `Genie`/`Explore`/`Orders`/`Account` nav, location pill, user avatar menu with `Enroll Passkey` / `Rotate Session` / `Logout`, `Cart N` badge pill) + minimal back-navigation bar variant.
- `frontend/src/components/UiPrimitives.tsx` — Editorial Button (`primary`, `secondary`, `accent`, `danger`), Badge (`numeric`, `success`, `warning`, `error`), Chip (`action`, `filter`, `input`), Card (`tonal`, `outlined`, `interactive`), ConfirmModal (`<dialog role="alertdialog">`).
- `frontend/src/components/AuthGate.tsx` — Styled in the exact *Twiggy Genie Editorial* palette/typography for `/api/auth/register` and `/api/auth/login-browser` (preserving HttpOnly cookie + CSRF + passkey enrollment).
- `frontend/src/screens/` — One focused typed component per Stitch screen:
  1. `WelcomeScreen.tsx`
  2. `GenieConversationScreen.tsx`
  3. `DiscoveryScreen.tsx`
  4. `RestaurantMenuScreen.tsx`
  5. `ActiveCartScreen.tsx`
  6. `OrderPreviewScreen.tsx`
  7. `HighValueApprovalScreen.tsx`
  8. `OrderTrackingScreen.tsx`

## 6. Backend API Gaps / Notes (No Backend Architecture Changes Required)
- Verify whether `GET /api/restaurants`, `GET /api/restaurants/{id}/menu`, and cart REST read/write helpers exist as direct REST routes or should be invoked via the existing authenticated API/MCP endpoints; during implementation we will reuse only existing verified backend routes and **will not modify backend business logic, DB schemas, MCP tools, or security architecture**.
- Existing `App.tsx` uses a dark slate/emerald theme; implementation will replace it with the *Twiggy Genie Editorial* design system in `frontend/index.html` and `frontend/src/index.css` (`@theme` tokens for Tailwind v4).
