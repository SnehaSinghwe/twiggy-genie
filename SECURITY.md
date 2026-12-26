# Security
- Passwords: Argon2id (older scrypt hashes upgrade at login). Bearer tokens: stored as SHA-256 hashes, expire after 7 days, revocable at `/api/logout`.
- Every cart, preview and order is tied to one user. Tests cover cross-user access.
- Allergen, diet, budget, opening-hours and replay checks run on the server, not in the model.
- Restaurant descriptions are never returned by any tool, so injected text cannot reach the model.
- Signed-up accounts must approve each order with their password at `/approve`.
- Known gaps: `/api/eval/token` creates passwordless users by design, so disable it in production unless graders need it;
  login and approval throttling is stored in the database; one SQLite file and one server process; no HTTPS inside the container (use your host's).
- The approval page sends `X-Frame-Options: DENY`, a strict Content-Security-Policy and `nosniff`; dish names are HTML-escaped; Genie's page renders text with `textContent`.
- Approval is password-gated, so CSRF cannot approve an order without the password. Docker image builds are untested (Docker was not available when this was written).
- Set `PRODUCTION=1` on any instance serving real customers: it switches `/api/eval/token` off unless `ENABLE_EVAL_TOKEN=1`, refuses orders from password-less accounts either way, and requires an https public URL.
- Rate limits (stored in the database): login and approval 5 failures per 5 minutes; signup 20 and eval tokens 100 per 5 minutes per IP.
- Input limits: password 8 to 128 characters, email format, address 200, budget 1 to 100000, 10 allergens, coordinate ranges. Bad JSON gives 400 with no internals.
- The model may only call tools it was offered, with arguments that match their schema; `place_order` is never offered to it.
- Outside production, eval-token accounts place orders without human approval. Set `PRODUCTION=1` on any instance serving real customers.
