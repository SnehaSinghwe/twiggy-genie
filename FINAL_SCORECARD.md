# Final scorecard (evidence only)
Author's sandbox: pytest 66 passed, browser-flow test 13 of 13 (scripted model). Docker, public hosting and Gemini were not available to the author.

## Objectives
| # | Objective | Status | Evidence | Gap |
|---|---|---|---|---|
| 1 | No auth or eval-token bypass | **PARTIAL** | Eval tokens are rate limited (100 per 5 min per IP), isolated per user, tested as unable to use a customer's preview; `PRODUCTION=1` turns them off | Eval-token accounts still place orders without human approval, because the brief requires a token that works as the MCP bearer. Run graders and real customers on separate instances |
| 2 | Atomic confirmation, replay protection | **PASS** | Race test over HTTP: two simultaneous `place_order` give one order; replay, expiry, tamper tests | SQLite, one process |
| 3 | User isolation | **PASS** | Cross-user cart, preview, order, tracking tests; eval user vs customer test | |
| 4 | Auth, rate limit, validation, errors | **PASS** | Argon2id, token expiry and revoke, database-backed throttles, profile bounds, bad JSON gives 400, no SQL text leaked; 12 new tests | No CSRF token (approval needs the password) |
| 5 | SQLite versus PostgreSQL | **PASS (decision)** | WAL and busy timeout set; see ARCHITECTURE.md for why Postgres is not justified for one process | Needed before running more than one instance |
| 6 | Persistence and recovery | **PASS** | Restart test: token, profile and login survive a server restart | No backup procedure |
| 7 | Gemini tool-call validation | **PASS (unit)** | Model calls are checked against each tool's schema; unknown tools (including `place_order`) are rejected; invented spending limits stripped | Behaviour with the real model not measured |
| 8 | 60 Gemini scenarios, 90%+ | **NOT VERIFIED** | Owner reported 42 of 60 (70%) before fixes; files not seen by the author | Rerun needed; target unproven |
| 9 | Adversarial tests and regressions | **PARTIAL** | 20 adversarial Gemini scenarios included in the owner's run; 66 deterministic tests | Adversarial results not seen |
| 10 | Every frontend workflow | **PARTIAL** | Signup, login (right and wrong password), chat, cards, cart, approval, confirm, tracking: 13 checks in a simulated browser | Not opened in a real browser by the author; quantity buttons and switch-restaurant button untested |
| 11 | Docker Compose clean build | **NOT VERIFIED** | Files exist | Docker unavailable to the author |
| 12 | Public HTTPS deployment | **NOT VERIFIED** | `render.yaml`, health route | Not deployed |
| 13 | Docs | **PASS** | README, ARCHITECTURE, SECURITY, API reference, status | |

## Acceptance criteria
| Criterion | Status |
|---|---|
| Zero critical or high security findings | **FAIL (open)**: eval-token accounts skip human approval; Docker and deployment unaudited |
| Zero diet or allergen violations | **PASS in tests** (all 3,000 dishes against an independent check); 0 in the owner's reported run |
| No duplicate orders from replay | **PASS** |
| No cross-user leakage | **PASS** |
| 90% of 60 Gemini scenarios | **NOT VERIFIED** (last reported 70%) |
| All automated tests pass | **PASS** (66 of 66, author's sandbox) |
| Clean Docker build and deployed health check | **NOT VERIFIED** |

## Rubric estimate
Auth 8/10, Commerce 10/15, MCP 14/20, Agent 13/20, Guardrails 13/15, Evals 7/10, Engineering 7/10. **Total about 72** (range 68 to 76). Not deployed and evals not rerun, so it cannot honestly be higher.
