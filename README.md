# Twiggy Genie

**Your cravings. Your rules. Your Genie.**

An AI-powered food ordering platform that turns natural-language requests into safe, constraint-aware orders using the Model Context Protocol (MCP).

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-Persistence-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![MCP](https://img.shields.io/badge/MCP-Streamable_HTTP-252525)](https://modelcontextprotocol.io/)

**Developer:** Dharunika B · B.Tech Information Technology  
**Repository:** [Dharunika192006/twiggy-genie](https://github.com/Dharunika192006/twiggy-genie)  
**Deployment:** Local application verified; public deployment pending.

## Project overview

Twiggy Genie bridges conversational AI and a traditional commerce system. Instead of manually browsing restaurant menus, users can describe what they want in a single request:

> Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian.

The Gemini-powered agent interprets the request, invokes authenticated MCP tools, finds eligible dishes, updates the cart and presents an order preview. The user must explicitly confirm before an order is placed.

The key design principle is **AI interprets; the backend validates and authorizes**. Dietary preferences, allergen restrictions, total budget, restaurant availability and order confirmation are enforced by server-side business logic, not left to the language model.

## Live Demo

- [Live Application](https://twiggy-genie.onrender.com)
- [API Documentation](https://twiggy-genie.onrender.com/docs)
- [Backend Health](https://twiggy-genie.onrender.com/api/health)

**Remote MCP Endpoint:**
https://twiggy-genie-kvak.onrender.com

The application is deployed on Render using Docker.
Remote MCP initialization and discovery of all eight
mandatory tools have been successfully verified using
the official Python MCP SDK over Streamable HTTP.

## Highlights

| Metric | Verified result |
|---|---:|
| Restaurants | 120 |
| Menu items | 3,000 |
| Supported cities | 6 |
| Distinct dish illustrations | 46 |
| Registered MCP tools | 8 |
| Local integration checks passed | 38/38 |
| Official intent profiles checked for catalogue safety | 40/40 |
| End-to-end AI evaluation success | 18/25 (72%) |
| Recorded constraint violations in optimized evaluation | 0 |

The 40 profile-based catalogue checks are separate from the 25 natural-language agent evaluations.

## Key features

- **Conversational ordering:** Gemini function calling supports natural-language requests, follow-up questions, quantity changes and dish substitutions.
- **Personalized recommendations:** Filters by diet, allergens, cuisine, city, spice level, rating, price and estimated delivery time.
- **Secure user profiles:** Email/password authentication, isolated carts and orders, adjustable dietary preferences and default budget.
- **Live cart and checkout:** Real server-calculated prices, quantity updates, order preview, budget tracking and confirmation.
- **Authenticated MCP service:** Eight typed tools via an official Python MCP SDK Streamable HTTP endpoint.
- **Order tracking:** Accelerated, timestamp-based delivery simulation with persistent order status and cancellation rules.
- **Transparent tool trace:** Shows actual tool executions and blocked operations during a conversation.
- **Product interface:** Responsive React storefront with local AI-generated dish illustrations for all catalogue entries.

Food photographs are illustrative, not restaurant-supplied photographs or evidence of particular ingredients.

## Architecture

```mermaid
flowchart TD
    User[User] --> UI[React Web Application]
    UI --> Agent[Genie Conversational Agent]
    Agent <--> Gemini[Gemini API]
    Agent --> MCP[Authenticated MCP Server /mcp]
    External[External MCP Client] --> MCP
    UI --> REST[FastAPI Commerce API]
    MCP --> Service[Commerce Service]
    REST --> Service
    Service --> Guardrails[Server-side Validation]
    Guardrails --> DB[(SQLite Database)]
    Service --> Tracker[Order Lifecycle Simulator]
    Tracker --> DB
```

The web agent and external MCP clients use the same commerce operations. This ensures the AI interface cannot bypass validations that apply to ordinary checkout.

### Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, CSS |
| Backend | Python 3.12, FastAPI, Uvicorn |
| AI agent | Gemini API, function calling (`gemini-3.5-flash-lite` verified locally) |
| Protocol | Official MCP Python SDK, Streamable HTTP |
| Database | SQLite |
| Validation | Pydantic and centralized commerce rules |
| Authentication | Salted scrypt password hashes and expiring opaque bearer tokens |
| Testing | Python integration tests and official intent evaluation runner |
| Deployment configuration | Docker and Render blueprint |

## How Genie works

1. **Understand the intent:** Extract the user's food preferences and constraints from the request and their profile.
2. **Search the catalogue:** Retrieve eligible dishes through MCP with authoritative prices and delivery estimates.
3. **Validate and update the cart:** Enforce diet, allergen, city, restaurant availability and total-budget rules.
4. **Generate an order preview:** Calculate the final total and issue a short-lived, single-use confirmation ID.
5. **Ask for approval:** Show the exact cart and wait for an affirmative user action.
6. **Place the order:** Revalidate the cart, consume the confirmation atomically and create the order.
7. **Track delivery:** Reconcile the persisted order state from server timestamps.

### Demonstrated conversation

| User request | Observed application behavior |
|---|---|
| Spicy vegetarian food under ₹300, no peanuts, within 30 minutes | Recommended Mysore Masala Dosa at ₹272, ETA 20 minutes, and generated a preview |
| Make it two | Blocked ₹544 total because it exceeded ₹300 |
| Swap it for something less spicy | Updated the cart to Masala Dosa, spice level 2, ₹272, ETA 23 minutes |
| Yes | Created a simulated order after the updated preview |

## Model Context Protocol

The MCP server exposes the following typed tools at `/mcp` over authenticated Streamable HTTP.

| Tool | Purpose |
|---|---|
| `search_restaurants` | Discover restaurants and dishes matching user constraints |
| `get_menu` | Retrieve eligible items for a restaurant |
| `add_to_cart` | Add, remove, change quantity or atomically swap a dish |
| `view_cart` | Retrieve the authenticated user's cart |
| `preview_order` | Validate a cart and generate a confirmation ID |
| `place_order` | Atomically create an order using a valid confirmation ID |
| `track_order` | Retrieve the authenticated user's order status |
| `cancel_order` | Cancel an eligible order before dispatch |

### Authenticate a test client

The following PowerShell commands create a fresh isolated evaluation user with a valid bearer token:

```powershell
$base = "http://127.0.0.1:8000"
$profile = @{
  diet = "veg"
  allergens = @("peanut")
  city = "Bengaluru"
  budget = 500
} | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body $profile).token
```

Use `Authorization: Bearer <token>` on requests to `http://127.0.0.1:8000/mcp`. Tokens expire after seven days; the database stores token hashes, not plaintext tokens. Never commit a token or API key.

MCP connection and all eight tools were verified with the official Python SDK through `tests/integration.py`. The MCP Inspector was also attempted, but its automatic OAuth registration flow did not interoperate with this bearer-token-only server; Inspector-specific verification remains pending. External clients must obtain human approval before invoking `place_order`.

## Security and engineering decisions

- **Allergen and diet validation:** Search, cart mutation, preview and placement enforce the authenticated profile and active request constraints.
- **Budget enforcement:** Uses authoritative dish prices multiplied by quantities; unsafe changes are rejected.
- **Confirmation state machine:** Cryptographically random IDs bind to the user, current cart snapshot, total and constraints; they expire after five minutes and cannot be reused.
- **High-value orders:** Orders above ₹2,000 require an additional confirmation.
- **Prompt injection resistance:** Untrusted restaurant descriptions remain in storage and are omitted from the model's tool context.
- **Per-user isolation:** Bearer tokens determine identity; client-provided user IDs do not grant access to other accounts.
- **Atomic placement:** SQLite write transactions serialize validation, confirmation consumption and order creation, preventing duplicate concurrent placement.
- **ETA calculation:** Maximum dish preparation time plus estimated travel time from the Haversine distance at a documented 20 km/h average speed, rounded up.
- **Database persistence:** SQLite retains profiles, carts, chat state and orders on disk; a persistent volume is required for cloud deployment.

The order lifecycle follows:

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
    PREPARING --> CANCELLED
```

The demonstration accelerates the lifecycle to two minutes. Orders are simulated: there are no actual payments, deliveries or restaurant fulfillment.

## Evaluation and iterative improvement

The official dataset provides 40 sample intents. Two experimental runs evaluated the same first 25 intents through the actual Gemini-powered agent.

| Metric | Initial run | Optimized run |
|---|---:|---:|
| Intent attempts | 25 | 25 |
| Successful tasks | 4 | 18 |
| Task success rate | 16% | 72% |
| Quota-affected intents | 18 | 0 |
| Recorded constraint violations | 0 | 0 |
| Average tool calls per intent | 1.16 | 3.20 |
| Average latency per intent | 3.74 s | 9.04 s |
| Recorded input tokens | 144,177 | 196,792 |
| Recorded output tokens | 914 | 2,892 |
| Estimated USD cost | Not measured | Not measured |

The initial run was heavily interrupted by HTTP 429 responses. Its tool-call and latency averages include early failures, so they are not directly comparable to the completed optimized run. The optimized run completed all 25 attempts, improving observed task success by **56 percentage points**. Zero recorded violations is a test observation, not a guarantee of production safety.

### What changed

- Reduced duplicate catalogue metadata and limited the model's search context to eight concise recommendations.
- Added a deterministic clarification path for underspecified requests.
- Generated confirmation questions directly from authoritative order previews.
- Improved responses when quantity changes violate the budget.
- Added paced, checkpointed evaluation execution that stops and resumes around provider quota errors.

For example, intent 1 used 19,726 recorded input tokens initially and 6,486 after optimization (about 67% fewer). Intent 4, an ambiguous request, and intent 5, an oversized budget request, failed initially but passed after the changes. Seven intents still failed, including a named restaurant that does not exist in the supplied catalogue; those failures are retained rather than excluded to inflate the score. Cost is not claimed because a verified model pricing rate was not provided. Token usage during provider failures may be incomplete.

Reports: [initial evaluation](eval-results.md) · [optimized evaluation](eval-results-v2.md).

### Reproduce the tests

With dependencies installed:

```powershell
python tests/integration.py
```

This starts an isolated test service, validates all eight MCP tools and runs commerce/security integration checks. A Windows temporary-file cleanup error occurred after an earlier run printed 38 passing checks; the cleanup correction must also be verified on Windows. Manual browser ordering was demonstrated locally; the optional automated Playwright browser smoke test was not completed in the original development environment.

With the application server running and a configured Gemini API key:

```powershell
python scripts/eval.py --url http://127.0.0.1:8000 --limit 25 --delay 12
```

To resume after a provider quota error:

```powershell
python scripts/eval.py --url http://127.0.0.1:8000 --limit 25 --delay 12 --resume
```

The updated runner writes `eval-results-v2.json` and `eval-results-v2.md`. It retains successful and non-quota completed cases on resume. Verified token pricing may be supplied using `--input-price` and `--output-price` (USD per million tokens). The evaluation uses conservative automated checks and is not independent benchmark certification.

## Run locally

Prerequisites: Python 3.12, Node.js 22+, Git and a Gemini API key for AI chat.

```powershell
git clone https://github.com/Dharunika192006/twiggy-genie.git
cd twiggy-genie
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

The official catalogue JSON is not redistributed in the public repository by default. Obtain the supplied [dataset archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip), then extract and verify it using:

```powershell
.\.venv\Scripts\python.exe scripts/seed.py "C:\path\1797832421911-twiggy_genie_v1.zip"
```

Set the following variables in `.env`. Obtain a key from [Google AI Studio](https://aistudio.google.com/apikey).

```env
GEMINI_API_KEY=your_actual_key
GEMINI_MODEL=gemini-3.5-flash-lite
PORT=8000
```

Build the frontend and start the backend:

```powershell
cd frontend
npm ci
npm run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Visit [http://127.0.0.1:8000](http://127.0.0.1:8000), register an account, set food preferences and start a conversation.

| Local endpoint | Purpose |
|---|---|
| `/` | React application |
| `/docs` | Interactive API documentation |
| `/api/health` | Service status and catalogue counts |
| `/mcp` | Authenticated MCP endpoint |
| `POST /api/eval/token` | Fresh evaluation user bearer token |

## Project structure

```text
twiggy-genie/
├── main.py               # FastAPI, MCP tools and Gemini agent
├── commerce.py           # Persistence, commerce rules and authorization
├── frontend/             # React application and local food assets
├── data/                 # Official data (seeded from the supplied archive)
├── scripts/
│   ├── seed.py           # Dataset extraction and validation
│   └── eval.py           # Reproducible evaluation runner
├── tests/                # MCP integration and UI smoke tests
├── Dockerfile            # Multi-stage build and service startup
├── render.yaml           # Deployment configuration
├── ARCHITECTURE.md
└── AI_USAGE.md
```

## Deployment and future work

The repository includes a Docker build and a Render configuration for a single web service. To preserve data across restarts, mount a persistent disk and set `TWIGGY_DB` to a writable location on it. Configure `GEMINI_API_KEY` and `GEMINI_MODEL` as environment variables in the hosting dashboard. The public origin will serve the React app, commerce API, evaluation endpoint and MCP endpoint.

**Current status:** Public repository created; cloud deployment and external live endpoint verification are pending. The local system, AI agent, and evaluation runner have been exercised with real requests.

Further improvements include broader natural-language coverage, better allergy-related clarification, production-grade session handling, stronger distributed rate limiting, address geocoding, live push notifications, verified external MCP interoperability and a scalable database. The current order tracking UI polls status; it does not push status into chat through SSE/WebSockets. The UI shows incremental tool events but not token-by-token model text. Voice input/output is available through browser APIs, but has not been systematically tested.

The catalogue is simulated and ingredient safety relies on dataset declarations. It does not guarantee kitchen cross-contamination safety. The current app supports a single restaurant per cart and uses city-centre coordinates by default unless explicit coordinates are provided through the profile API.

## About the project

Developed for the India AI Open AI Engineer Build Challenge using AI-assisted engineering, iterative implementation, local validation and reproducible evaluation. See [ARCHITECTURE.md](ARCHITECTURE.md) for the system design and [AI_USAGE.md](AI_USAGE.md) for the development-assistance record.

**Dharunika B** · Information Technology · Mepco Schlenk Engineering College
