from __future__ import annotations

import json
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.device_index import init_device_tables, validate_folder, scan_location, search_files

load_dotenv()
DB_PATH = Path(os.getenv("NOVA_DB_PATH", "./data/nova.db"))
if not DB_PATH.is_absolute():
    DB_PATH = (Path.cwd() / DB_PATH).resolve()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="NOVA API", version="0.1.0",
              description="Backend foundation for the NOVA personal AI agent.")
origins = [x.strip() for x in os.getenv(
    "NOVA_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:8000"
).split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Content-Type", "X-NOVA-API-Key"])

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db() -> None:
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS integrations (
            id TEXT PRIMARY KEY, provider TEXT NOT NULL, label TEXT NOT NULL,
            status TEXT NOT NULL, scopes TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS memories (
            id TEXT PRIMARY KEY, source TEXT NOT NULL, source_item_id TEXT,
            title TEXT NOT NULL, content TEXT NOT NULL,
            metadata TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
            memory_id UNINDEXED, title, content, source
        );
        CREATE TABLE IF NOT EXISTS agent_runs (
            id TEXT PRIMARY KEY, prompt TEXT NOT NULL, status TEXT NOT NULL,
            plan TEXT NOT NULL, result TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS action_approvals (
            id TEXT PRIMARY KEY, run_id TEXT NOT NULL, action_name TEXT NOT NULL,
            arguments TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(run_id) REFERENCES agent_runs(id)
        );
        """)
        init_device_tables(con)
init_db()

def verify_api_key(x_nova_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("NOVA_API_KEY", "")
    if not expected:
        if os.getenv("NOVA_ENV", "development") != "development":
            raise HTTPException(503, "NOVA_API_KEY must be configured")
        return
    if not x_nova_api_key or not secrets.compare_digest(x_nova_api_key, expected):
        raise HTTPException(401, "Invalid NOVA API key")

class IntegrationConnect(BaseModel):
    provider: str
    scopes: list[str] = Field(default_factory=list)

class MemoryCreate(BaseModel):
    source: str = "manual"
    source_item_id: str | None = None
    title: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)

class AgentRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=12000)

CATALOG = [
    {"id":"telegram","name":"Telegram","category":"messaging","description":"Search permitted messages and imported chat history.","connection":"telegram_user_session_or_export","available":False,"scopes":["read_messages","read_contacts_optional"],"note":"A bot token does not grant access to all personal chat history. Personal-account access needs a separate user-session flow or an export."},
    {"id":"google_drive","name":"Google Drive","category":"cloud","description":"Search and read selected Drive files; create files when authorized.","connection":"oauth2","available":False,"scopes":["drive.readonly","drive.file"],"note":"OAuth consent and Google Cloud credentials must be configured."},
    {"id":"youtube","name":"YouTube","category":"media","description":"Search videos and work with authorized playlists and metadata.","connection":"oauth2_or_api_key","available":False,"scopes":["youtube.readonly"],"note":"Private account data requires user authorization; public metadata can use an API key."},
    {"id":"local_files","name":"Память компьютера","category":"device","description":"Index folders explicitly selected by the user through NOVA Desktop Agent.","connection":"desktop_agent","available":False,"scopes":["files.read.selected","files.write.confirmed"],"note":"A browser or mobile app cannot silently scan the whole device. Install the local agent and select folders."},
    {"id":"notes","name":"Заметки","category":"productivity","description":"Search, create and organize NOVA notes and imported notes.","connection":"native","available":True,"scopes":["notes.read","notes.write"]},
    {"id":"calendar","name":"Календарь","category":"productivity","description":"Read events and create events after confirmation.","connection":"oauth2","available":False,"scopes":["calendar.readonly","calendar.events"],"note":"OAuth credentials and consent screen are required."},
    {"id":"email","name":"Почта","category":"messaging","description":"Search selected mail and prepare replies; sending requires confirmation.","connection":"oauth2","available":False,"scopes":["mail.readonly","mail.send.confirmed"],"note":"Provider OAuth and narrowly scoped permissions are required."}
]

@app.get("/health")
def health():
    return {"ok": True, "service":"nova-api", "version":"0.1.0", "time":now()}

@app.get("/v1/integrations", dependencies=[Depends(verify_api_key)])
def list_integrations():
    with db() as con:
        rows = con.execute("SELECT provider,status,scopes FROM integrations").fetchall()
    connected = {r["provider"]: r for r in rows}
    items = []
    for item in CATALOG:
        row = connected.get(item["id"])
        items.append({**item, "status": row["status"] if row else ("available" if item["available"] else "not_configured"),
                      "granted_scopes": json.loads(row["scopes"]) if row else []})
    return {"items":items}

@app.post("/v1/integrations/connect", dependencies=[Depends(verify_api_key)])
def request_integration(payload: IntegrationConnect):
    item = next((x for x in CATALOG if x["id"] == payload.provider), None)
    if not item:
        raise HTTPException(404, "Unknown integration")
    unknown = set(payload.scopes) - set(item["scopes"])
    if unknown:
        raise HTTPException(400, f"Unsupported scopes: {', '.join(sorted(unknown))}")
    if not payload.scopes:
        raise HTTPException(400, "Select at least one permission")
    integration_id, timestamp = str(uuid.uuid4()), now()
    status = "connected_local" if item["connection"] == "native" else "setup_required"
    with db() as con:
        con.execute("""INSERT INTO integrations(id,provider,label,status,scopes,created_at,updated_at)
                       VALUES(?,?,?,?,?,?,?)""",
                    (integration_id,item["id"],item["name"],status,json.dumps(payload.scopes),timestamp,timestamp))
    return {"id":integration_id,"provider":item["id"],"status":status,
            "granted_scopes":payload.scopes,
            "message":"Local connector enabled." if status == "connected_local"
            else "Permission selection saved. Provider authorization flow is not configured yet."}

@app.delete("/v1/integrations/{provider}", dependencies=[Depends(verify_api_key)])
def disconnect_integration(provider: str):
    with db() as con:
        cur = con.execute("DELETE FROM integrations WHERE provider=?", (provider,))
    if cur.rowcount == 0:
        raise HTTPException(404, "Integration not found")
    return {"ok":True,"provider":provider}

@app.post("/v1/memories", dependencies=[Depends(verify_api_key)])
def create_memory(payload: MemoryCreate):
    memory_id, timestamp = str(uuid.uuid4()), now()
    with db() as con:
        con.execute("""INSERT INTO memories(id,source,source_item_id,title,content,metadata,created_at)
                       VALUES(?,?,?,?,?,?,?)""",
                    (memory_id,payload.source,payload.source_item_id,payload.title,payload.content,
                     json.dumps(payload.metadata,ensure_ascii=False),timestamp))
        con.execute("INSERT INTO memories_fts(memory_id,title,content,source) VALUES(?,?,?,?)",
                    (memory_id,payload.title,payload.content,payload.source))
    return {"id":memory_id,"created_at":timestamp}

@app.get("/v1/memories/search", dependencies=[Depends(verify_api_key)])
def search_memories(q: str, limit: int = 20):
    limit = max(1,min(limit,100))
    terms = " ".join(q.split())
    if not terms:
        return {"items":[]}
    fts_query = " ".join('"' + term.replace('"','""') + '"' for term in terms.split())
    with db() as con:
        rows = con.execute("""SELECT m.id,m.source,m.title,m.content,m.metadata,m.created_at
            FROM memories_fts f JOIN memories m ON m.id=f.memory_id
            WHERE memories_fts MATCH ? ORDER BY rank LIMIT ?""",(fts_query,limit)).fetchall()
    return {"items":[{**dict(r),"metadata":json.loads(r["metadata"])} for r in rows]}

@app.post("/v1/agent/runs", dependencies=[Depends(verify_api_key)])
def create_agent_run(payload: AgentRequest):
    run_id, timestamp = str(uuid.uuid4()), now()
    terms = [t for t in payload.prompt.split() if len(t) > 2][:8]
    matches = []
    if terms:
        try:
            q = " ".join('"' + t.replace('"','""') + '"' for t in terms)
            with db() as con:
                rows = con.execute("""SELECT m.id,m.source,m.title,m.content
                    FROM memories_fts f JOIN memories m ON m.id=f.memory_id
                    WHERE memories_fts MATCH ? ORDER BY rank LIMIT 8""",(q,)).fetchall()
            matches = [dict(r) for r in rows]
        except sqlite3.OperationalError:
            matches = []
    plan = {"steps":[{"type":"understand","status":"complete"},
                     {"type":"search_connected_sources","status":"blocked" if not matches else "complete"},
                     {"type":"synthesize","status":"waiting_for_model"}],
            "matched_memories":len(matches),
            "requires_model_provider":not bool(os.getenv("AI_API_KEY"))}
    result = {"message":"NOVA Agent Core is initialized. The request was recorded and local memory was searched. Configure an AI provider and real connectors to enable autonomous planning and cross-app actions.",
              "memory_matches":matches}
    with db() as con:
        con.execute("INSERT INTO agent_runs(id,prompt,status,plan,result,created_at) VALUES(?,?,?,?,?,?)",
                    (run_id,payload.prompt,"needs_configuration",json.dumps(plan),json.dumps(result,ensure_ascii=False),timestamp))
    return {"id":run_id,"status":"needs_configuration","plan":plan,"result":result}

@app.get("/v1/agent/runs/{run_id}", dependencies=[Depends(verify_api_key)])
def get_agent_run(run_id: str):
    with db() as con:
        row = con.execute("SELECT * FROM agent_runs WHERE id=?", (run_id,)).fetchone()
    if not row:
        raise HTTPException(404,"Run not found")
    return {"id":row["id"],"prompt":row["prompt"],"status":row["status"],
            "plan":json.loads(row["plan"]),"result":json.loads(row["result"] or "null"),
            "created_at":row["created_at"]}

@app.get("/v1/actions/pending", dependencies=[Depends(verify_api_key)])
def pending_actions():
    with db() as con:
        rows = con.execute("SELECT * FROM action_approvals WHERE status='pending' ORDER BY created_at").fetchall()
    return {"items":[dict(r) for r in rows]}

@app.get("/v1/system/status", dependencies=[Depends(verify_api_key)])
def system_status():
    with db() as con:
        memories = con.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
        integrations = con.execute("SELECT COUNT(*) FROM integrations").fetchone()[0]
        runs = con.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0]
    return {"mode":os.getenv("NOVA_ENV","development"),"ai_provider_configured":bool(os.getenv("AI_API_KEY")),
            "memories":memories,"integration_records":integrations,"agent_runs":runs,
            "production_ready":False}

class DeviceFolderRequest(BaseModel):
    path: str = Field(min_length=3, max_length=2048)

@app.get("/v1/device/locations", dependencies=[Depends(verify_api_key)])
def device_locations():
    with db() as con:
        rows = con.execute("""SELECT l.id,l.path,l.created_at,COUNT(f.id) AS files
            FROM device_locations l LEFT JOIN device_files f ON f.location_id=l.id
            GROUP BY l.id ORDER BY l.created_at""").fetchall()
    return {"items":[dict(r) for r in rows]}

@app.post("/v1/device/locations", dependencies=[Depends(verify_api_key)])
def add_device_location(payload: DeviceFolderRequest):
    try:
        folder = validate_folder(payload.path)
    except (ValueError, OSError) as exc:
        raise HTTPException(400, str(exc))
    location_id = str(uuid.uuid4())
    with db() as con:
        existing = con.execute("SELECT id FROM device_locations WHERE path=?", (str(folder),)).fetchone()
        if existing:
            return {"id":existing["id"],"path":str(folder),"already_added":True}
        con.execute("INSERT INTO device_locations(id,path,created_at) VALUES(?,?,?)",
                    (location_id,str(folder),now()))
    return {"id":location_id,"path":str(folder),"status":"selected_waiting_for_scan"}

@app.post("/v1/device/locations/{location_id}/scan", dependencies=[Depends(verify_api_key)])
def scan_device_location(location_id: str):
    with db() as con:
        row = con.execute("SELECT id,path FROM device_locations WHERE id=?", (location_id,)).fetchone()
        if not row:
            raise HTTPException(404,"Selected folder not found")
        try:
            root = validate_folder(row["path"])
        except (ValueError, OSError):
            raise HTTPException(409,"Selected folder is no longer available")
        result = scan_location(con, location_id, root)
    return {"location_id":location_id,"path":row["path"],**result}

@app.get("/v1/device/search", dependencies=[Depends(verify_api_key)])
def search_device_files(q: str, limit: int = 20):
    with db() as con:
        items = search_files(con,q,limit)
    return {"items":items}

@app.delete("/v1/device/locations/{location_id}", dependencies=[Depends(verify_api_key)])
def remove_device_location(location_id: str):
    with db() as con:
        ids = [r["id"] for r in con.execute(
            "SELECT id FROM device_files WHERE location_id=?", (location_id,)).fetchall()]
        for file_id in ids:
            con.execute("DELETE FROM device_files_fts WHERE file_id=?", (file_id,))
        cur = con.execute("DELETE FROM device_locations WHERE id=?", (location_id,))
    if cur.rowcount == 0:
        raise HTTPException(404,"Selected folder not found")
    return {"ok":True,"removed_indexed_files":len(ids),"original_files_deleted":False}
