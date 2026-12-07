# University of Kamalia (UKM AIRS) — Step-by-Step Setup & Deployment Guide

This guide walks you step by step from uploading the project to GitHub, running it on your server computer, exposing it safely over HTTPS, and embedding the chatbot widget on **https://ukm.edu.pk/** without browser, CORS, or CSP blocking.

---

## 1. Prerequisites

On your **server computer** (Windows or Linux):
- **Python 3.10+** (verify with `python --version` or `python3 --version`)
- **Git** (verify with `git --version`)
- **At least one LLM API key** (or a local Ollama / LM Studio server):
  - Google Gemini (`GEMINI_API_KEY`)
  - Groq (`GROQ_API_KEY`)
  - OpenAI (`OPENAI_API_KEY`)
  - Local LLM (`LOCAL_LLM_ENABLED=true`, e.g., Ollama at `http://localhost:11434/v1`)
- **HTTPS domain or tunnel** for the backend (for example `https://ai.ukm.edu.pk` via Cloudflare Tunnel or Nginx + Let's Encrypt).
  > **Important:** Because `https://ukm.edu.pk/` uses **HTTPS**, browsers will block the widget if you point it to a plain `http://` URL (Mixed Content block). Always serve the chatbot backend over **HTTPS**.

---

## 2. Upload the Project Safely to GitHub

Your `.gitignore` already excludes `backend/.env`, `venv/`, `node_modules/`, and `.pytest_cache/` so your live API keys are **never** uploaded, while `backend/chroma_db/` (the pre-indexed UKM knowledge base) and `frontend/chatbot-widget.min.js` (the production widget bundle) **are** included.

Run these commands inside the project folder on your development computer:

```cmd
git init
git add .
git status
```

Check `git status` and confirm **`backend/.env` is NOT listed**. Then commit and push:

```cmd
git commit -m "Initial UKM AIRS production release"
git branch -M main
git remote add origin https://github.com/airsociety-ukm/University-Ai-assistant-.git
git push -u origin main
```

---

## 3. Install & Configure on the Server Computer

### Step 3.1 — Clone the Repository
```bash
git clone https://github.com/airsociety-ukm/University-Ai-assistant-.git
cd University-Ai-assistant-
```

### Step 3.2 — Create `backend/.env` on the Server
Create a single file at `backend/.env` and paste the configuration below (replace the API keys with your real key(s)):

```env
# -----------------------------------------------------------------------------
# LLM Providers (Auto Failover: tries configured keys in LLM_PRIORITY order)
# -----------------------------------------------------------------------------
LLM_PROVIDER=auto
LLM_PRIORITY=groq,gemini,openai,local
LLM_CONNECT_TIMEOUT=3.5
LLM_REQUEST_TIMEOUT=10.0
LLM_TOTAL_BUDGET_SECONDS=20.0
LLM_CIRCUIT_COOLDOWN_SECONDS=45.0
THREAD_POOL_TOKENS=100

# 1. Groq (optional)
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile

# 2. Google Gemini (optional)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-flash-lite-latest

# 3. OpenAI (optional)
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini

# 4. Local LLM (optional — set LOCAL_LLM_ENABLED=true to use Ollama/LM Studio)
LOCAL_LLM_ENABLED=false
LOCAL_LLM_BASE_URL=http://localhost:11434/v1
LOCAL_LLM_API_KEY=ollama
LOCAL_LLM_MODEL=llama3.2

# -----------------------------------------------------------------------------
# Server Settings
# -----------------------------------------------------------------------------
ENVIRONMENT=production
HOST=0.0.0.0
PORT=8000
DEBUG=false
APP_NAME=University of Kamalia AI Assistant (UKM AIRS)
APP_VERSION=1.0.0

# -----------------------------------------------------------------------------
# Vector Database (Local Zero-Cost ONNX Embeddings)
# -----------------------------------------------------------------------------
EMBEDDING_PROVIDER=chroma_default
CHROMA_PERSIST_DIR=./chroma_db
COLLECTION_NAME=university_knowledge

# -----------------------------------------------------------------------------
# Widget Security & Origin Allowlist for https://ukm.edu.pk/
# -----------------------------------------------------------------------------
WIDGET_SITE_KEY=ukm_live_widget_key_2026
ALLOWED_WIDGET_ORIGIN=https://ukm.edu.pk,https://www.ukm.edu.pk,https://*.ukm.edu.pk,http://ukm.edu.pk,http://www.ukm.edu.pk,http://localhost:8000,http://127.0.0.1:8000
RATE_LIMIT_PER_MINUTE=15
RATE_LIMIT_BURST_PER_IP=30
RATE_LIMIT_GLOBAL_PER_MINUTE=300

# IMPORTANT: Set true when behind Cloudflare Tunnel or Nginx so remote users get separate rate limits
TRUST_PROXY_HEADERS=true
TRUSTED_PROXY_IPS=127.0.0.1,::1
MAX_PROMPT_LENGTH=1000
MAX_HISTORY_TURNS=10

# -----------------------------------------------------------------------------
# RAG Settings
# -----------------------------------------------------------------------------
TOP_K=3
SIMILARITY_THRESHOLD=0.35
DIRECTORY_PATH=app/directory.json
```

> **Tip (Multiple API Keys):** With `LLM_PROVIDER=auto`, if you configure more than one key (for example both `GEMINI_API_KEY` and `OPENAI_API_KEY`), the backend automatically switches to the backup provider if the primary provider fails or times out. You do not need to change model names unless you want a specific model.

### Step 3.3 — Start the Server

**On Windows Server:**
Double-click `setup_and_run.bat` or run:
```cmd
setup_and_run.bat
```
- First run automatically creates `venv/`, installs `backend/requirements.txt`, and starts `backend/run.py`.
- Later runs skip `pip install` and launch immediately. Run `setup_and_run.bat --setup` whenever you want to update dependencies.

**On Linux Server:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
python backend/run.py
```

### Step 3.4 — Verify Server Locally
On the server computer itself, open:
- **Admin Dashboard:** `http://127.0.0.1:8000/admin`
- **API Docs:** `http://127.0.0.1:8000/docs`
- **Widget Bundle:** `http://127.0.0.1:8000/chatbot-widget.min.js`

---

## 4. Expose the Server Over HTTPS (Required for `https://ukm.edu.pk/`)

### Option A — Cloudflare Tunnel (Recommended, No Port Forwarding Needed)
1. Install `cloudflared` on the server computer.
2. Create a tunnel in Cloudflare Zero Trust pointing a subdomain (e.g., `https://ai.ukm.edu.pk`) to `http://127.0.0.1:8000`.
3. Run the tunnel service on the server computer.
4. Keep `TRUST_PROXY_HEADERS=true` and `TRUSTED_PROXY_IPS=127.0.0.1,::1` in `backend/.env`.

### Option B — Nginx Reverse Proxy + SSL (Linux Server)
```nginx
server {
    listen 443 ssl http2;
    server_name ai.ukm.edu.pk;

    # SSL certificates (e.g. via Certbot / Let's Encrypt)
    ssl_certificate     /etc/letsencrypt/live/ai.ukm.edu.pk/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/ai.ukm.edu.pk/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 35s;
    }
}
```

### Built-In Security Check
Because `StrictAdminIpFilterMiddleware` rejects any request carrying proxy/tunnel headers (`CF-Connecting-IP`, `X-Forwarded-For`, `X-Real-IP`, etc.) on admin routes:
- `https://ai.ukm.edu.pk/chatbot-widget.min.js` -> **Public (`200 OK`)**
- `https://ai.ukm.edu.pk/api/widget/chat` -> **Public (`200 OK` with valid `X-Site-Key` & `ukm.edu.pk` Origin)**
- `https://ai.ukm.edu.pk/admin` -> **Blocked from public internet (`403 Forbidden`)**
- `https://ai.ukm.edu.pk/docs` -> **Blocked from public internet (`403 Forbidden`)**

---

## 5. Embed the Chatbot Widget on `https://ukm.edu.pk/`

`https://ukm.edu.pk/` runs on LiteSpeed/PHP and serves both `https://ukm.edu.pk/` and `https://www.ukm.edu.pk/`.

### Step 5.1 — Add the Embed Snippet
Open your website's shared footer template (the file containing the closing `</body>` tag) and paste this snippet **right before `</body>`**:

```html
<!-- University of Kamalia (UKM) AI Assistant Widget -->
<script
  src="https://ai.ukm.edu.pk/chatbot-widget.min.js"
  data-api-url="https://ai.ukm.edu.pk"
  data-site-key="ukm_live_widget_key_2026"
  data-bot-name="UKM Assistant"
  data-university-name="University of Kamalia"
  data-primary-color="#0f223d"
  data-position="bottom-right"
  defer>
</script>
```
*(Replace `https://ai.ukm.edu.pk` with your actual HTTPS tunnel/server URL. Keep `data-site-key` identical to `WIDGET_SITE_KEY` in `backend/.env`.)*

### Step 5.2 — Why the Widget Will Not Be Blocked by `https://ukm.edu.pk/`
- **Both `ukm.edu.pk` and `www.ukm.edu.pk` (and all `*.ukm.edu.pk` subdomains)** are explicitly allowed in `ALLOWED_WIDGET_ORIGIN`.
- **Cross-origin headers enabled:** The backend sends `Access-Control-Allow-Origin`, `Access-Control-Allow-Headers` (including `X-Site-Key`), `Access-Control-Expose-Headers` (including `Retry-After`), and `Cross-Origin-Resource-Policy: cross-origin` on scripts and logo assets.
- **Shadow DOM isolation:** The widget renders inside an encapsulated Shadow DOM (`z-index: 2147483647`) so host website CSS cannot break the chat window and widget CSS cannot alter the university site.
- **No inline event handlers:** Logo fallbacks use delegated JS event listeners instead of inline `onerror="..."`, so even if a Content-Security-Policy (CSP) is enabled later, the widget will not violate script CSP rules.
- **Duplicate-load protection:** Including the script more than once on a page is safely ignored.

### Step 5.3 — Browser Verification Checklist on `https://ukm.edu.pk/`
1. Open `https://ukm.edu.pk/` and `https://www.ukm.edu.pk/` in Chrome/Edge.
2. Press **F12** -> **Console** and **Network** tabs.
3. Verify:
   - The floating UKM crest launcher button appears at the bottom-right.
   - `chatbot-widget.min.js` and `logo.png` return `200 OK`.
   - Clicking the launcher triggers `GET /api/widget/health` (`200 OK`) and shows the green online dot.
   - Sending a question triggers `POST /api/widget/chat` (`200 OK`) and displays a grounded answer.
   - Zero CORS, Mixed Content, or CSP errors appear in the Console.

---

## 6. Using the Admin Control Dashboard

Open **`http://127.0.0.1:8000/admin`** directly on the server computer:

1. **Resolution & Actions:** Review student CSAT ratings, unresolved inquiries, and mark follow-up actions as completed.
2. **Live Monitor:** Watch live queries, grounding confidence, routed departments, and response latency in real time.
3. **Persona & Tone:** Switch between *Student Advisor (Empathetic)*, *Academic*, *Concise*, or *Custom* system prompts, adjust reply length, and set greeting/fallback messages. Changes take effect immediately.
4. **Knowledge Base:** Drag and drop `.pdf`, `.txt`, or `.md` official university documents to index them into ChromaDB, or delete outdated documents.
5. **Embed Code:** Customize colors/position and copy the ready-to-paste `<script>` snippet.

---

## 7. Updating the Widget Bundle (Optional)

Only needed if you edit `frontend/widget.js`:
```cmd
npm install
node build.js
```
This regenerates `frontend/chatbot-widget.min.js`.

---

## 8. Troubleshooting

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `403 Forbidden: Origin ... is not authorized` | Site origin missing from `ALLOWED_WIDGET_ORIGIN` | Add the exact origin (no trailing slash) to `ALLOWED_WIDGET_ORIGIN` in `backend/.env` and restart the server. |
| Browser blocks script (`Mixed Content`) | Using `http://` backend URL on `https://ukm.edu.pk/` | Serve the backend over `https://` via Cloudflare Tunnel or Nginx SSL and update `src` & `data-api-url`. |
| `403 Forbidden: Invalid or missing X-Site-Key` | `data-site-key` does not match `WIDGET_SITE_KEY` | Make sure `data-site-key` in the HTML snippet matches `WIDGET_SITE_KEY` in `backend/.env`. |
| All remote users share one rate limit (`429`) | Proxy headers ignored | Set `TRUST_PROXY_HEADERS=true` in `backend/.env` when behind Cloudflare Tunnel or Nginx, then restart. |
| `.env` changes did not apply | Server not restarted | Restart `setup_and_run.bat` / `python backend/run.py`. |
| Want to verify backend health before deploying | Run automated tests | Run `pytest backend/tests -v` (all tests use isolated temporary storage and never touch live data). |
