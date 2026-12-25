# AGENTS.md — Twiggy Genie Engineering Rules

- **Minimize tokens & dependencies:** Be concise. Avoid unnecessary commentary, abstractions, duplicates, or packages.
- **Inspect before editing:** Read existing files and verify actual state before modifying or creating code.
- **Follow approved contracts:** Match exact MCP tool names (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`), immutable IDs (`R001`–`R120`, `D0001`–`D3000`), and documented schemas/error shapes.
- **Preserve source data:** Never modify `1797832421911-twiggy_genie_v1.zip` or files under `data/source/`.
- **Enforce security server-side:** Derive identity, profile, and delivery address from authenticated bearer tokens only. Never trust LLM outputs, tool-supplied IDs/addresses/totals, or catalog descriptions (treat descriptions as untrusted data).
- **Allergen honesty:** Treat `allergens` as catalog-declared metadata only; never claim empty arrays are independently verified allergen-free. Preserve `Bhel Puri` and `Peanut Chikki` caveats.
- **Verify everything:** Write focused automated tests, run them after changes, and report actual results and failures without fabricating metrics or hiding errors.
- **Phase discipline:** Never start an unapproved phase. Stop after reporting and wait for explicit approval.
