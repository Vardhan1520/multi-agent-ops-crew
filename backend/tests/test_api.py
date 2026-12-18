"""End-to-end tests through the HTTP API (demo mode, SQLite, background thread runner).

Requires the full dependency set (pip install -r requirements.txt).
"""
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("langgraph")
pytest.importorskip("bcrypt")
pytest.importorskip("jwt")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register(client, email="alice@example.com", name="Alice"):
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": "supersecret1"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _wait(fn, timeout=40.0, interval=0.25):
    end = time.time() + timeout
    while time.time() < end:
        value = fn()
        if value:
            return value
        time.sleep(interval)
    raise AssertionError("timed out waiting for condition")


def _wait_status(client, headers, task_id, statuses):
    def check():
        t = client.get(f"/api/tasks/{task_id}", headers=headers).json()
        return t if t["task"]["status"] in statuses else None
    return _wait(check)


@pytest.fixture(scope="module")
def alice(client):
    return _register(client)


def test_health_and_auth_required(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/agents").status_code == 401


def test_register_login_and_validation(client, alice):
    assert client.post("/api/auth/register", json={"name": "A", "email": "alice@example.com", "password": "supersecret1"}).status_code == 409
    assert client.post("/api/auth/register", json={"name": "B", "email": "not-an-email", "password": "supersecret1"}).status_code == 422
    assert client.post("/api/auth/register", json={"name": "B", "email": "b@example.com", "password": "short"}).status_code == 422
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-password"}).status_code == 401
    ok = client.post("/api/auth/login", json={"email": "ALICE@example.com", "password": "supersecret1"})
    assert ok.status_code == 200
    me = client.get("/api/auth/me", headers=alice)
    assert me.json()["email"] == "alice@example.com"


def test_agents_listed(client, alice):
    agents = client.get("/api/agents", headers=alice).json()
    assert [a["key"] for a in agents] == ["manager", "research", "analyst", "report", "quality", "execution"]


def test_full_task_run_produces_report_and_history(client, alice):
    r = client.post("/api/tasks", headers=alice, json={
        "prompt": "Analyze my company's monthly sales, identify problems, prepare a report, and suggest improvements."})
    assert r.status_code == 201
    task_id = r.json()["id"]

    detail = _wait_status(client, alice, task_id, {"completed", "failed"})
    assert detail["task"]["status"] == "completed", detail["task"].get("error")

    agents_run = [s["agent_key"] for s in detail["subtasks"]]
    assert agents_run == ["manager", "research", "analyst", "report", "quality"]
    assert all(s["status"] == "completed" for s in detail["subtasks"])

    report = detail["report"]
    assert report and "## Recommendations" in report["content_md"]
    assert report["quality_passed"] is True
    # planted data problem (Nimbus Tablet decline) must be found
    assert "Nimbus Tablet" in report["content_md"]

    logs = client.get(f"/api/tasks/{task_id}/logs", headers=alice).json()
    assert len(logs) >= 10 and {l["agent_key"] for l in logs} >= {"manager", "analyst", "quality"}
    convo = client.get(f"/api/tasks/{task_id}/conversations", headers=alice).json()
    assert any(c["sender"] == "manager" and c["recipient"] == "analyst" for c in convo)
    assert any(c["sender"] == "analyst" and c["recipient"] == "report" for c in convo)

    assert client.get("/api/reports", headers=alice).json()[0]["task_id"] == task_id
    stats = client.get("/api/stats", headers=alice).json()
    assert stats["tasks"]["by_status"]["completed"] >= 1
    assert stats["table_counts"]["reports"] >= 1


def test_human_approval_approve_flow(client, alice):
    r = client.post("/api/tasks", headers=alice, json={
        "prompt": "Analyze my sales and flag the worst performing product for review."})
    task_id = r.json()["id"]

    waiting = _wait_status(client, alice, task_id, {"awaiting_approval", "failed", "completed"})
    assert waiting["task"]["status"] == "awaiting_approval", waiting["task"].get("error")
    approval = [a for a in waiting["approvals"] if a["status"] == "pending"][0]
    assert approval["action"] == "flag_sales_records"
    assert client.get("/api/approvals?status=pending", headers=alice).json()[0]["id"] == approval["id"]

    d = client.post(f"/api/approvals/{approval['id']}/decision", headers=alice, json={"approve": True, "note": "ok"})
    assert d.status_code == 200 and d.json()["status"] == "approved"
    # cannot decide twice
    assert client.post(f"/api/approvals/{approval['id']}/decision", headers=alice, json={"approve": False}).status_code == 409

    done = _wait_status(client, alice, task_id, {"completed", "failed"})
    assert done["task"]["status"] == "completed"
    ex = done["executions"][0]
    assert ex["status"] == "completed" and ex["result"]["rows_flagged"] > 0
    assert "Actions executed" in done["report"]["content_md"]


def test_human_approval_reject_flow(client, alice):
    r = client.post("/api/tasks", headers=alice, json={"prompt": "Analyze sales and flag problem products."})
    task_id = r.json()["id"]
    waiting = _wait_status(client, alice, task_id, {"awaiting_approval", "failed", "completed"})
    approval = [a for a in waiting["approvals"] if a["status"] == "pending"][0]
    client.post(f"/api/approvals/{approval['id']}/decision", headers=alice, json={"approve": False, "note": "no"})
    done = _wait_status(client, alice, task_id, {"completed", "failed"})
    assert done["task"]["status"] == "completed"
    assert done["executions"][0]["status"] == "rejected"


def test_cancel_while_waiting_for_approval(client, alice):
    r = client.post("/api/tasks", headers=alice, json={"prompt": "Analyze sales and flag problem products."})
    task_id = r.json()["id"]
    _wait_status(client, alice, task_id, {"awaiting_approval"})
    assert client.post(f"/api/tasks/{task_id}/cancel", headers=alice).status_code == 200
    final = _wait(lambda: (lambda d: d if all(s["status"] != "awaiting_approval" and s["status"] != "running"
                                              for s in d["subtasks"]) else None)(
        client.get(f"/api/tasks/{task_id}", headers=alice).json()))
    assert final["task"]["status"] == "cancelled"
    assert client.post(f"/api/tasks/{task_id}/cancel", headers=alice).status_code == 400


def test_followup_task_is_draft_and_can_be_started(client, alice):
    r = client.post("/api/tasks", headers=alice, json={
        "prompt": "Analyze my sales and create a follow-up task to re-check the numbers."})
    done = _wait_status(client, alice, r.json()["id"], {"completed", "failed"})
    assert done["task"]["status"] == "completed", done["task"].get("error")
    drafts = client.get("/api/tasks?status=draft", headers=alice).json()
    assert drafts, "execution agent should have created a draft task"
    started = client.post(f"/api/tasks/{drafts[0]['id']}/run", headers=alice)
    assert started.status_code == 200 and started.json()["status"] in ("pending", "running", "completed")
    assert client.post(f"/api/tasks/{drafts[0]['id']}/run", headers=alice).status_code == 400


def test_users_cannot_see_each_others_data(client, alice):
    bob = _register(client, "bob@example.com", "Bob")
    task_id = client.get("/api/tasks", headers=alice).json()[0]["id"]
    assert client.get(f"/api/tasks/{task_id}", headers=bob).status_code == 404
    assert client.get(f"/api/tasks/{task_id}/logs", headers=bob).status_code == 404
    assert client.post(f"/api/tasks/{task_id}/cancel", headers=bob).status_code == 404
    assert client.get("/api/tasks", headers=bob).json() == []
    assert client.get("/api/logs", headers=bob).json() == []
    assert client.get("/api/reports", headers=bob).json() == []
    assert client.get("/api/approvals", headers=bob).json() == []
