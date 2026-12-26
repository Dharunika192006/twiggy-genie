# Architecture and walkthrough

```mermaid
flowchart TD
  U[React web user] --> A[FastAPI authenticated REST]
  U --> G[Genie agent]
  G --> L[Gemini API function calling]
  L --> G
  G --> M[Official MCP SDK /mcp]
  X[External MCP client] --> M
  M --> B[Commerce service]
  A --> B
  B --> V[Guardrails and transactions]
  V --> DB[(SQLite)]
  DB --> H[Order status reconciler]
  H --> U
```

Single-origin React build is served by FastAPI. /mcp is the SDK Streamable HTTP transport, not a custom protocol. An ASGI middleware validates bearer and allowed origin, sets request-local ContextVar; tools obtain authenticated identity from that context. Stateless requests prevent session crossing. Browser uses REST for manual actions; agent invokes actual MCP through an internal HTTP client. Authenticated profile and constraint data are attached to Gemini instructions as data; catalogue descriptions are removed entirely.

## Database
```mermaid
erDiagram
 USERS ||--o{ TOKENS : owns
 USERS ||--|| CARTS : owns
 USERS ||--o{ CONFIRMATIONS : owns
 USERS ||--o{ ORDERS : owns
 USERS ||--|| CHAT : owns
 RESTAURANTS ||--o{ DISHES : offers
 CARTS }o--o{ DISHES : contains
 ORDERS }o--o{ DISHES : snapshots
```
Users have profile JSON; carts have version, item-ID/quantity map and constraint JSON. Orders snapshot dish prices, address, items and status. SQLite relational owner keys, indexed dish/restaurant and order owner columns. Item snapshots intentionally denormalized for simple transactions and history. SQL parameterization and authenticated user filters enforce ownership. There is no row-level security engine or Supabase. SQLite BEGIN IMMEDIATE serializes writes, including confirmation consumption and order creation.

## Confirmation
```mermaid
sequenceDiagram
 participant Human
 participant Genie
 participant MCP
 participant DB
 Human->>Genie: Order request
 Genie->>MCP: search, add, preview_order
 MCP->>DB: Validate cart and issue random ID
 MCP-->>Genie: Cart, total, ETA, ID, expiry
 Genie-->>Human: Preview; ask yes
 Human->>Genie: yes
 Genie->>MCP: place_order(ID)
 MCP->>DB: Transaction: check ID, owner, expiry, hash, constraints; consume ID and create order
 MCP-->>Human: Order ID
```
Above ₹2,000, additional high-value confirmation is required. The server validates previous preview and creates an approved preview only on a separate explicit call. In Genie the app interprets exact affirmative user turns, not LLM claims. A preview hashes profile, actual cart snapshot (including version), and constraints. Any mutation invalidates that snapshot. Single-use transaction prevents parallel duplicate placement. External MCP client must obtain human consent; bearer call is the authorization boundary and cannot prove a human actually clicked yes.

## Guardrails
- Search screens city, original is_open, profile diet, request diet, allergens, max ETA and budget. Allergen alias list includes peanut/peanuts/groundnuts.
- Add validates entire new cart and price × quantity; remove allows correction even if other items are now invalid.
- Preview and place both recalculate from persistent data. Place atomically consumes ID and clears cart.
- No user_id supplied in tool input, no raw SQL from AI, no restaurant descriptions in output.
- Cart constraints are persisted by search and extracted from user chat for common diet/allergy/price/ETA patterns; budget and ETA constraints only tighten until profile edit or completed order. Profile restrictions always enforced.
- A model cannot call place_order or approve high-value in web chat. It can ask clarification or call tools based on prompt and real tool results. Actual quality must be verified with Gemini eval.

## Lifecycle
```mermaid
stateDiagram-v2
 [*] --> PLACED
 PLACED --> ACCEPTED: 10s
 ACCEPTED --> PREPARING: 25s from placement
 PREPARING --> OUT_FOR_DELIVERY: 60s
 OUT_FOR_DELIVERY --> DELIVERED: 120s
 PLACED --> CANCELLED
 ACCEPTED --> CANCELLED
 PREPARING --> CANCELLED
```
Status reconstructed from server timestamps at track/list calls, persisted current status, deterministic history. No browser-only timer; closed tabs do not stop progression. React polls order list every five seconds. MVP simulator does not push events into chat.

## Key files
- commerce.py: DB schema, seeding, auth, filters, guards, transaction, simulator
- main.py: FastAPI routes, middleware, MCP schemas and tools, Gemini integration, streaming NDJSON trace
- frontend/src/main.jsx: UI, account, chat, cart, tracking, MCP settings
- scripts/seed.py: dataset integrity and extraction
- tests/integration.py: actual protocol and transaction verification
- scripts/eval.py: actual Gemini benchmark runner
- Dockerfile/render.yaml: single-origin hosting blueprint

## Interview questions
Why confirmation in code? LLMs may hallucinate or be manipulated; random, expiring, single-use ID is an enforceable server state machine.
How does agent decide ask vs act? Stored profile and earlier constraints reduce ambiguity; prompt tells it to ask when no clear selection or no match. Strict server guardrails stop unsafe mutations even when model chooses incorrectly. Gemini behavior not yet benchmarked.
What failure changed? Initial HTTP test used an inherited unsupported SOCKS proxy. Direct loopback client configured trust_env=False; protocol checks then succeeded. Do not claim a Gemini benchmark improvement before running it.
