"""NOVA account authentication primitives.

Access tokens are short-lived HMAC-SHA256 JWTs. Refresh tokens are opaque,
stored only as SHA-256 hashes, and rotated on every refresh. Passwords use
scrypt with per-user random salts. Email verification and recovery delivery
must be configured before public launch.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import uuid
from pathlib import Path
from datetime import datetime, timezone

AUTH_DB_PATH = Path(os.getenv("NOVA_AUTH_DB_PATH", "./data/auth.db"))
if not AUTH_DB_PATH.is_absolute():
    AUTH_DB_PATH = (Path.cwd() / AUTH_DB_PATH).resolve()
AUTH_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

def _db():
    con = sqlite3.connect(AUTH_DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_auth_db():
    with _db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL, password_salt TEXT NOT NULL,
          created_at TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS auth_sessions (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
          refresh_hash TEXT NOT NULL UNIQUE, expires_at INTEGER NOT NULL,
          created_at TEXT NOT NULL, revoked_at TEXT,
          FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS auth_sessions_user_idx ON auth_sessions(user_id);
        CREATE TABLE IF NOT EXISTS auth_attempts (
          attempt_key TEXT NOT NULL, attempted_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS auth_attempts_idx ON auth_attempts(attempt_key,attempted_at);
        """)

def _now():
    return datetime.now(timezone.utc).isoformat()

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

def _secret() -> bytes:
    value = os.getenv("NOVA_AUTH_SECRET", "")
    if len(value) < 32:
        raise RuntimeError("NOVA_AUTH_SECRET must contain at least 32 characters")
    return value.encode()

def _password(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=64).hex()

def _access_token(user_id: str, session_id: str) -> str:
    now = int(time.time())
    header = _b64(json.dumps({"alg":"HS256","typ":"JWT"},separators=(",",":")).encode())
    payload = _b64(json.dumps({"sub":user_id,"sid":session_id,"iat":now,
        "exp":now+900,"iss":"nova","aud":"nova-api"},separators=(",",":")).encode())
    signing = (header+"."+payload).encode()
    signature = _b64(hmac.new(_secret(),signing,hashlib.sha256).digest())
    return header+"."+payload+"."+signature

def verify_access_token(token: str) -> dict | None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        signing = (parts[0]+"."+parts[1]).encode()
        expected = _b64(hmac.new(_secret(),signing,hashlib.sha256).digest())
        if not hmac.compare_digest(expected,parts[2]):
            return None
        payload = json.loads(_unb64(parts[1]))
        if payload.get("iss") != "nova" or payload.get("aud") != "nova-api":
            return None
        if int(payload.get("exp",0)) <= int(time.time()):
            return None
        with _db() as con:
            row = con.execute("""SELECT s.id,s.user_id,u.disabled FROM auth_sessions s
                JOIN users u ON u.id=s.user_id WHERE s.id=? AND s.user_id=? AND s.revoked_at IS NULL
                AND s.expires_at>?""",(payload["sid"],payload["sub"],int(time.time()))).fetchone()
        if not row or row["disabled"]:
            return None
        return {"user_id":row["user_id"],"session_id":row["id"]}
    except Exception:
        return None

def _rate_limit(key: str):
    now = int(time.time())
    with _db() as con:
        con.execute("DELETE FROM auth_attempts WHERE attempted_at<?",(now-3600,))
        count = con.execute("SELECT COUNT(*) FROM auth_attempts WHERE attempt_key=? AND attempted_at>?",
                            (key,now-900)).fetchone()[0]
        if count >= 8:
            raise ValueError("Too many attempts. Try again in 15 minutes.")
        con.execute("INSERT INTO auth_attempts(attempt_key,attempted_at) VALUES(?,?)",(key,now))

def register(email: str, password: str):
    email = email.strip().lower()
    if len(email)>254 or "@" not in email or email.startswith("@") or email.endswith("@"):
        raise ValueError("Enter a valid email address.")
    if len(password)<12 or len(password)>256:
        raise ValueError("Password must be between 12 and 256 characters.")
    salt = secrets.token_bytes(16)
    user_id = str(uuid.uuid4())
    try:
        with _db() as con:
            con.execute("INSERT INTO users(id,email,password_hash,password_salt,created_at) VALUES(?,?,?,?,?)",
                (user_id,email,_password(password,salt),salt.hex(),_now()))
    except sqlite3.IntegrityError:
        raise ValueError("An account with this email already exists.")
    return user_id, email

def login(email: str, password: str, rate_key: str):
    email = email.strip().lower()
    _rate_limit(hashlib.sha256((rate_key+"|"+email).encode()).hexdigest())
    with _db() as con:
        row = con.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
    # Perform a dummy scrypt for unknown accounts to reduce timing differences.
    salt = bytes.fromhex(row["password_salt"]) if row else b"nova-dummy-salt!"
    actual = _password(password,salt)
    if not row or row["disabled"] or not hmac.compare_digest(actual,row["password_hash"]):
        raise ValueError("Email or password is incorrect.")
    return row["id"], row["email"]

def issue_session(user_id: str):
    session_id = str(uuid.uuid4())
    refresh = secrets.token_urlsafe(48)
    expires = int(time.time()) + 30*24*3600
    with _db() as con:
        con.execute("INSERT INTO auth_sessions(id,user_id,refresh_hash,expires_at,created_at) VALUES(?,?,?,?,?)",
            (session_id,user_id,hashlib.sha256(refresh.encode()).hexdigest(),expires,_now()))
    return {"access_token":_access_token(user_id,session_id),"refresh_token":refresh,
            "token_type":"Bearer","expires_in":900,"refresh_expires_in":30*24*3600}

def refresh_session(refresh_token: str):
    digest = hashlib.sha256(refresh_token.encode()).hexdigest()
    with _db() as con:
        row = con.execute("""SELECT s.id,s.user_id FROM auth_sessions s JOIN users u ON u.id=s.user_id
            WHERE s.refresh_hash=? AND s.revoked_at IS NULL AND s.expires_at>? AND u.disabled=0""",
            (digest,int(time.time()))).fetchone()
        if not row:
            raise ValueError("Refresh token is invalid or expired.")
        new_refresh = secrets.token_urlsafe(48)
        new_expiry = int(time.time())+30*24*3600
        con.execute("UPDATE auth_sessions SET refresh_hash=?,expires_at=? WHERE id=?",
            (hashlib.sha256(new_refresh.encode()).hexdigest(),new_expiry,row["id"]))
    return {"access_token":_access_token(row["user_id"],row["id"]),
            "refresh_token":new_refresh,"token_type":"Bearer","expires_in":900,
            "refresh_expires_in":30*24*3600}

def revoke_session(session_id: str, user_id: str):
    with _db() as con:
        con.execute("UPDATE auth_sessions SET revoked_at=? WHERE id=? AND user_id=? AND revoked_at IS NULL",
                    (_now(),session_id,user_id))

def user_profile(user_id: str):
    with _db() as con:
        row=con.execute("SELECT id,email,created_at FROM users WHERE id=? AND disabled=0",(user_id,)).fetchone()
    return dict(row) if row else None

init_auth_db()
