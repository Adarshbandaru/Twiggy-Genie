# Stage 3 — Restrained Motion & Micro-Interactions Report

**Status:** Complete & verified locally (zero new dependencies, zero backend/DB/migration/MCP contract changes, zero commits/pushes/cloud provisioning).

## 1. Files Created / Modified
- [index.css](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/index.css) — Added GPU-friendly motion keyframes (`tg-screen-in`, `tg-toast-in`, `tg-digit-roll`, `tg-check-draw`, `tg-pulse-soft`, `tg-theme-reveal`), `.tg-btn-press`, `.tg-accordion` (`grid-template-rows: 0fr -> 1fr`), `::view-transition-new(root)` ink-spread circle reveal, and expanded `@media (prefers-reduced-motion: reduce)` to disable View Transitions and `.tg-pulse-dot` alongside all animations/transitions.
- [theme.ts](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/theme.ts) — Added `prefersReducedMotion()` and `applyThemeWithTransition(mode, origin?)` (uses `document.startViewTransition()` with click-origin CSS vars `--tg-theme-x`/`--tg-theme-y`, falling back instantaneously under reduced motion or unsupported browsers).
- [toastLogic.ts](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/toastLogic.ts) (new) — Pure testable toast helpers (`shouldAutoDismissToast` keeps errors sticky; `pushToast` caps visible queue at 3 without mutating state).
- [UiPrimitives.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/components/UiPrimitives.tsx) — Added `ToastStack` (bottom-right, `aria-live="polite"`, `clearTimeout` cleanup on unmount/dismiss, sticky `role="alert"` errors), `OdometerValue` (`tabular-nums`), `AnimatedCheck` (SVG stroke-dashoffset draw), and `CollapsibleSection` (`aria-expanded`, `aria-controls`, grid-row accordion).
- [ThemeToggle.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/components/ThemeToggle.tsx) — Passes button center coordinates to `applyThemeWithTransition`.
- [ShellHeader.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/components/ShellHeader.tsx) — Integrated `OdometerValue` on Cart count pill and `ThemeOrigin` prop forwarding.
- [AuthGate.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/components/AuthGate.tsx) — Updated `onToggleTheme` signature for `ThemeOrigin`.
- [ActiveCartScreen.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/screens/ActiveCartScreen.tsx) — Integrated `OdometerValue` on `Total to pay`.
- [OrderTrackingScreen.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/screens/OrderTrackingScreen.tsx) — Integrated `AnimatedCheck` on reached lifecycle stages and gentle `.tg-pulse-dot` on active in-progress orders (static for `DELIVERED` / `CANCELLED`).
- [GenieConversationScreen.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/screens/GenieConversationScreen.tsx) — Wrapped MCP tool badges inside accessible `CollapsibleSection` (`MCP tool activity (N)`) and added gentle `.tg-pulse-dot` streaming indicator.
- [App.tsx](file:///c:/Users/adars/Twiggy%20Genie/frontend/src/App.tsx) — Wired `key={screen}` `.tg-screen-enter` wrapper, `ToastStack` queue, and `applyThemeWithTransition`.
- [motion.test.mjs](file:///c:/Users/adars/Twiggy%20Genie/frontend/tests/motion.test.mjs) (new) — 5 unit tests covering toast auto-dismiss policy, immutable queue capping, `prefersReducedMotion()`, and View Transition bypass/invocation.

## 2. Verification Results
| Command / Check | Exit | Result |
|-----------------|------|--------|
| `docker compose exec -T frontend npm run build` | **`0`** | `tsc --noEmit && vite build` passed (5.13s; `index-DbnKuv7j.js` `307.51 kB` / `87.76 kB` gzip, `index-D4ZqjRAt.css` `32.34 kB` / `7.15 kB` gzip) |
| `docker compose exec -T frontend node --experimental-strip-types --test tests/webauthn.test.mjs tests/mcp_and_format.test.mjs tests/theme.test.mjs tests/motion.test.mjs` | **`0`** | **`19 passed, 0 failed, 0 skipped`** (334 ms) |
| **Live Browser Motion & Reduced-Motion QA (`http://localhost:5180`, `1280×800`)** | **`0`** | **PASS** — Theme toggle transition verified; `OdometerValue` verified on Cart `₹2,205.90` (`tabular-nums`); `ToastStack` auto-dismissed cleanly; Genie `CollapsibleSection` toggled `aria-expanded="false"` → `"true"` showing `search_restaurants: start` & `result` (screenshot: `steps/830/media_0.png`); `@media (prefers-reduced-motion: reduce)` verified active in live stylesheet and emulated `matchMedia === true`. |
| **Console / CSP / HTTP errors** | — | **0 app console errors, 0 CSP violations, 0 failed HTTP requests.** |

## 3. Known Limitations & Unchanged Invariants
- Rapid double-clicks during the 360ms View Transition animation frame can briefly hit the transitioning snapshot overlay (normal browser View Transitions behavior; single clicks transition cleanly).
- `Order Tracking` SVG `AnimatedCheck` stroke-draw was built and verified statically/via CSS (not triggered via a new order during this pass to avoid mutating the QA account).
- Backend pytest suite was **not** re-run (zero backend, DB, migration, or MCP files were modified in Stage 3; baseline remains `61 passed, 0 failed, 0 skipped`).
- **Deliberately omitted** (per Stage 0 audit): drag-lift reorder, avatar fan-out stack, swipe-to-reveal cart delete (no backend decrement/delete MCP tool), and headline scramble/decode.
