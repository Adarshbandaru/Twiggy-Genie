# Phase 4.2 — Compact Local Verification & Audit Report

## 1. Changes Made
1. `backend/alembic/versions/0006_confirmation_items_snapshot.py`: Adds `items_snapshot JSONB NOT NULL`, immediately invalidates all pre-existing unconsumed confirmations (`consumed_at = now()`, `review_nonce_hash = NULL`), then drops `server_default`. Migrations `0001`–`0005` unchanged.
2. `backend/app/commerce.py`: Added defense-in-depth empty-snapshot guard in `get_high_value_review()`, `issue_high_value_review_nonce()`, `approve_high_value()`, and `place_order()`.
3. `backend/tests/test_migrations.py`: Added `test_migration_0006_invalidates_preexisting_unconsumed_confirmations`.
4. `docs/SECURITY_THREAT_MODEL.md`: Updated `T9` honestly documenting the human-approval trust boundary and proposed Phase 5+ mitigation.

## 2. Minimal Source Excerpts

**Migration `0006_confirmation_items_snapshot.py` (invalidation step):**
```python
op.execute(
    sa.text(
        "UPDATE order_confirmations "
        "SET consumed_at = now(), review_nonce_hash = NULL "
        "WHERE consumed_at IS NULL AND items_snapshot = '[]'::jsonb"
    )
)
op.alter_column("order_confirmations", "items_snapshot", server_default=None)
```

**Runtime guard (`commerce.py`, in all 4 confirmation handlers):**
```python
if not isinstance(conf.items_snapshot, list) or len(conf.items_snapshot) == 0:
    raise CommerceError("CART_MODIFIED", "Confirmation is missing item snapshot; please preview again")
```

## 3. Exact Migration Behavior
- Pre-existing unconsumed `0005` confirmations receive `items_snapshot='[]'::jsonb`, then are immediately marked `consumed_at = now()` with `review_nonce_hash = NULL` during `0006` upgrade.
- Attempting `get_high_value_review`, `issue_high_value_review_nonce`, `approve_high_value`, or `place_order` on them fails with `CONFIRMATION_ALREADY_USED`.
- Newly created `0006` confirmations populate full immutable `items_snapshot` and work normally.
- Downgrade `0006 → 0005` drops `items_snapshot`; re-upgrade `0005 → 0006` restores the column and guard cleanly.

## 4. Human Approval Security Assessment
- **Question:** Can an AI client possessing only the MCP bearer token independently invoke the approval endpoint?
- **Answer:** **Yes, if it is permitted to make direct HTTP requests outside MCP.** The REST endpoints (`POST /api/orders/confirmations/{id}/review-nonce` and `POST /api/orders/high-value-approval`) share the same opaque bearer-token auth as `/mcp`, and `human_consent=True` is a client-supplied boolean — it does **NOT** cryptographically prove human presence.
- **Required Phase 5+ mitigation:**
  1. Scope-restrict MCP bearer tokens (`scope: "mcp:commerce"`) and reject them on approval endpoints.
  2. Gate review/approval behind an interactive browser session (`HttpOnly; Secure; SameSite=Strict` cookie + CSRF token) never exposed to the LLM.
  3. Optionally require WebAuthn/passkey assertion or OTP bound to `(confirmation_id, cart_hash, total_amount)`.

## 5. Verification Results
- **Python compilation:** `docker compose exec -T backend python -m compileall -q app tests alembic/versions` → exit `0`.
- **Full backend pytest suite:** `docker compose exec -T backend pytest -v` → exit `0`, **`48 passed, 0 failed, 30 warnings in 43.07s`**.
  - Key tests verified `PASSED`:
    - `test_migration_0006_invalidates_preexisting_unconsumed_confirmations`
    - `test_migration_0003_0004_0003_0004_and_0005_cycle`
    - `test_clean_migration_cycle_on_isolated_db`
    - `test_upgrade_0003_on_manually_cleaned_0002_db`
    - `test_high_value_snapshot_integrity_revalidation_and_concurrency`
    - `test_high_value_order_requires_separate_rest_approval`
    - `test_confirmation_guards_replay_mutation_expiry_and_idempotency`
    - `test_concurrent_placement_allows_exactly_one_order`
    - `test_real_mcp_commerce_end_to_end_and_security`
    - `test_mcp_auth_post_get_delete_and_token_states`
    - `test_mcp_transport_security_host_and_origin_validation`
    - `test_mcp_concurrent_clients_isolation_and_untrusted_catalog_markers`
- **Alembic current:** `0006_confirmation_items_snap (head)`.
- **Database integrity (`twiggy_genie`):**
  - Databases present: only `twiggy_genie` (zero leaked `_test` DBs).
  - Catalog counts: `restaurants=120`, `dishes=3000`.
  - Unconsumed empty-snapshot confirmations: `0`.

## 6. Changed File SHA-256 Hashes

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `backend/alembic/versions/0006_confirmation_items_snapshot.py` | 1,456 | `1f06b3c40d90ee762f91762ad043552fe39052e0660c4c4a842c137ad03605c0` |
| `backend/app/commerce.py` | 41,841 | `7c152fb0d6cc4a36d200c615b4ef258d24210a0b8c387e1957e51abc41a8a41e` |
| `backend/tests/test_migrations.py` | 18,237 | `363b167a825c8aa447fb64786fa2c933715f30e8b208d5881072a4c99675bdcd` |
| `docs/SECURITY_THREAT_MODEL.md` | 6,904 | `e91a408002cf7773e6f188c0e8ca41fc922de9ae2b12c7b8bfcfd81b877d7bdc` |

## 7. Remaining Limitations
- Cryptographic human-presence verification for `> ₹2,000` approvals is deferred to Phase 5+ (browser session / scoped tokens / WebAuthn or OTP).
- `restaurant_name` in `get_high_value_review()` is read from live `Restaurant.name` (minor; catalog is immutable).
