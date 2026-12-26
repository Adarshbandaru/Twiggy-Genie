# Twiggy Genie — Submission Readiness Report

Date: 2026-12-26

## Phase 1 — Repository and release audit

### Repository state

- Branch: `main`
- Origin: `https://github.com/Adarshbandaru/Twiggy-Genie.git`
- Recent history: two commits, with the latest implementation/hardening commit dated 2026-12-26
- Public visibility: not independently verified from this environment
- Working tree: implementation and documentation changes are uncommitted

### Intended implementation changes

- Backend order-history list/detail APIs
- Frontend order-history screen and navigation
- Warm ivory/espresso/terracotta frontend redesign
- Focused order-history and frontend tests
- Submission-facing README and architecture documentation

### Release blockers from the working tree

- No public deployment URL has been verified
- README and architecture were previously stale; they have now been updated
- Evaluator credentials must not be invented or published
- Final commit and optional release tag require explicit approval

### Secret review

- `.env.example` contains placeholders only
- No real API key, database password or private credential was added to source
- Read-only Git-history secret-pattern scan found 0 matches for AWS keys, GitHub tokens, private-key headers, generic service tokens and PostgreSQL URLs containing embedded credentials
- This is a pattern scan, not a complete cryptographic secret audit or provider-side deployment-secret review
- The public repo/remote has no currently approved deployment instruction that verifies secret hygiene
- Secret values must be excluded from Git history and browser environment variables

### Production configuration verification

- Placeholder production settings passed `Settings.validate_production_config()` with HTTPS origins, secure cookies and explicit WebAuthn/MCP settings
- This validates configuration shape only; it does not verify a real domain, TLS certificate, DNS, managed PostgreSQL or deployed service

## Phase 2 — Documentation

Updated:

- `README.md`
- `docs/ARCHITECTURE.md`

Both now describe the implemented MCP tools, security model, local setup, database operations, tests, evaluator flow, AI usage and limitations without claiming a public deployment or live Groq use.

## Phase 3 — Evaluator experience

Recommended safe strategy:

1. Use the UI's Create account flow for evaluator onboarding.
2. Do not publish a shared real password or private email.
3. Optionally seed disposable evaluator accounts at deployment time through an explicit, non-production script.
4. Use `POST /api/eval/token` for MCP-only evaluation by creating a fresh evaluation user and returning a scoped bearer token.
5. Provide a first-run journey: create account, save address, search, add to cart, preview, place, view history and track.
6. For high-value orders, require browser passkey enrollment and WebAuthn approval; do not provide a bypass credential.

Demo seed data should contain no real person information and should not expose any secret.

## Phase 4 — Deployment readiness

Minimum public deployment requirements:

- A container host or PaaS supporting Docker
- Managed PostgreSQL or a persistent containerized PostgreSQL service
- HTTPS public domain
- Persistent database volume
- Correct production environment variables
- CORS/browser origin allowlist set to the exact HTTPS frontend origin
- WebAuthn RP ID and allowed origin set to the exact HTTPS domain
- Secure cookies enabled
- Internal `/mcp` URL reachable from the backend process
- Optional Groq API key if live Groq mode is desired

Required environment groups:

| Area | Variables |
| --- | --- |
| Database | `DATABASE_URL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` |
| Auth/session | `APP_ENV`, `COOKIE_SECURE`, `TOKEN_TTL_HOURS`, `BROWSER_ALLOWED_ORIGINS` |
| WebAuthn | `WEBAUTHN_RP_ID`, `WEBAUTHN_ALLOWED_ORIGINS` |
| MCP | `INTERNAL_MCP_URL`, `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS` |
| LLM | `GROQ_API_KEY` optional, `GROQ_MODEL` optional |
| Frontend | `VITE_API_BASE_URL` or equivalent build-time API configuration |

External services/cost considerations:

- Container hosting: provider-dependent
- PostgreSQL: provider-managed cost or a persistent server
- Domain/TLS: domain cost; TLS may be included by the host
- Groq: optional paid/provider usage; no key or quota is bundled
- No paid food/catalog inventory or payment API is required

No deployment was performed.

## Phase 5 — Final submission checklist

| Item | Status |
| --- | --- |
| Public GitHub repository | Needs final confirmation |
| Repository created after brief unlock | Review against GitHub metadata before submission |
| README accurate | Prepared |
| Architecture accurate | Prepared |
| Public live URL | BLOCKED — not verified |
| Health endpoint | Local only: frontend 5180 and backend 8010 return 200 |
| Incognito live journey | BLOCKED until public deployment |
| Evaluator login/demo journey | Use UI registration or fresh `/api/eval/token`; no published credentials |
| MCP `/mcp` connectivity | Implemented; public transport not verified |
| Exact eight MCP tools | Confirmed in source |
| Core cart/order guardrails | Implemented |
| M6 evaluation harness | M6.1: 19 PASS, 12 FAIL, 22 NOT_VERIFIABLE; 0 violations; 1.17 MCP calls/task; 720.18 ms average; deterministic fallback; cleanup PASS |
| Backend suite | 67 passed in prior actual run |
| Focused order-history fixtures | 2 passed in prior actual run |
| Frontend suite | 25 passed in prior actual run |
| Production build | Passed in prior actual run |
| Security/secrets review | `.env.example` is placeholder-only; no real secret value found |
| AI usage disclosure | Documented |
| Final commit | Needs explicit approval |
| Release tag | Needs explicit approval |

## Proposed release actions for approval

1. Review this readiness report and the updated documentation.
2. Choose a public deployment provider.
3. Create a public HTTPS domain and managed PostgreSQL service.
4. Set production environment variables and a secure evaluator onboarding path.
5. Deploy, verify `/health`, `/mcp`, login, cart, preview, order and history, and run an incognito pass.
6. Commit the implementation and documentation changes with the required co-author trailer.
7. Optionally add and push a release tag.
8. Submit the public repository URL and verified live URL.

No commit, tag, push, deployment or paid-service action is included in this preparation.
