# Status (matches the code and tests as of this version)
**Tools:** 12 MCP tools: the 8 required plus `search_dishes`, `add_allergy`, `clear_cart`, `get_usual`.
**Tests:** 66 pass locally (`pytest -q`), including all tools over real HTTP with the official MCP client.

| Area | State | Known gap |
|---|---|---|
| Auth | Argon2id (old scrypt hashes upgrade at login), token expiry and revoke, throttle kept in the database | No profile screen, no refresh tokens |
| Commerce | Search, dish search, cart rules, hours, history, simulated steps | No REST commerce API, straight-line ETA, simulated delivery |
| MCP | 12 tools, bearer auth, race tests for checkout and cancel | Not deployed; MCP Inspector and Claude Desktop not tried |
| Consent | Signed-up accounts: password approval; above Rs 2000 a second approval where the total is typed | **Eval-token accounts have no human approval** (the brief needs this); `PRODUCTION=1` turns eval tokens off |
| Genie | Reported by the owner: 42/60 (70%) with 0 violations; follow-up and diet-only fixes since then are not re-measured. Browser flow tested 11/11 with a scripted model | Fixes since then, Hinglish and the page are not re-measured |
| Evals | 60 scenarios, independent checks, reports | Reported 42/60; **not rerun since the fixes** |
| Deploy | Dockerfile, compose, render.yaml, health | Nothing deployed; Docker build untested; SQLite, one process |
