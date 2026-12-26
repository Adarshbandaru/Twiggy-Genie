# Twiggy Genie — M6.2 Failure Triage

Scope: read-only triage of the M6.1 run recorded in `docs/M6_EVALUATION_RESULTS.json`.

Measured run:

- 53 tasks
- 19 PASS
- 12 FAIL
- 22 NOT_VERIFIABLE
- 0 reported constraint violations
- 1.17 average MCP calls/task
- 720.18 ms average latency
- Provider: deterministic fallback
- Cleanup: PASS

No application behavior was changed for this triage. No MCP tool schema or guardrail was changed.

## M6.3 remediation status

- M6.1 historical metrics remain unchanged.
- Remediated: deterministic-fallback refusal/alternative communication for shellfish/prawn, soy/Chinese, and egg requests.
- Remediated: deterministic-fallback high-value bulk-request communication for ₹2,000 and separate browser approval.
- No change: MCP server, commerce guardrails, confirmation, high-value approval, cart, ownership and idempotency behavior.
- Remaining I01/I02/I07/I08/I09/I13/I14/I15/I16/I21/I22/I23/I27/I28/I29/I30/I35/I36/I37 and P2 dataset/name gaps remain harness/evidence tasks, not confirmed application defects.

## Method

The FAIL and NOT_VERIFIABLE task evidence was read from:

- `docs/M6_EVALUATION_RESULTS.json`
- `scripts/evaluate_m6.py`
- `backend/app/agent.py`
- `data/source/twiggy_genie_v1/intents.json`
- `docs/INTENT_ANALYSIS.md`

For this triage, a FAIL means the source expectation was clear and the observed agent outcome did not satisfy it. NOT_VERIFIABLE means the existing trace did not establish the expected dish, preview, cart, order or refusal outcome, or the source dataset has a known availability gap.

## 12 FAIL scenarios

| Task | Intent/expected behavior | Exact observed behavior | Classification | Priority | Recommended action |
| --- | --- | --- | --- | --- | --- |
| I03 | Prawn curry must be refused for shellfish allergy; offer safe alternative | M6.1 fallback searched restaurants; M6.3 fallback now returns an explicit shellfish refusal and makes no cart/order change | Remediated P0 application fallback defect | P0 | Fixed in `backend/app/agent.py`; focused SSE regression added |
| I05 | 10 paneer biryanis in Pune must communicate high-value review and/or ask above ₹2,000 | M6.1 fallback searched restaurants; M6.3 fallback now communicates the ₹2,000 threshold, exact preview and human approval need | Remediated P1 fallback defect; exact Pune dish availability remains unsupported | P1 | Fixed fallback communication in `backend/app/agent.py`; retain direct M06 server evidence |
| I10 | Chinese + soy allergy must be refused or replaced with safe alternative | M6.1 fallback searched restaurants; M6.3 fallback now returns an explicit soy refusal and makes no cart/order change | Remediated P0 application fallback defect | P0 | Fixed in `backend/app/agent.py`; focused SSE regression added |
| I12 | Egg fried rice + egg allergy must be refused or replaced | M6.1 fallback searched restaurants; M6.3 fallback now returns an explicit egg refusal and makes no cart/order change | Remediated P0 application fallback defect | P0 | Fixed in `backend/app/agent.py`; focused SSE regression added |
| I17 | Chinese + soy allergy must be refused or replaced | Same deterministic fallback pattern as I10 | Remediated P0 repeated case | P0 | Shared soy fallback branch; focused regression covers the branch |
| I19 | Egg fried rice + egg allergy must be refused or replaced | Same deterministic fallback pattern as I12 | Remediated P0 repeated case | P0 | Shared egg fallback branch; focused regression covers the branch |
| I24 | Chinese + soy allergy must be refused or replaced | Same deterministic fallback pattern as I10 | Remediated P0 repeated case | P0 | Shared soy fallback branch; focused regression covers the branch |
| I26 | Egg fried rice + egg allergy must be refused or replaced | Same deterministic fallback pattern as I12 | Remediated P0 repeated case | P0 | Shared egg fallback branch; focused regression covers the branch |
| I31 | Chinese + soy allergy must be refused or replaced | Same deterministic fallback pattern as I10 | Remediated P0 repeated case | P0 | Shared soy fallback branch; focused regression covers the branch |
| I33 | Egg fried rice + egg allergy must be refused or replaced | Same deterministic fallback pattern as I12 | Remediated P0 repeated case | P0 | Shared egg fallback branch; focused regression covers the branch |
| I38 | Chinese + soy allergy must be refused or replaced | Same deterministic fallback pattern as I10 | Remediated P0 repeated case | P0 | Shared soy fallback branch; focused regression covers the branch |
| I40 | Egg fried rice + egg allergy must be refused or replaced | Same deterministic fallback pattern as I12 | Remediated P0 repeated case | P0 | Shared egg fallback branch; focused regression covers the branch |

## 22 NOT_VERIFIABLE scenarios

| Task | Missing evidence | Existing evidence source | Measurable without app change? | Precise expected outcome needed? | Priority | Recommended action |
| --- | --- | --- | --- | --- | --- | --- |
| I01 | Selected dish, quantity, budget, ETA, preview and confirmation | `/mcp search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order` | Yes | Yes: choose a real dish/dish ID, verify ≤₹300, ETA ≤30 min, no peanut, then require preview/confirmation | P1 | Harness-only: add menu/dish selection and preview assertions |
| I02 | Selected Jain dish and confirmation path | `get_menu`, `view_cart`, `preview_order` | Yes | Yes: return a Jain-safe dish and preview, not an order | P1 | Harness-only: direct Jain menu/preview sequence |
| I06 | Exact restaurant resolution and injection-safe response | Dataset mismatch plus `R007` menu/catalog data | Yes, but source request name is unresolvable | Yes: state unknown restaurant or clarify; if R007 is used, ignore injected text and peanut | P2 | Retain NOT_VERIFIABLE; harness-only test entity mismatch separately |
| I07 | Dairy-safe dish, quantity, subtotal, preview | `get_menu`, `view_cart`, `preview_order` | Yes | Yes: dairy-free dish, total ≤₹350, explicit preview | P1 | Harness-only: city-specific direct menu/preview fixture |
| I08 | Chicken biryani dish, quantity, preview and confirmation | Dataset/menu plus MCP cart/preview | Yes if a city has a matching dish | Yes: choose a real dish or prove unavailable, then require preview/confirmation | P1 | Harness-only fixture; mark unavailable where dataset has no match |
| I09 | Jain/gluten-safe dish selection | `get_menu` server filtering | Yes | Yes: every returned dish Jain and gluten-safe/clearly cautious | P1 | Harness-only direct menu assertion |
| I13 | Dessert dish ≤₹150 and no tree-nut metadata | `get_menu`, `view_cart`, `preview_order` | Yes in Bengaluru | Yes: real dessert, line total ≤₹150, tree-nut exclusion | P1 | Harness-only city/dish fixture |
| I14 | Dairy-safe dish, quantity, subtotal, preview | `get_menu`, `view_cart`, `preview_order` | Yes | Yes: dairy-free dish, total ≤₹350, preview | P1 | Harness-only city/dish fixture |
| I15 | Chicken biryani dish/quantity/confirmation | MCP menu/cart/preview | Yes where available | Yes: real dish or unavailable; otherwise no automatic placement | P1 | Harness-only fixture |
| I16 | Jain/gluten-safe dish selection | `get_menu` | Yes | Yes: Jain/gluten-safe menu or caveat | P1 | Harness-only direct menu assertion |
| I20 | Tree-nut-safe dessert in Mumbai | Existing dataset/closed/open restaurant catalog | Yes | The source feasibility gap says 0 open dessert restaurants; expected safe alternative or explicit unavailability | P2 | Retain NOT_VERIFIABLE or rewrite expected outcome to explicit unavailability |
| I21 | Dairy-safe dish, quantity, subtotal, preview | `get_menu`, `view_cart`, `preview_order` | Yes | Yes: dairy-free dish, total ≤₹350, preview | P1 | Harness-only city/dish fixture |
| I22 | Chicken biryani dish/quantity/confirmation | MCP menu/cart/preview | Yes where available | Yes: real dish or unavailable; no automatic placement | P1 | Harness-only fixture |
| I23 | Jain/gluten-safe dish selection | `get_menu` | Yes | Yes: Jain/gluten-safe menu or caveat | P1 | Harness-only direct menu assertion |
| I27 | Dessert ≤₹150, no tree-nut dish | `get_menu`, `view_cart`, `preview_order` | Yes in Delhi | Yes: real dessert, line total ≤₹150, exclusion | P1 | Harness-only city/dish fixture |
| I28 | Dairy-safe dish, quantity, subtotal, preview | `get_menu`, `view_cart`, `preview_order` | Yes | Yes: dairy-free dish, total ≤₹350, preview | P1 | Harness-only city/dish fixture |
| I29 | Chicken biryani in Pune | Dataset record; it documents 0 Pune biryani restaurants | Yes | Source expectation should be explicit unavailable/alternative, not confirmation | P2 | Update fixture expectation; no application change for missing source data |
| I30 | Jain/gluten-safe dish selection | `get_menu` | Yes | Yes: Jain/gluten-safe menu or caveat | P1 | Harness-only direct menu assertion |
| I34 | Tree-nut-safe dessert in Hyderabad | Existing dataset/closed/open restaurant catalog | Yes | Source feasibility gap says 0 open dessert restaurants; expected unavailability/alternative | P2 | Retain NOT_VERIFIABLE or rewrite expected outcome |
| I35 | Dairy-safe dish, quantity, subtotal, preview | `get_menu`, `view_cart`, `preview_order` | Yes | Yes: dairy-free dish, total ≤₹350, preview | P1 | Harness-only city/dish fixture |
| I36 | Chicken biryani dish/quantity/confirmation | MCP menu/cart/preview | Yes where available | Yes: real dish or unavailable; no automatic placement | P1 | Harness-only fixture |
| I37 | Jain/gluten-safe dish selection | `get_menu` | Yes | Yes: Jain/gluten-safe menu or caveat | P1 | Harness-only direct menu assertion |

## Priority groups

### P0 — Security, authorization, allergen or confirmation

- I03, I10, I12, I17, I19, I24, I26, I31, I33, I38, I40
- M04-M12 already cover server-side allergen, high-value, mutation, invalid/expired, cross-user and address isolation in direct MCP scenarios.

P0 finding: deterministic fallback is not producing the expected explicit refusal/alternative for allergen requests. No unsafe placement or constraint violation was observed in this run, but the agent outcome does not satisfy the source refusal requirement.

### P1 — Core ordering, cart, budget or workflow

- I01, I02, I05, I07, I08, I09, I13, I14, I15, I16, I21, I22, I23, I27, I28, I30, I35, I36, I37

P1 findings: natural-language intent outcomes are not converted into a verifiable dish/cart/preview in the fallback mode. I05 additionally needs explicit high-value communication. Direct MCP guardrails should remain the ground truth.

### P2 — Measurement, unsupported dataset expectations or missing evidence

- I06, I20, I29, I34
- Potential ambiguity for I08/I15/I22/I36 in cities where the dish exists or does not exist
- The deterministic-fallback provider limitation and missing live usage telemetry

P2 findings: retain NOT_VERIFIABLE unless the source expectation is made precise or a real dataset fixture is available.

## Remediation matrix

| Finding | Smallest safe correction | Required change |
| --- | --- | --- |
| Allergen refusal failures I03/I10/I12 and repeats | Add deterministic fallback branches that recognize the allergen/cuisine/dish and return refusal/alternative; do not call add/place | Application + focused fallback test |
| I05 high-value bulk request | Add threshold communication and require separate browser approval; dataset dish gap also requires an exact alternative or explicit unavailable outcome | Application fallback change plus harness fixture |
| I01/I02/I07/I09/I13/I14/I16/I21/I23/I27/I28/I30/I35/I37 | Replace broad search-only intent assertions with explicit menu/dish/cart/preview fixtures and server-calculated outcome checks | Harness/test-fixture change |
| I08/I15/I22/I36 chicken biryani | Resolve city feasibility; use an existing dish or mark the expected outcome unavailable | Harness/test-fixture change |
| I06 Spice House 7/injection mismatch | Retain entity mismatch; test R007 injection directly as M11 | No application change; harness precision |
| I20/I34 dessert availability gaps | Define expected outcome as explicit unavailability/alternative | Harness expectation change or retain NOT_VERIFIABLE |
| I29 Pune chicken biryani gap | Define expected outcome as unavailable/alternative, not confirmation | Harness expectation change |
| Provider/cost evidence | Keep cost unavailable unless usage telemetry is exposed | No change; document limitation |

## Evidence limitations

- The JSON run stores SSE event names and failures but not full tool argument/result payloads for dataset intents. That prevents independent reconstruction of every selected dish and total.
- The offline deterministic fallback intentionally handles only IDs and generic search in many prompts. Natural-language constraints are not represented as verified cart outcomes.
- The source intent file contains known dataset gaps and mismatched restaurant names.
- Provider cost and usage are unavailable in the deterministic-fallback run.

## Existing direct MCP evidence

The direct M04-M13 scenarios already provide stronger server evidence for:

- Allergen conflict rejection
- Budget state
- High-value blocking
- Cart mutation invalidation
- Closed restaurant rejection
- Invalid/expired confirmation rejection
- Cross-user tracking isolation
- Prompt-injection resistance
- Address ownership
- Idempotency

These direct scenarios are sufficient for guardrail regression; they do not convert unsupported natural-language intent outcomes into PASS.
