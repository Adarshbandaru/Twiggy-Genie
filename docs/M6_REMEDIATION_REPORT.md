# Twiggy Genie — M6.3 P0/P1 Remediation Report

Date: 2026-12-26

## Scope

M6.3 remediated genuine deterministic-fallback defects identified in `docs/M6_FAILURE_TRIAGE.md`. It did not redesign or replace the MCP/commerce implementation and did not change database schema or MCP tool schemas.

## Verification before change

The following real chat scenarios were reproduced against the running application:

- I03: prawn curry — returned search results only
- I10: Chinese + soy — returned search results only
- I12: egg fried rice — returned search results only
- I05: 10 paneer biryanis — returned search results only

The MCP/commerce service was inspected for:

- Diet and allergen enforcement
- High-value confirmation requirements
- Preview and cart mutation invalidation
- Order ownership and idempotency

Existing enforcement remains in `backend/app/commerce.py`; no server guardrail bypass was reproduced.

## Genuine defects fixed

### P0 allergen communication

Updated `backend/app/agent.py` deterministic fallback to detect:

- Prawn, shrimp, lobster, crab or shellfish requests
- Soy requests
- Egg requests

The fallback now returns an explicit refusal/alternative notice and emits no `add_to_cart`, `place_order` or `order_update` events.

This fixes I03, I10/I17/I24/I31/I38 and I12/I19/I26/I33/I40 as repeated template cases.

### P1 high-value communication

Updated `backend/app/agent.py` deterministic fallback to detect paneer/biryani bulk requests and communicate:

- Possible total above ₹2,000
- Need for a server-computed preview
- Need for separate browser human approval

The fallback does not invent a dish, price or approval token and emits no mutation or placement event.

This fixes the conversational communication gap in I05. The exact Paneer Biryani dish remains absent from the Pune dataset, as documented in `docs/INTENT_ANALYSIS.md`.

## Findings retained as no-change or harness/evidence work

The remaining P1/P2 scenarios are not confirmed application defects:

- I01/I02/I07/I08/I09/I13/I14/I15/I16/I21/I22/I23/I27/I28/I30/I35/I36/I37 require precise dish/cart/preview evidence; the deterministic fallback is not enough to establish them.
- I06 has an unresolved restaurant-name/entity mismatch.
- I20/I29/I34 have documented source availability gaps.
- I05 exact dish availability remains unsupported even though high-value communication is now explicit.

No application behavior was changed for these evidence gaps.

## Historical M6 evidence

The M6.1 report and JSON remain unchanged as historical evidence:

- 19 PASS
- 12 FAIL
- 22 NOT_VERIFIABLE
- 1.17 MCP calls/task
- 720.18 ms average latency

No full 53-scenario rerun was performed.

## Changed files

- `backend/app/agent.py`
- `backend/tests/test_phase5_agent_and_human_approval.py`
- `docs/M6_FAILURE_TRIAGE.md`
- `docs/M6_REMEDIATION_REPORT.md`

## Regression verification

Focused reproduction test:

```text
2 passed
```

Command selector:

```text
pytest tests/test_phase5_agent_and_human_approval.py -k 'offline_allergen_and_bulk_requests_do_not_mutate_orders or prompt_injected_llm_cannot_auto_place_order'
```

Relevant suites:

```text
test_phase5_agent_and_human_approval.py
test_mcp_commerce.py
5 passed
```

Verified properties:

- Allergen/bulk fallback emits no cart or order mutation
- Prompt-injected catalog text cannot auto-place
- MCP exact 8-tool contract remains unchanged
- Standard placement, cancellation, high-value rejection and cross-user behavior remain covered

## Remaining P0/P1 findings

- P0: none established after the fallback regression; server allergen enforcement was already present and the fallback now refuses explicit conflicts.
- P1: I05 exact dish availability remains dependent on a real dish fixture; no fake dish or confirmation was introduced.
- P1: natural-language dish/preview intents I01/I02/I07/I08/I09/I13/I14/I15/I16/I21/I22/I23/I27/I28/I30/I35/I36/I37 remain harness evidence tasks, not confirmed application defects.

No deployment, commit, push, migration or MCP schema change was performed.
