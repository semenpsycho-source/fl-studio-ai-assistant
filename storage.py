import sqlite3
import datetime
from config import DB_PATH


def _conn():
    c = sqlite3.connect(str(DB_PATH))
    c.row_factory = sqlite3.Row
    return c


def init_db():
    c = _conn()
    cur = c.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            image_path TEXT,
            created_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS progress (
            chapter_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'not_started',
            notes TEXT,
            updated_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS homework (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chapter_id TEXT,
            screenshot_path TEXT,
            feedback TEXT,
            created_at TEXT NOT NULL
        )
    """)
    c.commit()
    c.close()


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def add_message(role, content, image_path=None):
    c = _conn()
    c.execute("INSERT INTO messages (role, content, image_path, created_at) VALUES (?,?,?,?)",
              (role, content, image_path, _now()))
    c.commit()
    c.close()


def get_recent_messages(limit=40):
    c = _conn()
    rows = c.execute("SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    c.close()
    rows = list(reversed(rows))
    return [{"role": r["role"], "content": r["content"]} for r in rows]


def get_message_count():
    c = _conn()
    n = c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    c.close()
    return n


def clear_messages():
    c = _conn()
    c.execute("DELETE FROM messages")
    c.execute("DELETE FROM summaries")
    c.commit()
    c.close()


def clear_raw_messages():
    c = _conn()
    c.execute("DELETE FROM messages")
    c.commit()
    c.close()


def save_summary(content):
    c = _conn()
    c.execute("INSERT INTO summaries (content, created_at) VALUES (?,?)", (content, _now()))
    c.commit()
    c.close()


def get_latest_summary():
    c = _conn()
    row = c.execute("SELECT content FROM summaries ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    return row["content"] if row else None


def set_meta(key, value):
    c = _conn()
    c.execute("INSERT INTO meta (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
              (key, str(value)))
    c.commit()
    c.close()


def get_meta(key, default=None):
    c = _conn()
    row = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    c.close()
    return row["value"] if row else default


def set_progress(chapter_id, status, notes=None):
    c = _conn()
    c.execute("""INSERT INTO progress (chapter_id, status, notes, updated_at) VALUES (?,?,?,?)
                 ON CONFLICT(chapter_id) DO UPDATE SET status=excluded.status, notes=excluded.notes, updated_at=excluded.updated_at""",
              (chapter_id, status, notes, _now()))
    c.commit()
    c.close()


def get_progress(chapter_id):
    c = _conn()
    row = c.execute("SELECT status, notes FROM progress WHERE chapter_id=?", (chapter_id,)).fetchone()
    c.close()
    return dict(row) if row else {"status": "not_started", "notes": None}


def get_all_progress():
    c = _conn()
    rows = c.execute("SELECT chapter_id, status, notes FROM progress").fetchall()
    c.close()
    return {r["chapter_id"]: {"status": r["status"], "notes": r["notes"]} for r in rows}


def add_homework(chapter_id, screenshot_path, feedback):
    c = _conn()
    c.execute("INSERT INTO homework (chapter_id, screenshot_path, feedback, created_at) VALUES (?,?,?,?)",
              (chapter_id, screenshot_path, feedback, _now()))
    c.commit()
    c.close()
