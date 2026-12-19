"""Explicitly consented local-folder indexing for NOVA Desktop.

This module indexes only folders the user explicitly adds. It never crawls the
whole disk by default, follows symlinks, or reads application credential stores.
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

ALLOWED_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".log", ".html", ".htm",
                      ".pdf", ".docx", ".xlsx", ".pptx"}
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TEXT_CHARS = 180_000
MAX_FILES_PER_SCAN = 2500
SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", "appdata",
    "program files", "program files (x86)", "windows", "system volume information",
    "$recycle.bin", ".ssh", ".gnupg", ".aws", ".azure",
}

def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()

def init_device_tables(con: sqlite3.Connection) -> None:
    con.executescript("""
    CREATE TABLE IF NOT EXISTS device_locations (
      id TEXT PRIMARY KEY, path TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS device_files (
      id TEXT PRIMARY KEY, location_id TEXT NOT NULL, path TEXT NOT NULL UNIQUE,
      name TEXT NOT NULL, extension TEXT NOT NULL, size INTEGER NOT NULL,
      modified_at TEXT NOT NULL, sha256 TEXT NOT NULL, extracted_text TEXT NOT NULL,
      indexed_at TEXT NOT NULL,
      FOREIGN KEY(location_id) REFERENCES device_locations(id) ON DELETE CASCADE
    );
    CREATE VIRTUAL TABLE IF NOT EXISTS device_files_fts USING fts5(
      file_id UNINDEXED, name, path, extracted_text
    );
    """)

def validate_folder(raw_path: str) -> Path:
    path = Path(raw_path).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise ValueError("Выбранный путь не является папкой")
    if path == Path(path.anchor):
        raise ValueError("Нельзя индексировать корень диска целиком")
    if path.name.lower() in SKIP_DIRS:
        raise ValueError("Эта системная или приватная папка исключена из индекса NOVA")
    low = str(path).lower()
    blocked = ("\\windows", "\\program files", "\\program files (x86)",
               "/system", "/proc", "/sys", "/dev", "/etc", "/var")
    if any(part in low for part in blocked):
        raise ValueError("Системные каталоги нельзя добавлять в индекс NOVA")
    return path

def _extract(path: Path) -> str:
    suffix = path.suffix.lower()
    try:
        if suffix in {".txt", ".md", ".csv", ".json", ".log", ".html", ".htm"}:
            return path.read_text(encoding="utf-8", errors="replace")[:MAX_TEXT_CHARS]
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            return "\n".join((page.extract_text() or "") for page in reader.pages[:80])[:MAX_TEXT_CHARS]
        if suffix == ".docx":
            from docx import Document
            doc = Document(str(path))
            chunks = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                chunks.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
            return "\n".join(chunks)[:MAX_TEXT_CHARS]
        if suffix == ".xlsx":
            from openpyxl import load_workbook
            wb = load_workbook(str(path), read_only=True, data_only=True)
            out = []
            for ws in wb.worksheets[:20]:
                out.append(f"[{ws.title}]")
                for row in ws.iter_rows(max_row=500, values_only=True):
                    values = [str(v) for v in row if v is not None]
                    if values:
                        out.append(" | ".join(values))
            wb.close()
            return "\n".join(out)[:MAX_TEXT_CHARS]
        if suffix == ".pptx":
            from pptx import Presentation
            prs = Presentation(str(path))
            out = []
            for slide in prs.slides[:100]:
                out.extend(shape.text for shape in slide.shapes if getattr(shape, "has_text_frame", False))
            return "\n".join(out)[:MAX_TEXT_CHARS]
    except Exception:
        return ""
    return ""

def _raise_walk_error(error: OSError) -> None:
    raise error

def _iter_files(root: Path) -> Iterable[Path]:
    count = 0
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False, onerror=_raise_walk_error):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS
                   and not (Path(current) / d).is_symlink()]
        for name in files:
            p = Path(current) / name
            sensitive_name = p.name.lower()
            if (p.is_symlink() or p.suffix.lower() not in ALLOWED_EXTENSIONS
                or sensitive_name in {".env","credentials","secrets","id_rsa","id_ed25519"}
                or p.suffix.lower() in {".pem",".key",".p12",".pfx",".kdbx"}):
                continue
            try:
                if p.stat().st_size > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            yield p
            count += 1
            if count >= MAX_FILES_PER_SCAN:
                return

def scan_location(con: sqlite3.Connection, location_id: str, root: Path) -> dict:
    scanned = indexed = skipped = removed = 0
    seen_paths: set[str] = set()
    for path in _iter_files(root):
        scanned += 1
        seen_paths.add(str(path))
        try:
            stat = path.stat()
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            rel = str(path)
            existing = con.execute("SELECT id,sha256 FROM device_files WHERE path=?", (rel,)).fetchone()
            if existing and existing["sha256"] == digest:
                skipped += 1
                continue
            content = _extract(path)
            file_id = existing["id"] if existing else hashlib.sha256(rel.encode()).hexdigest()
            if existing:
                con.execute("DELETE FROM device_files_fts WHERE file_id=?", (file_id,))
                con.execute("""UPDATE device_files SET name=?,extension=?,size=?,modified_at=?,
                               sha256=?,extracted_text=?,indexed_at=? WHERE id=?""",
                            (path.name,path.suffix.lower(),stat.st_size,
                             datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                             digest,content,utcnow(),file_id))
            else:
                con.execute("""INSERT INTO device_files
                    (id,location_id,path,name,extension,size,modified_at,sha256,extracted_text,indexed_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (file_id,location_id,rel,path.name,path.suffix.lower(),stat.st_size,
                     datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                     digest,content,utcnow()))
            con.execute("INSERT INTO device_files_fts(file_id,name,path,extracted_text) VALUES(?,?,?,?)",
                        (file_id,path.name,rel,content))
            indexed += 1
        except (OSError, sqlite3.Error):
            skipped += 1
    # Remove stale index entries for files deleted or moved since the previous scan.
    complete = scanned < MAX_FILES_PER_SCAN
    if complete:
        old_rows = con.execute("SELECT id,path FROM device_files WHERE location_id=?", (location_id,)).fetchall()
        for old in old_rows:
            if old["path"] not in seen_paths:
                con.execute("DELETE FROM device_files_fts WHERE file_id=?", (old["id"],))
                con.execute("DELETE FROM device_files WHERE id=?", (old["id"],))
                removed += 1
    return {"scanned":scanned,"indexed_or_updated":indexed,"unchanged_or_skipped":skipped,
            "removed_missing":removed,"complete_scan":complete,"limit":MAX_FILES_PER_SCAN}

def search_files(con: sqlite3.Connection, query: str, limit: int = 20) -> list[dict]:
    terms = [t for t in re.findall(r"[\w-]{2,}", query, flags=re.UNICODE)][:12]
    if not terms:
        return []
    fts = " AND ".join('"' + t.replace('"','""') + '"' for t in terms)
    rows = con.execute("""SELECT f.id,f.name,f.path,f.extension,f.size,f.modified_at,
        snippet(device_files_fts,3,'[',']','…',18) AS excerpt
        FROM device_files_fts JOIN device_files f ON f.id=device_files_fts.file_id
        WHERE device_files_fts MATCH ? ORDER BY rank LIMIT ?""",
        (fts,max(1,min(limit,50)))).fetchall()
    return [dict(row) for row in rows]
