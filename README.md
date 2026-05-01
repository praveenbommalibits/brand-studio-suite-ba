# Brand Asset Studio — Backend API

FastAPI backend for Brand Asset Studio. Accepts a hero photo + unstructured brief, parses it into structured constraints via an LLM-powered brief parser, routes tasks through a capability-driven tool catalog, generates assets, scores them via brand QA, and packages results.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

The server starts with `USE_MOCKS=true` by default — no external API keys needed. Seed data (2 demo jobs, 1 brand) is loaded automatically.

## Front-end

This backend serves the [brand-studio-suite](https://github.com/praveenbommalibits/brand-studio-suite) front-end. Set `VITE_USE_MOCKS=false` and `VITE_API_BASE_URL=http://localhost:8000` in the front-end `.env` to connect.

## Architecture

```
Brief + Hero Image
       ↓
   brain/parser.py      → ParsedBrief (Claude or mock)
       ↓
   brain/planner.py     → list[Task]
       ↓
   brain/router.py      → ToolChain per task (capability-driven)
       ↓
   brain/validator.py   → validates plan, surfaces unmet constraints
       ↓
   User approves plan
       ↓
   orchestrator/executor.py → runs tool chains concurrently
       ↓
   orchestrator/qa.py       → scores assets via Claude vision
       ↓
   orchestrator/packager.py → ZIPs approved assets with manifest
```

## Project structure

```
app/
  main.py              # FastAPI app, CORS, routers
  config.py            # pydantic-settings
  api/
    uploads.py         # POST /api/uploads
    jobs.py            # CRUD + pipeline triggers
    assets.py          # approve / reject / regenerate
    brands.py          # derived brand profiles
  brain/
    parser.py          # brief → ParsedBrief (Claude + mock)
    planner.py         # ParsedBrief → list[Task]
    router.py          # Task + catalog → ToolChain
    validator.py       # plan validation
    canonical_channels.py
  orchestrator/
    executor.py        # concurrent task execution with retries
    qa.py              # brand QA scoring (Claude vision + mock)
    packager.py        # ZIP with manifest
  tools/
    base.py            # ToolAdapter ABC
    catalog.py         # capability registry (source of truth for routing)
    photoroom.py       # Photoroom API adapter
    bannerbear.py      # Bannerbear API adapter
    ideogram.py        # Ideogram API adapter
    mock_tools.py      # mock adapters for dev
  storage/
    local.py           # filesystem storage
    s3.py              # S3 with presigned URLs
  workers/
    tasks.py           # in-memory store + background pipelines
  db/
    base.py            # SQLAlchemy declarative base
    session.py         # async engine + session
    models.py          # Job, Brand, Asset, ToolCallLog, AuditLog
  schemas/
    brief.py, plan.py, tool.py, job.py, asset.py
tests/
alembic/
```

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/healthz` | Health check |
| POST | `/api/uploads` | Upload file (multipart) |
| GET | `/api/jobs` | List jobs (paginated) |
| POST | `/api/jobs` | Create job → starts parsing pipeline |
| GET | `/api/jobs/{id}` | Full job detail |
| GET | `/api/jobs/{id}/status` | Light status poll |
| PATCH | `/api/jobs/{id}/brief` | Edit brief → re-parse |
| POST | `/api/jobs/{id}/approve_plan` | Approve plan → start generation |
| POST | `/api/jobs/{id}/cancel` | Cancel job |
| GET | `/api/jobs/{id}/download` | Download ZIP |
| POST | `/api/assets/{id}/approve` | Approve asset |
| POST | `/api/assets/{id}/reject` | Reject asset |
| POST | `/api/assets/{id}/regenerate` | Regenerate asset |
| GET | `/api/brands` | List derived brands |
| GET | `/api/brands/{id}` | Brand detail |

## Adding a new tool adapter

1. Add a `ToolCapability` entry in `app/tools/catalog.py`
2. Create `app/tools/your_tool.py` implementing `ToolAdapter`
3. Add a mock alias in `app/tools/mock_tools.py`
4. No router code changes needed — the catalog drives routing

## Environment variables

See `.env.example` for all options. Key ones:

- `USE_MOCKS=true` — use mock tools, skip real API calls
- `ANTHROPIC_API_KEY` — enables Claude for brief parsing and QA
- `PHOTOROOM_API_KEY`, `BANNERBEAR_API_KEY`, `IDEOGRAM_API_KEY` — real tool integrations
- `ALLOWED_ORIGINS` — CORS origins (default: `http://localhost:5173`)

## Tests

```bash
pytest tests/ -v
```

19 tests covering API integration, brain modules, and channel resolution.
