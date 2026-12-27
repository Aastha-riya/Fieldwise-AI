# FIELDWISE AI

**Multimodal agentic field-operations copilot for frontline workers.**

FIELDWISE AI guides workers through prescribed tasks using voice, photographs, structured forms, and checklists. It collects and links evidence to checklist observations, detects missing or contradictory information, applies deterministic validation rules, and generates a review-ready PDF dossier for supervisor sign-off.

> **Disclaimer:** All conclusions labeled "review-ready" are preliminary and require human authorisation. FIELDWISE AI does not make professional safety, medical, engineering, legal, or financial decisions.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, Zustand, Lucide React |
| Backend | Python 3.15.3, FastAPI, Uvicorn |
| ORM | SQLAlchemy 2.x (async) |
| Database | SQLite (`fieldwise.db`) or PostgreSQL (`postgresql+asyncpg://...`) |
| LLM / Vision | Groq API (`llama-3.1-8b-instant`, `qwen/qwen3.8-27b`) |
| PDF Generation | ReportLab |
| Image Processing | OpenCV (`opencv-python-headless`), Pillow |
| Document Parsing | PyMuPDF, pytesseract (OCR fallback) |
| Testing | pytest, pytest-asyncio, Hypothesis |

---

## Quick Start (Localhost — Windows)

All commands run from the `fieldwise-ai/` directory.

### Option A: One-click script

Double-click `start.bat` or run:

```powershell
.\start.ps1
```

This activates `.venv`, starts the FastAPI backend on `http://127.0.0.1:8000`, and serves the built React UI at `http://127.0.0.1:8000/` when `frontend/dist` exists.

### Option B: Manual setup

```powershell
# 1. Create and activate a Python 3.15.3 virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install backend dependencies
pip install --upgrade pip
pip install -r backend\requirements.txt

# 3. Configure environment variables
copy .env.example .env
# Edit .env and set your GROQ_API_KEY (optional for deterministic/demo mode)

# 4. Run the backend
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend development server (requires Node.js 20 LTS)

```powershell
cd frontend
npm ci
npm run dev       # http://localhost:5173 (proxies /api -> http://localhost:8000)
npm run build     # builds production bundle into frontend/dist
```

---

## Running Tests

```powershell
.venv\Scripts\python.exe -m pytest backend/tests/ -v
```

Tests run against an isolated in-memory SQLite database and never touch your local `fieldwise.db`.

---

## Deployment (Hackathon Submission)

This repository includes production-ready, multi-stage **Docker** configs so the React frontend and Python **3.15.3** FastAPI backend deploy together as a **single service** on one URL.

### Option 1: Render (recommended)

1. Push the repository to GitHub (verify `.env` is **not** staged — `.gitignore` excludes it automatically).
2. In Render, click **New → Blueprint** and select this repository (`render.yaml` is picked up automatically).
3. In the Render dashboard, set the secret environment variables:
   - `GROQ_API_KEY` — your Groq API key (`sync: false` keeps it out of Git)
   - `CORS_ORIGINS` — your deployed URL (e.g. `https://fieldwise-ai.onrender.com`)
4. Deploy! Render runs `GET /api/health` to verify readiness.

### Option 2: Railway / Docker hosts

`railway.toml` and `Dockerfile` are ready out of the box:

```bash
docker build -t fieldwise-ai .
docker run -p 8000:8000 -e GROQ_API_KEY=your_key -e CORS_ORIGINS=http://localhost:8000 fieldwise-ai
```

### Option 3: Split frontend (Vercel) + backend (Render/Railway)

- Deploy `frontend/` to Vercel (`frontend/vercel.json` handles SPA routing) with `VITE_API_BASE_URL=https://<your-backend>/api`.
- Set `CORS_ORIGINS=https://<your-vercel-app>.vercel.app` on the backend.

> **Note on SQLite persistence:** Free containers reset local disk on redeploy. For persistent data in production, attach a persistent disk mounted at `/app/data` (and `/app/uploads`) or set `DATABASE_URL` to a managed PostgreSQL database (`postgresql+asyncpg://...`, and uncomment `asyncpg` in `backend/requirements.txt`).

---

##Live link-"https://frontend-psi-vert-34.vercel.app/"

## Security Checklist

- `.env`, `*.db`, `uploads/`, `.venv/`, and `node_modules/` are all excluded via `.gitignore` and `.dockerignore`.
- Never commit API keys — rotate your `GROQ_API_KEY` at https://console.groq.com/keys if this folder was ever shared or zipped with `.env` inside.
- CORS uses an explicit `CORS_ORIGINS` allowlist and never pairs `*` with credentials.
- Uploads enforce capped streaming reads, MIME/extension allowlists, magic-byte content checks, sanitized filenames, and strict path-containment checks inside `UPLOAD_BASE_DIR`.
- PDF dossier generation XML-escapes all dynamic text in ReportLab `Paragraph()` elements.
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, and `HSTS` in production) are applied to responses.
- Unhandled exceptions log server-side and return generic `500` JSON without leaking internals or secrets.

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `ENV` | `development` | `development` or `production` |
| `ENABLE_DOCS` | `true` | Expose `/api/docs` and `/api/openapi.json` |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed origins |
| `GROQ_API_KEY` | *(optional)* | Groq API key for LLM extraction & vision |
| `GROQ_TEXT_MODEL` | `llama-3.1-8b-instant` | Active Groq text model |
| `GROQ_VISION_MODEL` | `qwen/qwen3.8-27b` | Active Groq multimodal vision model |
| `DATABASE_URL` | `sqlite+aiosqlite:///./fieldwise.db` | Async SQLAlchemy DB URL |
| `TASK_PACK_PATH` | *(empty — built-in pack)* | Optional path to a Task Pack JSON file |
| `UPLOAD_BASE_DIR` | `./uploads` | Upload & PDF dossier directory |
| `BLUR_THRESHOLD` | `100.0` | Laplacian variance blur cutoff |
| `MAX_IMAGE_SIZE_MB` | `20` | Max image upload size (MB) |
| `MAX_DOC_SIZE_MB` | `50` | Max document upload size (MB) |
