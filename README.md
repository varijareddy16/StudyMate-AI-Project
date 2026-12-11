# StudyMate AI

An AI-powered personal learning assistant with a FastAPI backend and React frontend.

## Architecture

```
React + Vite Frontend (TypeScript)
        │  HTTPS + Bearer JWT
        ▼
FastAPI Backend (async)
        │
        ▼
Orchestrator Agent ──► classifies intent, routes to relevant agent(s)
        │
   ┌────┼─────────┬──────────────┬──────────────┬──────────────┐
   ▼    ▼          ▼             ▼              ▼              ▼
Planner Study    PDF Agent    Browser         Q&A Agent    Notification
Agent   Agent    (RAG)        Agent           (grounded)   Agent
                     │            ▲
                     └────────────┘
                                    ▼
                       Supabase (Postgres + pgvector)
```

## Prerequisites

- Python 3.11+
- Node.js 18+
- A [Supabase](https://supabase.com) project
- A [Gemini API key](https://aistudio.google.com/app/apikey)
- A [Firecrawl API key](https://www.firecrawl.dev)

## Quick Start

### 1 — Supabase setup

1. Create a new project at [supabase.com](https://supabase.com)
2. Enable the **pgvector** extension:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
3. Run `backend/app/db/migrations/001_initial_schema.sql` in the SQL editor
4. Run `backend/app/db/migrations/002_pgvector_functions.sql` in the SQL editor
5. Copy your project URL, anon key, service-role key, and JWT secret from **Settings → API**

### 2 — Backend

```bash
cd backend

# Copy and fill in environment variables
cp .env.example .env
# Edit .env with your real API keys

# Install dependencies
pip install -r requirements.txt

# Start the development server
uvicorn app.main:app --reload --port 8000
```

Visit http://localhost:8000/docs for the interactive API reference.

### 3 — Frontend

```bash
cd frontend

# Copy and fill in environment variables
cp .env.example .env
# VITE_API_URL should point to your backend (default: http://localhost:8000)

# Install dependencies
npm install

# Start the development server
npm run dev
```

Visit http://localhost:5173

## Environment Variables

### Backend (`backend/.env`)

| Variable | Source | Description |
|---|---|---|
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) | Powers all AI agents |
| `SUPABASE_URL` | Supabase → Settings → API | Project URL |
| `SUPABASE_KEY` | Supabase → Settings → API | Anon (public) key |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase → Settings → API | Service-role key (server-only) |
| `SUPABASE_JWT_SECRET` | Supabase → Settings → API → JWT Settings | Used to verify auth tokens |
| `FIRECRAWL_API_KEY` | [Firecrawl Dashboard](https://www.firecrawl.dev/app) | Web search & scraping |
| `ALLOWED_ORIGINS` | Your frontend URLs | Comma-separated CORS origins |

### Frontend (`frontend/.env`)

| Variable | Description |
|---|---|
| `VITE_API_URL` | Backend URL (e.g. `http://localhost:8000`) |
| `VITE_SUPABASE_URL` | Same as backend `SUPABASE_URL` |
| `VITE_SUPABASE_ANON_KEY` | Same as backend `SUPABASE_KEY` |

## Deployment

### Backend (Railway / Render / Fly.io)

1. Set all environment variables from `backend/.env.example` in your hosting provider
2. Set `APP_ENV=production` and `DEBUG=false`
3. Set `ALLOWED_ORIGINS` to your frontend's production URL
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

### Frontend (Vercel / Netlify / static export)

1. Set `VITE_API_URL` to your deployed backend URL
2. Build command: `npm run build`
3. Output directory: `dist`

## Project Structure

```
SMAI/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI app + scheduler startup
│   │   ├── core/
│   │   │   ├── config.py              # Pydantic Settings
│   │   │   ├── gemini.py              # Reusable Gemini wrapper
│   │   │   └── logging_config.py
│   │   ├── db/
│   │   │   ├── supabase_client.py     # Supabase client factory
│   │   │   └── migrations/            # SQL schema + pgvector functions
│   │   ├── agents/
│   │   │   ├── pdf/pdf_agent.py       # RAG: extract, chunk, embed, search
│   │   │   ├── browser/browser_agent.py  # Firecrawl search + scrape
│   │   │   ├── planner/planner_agent.py  # Task CRUD + NL parsing
│   │   │   ├── study/study_agent.py   # Quiz, flashcard, dashboard
│   │   │   ├── qa/qa_agent.py         # Grounded Q&A
│   │   │   └── notification/notification_agent.py
│   │   ├── orchestrator/orchestrator.py  # Intent classify + route + merge
│   │   ├── middleware/auth.py         # JWT verification dependency
│   │   └── routes/                    # One file per agent + auth + chat
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── App.tsx                    # Routes + AuthContext provider
    │   ├── components/
    │   │   ├── layout/                # Sidebar, AppLayout
    │   │   └── ui/                    # LoadingSpinner, EmptyState, ErrorMessage
    │   ├── pages/                     # One page per section
    │   ├── services/api.ts            # All API calls (axios client)
    │   ├── store/authStore.ts         # Auth context + localStorage helpers
    │   ├── hooks/useNotificationCount.ts
    │   └── types/index.ts             # Shared TypeScript types
    └── .env.example
```
