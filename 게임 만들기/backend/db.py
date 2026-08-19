import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from .config import DB_PATH, DATA_DIR, MEDIA_DIR

def now():
    return datetime.now(timezone.utc).isoformat()

def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

@contextmanager
def session():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with session() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS characters (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
          design_rules TEXT NOT NULL DEFAULT '', trigger_word TEXT NOT NULL UNIQUE,
          cover_path TEXT, training_status TEXT NOT NULL DEFAULT 'untrained',
          model_owner TEXT, model_name TEXT, model_version TEXT,
          active_training_id TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS character_images (
          id TEXT PRIMARY KEY, character_id TEXT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
          path TEXT NOT NULL, sha256 TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
          created_at TEXT NOT NULL, UNIQUE(character_id, sha256)
        );
        CREATE TABLE IF NOT EXISTS training_jobs (
          id TEXT PRIMARY KEY, character_id TEXT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
          provider_id TEXT, status TEXT NOT NULL, logs TEXT NOT NULL DEFAULT '', error TEXT,
          model_version TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS generations (
          id TEXT PRIMARY KEY, character_id TEXT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
          provider_id TEXT, expression TEXT NOT NULL, action TEXT NOT NULL, prop TEXT NOT NULL,
          user_prompt TEXT NOT NULL, design_changes TEXT NOT NULL, final_prompt TEXT NOT NULL,
          seed INTEGER NOT NULL, aspect_ratio TEXT NOT NULL, status TEXT NOT NULL,
          model_version TEXT, result_path TEXT, error TEXT, favorite INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS settings (
          key TEXT PRIMARY KEY, value TEXT NOT NULL
        );
        """)

def rows(query, args=()):
    with session() as db:
        return [dict(r) for r in db.execute(query, args).fetchall()]

def row(query, args=()):
    with session() as db:
        found = db.execute(query, args).fetchone()
        return dict(found) if found else None

def setting(key, default=""):
    found = row("SELECT value FROM settings WHERE key=?", (key,))
    return found["value"] if found else default

def set_setting(key, value):
    with session() as db:
        db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

