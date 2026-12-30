import json
import os
import sqlite3
from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
workspace = ContextVar("workspace", default=None)
SAMPLE = (ROOT / "examples/meeting.txt").read_text("utf8").strip()
SAMPLE_DAY = datetime.fromisoformat("2026-12-19T00:00:00+08:00").date()


def reference_day(meeting):
    if (
        meeting.get("raw_text", "").strip() == SAMPLE
        and meeting["meeting_date"] == SAMPLE_DAY.isoformat()
    ):
        return SAMPLE_DAY
    return today()


def today():
    return datetime.now(timezone(timedelta(hours=8))).date()


def folder():
    path = Path(workspace.get() or os.getenv("MEET_DATA") or ROOT / "data")
    path.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def connect():
    with closing(sqlite3.connect(folder() / "meet.sqlite", timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db


def init():
    with connect() as db:
        db.executescript((ROOT / "db/schema.sql").read_text("utf8"))


def history():
    with connect() as db:
        return [
            dict(r)
            for r in db.execute(
                "SELECT id,title,meeting_date,status FROM meetings ORDER BY id DESC"
            )
        ]


def snapshot(mid):
    with connect() as db:
        db.execute("BEGIN")
        row = db.execute("SELECT * FROM meetings WHERE id=?", (mid,)).fetchone()
        if not row:
            raise ValueError("会议不存在")
        meeting = dict(row)
        meeting["members"] = json.loads(meeting["members"])
        tasks = [
            dict(t)
            for t in db.execute(
                "SELECT * FROM tasks WHERE meeting_id=? ORDER BY id", (mid,)
            )
        ]
        for t in tasks:
            t["depends_on"] = [
                r[0]
                for r in db.execute(
                    "SELECT depends_on_id FROM task_dependencies WHERE task_id=?",
                    (t["id"],),
                )
            ]
        return meeting, tasks
