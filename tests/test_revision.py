from datetime import date

import pytest

from agent.controller import run
from agent.mock import COMMANDS, SAMPLE
from db.database import connect, init, reference_day, snapshot, today
from services.tasks import (
    Changes,
    Task,
    latest_edit,
    preview_meeting,
    save_meeting,
    undo_edit,
    update_task,
)


@pytest.fixture()
def meeting(tmp_path, monkeypatch):
    monkeypatch.setenv("MEET_DATA", str(tmp_path))
    init()
    mid = preview_meeting(
        "测试",
        date(2026, 12, 19),
        [],
        "摘要",
        "测试原文",
        [Task(title="绘制页面"), Task(title="确认方案")],
    )["meeting_id"]
    save_meeting(mid)
    return mid


def test_clock(meeting):
    assert reference_day(snapshot(meeting)[0]) == today()
    assert reference_day({"raw_text": SAMPLE, "meeting_date": "2026-12-19"}) == date(
        2026, 12, 19
    )


def test_history_rollback(meeting, monkeypatch):
    monkeypatch.setenv("MEET_TURN", "batch1")
    initial = snapshot(meeting)
    update_task(meeting, 1, Changes(assignee="小林"))
    update_task(meeting, 1, Changes(assignee="小陈"))
    update_task(meeting, 2, Changes(status="done"))
    version = latest_edit(meeting)[-1]["id"]
    with pytest.raises(ValueError):
        undo_edit(meeting + 1, version)
    assert undo_edit(meeting, version) == {"restored": [1, 2]}
    assert snapshot(meeting) == initial
    assert latest_edit(meeting) == []
    with pytest.raises(ValueError):
        undo_edit(meeting, version)


def test_stale_change(meeting):
    update_task(meeting, 1, Changes(status="done"))
    version = latest_edit(meeting)[-1]["id"]
    update_task(meeting, 1, Changes(status="doing"))
    with pytest.raises(ValueError):
        undo_edit(meeting, version)
    assert snapshot(meeting)[1][0]["status"] == "doing"


def test_untracked_conflict(meeting, monkeypatch):
    monkeypatch.setenv("MEET_TURN", "batch2")
    for tid in (1, 2):
        update_task(meeting, tid, Changes(status="done"))
    with connect() as db:
        db.execute("UPDATE tasks SET status='doing' WHERE id=1")
    with pytest.raises(ValueError):
        undo_edit(meeting, latest_edit(meeting)[-1]["id"])
    assert snapshot(meeting)[1][1]["status"] == "done"


def test_mcp_undo(meeting):
    mid, _, _, _ = run(SAMPLE)
    save_meeting(mid)
    before = snapshot(mid)
    events = []
    _, _, trace, failed = run(
        COMMANDS[0], mid, on_tool=lambda name, n: events.append(name)
    )
    assert not failed and events == [r["name"] for r in trace]
    assert all(r["ms"] >= 0 for r in trace)
    history = latest_edit(mid)
    assert len(history) == 2 and latest_edit(meeting) == []
    result = run("撤销", mid, action=[("undo_edit", {"revision": history[-1]["id"]})])
    assert not result[-1]
    assert snapshot(mid) == before
