# Twiggy Genie — Food your way

A competition-ready **source-code candidate**, not a published service. React/Vite + Python FastAPI + SQLite + official MCP Python SDK + Gemini REST tool calling. The supplied official catalogue remains unchanged; the original restaurant and dish IDs are primary keys. No payments or real restaurant fulfillment occur.

## Quick start — Windows 11 / VS Code

1. Extract the supplied project ZIP. Open the extracted `twiggy-genie` folder in VS Code.
2. Install Python 3.12 and Node.js 22 LTS if missing. Open Terminal → New Terminal (PowerShell).
3. Run the commands below individually from the project folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

4. Obtain your own Gemini API key at https://aistudio.google.com/apikey. Open `.env` in VS Code and set `GEMINI_API_KEY=your_actual_key`. Never commit this file. Model name is configurable via GEMINI_MODEL. Without the key, signup, browsing, cart, ordering, MCP and status tracking still work, but chat returns a configuration notice.
5. The ZIP includes a prebuilt frontend. If you modify the React code, rebuild it:

```powershell
cd frontend
npm ci
npm run build
cd ..
```

6. Start the server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

7. Open http://127.0.0.1:8000 in Chrome. Sign up with an email/password, choose your city, diet, allergens and default budget. Enter an address. Browse or ask Genie. No demo password is hardcoded. Try "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian". Confirm the preview manually.
8. Keep the terminal open. Ctrl+C stops the server. SQLite file `twiggy.sqlite3` persists accounts, carts and orders between restarts.

No PowerShell execution-policy change or venv activation is necessary. API docs: http://127.0.0.1:8000/docs. Health: http://127.0.0.1:8000/api/health.

## Dataset

Included privately in this ZIP: original restaurants.json (120), dishes.json (3,000), intents.json (40). On first start the system seeds SQLite idempotently. To re-extract your original official ZIP:

```powershell
.\.venv\Scripts\python.exe scripts/seed.py "C:\path\1797832421911-twiggy_genie_v1.zip"
```

Restaurant descriptions are preserved in storage but never exposed to the AI or rendered in the app. City centre coordinates are deterministic defaults; profile API accepts explicit lat/lng. The application does not geocode street addresses. One restaurant per cart; delivery speed 20 km/h, cart ETA = max dish prep + Haversine travel time, rounded up. No hidden fee. Dataset is_open flag is authoritative.

## MCP: required exact endpoint and token

MCP uses actual official SDK Streamable HTTP, stateless JSON responses. All requests to /mcp require Authorization: Bearer. No session sharing. External clients must obtain human approval before invoking place_order; the server enforces preview, expiry, identity, matching cart and one-time use regardless of client.

PowerShell:

```powershell
$base = "http://127.0.0.1:8000"
$body = @{diet="veg";allergens=@("peanut");city="Chennai";budget=500} | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body $body).token
$token
```

Each request creates an isolated evaluation account. Token is valid for 7 days; only SHA-256 token hashes are stored. Treat the token as a password.

MCP Inspector (requires Node):

```powershell
npx @modelcontextprotocol/inspector
```

Choose Streamable HTTP, URL http://127.0.0.1:8000/mcp, add Authorization header with value Bearer + token (or use its bearer token field), then Connect. Inspector versions differ; use the transport and bearer header controls. List tools, search, add a returned dish ID, preview, then place with that exact confirmation_id. Do not test real order approval without consent. For remote Inspector origin allowlist, configure MCP_ALLOWED_ORIGINS to exact trusted origins. Server checks Origin and bearer for every call.

| Tool | Key inputs | Behavior |
|---|---|---|
| search_restaurants | query, cuisine, diet, allergens, budget, max_price, min_rating, max_eta_minutes, spice filters, limit | Safe eligible dishes + restaurants, persists explicit safety constraints |
| get_menu | restaurant_id, filters | Safe menu including exact IDs |
| add_to_cart | dish_id, quantity, operation, replace_dish_id | add/set/remove/swap; validates entire cart |
| view_cart | none | actual total, ETA, items and budget |
| preview_order | previous_confirmation_id, confirm_high_value (optional) | five-minute confirmation ID, high-value warning |
| place_order | confirmation_id | atomic, single-use order placement |
| track_order | order_id | own status + timestamp history |
| cancel_order | order_id | before out-for-delivery only |

MCP results are typed envelopes: ok, data, error, message. SDK publishes input and output schemas. The supplied integration script initializes a real client and invokes all tools.

## Tests and actual results (local)

```powershell
.\.venv\Scripts\python.exe tests/integration.py
```

Verified: **38 integration checks passed**, including actual HTTP MCP initialization, all eight tools, signup/login, profile isolation, dataset counts, diet, allergens, budget, closed restaurants, invalid IDs, high-value confirmation, expired/reused/cross-user/stale confirmations, concurrent placement, delivery reconciliation and cancellation. All **40 official intent profiles** were also exercised through MCP catalogue filtering in 1.49 seconds; this is NOT the 40-intent natural-language benchmark. See tests/results.txt.

React production build succeeded and the HTML was served over HTTP. A Playwright UI smoke test could not launch because this environment lacked a Chromium executable; no browser-level pass is claimed. The optional tests/browser_smoke.py can be run locally with Playwright and CHROMIUM_PATH pointing to Chrome/Chromium. The full Gemini agent benchmark has **not** been run because no Gemini API key was available. Do not report 40/40 agent task success or a fabricated cost.

With a configured Gemini key and server running, use:

```powershell
.\.venv\Scripts\python.exe scripts/eval.py --url http://127.0.0.1:8000 --limit 25
```

For all 40 change --limit 40. The runner creates fresh users, submits the official intent to the real agent, checks cart/confirmation and constraints, submits an explicit "yes" as a separate turn when applicable, then reports task success, violations, average calls, latency and token usage. Set --input-price and --output-price to your verified USD rates per million tokens for estimated cost; otherwise cost is null. It writes eval-results.json and eval-results.md. Its semantic checks are conservative heuristics and should be reviewed manually, especially clarifying/refusal quality. Copy actual summary to this README before submission.

### One observed development failure
Initial local HTTP verification failed because the execution environment advertised a SOCKS proxy but httpx did not have SOCKS support. The local MCP client was corrected to use trust_env=False, allowing direct loopback requests; an isolated subprocess starts the server during tests. The complete protocol test then passed. No actual Gemini eval failure has been observed because credentials are absent.

## Deploy and submit

1. Create a NEW public GitHub repository after the brief unlock time. In VS Code terminal:

```powershell
git init
git add .
git commit -m "Build Twiggy Genie"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/twiggy-genie.git
git push -u origin main
```

The dataset JSON files are gitignored by default because redistribution permission is not established. If competition rules permit public redistribution, explicitly stage them using `git add -f data/*.json` before committing. Otherwise retain them privately; Docker can download the official ZIP at build time using the public dataset URL as documented below. Do not upload .env or SQLite databases. Review git status.

2. Deploy Docker on a service supporting public HTTP, environment variables and persistent disk. A Render blueprint is supplied as an example (paid persistent disk plan is selected; confirm current pricing/availability before purchase). Connect repository, use Docker runtime, add GEMINI_API_KEY secret and TWIGGY_DB pointing to mounted persistent storage (e.g. /var/data/twiggy.sqlite3). Keep one application process/replica with SQLite. Docker builds React and serves site + /api and /mcp on one public origin. Docker build can fetch official dataset if JSON isn't present in repo.
3. Ensure persistent disk directory is writable. On another hosting provider, set appropriate PORT; internal MCP URL defaults to 127.0.0.1:$PORT/mcp. Set MCP_INTERNAL_URL only if different.
4. Visit deployed /api/health and confirm counts. Open public site in incognito. Sign up a non-privileged demo account, verify chat with your key, test /api/eval/token and /mcp via Inspector. Run the eval script against the live URL; update README with real results. Keep service running through the competition's required availability period.
5. Fill in actual URLs and demo credentials (competition-only disposable account, no real personal data). Do not claim it is live until checked.

Public URL: **not deployed yet**.
Public repo URL: **not created yet**.
Demo login: **create on deployed site**.
MCP URL: `https://YOUR_HOST/mcp`.
Evaluator endpoint: `https://YOUR_HOST/api/eval/token`.

## Feature status

| Requirement | Status |
|---|---|
| M1 auth + profile + per-user storage | Implemented and local integration tested |
| M2 commerce, ETA, lifecycle, closed restaurant | Implemented and local integration tested |
| M3 official MCP protocol, exact endpoints | Implemented and local integration tested; external remote deployment pending |
| M4 Gemini tool calling, dialogue, preview & explicit yes | Implemented in source; requires live Gemini verification |
| M5 server guardrails | Implemented, main checks tested; no formal security audit |
| M6 25+ intent agent eval | Script implemented, live execution blocked by key; not fulfilled yet |
| G1 tool trace | Incremental tool events; final Gemini reply delivered as one event, not token-by-token |
| G2 preference memory | Not implemented |
| G3 tracking | Persisted status reconciled on read; UI polls every 5s, no SSE status push |
| Bonus voice | Browser speech input/output, not browser-tested |
| Bonus Hinglish | Gemini can interpret if model supports it, not tested |
| Group orders/weather/time suggestions | Not implemented |
| Engineering docs/tests | Included; deployment and public repo pending |

## Security and limitations

Passwords use salted scrypt; opaque tokens are random, hashed at rest, expiring. No external payment. Public eval endpoint creates isolated accounts, with process-local request limits; production needs stronger distributed abuse prevention and cleanup. Browser token kept in localStorage for demo convenience (production should use stronger XSS defenses/session storage). Use HTTPS in deployment. No real kitchen cross-contamination guarantees; dataset declared allergen information only. Budget is a strict upper bound, may be changed by authenticated user in Profile. Current query safety constraints remain for active cart, and clear after order/profile change. User should remove incompatible cart items if preferences change. High-value external MCP approval is client-attested; server requires second preview with previous token. No model tool may approve high value or invoke place_order in web chat. SQLite is single-instance, not intended for horizontally scaled production. Cancellation allowed only PLACED/ACCEPTED/PREPARING; status simulator based on persisted time, accelerated to 120 seconds. No password reset or GPS geocoding.

## Walkthrough and AI use

Read ARCHITECTURE.md and AI_USAGE.md. Understand backend checks and MCP transport before submission; do not present generated code as personally written without review.
