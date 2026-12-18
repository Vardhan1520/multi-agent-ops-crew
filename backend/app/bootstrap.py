"""Startup work: create tables, register agents, seed demo data, recover interrupted tasks."""
import logging
import random
from datetime import date

from sqlalchemy import func, select, update

from .agents import AGENTS
from .config import settings
from .database import Base, SessionLocal, engine
from .models import Agent, Approval, SalesRecord, Subtask, Task, utcnow

logger = logging.getLogger(__name__)


def init_db() -> None:
    # For production, replace create_all with Alembic migrations.
    Base.metadata.create_all(bind=engine)


def seed_agents() -> None:
    with SessionLocal() as db:
        for a in AGENTS.values():
            row = db.scalar(select(Agent).where(Agent.key == a.key))
            if row is None:
                db.add(Agent(key=a.key, name=a.name, description=a.description, status="idle"))
            else:
                row.name, row.description = a.name, a.description
        db.commit()


def recover_interrupted() -> None:
    """In thread mode a restart kills running tasks; mark them failed so they don't look stuck forever."""
    if settings.task_runner == "celery":
        return
    with SessionLocal() as db:
        stuck = db.scalars(select(Task.id).where(Task.status.in_(("pending", "running", "awaiting_approval")))).all()
        if stuck:
            now = utcnow()
            db.execute(update(Task).where(Task.id.in_(stuck)).values(
                status="failed", error="Interrupted by a server restart", completed_at=now))
            db.execute(update(Subtask).where(Subtask.task_id.in_(stuck),
                                             Subtask.status.in_(("pending", "running", "awaiting_approval")))
                       .values(status="cancelled", completed_at=now))
            db.execute(update(Approval).where(Approval.task_id.in_(stuck), Approval.status == "pending")
                       .values(status="expired", note="Server restarted"))
            logger.warning("Marked %d interrupted task(s) as failed", len(stuck))
        db.execute(update(Agent).values(status="idle"))
        db.commit()


# product: (unit price, cost ratio, base units per region-month)
_PRODUCTS = {
    "Aurora Laptop": (950.0, 0.70, 60),
    "Nimbus Tablet": (420.0, 0.66, 90),
    "Pulse Earbuds": (95.0, 0.84, 400),  # deliberately thin margin
    "Vertex Monitor": (310.0, 0.68, 110),
    "Orbit Keyboard": (75.0, 0.55, 300),
}
_REGIONS = {"North": 1.0, "South": 0.9, "East": 1.15, "West": 0.4}  # West is deliberately weak


def _last_full_months(n: int) -> list[tuple[int, int]]:
    today = date.today()
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        out.append((y, m))
    return list(reversed(out))


def seed_sales() -> None:
    """Deterministic demo dataset with two planted problems (a product decline and a thin-margin product)."""
    if not settings.seed_demo_data:
        return
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(SalesRecord)):
            return
        rng = random.Random(42)
        months = _last_full_months(6)
        for idx, (y, m) in enumerate(months):
            for product, (price, cost_ratio, base) in _PRODUCTS.items():
                for region, factor in _REGIONS.items():
                    growth = 1 + 0.03 * idx
                    units = base * factor * growth * rng.uniform(0.92, 1.08)
                    if product == "Nimbus Tablet" and idx == len(months) - 1:
                        units *= 0.62  # planted decline in the latest month
                    units = max(1, round(units))
                    unit_price = round(price * rng.uniform(0.98, 1.02), 2)
                    revenue = round(units * unit_price, 2)
                    db.add(SalesRecord(
                        sale_date=date(y, m, 15), month=f"{y:04d}-{m:02d}", product=product, region=region,
                        units=units, unit_price=unit_price, revenue=revenue,
                        cost=round(revenue * cost_ratio * rng.uniform(0.98, 1.02), 2),
                    ))
        db.commit()
        logger.info("Seeded demo sales data")


def bootstrap() -> None:
    init_db()
    seed_agents()
    seed_sales()
    recover_interrupted()
