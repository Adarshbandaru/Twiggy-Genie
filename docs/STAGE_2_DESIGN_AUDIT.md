# Stage 2 — Design Audit & Architecture (Forest Green · Warm Cream · Muted Gold)

## 1. Existing Design Architecture
- **Stack:** React 19 + Vite 6 + TypeScript 5.7 + Tailwind CSS v4 (`@tailwindcss/vite`).
- **Current palette (`frontend/src/index.css`):** *Twiggy Genie Editorial* (warm ivory `#FDF9F3`, espresso burgundy `#4F0518`, toasted saffron `#954A02`, hairline `#DAC0C2`).
- **Typography:** `Yrsa` (editorial serif display/headlines), `Lato` (body/UI/labels), `Red Hat Mono` (tabular ₹ prices, IDs, timestamps, MCP tool activity), `Material Symbols Outlined` (icons).
- **Screens (8):** `WelcomeScreen`, `GenieConversationScreen`, `DiscoveryScreen`, `RestaurantMenuScreen`, `ActiveCartScreen`, `OrderPreviewScreen`, `HighValueApprovalScreen`, `OrderTrackingScreen`.
- **Shared components:** `AuthGate`, `ShellHeader` (incl. `BackHeader`), `UiPrimitives` (`StatusBanner`, `DietBadge`, `CaveatNotice`).

## 2. Current Inconsistencies & Gaps
1. **Color identity:** Burgundy/saffron diverges from the target **Forest Green · Warm Cream · Muted Gold** identity.
2. **Dark theme:** Absent (`0` dark tokens, `0` theme switcher, `0` flash-prevention script).
3. **Motion & reduced motion:** `0` `prefers-reduced-motion` rules; no shared elevation/focus-ring/motion tokens.
4. **Images:** All 6 food photos are unoptimized `1200×896` JPEGs (**`4.92 MB`** total) with zero WebP variants, zero `loading="lazy"`, and no explicit `width`/`height` attributes (CLS risk).
5. **Contrast check:** Raw muted gold `#B59652` on cream `#F8F5EC` is **`2.59:1` (FAIL)** for text — must be restricted to borders/decorative accents while text uses darkened antique gold **`#735A26` (`5.98:1`)**.

## 3. Image Inventory & WebP Optimization (`quality=82, method=6`, originals preserved)
| Image | Dimensions | Original JPG | Optimized WebP | Reduction |
|-------|------------|--------------|----------------|-----------|
| `burma_khow_suey` | `1200×896` | `784,711 B` | `103,914 B` | **86.8%** |
| `burma_tea_salad` | `1200×896` | `938,526 B` | `183,594 B` | **80.4%** |
| `burma_truffle_buns` | `1200×896` | `770,189 B` | `99,704 B` | **87.1%** |
| `masala_dosa` | `1200×896` | `807,791 B` | `111,824 B` | **86.2%** |
| `sesame_ramen` | `1200×896` | `810,183 B` | `118,436 B` | **85.4%** |
| `sourdough_pizza` | `1200×896` | `813,688 B` | `122,096 B` | **85.0%** |
| **Total** | — | **`4,925,088 B` (`4.70 MiB`)** | **`739,568 B` (`0.71 MiB`)** | **`85.0%`** |

Original `.jpg` files remain intact as `<picture>` fallback sources.

## 4. Proposed Semantic Design Tokens (WCAG AA Verified)
| Semantic Role | Light Mode | Contrast vs Bg | Dark Mode | Contrast vs Bg |
|---------------|------------|----------------|-----------|----------------|
| `--color-background` | `#F8F5EC` (Warm Cream) | — | `#0E1915` (Deep Forest) | — |
| `--color-surface` | `#FFFDF7` | — | `#15251F` | — |
| `--color-surface-secondary` | `#F0EBDD` | — | `#1B2F27` | — |
| `--color-surface-elevated` | `#FFFFFF` | — | `#20362D` | — |
| `--color-text-primary` | `#202820` | `13.90:1` | `#F3EFE5` | `15.65:1` |
| `--color-text-secondary` | `#555F56` | `6.10:1` | `#B5C0B8` | `9.58:1` |
| `--color-brand-primary` | `#173F35` (Forest Green) | `11.48:1` (cream text) | `#2B6251` | `6.16:1` (cream text) |
| `--color-brand-primary-deep` | `#102D26` | — | `#1F4B3D` | — |
| `--color-brand-soft` | `#E6EFE9` | — | `#1D382D` | — |
| `--color-brand-accent` | `#B59652` (borders/accents only) | `2.59:1` (non-text only) | `#D6BD83` | `9.81:1` |
| `--color-brand-accent-text` | `#735A26` (Antique Gold text) | `5.98:1` | `#D6BD83` | `9.81:1` |
| `--color-brand-accent-btn` | `#C6A868` (`#17201B` ink) | `7.31:1` | `#D6BD83` (`#0E1915` ink) | `9.81:1` |
| `--color-border` | `#E4E0D5` | — | `#294037` | — |
| `--color-success` / bg | `#145334` / `#E3F1E8` | `7.78:1` | `#BFE6CD` / `#163526` | `9.81:1` |
| `--color-warning` / bg | `#754300` / `#FBF0DC` | `7.27:1` | `#F6D9A5` / `#3A2B11` | `10.03:1` |
| `--color-danger` / bg | `#8F1D1D` / `#FCE8E6` | `7.55:1` | `#F9C5C0` / `#3D1816` | `10.28:1` |

## 5. Implementation Plan & Risks
- **CSP-safe zero-flash theme init:** Because Stage 1 enforces `script-src 'self'` (zero inline JS), theme initialization uses a tiny external `frontend/public/theme-init.js` loaded synchronously in `<head>` (stores **only** `"light"` / `"dark"` under `twiggy-theme` in `localStorage`; never tokens/credentials).
- **Backward-compatible Tailwind v4 `@theme` mapping:** Map existing semantic utility classes (`bg-surface`, `text-on-surface`, `bg-primary`, `bg-secondary`, `border-outline-variant`, etc.) to dynamic CSS custom properties that swap seamlessly under `[data-theme="dark"]` — zero broken classes across all 8 screens and crisp dark-mode contrast everywhere.
- **Reusable `<FoodImage>` component:** `<picture>` serving `.webp` with `.jpg` fallback, explicit `width={1200} height={896}`, configurable `loading="lazy"` (eager only for hero), and descriptive `alt` text.
- **Risks:** Ensuring Material Symbols / subtle borders remain clear in dark mode, verifying no white flash on load, and ensuring touch targets reach ~44px on mobile.
