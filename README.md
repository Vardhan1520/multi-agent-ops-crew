# Multi-Agent Ops Crew

A multi-agent system that turns one instruction ("Analyze my monthly sales, find problems, write a report, suggest improvements") into coordinated work by six specialist AI agents, with human approval for sensitive actions and a full audit trail in PostgreSQL.

## How it works

```
User task → Manager ─► Research ─► Data Analyst ─► Report ─► Quality ─┬─ score too low → back to Report (max 1 retry)
            (plans)                                                    └─ accepted ─► Execution ─► done
                                                                                      (approval gate)
```

| Agent | What it really does |
|---|---|
| Manager | Reads the request, produces a plan (which agents, what instruction each) and creates the subtasks |
| Research | Queries the ChromaDB knowledge base (earlier reports) and writes a brief |
| Data Analyst | Runs read-only SQL on `sales_records`, computes metrics, detects problems |
| Report | Writes the Markdown report from research + analysis |
| Quality | Scores the report 0–10, checks structure; sends it back once if it fails, then stores it |
| Execution | Proposes and runs actions (`flag_sales_records`, `send_email`, `create_followup_task`). Sensitive ones **pause until you approve** |

Orchestration is a LangGraph `StateGraph` (`backend/app/orchestrator.py`). Agents hand work over through shared state and also write messages to the `conversations` table, which the UI shows.

**Demo mode:** with no `OPENAI_API_KEY`, agents use deterministic logic (real SQL, real analysis, template-written report), so the whole system works without a key. Set the key and the same agents use OpenAI for planning, extra queries, research, writing and review.

**Safety:** LLM-written SQL must pass `sql_guard.py` (single SELECT, allow-listed table, no comments) and runs in a read-only transaction. Actions are an allow-list in `actions.py`. Approvals are decided with a conditional update, so they cannot be applied twice.

## Run with Docker (recommended)

```bash
cp .env.example .env        # set SECRET_KEY, optionally OPENAI_API_KEY
docker compose up --build
```

Open http://localhost:8080, create an account, and run the first example task. API docs: http://localhost:8000/docs.

Services: postgres, redis, chroma, backend (FastAPI), worker (Celery), frontend (nginx).

## Run locally (VS Code)

Backend (needs PostgreSQL, or use SQLite for a quick start):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=sqlite:///./dev.db      # or your postgresql+psycopg2://... URL
export VECTOR_STORE_ENABLED=false           # optional; skips ChromaDB
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api to :8000
```

Locally, tasks run in a background thread pool (`TASK_RUNNER=thread`), so Redis and Celery are not needed.

## Tests

```bash
cd backend && pytest
```

- `tests/test_logic.py`: planning, analysis, SQL guard (no dependencies needed).
- `tests/test_api.py`: end-to-end through HTTP: register/login, full task run, approve flow, reject flow, cancel, follow-up drafts, per-user data isolation.

## Try these tasks

1. *Analyze my company's monthly sales, identify problems, prepare a report, and suggest improvements.* The seeded data has a planted problem (Nimbus Tablet drops in the latest month, Pulse Earbuds has thin margins, West region is weak).
2. *Analyze sales and flag the worst performing product for review.* Pauses for your approval.
3. *Analyze sales and email the report to someone@example.com.* Approval needed; without SMTP configured the email is recorded as simulated, not sent.

## Layout

```
backend/app/   agents/ (6 agents)  orchestrator.py  actions.py  sql_guard.py  routers/  models.py (9 tables + sales_records)
frontend/src/  pages/ (Dashboard, Agents, Tasks, TaskDetail = live monitor, Approvals, Logs, Reports, DatabaseActivity, Settings)
```

## Known limits / next steps

- Tables are created with `create_all`; add Alembic migrations before production.
- Live monitoring uses polling (2s while a task is active), not WebSockets.
- Single role per user; no admin/team features.
- In thread mode a server restart marks running tasks failed; Celery mode keeps them in the queue.
- The sales dataset is demo data. Point `sql_guard.ALLOWED_TABLES` and the analyst's schema at your own tables.
