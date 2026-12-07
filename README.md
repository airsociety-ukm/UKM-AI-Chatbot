# 🏛️ University of Kamalia (UKM) — AI Student Assistant & Enterprise Administration Platform (AIRS)

A complete, production-grade enterprise AI management platform and embeddable widget solution built for the **University of Kamalia (UKM)**. **UKM AIRS** serves as the **centralized control and monitoring hub** where university administrators manage institutional knowledge bases, monitor student interactions in real-time, inspect RAG telemetry (similarity distances, latencies, grounding confidence rates), configure smart department fallback routing, and generate isolated Shadow DOM embed scripts for official university web portals.

---

## 👑 Engineering & Leadership Credits

This platform was designed, engineered, and hardened by the **AI Research Society (AIR Society)** at the **University of Kamalia (UKM)**:

| Role | Name | Title & Affiliation |
|---|---|---|
| **President & Lead Systems Architect** | **Abdullah Shami** | President, AIR Society — University of Kamalia |
| **Vice President & Core AI Engineer** | **Asad Kamal** | Vice President, AIR Society — University of Kamalia |
| **Host Institution** | **University of Kamalia (UKM)** | Punjab, Pakistan • [https://ukm.edu.pk](https://ukm.edu.pk) |

---

## 🌟 Platform Capabilities & Production Architecture

| Capability | Institutional Requirement | UKM AIRS Implementation |
| :--- | :--- | :--- |
| **Strict Route Isolation** | Public widget vs private admin separation | Public `/api/widget/*` routes isolated from localhost-only `/admin` & `/api/admin/*` |
| **Anti-Tunnel Shield** | Protect dashboard from external tunnel exposure | `StrictAdminIpFilterMiddleware` drops tunnel requests containing `X-Forwarded-For`, `CF-Connecting-IP`, `True-Client-IP` |
| **Shadow DOM Widget** | Zero CSS bleed with host website CMS | Vanilla JS Web Component (`<institutional-chatbot>`) encapsulated in `attachShadow({ mode: 'open' })` |
| **Dynamic API Routing** | Zero hardcoded `localhost` URLs | Script dynamically reads API endpoint from `data-api-url` attribute |
| **Public Site-Key Verification**| Prevent unauthorized widget API usage | Verifies `X-Site-Key` against `WIDGET_SITE_KEY` in configuration |
| **Abuse & Rate Limiting** | Prevent compute exhaustion | Dual-tier limiter: 15 req/min per session, 30 burst/min per IP with `Retry-After` headers |
| **Strict RAG Grounding** | Zero hallucination on official university rules | Low-temperature RAG, similarity filtering, and strict citation of UKM policies |
| **Sub-50ms Fast Fallback** | Instant answers during LLM latency or cold starts | Instant fallback to verified ChromaDB vector excerpts if cloud/local LLM exceeds timeout |
| **Smart Department Routing** | Route out-of-scope inquiries to official offices | Static intent matcher for UKM Treasurer, Registrar, Examinations, IT Services, ORIC, QEC |
| **Institutional Theme** | Authentic UKM branding | Official UKM Navy (`#0f223d`) and Academic Amber (`#e8a824`) palette with university crest |
| **Non-Blocking Concurrency** | Zero event-loop blocking for multiple users | RAG inference and document processing offloaded to worker threads via `asyncio.to_thread` |

---

## 🏗️ Architecture & Security Model

```mermaid
graph TD
    subgraph Public Internet / University Web Portals
        A["Student / Portal Visitor"] -->|Interacts with Widget| B["Embeddable Widget (chatbot-widget.min.js)"]
        B -->|HTTPS via Subdomain / Tunnel| T["Cloudflare / Nginx Reverse Proxy"]
    end

    subgraph Host Machine Security Perimeter
        T -->|Proxied Request| M["Strict Route & IP Isolation Middleware"]
        
        M -->|Path = /api/widget/* + Valid X-Site-Key| W["Widget API Zone"]
        M -->|Path = /admin/* or /docs from Tunnel| D1["403 FORBIDDEN - Tunnel Blocked"]
        
        L["Local Administrator 127.0.0.1 / ::1"] -->|Direct Socket Connection| M
        M -->|Direct Localhost Access| AD["Admin Console & Dashboard"]
    end

    subgraph Intelligence Engine
        W --> RAG["RAG Retrieval Engine"]
        RAG -->|Vector Similarity| V[("ChromaDB Persistent Store - 51 Chunks")]
        V -->|Official UKM Chunks| RAG
        RAG -->|Context + UKM Directives| LLM["LLM Client: Groq / OpenAI-Compatible API"]
        LLM -->|Grounded Answer with Citations| W
        RAG -.->|Context Not Found| DIR["UKM Department Router: directory.json"]
        DIR -.->|Referral Card: Office, Email, Phone| W
    end
```

---

## 📁 Repository Structure

```
Chat bot/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── admin_security.py     # IP socket filtering, anti-tunnel shield, & zone CORS
│   │   ├── config.py             # Pydantic v2 Settings & environment variables
│   │   ├── directory.json        # UKM offices directory (Registrar, Treasurer, Exams, IT)
│   │   ├── directory_router.py   # Intent matcher & departmental fallback routing
│   │   ├── feedback_store.json   # Persistent student feedback storage
│   │   ├── main.py               # FastAPI entrypoint, middleware stack, & static assets
│   │   ├── models.py             # Pydantic request & response schemas
│   │   ├── persona_config.json   # Bot personality, greeting, & response settings
│   │   ├── persona_manager.py    # System prompt builder & institutional directives
│   │   ├── rag_engine.py         # ChromaDB persistence, embeddings, & vector retrieval
│   │   ├── rate_limiter.py       # Session, IP, & global sliding-window rate limiter
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── admin.py          # Localhost-only /api/admin/* endpoints
│   │   │   └── widget.py         # Public /api/widget/* endpoints
│   │   ├── sanitizer.py          # XSS stripping, input length & script sanitization
│   │   ├── security.py           # Site-key verification & strict origin validation
│   │   ├── storage.py            # Thread-safe atomic JSON list persistence
│   │   └── telemetry_store.json  # Latency, grounding rates, and query telemetry
│   ├── chroma_db/                # Canonical Chroma vector database (51 UKM chunks)
│   ├── tests/                    # Isolated pytest verification suite
│   │   ├── conftest.py
│   │   ├── test_admin_api.py
│   │   ├── test_rag_and_router.py
│   │   ├── test_route_isolation.py
│   │   └── test_security_and_limits.py
│   ├── .env                      # Single unified environment configuration (gitignored)
│   ├── requirements.txt          # Python runtime dependencies
│   ├── requirements-dev.txt      # Python test dependencies (pytest, httpx)
│   ├── run.py                    # Single Python server entrypoint
│   └── seed_knowledge.py         # Vector database ingestion script (requires sample_data/)
├── frontend/
│   ├── admin.js                  # Admin Dashboard client application logic
│   ├── chatbot-widget.min.js     # Minified standalone Web Component bundle
│   ├── index.html                # UKM Admin Dashboard & Real-Time Monitoring Portal
│   ├── logo.png                  # Official University of Kamalia Crest
│   ├── style.css                 # Admin Console UI stylesheet
│   └── widget.js                 # Source Web Component & Shadow DOM widget code
├── build.js                      # High-speed esbuild bundling script
├── package.json                  # Frontend build configuration
├── setup_and_run.bat             # Single 1-Click Windows installer & launcher
├── SETUP_AND_USAGE_GUIDE.md      # Step-by-step GitHub, server & ukm.edu.pk setup guide
└── README.md                     # Institutional documentation
```

---

## 🚀 Quick Start (1-Click Launcher)

### Windows
Double-click `setup_and_run.bat` or run:
```cmd
setup_and_run.bat
```
This creates the virtual environment and installs dependencies on first run, seeds ChromaDB if `backend/sample_data/` contains files, and boots the ASGI server on port 8000 via `backend/run.py`.

### Manual Run
```bash
# 1. Activate virtual environment
venv\Scripts\activate

# 2. Configure API key in backend/.env (gitignored)

# 3. Install dependencies
pip install -r backend/requirements.txt

# 4. (Optional) Re-seed vector database if backend/sample_data/ contains source documents
python backend/seed_knowledge.py

# 5. Start ASGI server
python backend/run.py
```

Server endpoints upon startup:
- **Admin Dashboard:** [http://127.0.0.1:8000/admin](http://127.0.0.1:8000/admin)
- **Interactive Swagger:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Standalone Widget Bundle:** [http://127.0.0.1:8000/chatbot-widget.min.js](http://127.0.0.1:8000/chatbot-widget.min.js)

---

## 🌐 Embedding the Widget

To embed the UKM AI Assistant on any institutional webpage or portal, include this drop-in snippet before `</body>`:

```html
<script
  src="https://ai.ukm.edu.pk/chatbot-widget.min.js"
  data-api-url="https://ai.ukm.edu.pk"
  data-site-key="ukm_live_widget_key_2026"
  data-bot-name="UKM Assistant"
  data-university-name="University of Kamalia"
  data-primary-color="#0f223d"
  data-position="bottom-right">
</script>
```

### Configuration Options
- `data-api-url`: The public backend domain (e.g., `https://ai.ukm.edu.pk` or `http://127.0.0.1:8000`).
- `data-site-key`: Institutional key verified via `X-Site-Key` header (`ukm_live_widget_key_2026`).
- `data-bot-name`: Title displayed in the widget window (`UKM Assistant`).
- `data-university-name`: Subtitle displayed in the header (`University of Kamalia`).
- `data-primary-color`: Primary hex brand color (UKM Navy: `#0f223d`).
- `data-position`: Alignment on screen (`bottom-right` or `bottom-left`).

---

## 🛡️ Security & Route Isolation Architecture

1. **Widget Public Zone (`/api/widget/*`)**:
   - `POST /api/widget/chat`: Student chat completion with rate limiting (15 req/min per session, 30 req/min per IP, 300 req/min global) and XSS stripping.
   - `POST /api/widget/feedback`: Session feedback collection and automated action ticket generation.
   - `GET /api/widget/health`: Lightweight widget connectivity check requiring `X-Site-Key`.
   - Requires valid `X-Site-Key` header and respects `ALLOWED_WIDGET_ORIGIN` (with strict subdomain boundary validation; production deployments should configure explicit origins rather than `*`).

2. **Admin Localhost Zone (`/admin`, `/api/admin/*`, `/docs`, `/openapi.json`)**:
   - Accessible **ONLY** from `127.0.0.1` and `::1`.
   - **Anti-Tunnel Protection**: Automatically drops any request with `X-Forwarded-For`, `CF-Connecting-IP`, `True-Client-IP`, `X-Real-IP`, or `Forwarded` headers with `403 Forbidden`. External tunnel visitors cannot access the admin console, upload knowledge documents, or inspect OpenAPI schemas.

---

## 🧪 Verification & Automated Testing

Install dev/test dependencies and run the isolated `pytest` suite:
```bash
pip install -r backend/requirements-dev.txt
pytest backend/tests -v
```
The test suite uses temporary storage and ChromaDB fixtures so live workspace data is never modified, covering:
- Route isolation, localhost IP filtering, anti-tunnel protection, and CORS zone rules
- Input sanitization, Pydantic schema validation, strict subdomain matching, and rate limiting
- RAG chunking/ingestion/retrieval, department directory routing, and persona prompt construction
- Admin CRUD endpoints (`/api/admin/upload`, `/documents`, `/analytics`, `/logs`, `/actions/.../resolve`, `/persona/config`)

---

## 📜 License & Institutional Notice

© 2026 **University of Kamalia (UKM)**. Engineered by the **AIR Society (AI Research Society)**.
All rights reserved for official institutional deployment across UKM digital infrastructure.
