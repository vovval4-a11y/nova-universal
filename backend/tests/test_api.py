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
