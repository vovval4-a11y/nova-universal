import os
import sys
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["NOVA_ENV"] = "development"
os.environ.pop("NOVA_API_KEY", None)

from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "nova-api"

def test_catalog_contains_expected_integrations():
    response = client.get("/v1/integrations")
    assert response.status_code == 200
    ids = {item["id"] for item in response.json()["items"]}
    assert {"telegram", "youtube", "local_files", "notes"} <= ids

def test_connect_notes_and_search_memory():
    connected = client.post("/v1/integrations/connect", json={
        "provider": "notes", "scopes": ["notes.read", "notes.write"]
    })
    assert connected.status_code == 200
    assert connected.json()["status"] == "connected_local"

    saved = client.post("/v1/memories", json={
        "source": "test", "title": "NOVA test memory",
        "content": "remember the blue bicycle"
    })
    assert saved.status_code == 200

    found = client.get("/v1/memories/search", params={"q": "bicycle"})
    assert found.status_code == 200
    assert any("bicycle" in item["content"] for item in found.json()["items"])

def test_unknown_permission_is_rejected():
    response = client.post("/v1/integrations/connect", json={
        "provider": "notes", "scopes": ["admin.everything"]
    })
    assert response.status_code == 400

def test_explicit_folder_indexing_and_search(tmp_path):
    folder = tmp_path / "chosen-documents"
    folder.mkdir()
    (folder / "project-note.txt").write_text(
        "NOVA project deadline is next Friday", encoding="utf-8"
    )
    added = client.post("/v1/device/locations", json={"path": str(folder)})
    assert added.status_code == 200
    location_id = added.json()["id"]

    scanned = client.post(f"/v1/device/locations/{location_id}/scan")
    assert scanned.status_code == 200
    assert scanned.json()["indexed_or_updated"] == 1

    found = client.get("/v1/device/search", params={"q": "project deadline"})
    assert found.status_code == 200
    assert any("project-note.txt" in item["path"] for item in found.json()["items"])

    removed = client.delete(f"/v1/device/locations/{location_id}")
    assert removed.status_code == 200
    assert (folder / "project-note.txt").exists()
    assert removed.json()["original_files_deleted"] is False

def test_agent_tool_call_creates_pending_approval_only(monkeypatch):
    import json
    from app import main as main_module

    monkeypatch.setenv("AI_API_KEY", "test-provider-key")
    responses = [
        {"choices":[{"message":{
            "role":"assistant",
            "tool_calls":[{"id":"call-1","type":"function","function":{
                "name":"propose_action",
                "arguments":json.dumps({"name":"create_reminder","description":"Remind me tomorrow","arguments":{"when":"tomorrow"}})
            }}]
        }}]},
        {"choices":[{"message":{"role":"assistant","content":"Я подготовил напоминание. Подтверди его перед созданием."}}]}
    ]
    monkeypatch.setattr(main_module,"_call_ai",lambda messages,tools: responses.pop(0))
    response=client.post("/v1/agent/runs",json={"prompt":"Напомни мне завтра"})
    assert response.status_code==200
    assert response.json()["status"]=="completed"
    pending=client.get("/v1/actions/pending")
    assert any(item["action_name"]=="create_reminder" for item in pending.json()["items"])

def test_import_telegram_json_export():
    payload = {"chats":{"list":[{"id":123,"name":"Friends","messages":[
        {"id":7,"type":"message","date":"2024-01-02T10:00:00","from":"Alex","text":"Please buy bread"},
        {"id":8,"type":"service","action":"topic_created","text":""}
    ]}]}}
    response=client.post("/v1/import/telegram-export",json={"export":payload})
    assert response.status_code==200
    assert response.json()["imported"]==1
    found=client.get("/v1/memories/search",params={"q":"bread"})
    assert any("buy bread" in item["content"] for item in found.json()["items"])

def test_credential_directories_are_rejected(tmp_path):
    private = tmp_path / ".ssh"
    private.mkdir()
    response = client.post("/v1/device/locations", json={"path": str(private)})
    assert response.status_code == 400


def test_approved_action_creates_reminder_and_audit():
    import json
    import uuid
    from datetime import datetime, timezone
    from app import main as main_module

    run_id = str(uuid.uuid4())
    approval_id = str(uuid.uuid4())
    with main_module.db() as con:
        con.execute(
            "INSERT INTO agent_runs(id,prompt,status,plan,result,created_at) VALUES(?,?,?,?,?,?)",
            (run_id, "test reminder", "completed", "{}", "{}", main_module.now())
        )
        con.execute(
            "INSERT INTO action_approvals(id,run_id,action_name,arguments,status,created_at) VALUES(?,?,?,?,?,?)",
            (approval_id, run_id, "create_reminder",
             json.dumps({"title":"Test reminder","details":"Created after explicit approval",
                         "due_at":"2099-01-01T10:00:00+03:00"}),
             "pending", main_module.now())
        )

    decision = client.post(f"/v1/actions/{approval_id}/decision", json={"decision":"approve"})
    assert decision.status_code == 200
    assert decision.json()["executed"] is True
    assert decision.json()["result"]["title"] == "Test reminder"

    reminders = client.get("/v1/reminders", params={"status":"scheduled"})
    assert any(item["title"] == "Test reminder" for item in reminders.json()["items"])
    with main_module.db() as con:
        audit = con.execute(
            "SELECT event_type FROM audit_events WHERE target_id=?", (approval_id,)
        ).fetchone()
    assert audit["event_type"] == "action.executed"


def test_action_cannot_be_executed_twice_or_run_unknown_code():
    import json
    import uuid
    from app import main as main_module

    run_id = str(uuid.uuid4())
    approval_id = str(uuid.uuid4())
    with main_module.db() as con:
        con.execute(
            "INSERT INTO agent_runs(id,prompt,status,plan,result,created_at) VALUES(?,?,?,?,?,?)",
            (run_id, "test unsupported action", "completed", "{}", "{}", main_module.now())
        )
        con.execute(
            "INSERT INTO action_approvals(id,run_id,action_name,arguments,status,created_at) VALUES(?,?,?,?,?,?)",
            (approval_id, run_id, "execute_shell_command",
             json.dumps({"command":"echo unsafe"}), "pending", main_module.now())
        )

    response = client.post(f"/v1/actions/{approval_id}/decision", json={"decision":"approve"})
    assert response.status_code == 400
    assert client.post(f"/v1/actions/{approval_id}/decision", json={"decision":"reject"}).status_code == 200
    assert client.post(f"/v1/actions/{approval_id}/decision", json={"decision":"approve"}).status_code == 409


def test_reminder_requires_explicit_timezone():
    response = client.post("/v1/reminders", json={
        "title":"Timezone test", "due_at":"2099-01-01T10:00:00"
    })
    assert response.status_code == 400


def test_account_auth_and_tenant_isolation(monkeypatch):
    import uuid
    monkeypatch.setenv("NOVA_AUTH_SECRET","test-secret-that-is-at-least-32-bytes-long")
    email_a=f"nova-a-{uuid.uuid4().hex}@example.test"
    email_b=f"nova-b-{uuid.uuid4().hex}@example.test"
    password="A-very-long-test-password-2026!"
    a=client.post("/v1/auth/register",json={"email":email_a,"password":password})
    b=client.post("/v1/auth/register",json={"email":email_b,"password":password})
    assert a.status_code==200, a.text
    assert b.status_code==200, b.text
    token_a=a.json()["tokens"]["access_token"]
    token_b=b.json()["tokens"]["access_token"]
    headers_a={"Authorization":f"Bearer {token_a}"}
    headers_b={"Authorization":f"Bearer {token_b}"}
    saved=client.post("/v1/memories",headers=headers_a,json={
        "source":"test","title":"Private account A","content":"tenant secret blue whale"
    })
    assert saved.status_code==200, saved.text
    found_a=client.get("/v1/memories/search",headers=headers_a,params={"q":"blue whale"})
    found_b=client.get("/v1/memories/search",headers=headers_b,params={"q":"blue whale"})
    assert found_a.status_code==200 and len(found_a.json()["items"])==1
    assert found_b.status_code==200 and found_b.json()["items"]==[]
    assert client.get("/v1/auth/me",headers=headers_a).json()["user"]["email"]==email_a
    refreshed=client.post("/v1/auth/refresh",json={
        "refresh_token":a.json()["tokens"]["refresh_token"]
    })
    assert refreshed.status_code==200
    assert client.post("/v1/auth/refresh",json={
        "refresh_token":a.json()["tokens"]["refresh_token"]
    }).status_code==401
    # Rotating a refresh token does not invalidate already-issued short-lived access tokens.
    assert client.get("/v1/memories/search",headers=headers_a,params={"q":"blue whale"}).status_code==200
    refreshed_headers={"Authorization":"Bearer "+refreshed.json()["tokens"]["access_token"]}
    assert client.get("/v1/memories/search",headers=refreshed_headers,params={"q":"blue whale"}).status_code==200
    assert client.post("/v1/auth/logout",headers=refreshed_headers).status_code==200
    assert client.get("/v1/memories/search",headers=refreshed_headers,params={"q":"blue whale"}).status_code==401
