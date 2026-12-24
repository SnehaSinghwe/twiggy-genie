# API reference
Bearer token in the `Authorization` header unless noted. Errors are JSON `{"error": "..."}`.

## HTTP (port 8000)
| Route | Purpose |
|---|---|
| `POST /api/signup` `{email, password (8+), profile}` | Create an account, returns `{token}` |
| `POST /api/login` `{email, password}` | Returns `{token}`; 429 after 5 failures in 5 minutes |
| `POST /api/logout` | Revokes the presented token |
| `GET`/`PUT /api/profile` | Read or change diet, allergens, city, address, budget; a change voids open previews |
| `POST /api/eval/token` `{diet, allergens, city, budget}` | Test user and token (no auth); disable with `ENABLE_EVAL_TOKEN=0` |
| `GET /api/orders/{id}/events` | Server-sent events, one message per status change |
| `GET`/`POST /approve?id=` | Human approval page (password) for signed-up accounts |
| `GET /health` | Liveness and dataset counts |
| `POST /mcp` | MCP over Streamable HTTP |

## MCP tools
Required: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
Extra: `search_dishes`, `add_allergy` (add only), `clear_cart`, `get_usual`.
`preview_order(max_total?)` returns `confirmation_id` (5 minutes, single use, bound to user, cart and profile).
`place_order(confirmation_id, confirm_high_value?)`: above Rs 2000, signed-up accounts need a second approval at `approval_url`; eval-token accounts are refused on the first call.

## Genie (port 3000)
`POST /chat/stream` (SSE: `tool` events then `done`), `POST /tool` (cart and tracking tools only),
`POST /orders/events` (SSE proxy), `/api/{signup,login,logout,profile}` (proxy), `GET /health`.
