# Deploying to Render

## Architecture
    browser --https--> twiggy-genie (:3000, disk: sessions.db) --private http--> twiggy-mcp (:8000, disk: twiggy.db)
    browser --https--> twiggy-mcp /approve   (password approval, so the backend must stay public)

One Docker image, two web services, two disks.

## Persistence and limits
- A Render disk attaches to one service only, so the services never share a database file.
- `twiggy.db` (users, tokens, carts, previews, orders, approvals) is the data of record.
- `sessions.db` holds chat history and the pending preview (24 h). It has its own disk so a redeploy does not drop a
  conversation waiting for "yes". To save cost, remove the genie disk (the plan may then be `free`); sessions reset on restart.
- A service with a disk runs one instance and has a short outage on each deploy. To scale, move to PostgreSQL first.
- Render snapshots disks daily (kept 7 days). Restoring discards later writes.

## Steps
1. Commit and push `production-deployment-fixes`.
2. Render dashboard: New > Blueprint, pick the repo **and that branch**.
3. Enter `GEMINI_API_KEY` when asked (stored by Render, never in git).
4. Auto-deploy is off. Deploy `twiggy-mcp` first, then `twiggy-genie`.
5. If a service named `twiggy-mcp` already exists, check its region (must be Singapore, or change both in `render.yaml`)
   and delete any stale `PUBLIC_URL` / `ENABLE_EVAL_TOKEN` overrides.

## Verify after deploy (not yet done)
    curl https://<mcp>/health            # {"status":"ok",...}
    curl https://<genie>/health          # {"status":"ok"}
    curl https://<genie>/health/mcp      # {"status":"ok"} proves the private link
    curl -i -X POST https://<mcp>/api/eval/token -d '{}'   # 404
Then in the browser: sign up, chat, add to cart, preview, open the approval link (it must be https on the MCP host),
approve, reply yes, watch tracking. Redeploy both services, log in again and check that the profile and order remain.
