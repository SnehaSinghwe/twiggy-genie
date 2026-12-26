# Twiggy Genie

A food-ordering agent in English and Hinglish: a web app, a Gemini tool-calling agent and an MCP server with 12 tools. Safety rules are enforced in server code, not by the model.

- Web app: https://twiggy-genie-uiey.onrender.com
- MCP server: https://twiggy-genie-mcp-uwor.onrender.com/mcp

**Simulated service.** Restaurants and dishes are sample data. There is no real payment, restaurant or delivery partner, and order status advances on a timer.

## Quick start (backend + MCP server)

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
    python genie.py                  # http://localhost:3000, sign up in the page

The model has no `place_order` tool. The app calls it only when the user replies "yes".
Allergy words near cues such as "no", "without", "free" or "allergic" are saved to the profile. This is a simple keyword
match: it can add an allergy from a negated sentence, can miss phrasings such as "I can't eat X", and does not cover sesame, fish or mustard.

## Tests
    pip install -r requirements-dev.txt
    pytest -q   # 78 tests, no Gemini needed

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
Needs `server.py` running and `GEMINI_API_KEY` set. Without arguments, `python evals.py` runs the first 25 intents.
`python evals.py 40` runs the 40 challenge intents; `python evals.py 60 all` runs all 60 in one report. `python evals.py 20 adversarial` runs 20 extra injection, Hinglish,
diet and budget scenarios from `data/adversarial.json` (reports get an `_adversarial` suffix). Delete the matching `.jsonl` file to start a run over.

The committed run ([EVAL_RESULTS_ALL.md](EVAL_RESULTS_ALL.md)) passed 56 of 60 with no recorded constraint violations.
The four failures (15, 20, 29, 114) ask for food the sample data does not have in that city. The checks are heuristics and
also pass some weak replies, such as offers of cuisines that are not in the data, so this is not an accuracy figure.
The run predates the latest budget-enforcement change.

## Extra tools
`search_dishes`, `add_allergy`, `clear_cart` and `get_usual` (most-ordered dishes, for "my usual") are extra to the required eight.
Orders show `placed_at` and a `history` of simulated status changes. Login and approval lock for 5 minutes after 5 failures.
`evals.py` also writes `eval_results.json` and `eval_results.csv`, with p50 and p95 latency once 20 or more intents have run.

## Live tracking
`GET /api/orders/{id}/events` (bearer header) pushes a message on each real status change and closes when the order ends.
The page uses it through Genie. Status steps are still simulated (one per 30 seconds).
Set `ENABLE_EVAL_TOKEN=0` to switch off `/api/eval/token` where graders don't need it.

## Streaming and interface
The page is `static/index.html` (plain HTML, CSS and JavaScript, no build step). It has light and dark themes, a mobile layout, dish and restaurant cards built from real tool results, a confirm card for the order preview, a cart with quantity controls and an order timeline. The page flow is checked in a simulated browser (see below).

`/chat/stream` sends server-sent events: each tool call appears the moment it runs. The final reply arrives as one
message, not word by word. The page has sign-up and login, a cart with +/- buttons that call the real tools,
and an order status line pushed live from the server.

## Deploy
    docker compose up --build
Without a volume at `/data`, data resets on every redeploy. `render.yaml` deploys two services with separate disks; see [DEPLOYMENT.md](DEPLOYMENT.md). Do not set `TWIGGY_CLOCK`.
Check `/health`, then connect an MCP client to `https://<host>/mcp` with a bearer token. `/api/eval/token` is off in `render.yaml`.
The two services above are deployed on Render. A manual live smoke test passed; its script is not part of this repository.

## Not yet built
Word-by-word text streaming, preference memory beyond order history, a Postgres option, confirmation before cancelling or clearing from chat.

## Browser-flow test
`e2e/run.sh` signs up in the real page (simulated browser, jsdom), chats, sees dish cards, a cart and a preview, is refused before
approval, approves with the password, confirms and watches tracking. It uses the real server, tools and Genie with a **scripted stand-in
for Gemini** (`e2e/fake_gemini.py`), so it proves the plumbing, not the model's judgement. Needs Node 20+ and `npm i jsdom`
(set `NODE_PATH` to where it is installed). Last run: 13 of 13 checks passed.

## One restaurant per cart
A cart holds dishes from one restaurant only, as one order is prepared and delivered by one restaurant. Several dishes from the same restaurant are fine. Adding from another restaurant is refused with a clear message, and the page offers "Switch cart to this restaurant".
