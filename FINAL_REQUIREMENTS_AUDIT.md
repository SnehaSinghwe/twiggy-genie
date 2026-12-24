# Requirements audit
Evidence levels: **T** unit or integration test run locally, **R** run on a real machine, **-** not done.

| Requirement | Evidence | Gap |
|---|---|---|
| M1 signup, login, profile, per-user data | T | Argon2/bcrypt not used (scrypt is); no refresh tokens |
| `/api/eval/token` contract | T | Passwordless by design; `ENABLE_EVAL_TOKEN=0` turns it off |
| Token expiry, revocation, login throttling | T | Throttle is in memory, so it resets on restart |
| M2 search, menus, cart, ETA, hours, lifecycle | T | ETA is straight-line distance at 20 km/h; delivery is simulated; no separate REST commerce API |
| M3 eight MCP tools, Streamable HTTP, bearer auth | T (official Python client) | Not tried in Claude Desktop, Cursor or Inspector; not deployed |
| Confirmation id bound to user, cart, profile, expiry; replay and tamper rejected | T | A confirmation id is not proof of human consent |
| Human consent | T for signed-up accounts (password approval) | Eval-token users have none; Genie relies on its own "yes" check |
| Above Rs 2000 | T | Two calls are needed, but one caller can make both |
| M4 Genie multi-turn, clarifying question, "yes" gate | R for intent 1 and a 40-intent run (25/40 before fixes) | Fixes since then have not been re-measured; Hinglish is prompt-only and untested |
| M5 allergen, diet, Jain, eggetarian, hours, budget, injection | T (39 tests; races over real HTTP) | Budget set by the user is a hard cap; the default Rs 500 only warns |
| M6 evals | R, on my own machine (result files were not in the zip you reviewed) | No 20 extra adversarial LLM scenarios; no rerun; reports are generated but not yet produced from a run |
| G1 streaming | T (tool events live; reply in one piece) | No word-by-word text |
| G2 memory | T (`get_usual`) | No view or clear control |
| G3 live tracking | T (server push) | Delivery steps are simulated |
| Engineering: Docker, health, README, SECURITY.md | Files only | **Not deployed**; SQLite, not Postgres; one process only |

Owner-reported Gemini run: 42/60 passed, 0 violations. Not independently verified by the author (result files not seen).
Browser flow (signup, chat, cards, cart, approval, confirm, tracking): 11/11 with a scripted model, `e2e/run.sh`.
