import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .bootstrap import bootstrap
from .config import settings
from .routers import activity, agents, approvals, auth, reports, system, tasks

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("ops-crew")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.secret_key == "dev-secret-change-me":
        logger.warning("SECRET_KEY is the insecure default. Set a long random value before deploying.")
    bootstrap()
    yield


app = FastAPI(title="Multi-Agent Ops Crew", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (system.router, auth.router, agents.router, tasks.router, approvals.router, activity.router, reports.router):
    app.include_router(r, prefix="/api")
