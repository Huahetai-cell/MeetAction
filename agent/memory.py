import json

from db.database import connect


def remember(mid, user, answer, trace):
    with connect() as db:
        db.executemany(
            "INSERT INTO messages(session_id,meeting_id,role,content,trace) VALUES(?,?,?,?,?)",
            [
                (str(mid), mid, "user", user, "[]"),
                (
                    str(mid),
                    mid,
                    "assistant",
                    answer,
                    json.dumps(trace, ensure_ascii=False),
                ),
            ],
        )


def recent(mid):
    with connect() as db:
        rows = db.execute(
            "SELECT role,content,trace FROM messages WHERE meeting_id=? ORDER BY id DESC LIMIT 20",
            (mid,),
        ).fetchall()
        return [
            {"role": r[0], "content": r[1], "trace": json.loads(r[2])}
            for r in reversed(rows)
        ]


def focus(messages):
    for msg in reversed(messages):
        for item in reversed(msg["trace"]):
            if item["ok"] and item["name"] == "undo_edit":
                return None
            if item["ok"] and item["name"] == "update_task":
                return item["result"]["id"]
            if item["ok"] and item["name"] == "list_tasks":
                tasks = item["result"]["tasks"]
                return tasks[0]["id"] if len(tasks) == 1 else None
