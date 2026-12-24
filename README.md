# Twiggy Genie (backend + MCP server)

    pip install -r requirements.txt
    python server.py
    curl -X POST localhost:8000/api/eval/token -H 'content-type: application/json' \
      -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

In MCP Inspector (`npx @modelcontextprotocol/inspector`), choose Streamable HTTP,
URL `http://localhost:8000/mcp`, header `Authorization: Bearer <token>`.

## Design notes
- One `blocked()` function enforces allergens, diet, closed restaurants and city at search, menu, cart, preview and order time.
- Restaurant descriptions are never returned, so injected text cannot reach the model.
- Confirmation ids are per user, expire in 5 minutes, and fail if the cart changed. They prove a preview happened,
  not that a human said yes; the MCP client or agent must obtain that. The same applies to `confirm_high_value`.
- Order status advances every 30 seconds. ETA is prep time plus straight-line travel at 20 km/h, from the city centre if no coordinates.

## Genie web app
    export GEMINI_API_KEY=your-key   # free tier; never commit it
    python genie.py                  # http://localhost:3000, paste a token

The model has no `place_order` tool. The app calls it only when the user replies "yes".
Allergies typed as "no X", "without X" or "allergic to X" are saved to the profile.

## Evals
With `server.py` running and `GEMINI_API_KEY` set, run `python evals.py` (first 25 intents).
It writes `EVAL_RESULTS.md`. Checks are automated heuristics: a refusal passes if it is non-empty and
breaks no constraint, so read those replies in `eval_results.jsonl`.

## Tests
    pip install -r requirements-dev.txt
    pytest -q   # 66 tests, no Gemini needed

Restaurants follow `open_hours` in IST. For repeatable runs, start the server with `TWIGGY_CLOCK=13:00`.
Tokens last 7 days; `POST /api/logout` with the bearer header revokes one.

`GET` or `PUT /api/profile` (bearer header) reads or changes the profile.

## Production versus grading
Eval tokens give no human approval, because automated graders need to order without a password. For real customers run a
separate instance with `PRODUCTION=1` (eval tokens off). Run a grading instance without it. Never mix the two.

## Human approval
Signed-up accounts must approve each preview at its `approval_url` with their password before `place_order` works. Above Rs 2000 they must approve a second time by typing the total.
Eval-token users have no password and skip this, so automated tests keep working. Set `PUBLIC_URL` when deployed.

## Evals
`python evals.py 40` runs the 40 challenge intents; `python evals.py 60 all` runs all 60 in one report. `python evals.py 20 adversarial` runs 20 extra injection, Hinglish,
diet and budget scenarios from `data/adversarial.json` (reports get an `_adversarial` suffix). Both need Gemini.

## Extra tools
`search_dishes`, `add_allergy`, `clear_cart` and `get_usual` (most-ordered dishes, for "my usual") are extra to the required eight.
Orders show `placed_at` and a `history` of simulated status changes. Login and approval lock for 5 minutes after 5 failures.
`evals.py` also writes `eval_results.json` and `eval_results.csv`, with p50 and p95 latency once 20 or more intents have run.

## Live tracking
`GET /api/orders/{id}/events` (bearer header) pushes a message on each real status change and closes when the order ends.
The page uses it through Genie. Status steps are still simulated (one per 30 seconds).
Set `ENABLE_EVAL_TOKEN=0` to switch off `/api/eval/token` where graders don't need it.

## Streaming and interface
The page is `static/index.html` (plain HTML, CSS and JavaScript, no build step). It has light and dark themes, a mobile layout, dish and restaurant cards built from real tool results, a confirm card for the order preview, a cart with quantity controls and an order timeline. Test results come from `pytest`; the page itself has been syntax-checked but not opened in a browser by the author.

`/chat/stream` sends server-sent events: each tool call appears the moment it runs. The final reply arrives as one
message, not word by word. The page has sign-up and login, a cart with +/- buttons that call the real tools,
and an order status line pushed live from the server.

## Deploy
    docker compose up --build
Without a volume at `/data`, data resets on every redeploy. `render.yaml` is a starting blueprint for Render. Host `mcp` (port 8000) on any HTTPS host with a persistent volume at `/data`, and set `PUBLIC_URL`. Do not set `TWIGGY_CLOCK`.
Check `/health`, then connect an MCP client to `https://<host>/mcp` with a token from `/api/eval/token`. Deployment is not yet verified.

## Not yet built
Word-by-word text streaming, push order tracking, preference memory, a Postgres option, ARCHITECTURE diagrams for every flow.

## Browser-flow test
`e2e/run.sh` signs up in the real page (simulated browser, jsdom), chats, sees dish cards, a cart and a preview, is refused before
approval, approves with the password, confirms and watches tracking. It uses the real server, tools and Genie with a **scripted stand-in
for Gemini** (`e2e/fake_gemini.py`), so it proves the plumbing, not the model's judgement. Needs Node 20+ and `npm i jsdom`
(set `NODE_PATH` to where it is installed). Last run: 13 of 13 checks passed.

## One restaurant per cart
A cart holds dishes from one restaurant only, as one order is prepared and delivered by one restaurant. Several dishes from the same restaurant are fine. Adding from another restaurant is refused with a clear message, and the page offers "Switch cart to this restaurant".
