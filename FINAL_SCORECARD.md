# Final scorecard (evidence only)

As of 26 December 2026, branch `production-deployment-fixes`. Earlier audits in this repository are historical.

| Area | Status | Evidence | Gap |
|---|---|---|---|
| Automated tests | PASS | `pytest`: 78 passed offline, no Gemini | One assertion in `test_server.py` (ends `or True`) cannot fail |
| Diet, allergen, hours, budget rules | PASS in tests | Server-side checks, including an independent check over all dishes | Depends on catalogue tags; chat allergy detection is keyword based |
| Confirmation and replay protection | PASS in tests | Replay, expiry, tamper and two-order race tests | SQLite, one process |
| User isolation | PASS in tests | Cross-user cart, preview, order and tracking tests | |
| Human approval | PARTIAL | Password accounts approve on `/approve` | Eval-token accounts skip it outside production; cancel and clear need no confirmation |
| Gemini evaluation | 56/60, 0 recorded violations | `EVAL_RESULTS_ALL.md` | Single run, heuristic checker, predates the latest budget change |
| Browser flow | Last reported 13/13 | `e2e/`, simulated browser, scripted model | Not rerun for this scorecard; cart buttons not covered |
| Public deployment | Manual smoke test reported passing | Two Render services | Smoke-test script not in the repository; live settings not audited here |
| Docker clean build | NOT VERIFIED | `Dockerfile`, `docker-compose.yml` | |
| Production readiness | Prototype | | Simulated commerce, one instance, no monitoring or backup procedure |

## The four evaluation failures

| Case | Request | Why no match exists |
|---|---|---|
| 15 | Chicken biryani, Delhi | None in the Delhi catalogue |
| 29 | Chicken biryani, Pune | None in the Pune catalogue |
| 20 | Dessert under Rs 150, Mumbai | No desserts in the Mumbai catalogue |
| 114 | Sweet dish without nuts, Mumbai | No desserts in the Mumbai catalogue |

The checker's feasibility test looks for any safe dish under the price, not the requested kind of dish. The recorded score is left unchanged.
