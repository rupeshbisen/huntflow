# HuntFlow — Autonomous 24/7 AI Job & Freelance Hunting Engine

**HuntFlow v2.0** is an enterprise-grade autonomous job & freelance hunting platform built following Clean Architecture principles. It connects your master candidate profile with major portals (**LinkedIn, Naukri, WorkIndia, Greenhouse, Lever, Indeed, Glassdoor, Monster, Jobright, Upwork**), semantically ranks requisitions using an AI vector database (**PostgreSQL + pgvector**), generates tailored ATS resumes/cover letters per job, conducts real headless browser auto-applications via **Playwright**, and operates **24/7 autonomously in the cloud without requiring manual clicks or open browser windows**.

---

## 🏗️ Architecture Overview

```mermaid
flowchart TD
    subgraph Storage ["1. AI-Supportive Vector Storage (PostgreSQL 16 + pgvector)"]
        DB[(PostgreSQL 16)]
        VEC["pgvector Extension\nSemantic Embeddings (Cosine <->)"]
        DB --- VEC
    end

    subgraph Backend ["2. Python Automation & AI Core (FastAPI :8000)"]
        Daemon["24/7 Cloud Background Daemon\n(Scheduled Headless Ingest & Auto-Apply)"]
        Gateway["Universal Multi-LLM Gateway\n(Claude / OpenAI / Gemini / Custom LLMs / Ollama)"]
        Profile["Master Profile Engine\n(Verified Milestones, Quantified Achievements)"]
        Ranker["Semantic Match & Ranking Agent\n(Vector Similarity + ATS Keyword Overlap)"]
        Screening["Context-Aware Screening Agent\n(Solves arbitrary questions from candidate ground truth)"]
        ResumeGen["ATS Resume & Cover Letter Tailor\n(Per-Job ATS PDF Generation)"]
        Orchestrator["Playwright Stealth Auto-Apply Engine"]
    end

    subgraph Adapters ["3. Platform Connectors"]
        GH["Greenhouse Adapter"]
        LEV["Lever Adapter"]
        LI["LinkedIn Easy Apply Adapter"]
        NAU["Naukri / WorkIndia Connector"]
        IND["Indeed Adapter"]
        GD["Glassdoor Adapter"]
        MON["Monster Adapter"]
        JR["Jobright AI Adapter"]
        UPW["Upwork / Freelance Proposal Agent"]
    end

    subgraph Frontend ["4. Next.js 16+ App Router Dashboard (:3001)"]
        UIP["Profile Hub & 1-Click Sync"]
        UIJ["Job & Freelance Feed with pgvector Scores"]
        UIT["Playwright Live Telemetry Terminal"]
        UIC["Application Pipeline CRM"]
        UID["24/7 Cloud Daemon Controller"]
    end

    Frontend <--> Backend
    Backend <--> Storage
    Daemon --> Orchestrator
    Orchestrator --> Adapters
```

---

## 🌐 Supported Platforms (Full-Time & Freelance)

HuntFlow connects both full-time job boards and freelance bidding platforms through specialized connectors:

| Platform Category | Portals Supported | Automation Capabilities |
| :--- | :--- | :--- |
| **Enterprise ATS** | **Greenhouse**, **Lever** | DOM field mapping, dynamic question solving, tailored ATS PDF upload. |
| **Major Job Portals** | **LinkedIn**, **Indeed**, **Glassdoor**, **Monster**, **Naukri**, **WorkIndia** | Session cookie persistence, easy-apply execution, profile synchronization. |
| **AI Job Curators** | **Jobright** | Ingestion of high-signal curated tech roles with semantic fit scoring. |
| **Freelance & Contract** | **Upwork**, **Freelancer** | **AI Proposal Generator**: Writes winning custom client proposals, extracts deliverables, and calculates recommended hourly bid rates. |
| **ANY Unmapped Portal / Website** | **Workday, Ashby, SmartRecruiters, ZipRecruiter, Dice, Otta, Company Sites** | **Universal Autonomous AI Adapter**: Zero custom code required. Uses real-time DOM accessibility & label parsing to auto-fill fields, answer dynamic screening questions, attach resumes, and submit. |

---

## ☁️ 24/7 Headless Cloud Operation (Zero-Touch)

When deployed to a cloud server (AWS EC2, DigitalOcean, GCP, Hetzner, VPS, or Railway), **you do not need to open the application or click any buttons**:

1. **Automatic Scheduled Hunting**:
   - The built-in **`AutonomousCloudDaemon`** boots automatically on container start.
   - Runs every `AUTONOMOUS_INTERVAL_HOURS` (default: every 6 hours).
2. **Headless Pipeline**:
   - Automatically ingests fresh requisitions from connected platforms.
   - Computes `pgvector` vector similarity against your candidate profile.
   - Filters jobs matching your fit threshold (`AUTONOMOUS_MIN_MATCH_SCORE=80.0%`).
   - Compiles bespoke ATS-tailored PDF resumes and personalized cover letters.
   - Submits applications via Playwright stealth headless browser.
3. **Webhook Alerts (Discord / Slack / Telegram)**:
   - Dispatches instant execution summaries directly to your phone/chat with matched roles and confirmation tokens.

---

## 🧠 Universal Multi-LLM Gateway

HuntFlow is completely provider-agnostic. You can run it with any LLM backend simply by configuring `.env`:

| Provider | Supported Models | Configuration in `.env` |
| :--- | :--- | :--- |
| **Google Gemini** | `gemini-1.5-flash`, `gemini-1.5-pro`, `gemini-2.0` | `GEMINI_API_KEY=your_key` |
| **OpenAI** | `gpt-4o-mini`, `gpt-4o`, `o1-mini` | `OPENAI_API_KEY=your_key` |
| **Anthropic Claude** | `claude-3-5-sonnet-20241022`, `claude-3-5-haiku` | `CLAUDE_API_KEY=your_key` |
| **Custom / Self-Hosted / Private LLM** | Any OpenAI-compatible server (Ollama, vLLM, Groq, DeepSeek, LocalAI) | `CUSTOM_LLM_BASE_URL=http://localhost:11434/v1`<br>`CUSTOM_LLM_MODEL=llama3.1` |
| **Built-in Offline Engine** | Zero API keys required | Default when no keys are provided |

---

## 🚀 Quick Start with Docker

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/Mac) or Docker Engine (Linux).

### 1. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
*(Edit `.env` to set your desired LLM key, or leave blank to use the built-in offline engine).*

### 2. Build and Launch Containers
```bash
docker compose up --build
```

This launches three containerized services:
1. `huntflow_postgres`: PostgreSQL 16 with native `pgvector` on host port `5433` (internal port `5432`).
2. `huntflow_backend`: FastAPI backend + Playwright stealth engine + 24/7 cloud daemon on port `8000`.
3. `huntflow_frontend`: Modern Next.js 16+ Turbopack dashboard on host port `3001` (configurable via `FRONTEND_PORT`).

### 3. Access the Application
- **Web Dashboard**: `http://localhost:3001`
- **FastAPI Backend & API Docs**: `http://localhost:8000/docs`
- **System Health Check**: `http://localhost:8000/health`

---

## 🛠️ Local Development (Without Docker)

### Backend Setup (Python 3.11+)
```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt
playwright install chromium

# 3. Start the FastAPI server with live reload
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup (Next.js 16+ with pnpm)
```bash
# 1. Navigate to frontend
cd frontend

# 2. Install dependencies using pnpm
pnpm install

# 3. Start the Next.js Turbopack development server
pnpm dev
```
Open [http://localhost:3000](http://localhost:3000) (proxies `/api` calls to `http://localhost:8000`).

---

## 📁 Clean Codebase Directory Tree

```
huntflow/
├── docker-compose.yml             # Orchestrates Database, Backend, and Frontend
├── Dockerfile.backend             # Container with Python 3.11 & Playwright Chromium
├── Dockerfile.frontend            # Container with Node 20 & pnpm frozen lockfile
├── requirements.txt               # Backend Python dependencies
├── pyproject.toml                 # PEP 517/621 packaging and Pyright extraPaths
├── tsconfig.json                  # Root monorepo TypeScript project references
├── .env.example                   # Environment configuration template
│
├── backend/                       # Python 3.11+ Automation & AI Core
│   ├── app/
│   │   ├── main.py                # FastAPI server entrypoint (lifespan handler)
│   │   ├── core/                  # Database, Config, Universal LLM Gateway
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   └── llm_gateway.py
│   │   ├── models/                # SQLAlchemy Models with native pgvector
│   │   │   ├── __init__.py        # Re-exports Base with all model metadata
│   │   │   ├── profile.py
│   │   │   ├── platform.py
│   │   │   ├── job.py
│   │   │   ├── application.py
│   │   │   └── interview.py
│   │   ├── agents/                # AI Agents
│   │   │   ├── screening_agent.py # Dynamic screening form solver
│   │   │   ├── ranking_agent.py   # pgvector semantic match scoring
│   │   │   ├── resume_agent.py    # Custom ATS PDF resume & cover letter generator
│   │   │   ├── interview_agent.py # STAR behavioral dossier & technical prep
│   │   │   └── embedding_engine.py
│   │   ├── automation/            # Unified Autonomous AI Playwright Engine
│   │   │   ├── browser_manager.py     # Stealth session & cookie manager
│   │   │   ├── autonomous_agent.py    # Universal agent (handles ANY portal/site)
│   │   │   └── auto_apply_orchestrator.py # Pipeline coordinator
│   │   ├── scheduler/             # 24/7 Cloud Background Daemon
│   │   │   └── autonomous_daemon.py
│   │   └── api/                   # REST API v1 + SSE Telemetry
│   │       ├── compat.py          # Backward-compatibility API endpoints
│   │       └── v1/
│   │           └── endpoints/     # profile, jobs, apply, interview, analytics, daemon
│   └── scripts/
│       ├── init.sql               # PostgreSQL pgvector extension initializer
│       └── init_db.py             # Database migration and seeding
│
└── frontend/                      # Next.js 16+ (App Router + Turbopack + Tailwind v4)
    ├── package.json               # Next.js (^16.4.6), React (^19.3.0), Tailwind v4
    ├── pnpm-lock.yaml             # Deterministic pnpm dependency lockfile
    ├── tsconfig.json              # Paths mapped to @/* -> ./src/*
    ├── next.config.ts             # Turbopack rules & backend proxy rewrites
    ├── eslint.config.mjs          # ESLint 9 flat configuration
    └── src/                       # Central application source
        ├── app/                   # Next.js App Router (layout.tsx, page.tsx, globals.css)
        ├── components/            # Navbar, JobFeed, TelemetryStage, ProfileView, Modals
        ├── services/              # Strongly typed API client for FastAPI
        └── types/                 # Strongly typed TypeScript domain interfaces
```

---

## 🔒 Security & Privacy

- **Zero Credential Sharing**: Platform session cookies and credentials remain 100% on your private host/container.
- **Stealth Automation**: Playwright utilizes customized User-Agent headers, anti-fingerprinting stealth flags, and human-like typing delays to avoid bot detection.
- **Local Fallback**: No data is sent to external LLMs unless you explicitly provide an API key in `.env`.
