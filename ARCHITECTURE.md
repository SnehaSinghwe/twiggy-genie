# Architecture
```mermaid
flowchart LR
  B[Browser] --> G[genie.py] --> L[Gemini]
  G -- MCP + user token --> S[server.py]
  C[Other MCP clients] -- MCP + user token --> S
  S --> DB[(SQLite)]
  S --> J[Dataset JSON]
```
```mermaid
stateDiagram-v2
  Cart --> Previewed: preview_order
  Previewed --> Cart: cart changes
  Previewed --> Placed: user says yes, place_order
  Placed --> [*]
```
- Guardrails live in `blocked()` and the order tools, so no client or model can skip them.
- Signed-up accounts approve previews with their password. Eval-token users rely on the client for consent.
- Genie sessions are stored in SQLite and expire after a day.

## Database decision
SQLite in WAL mode with a 5 second busy timeout. The server runs tool calls one at a time in a single process, and checkout uses
`begin immediate`, so double orders and double cancels are impossible there (tested over HTTP). PostgreSQL is not justified for
one instance and would add risk before the deadline. **Move to PostgreSQL before running more than one server instance**, because the
approval, throttle and session tables would then need real multi-writer transactions.
