import json
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from db.database import connect, snapshot

Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]
Status = Literal["todo", "doing", "done"]
LABEL = {"todo": "待处理", "doing": "进行中", "done": "已完成"}


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Text
    assignee: Text | None = None
    due_date: date | None = None
    description: str = ""
    depends_on: list[int] = Field(
        default_factory=list, description="前置任务在本次输入列表的序号，从1开始"
    )


class Changes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Text | None = None
    assignee: Text | None = None
    due_date: date | None = None
    status: Status | None = None
    description: str | None = None


def preview_meeting(
    title: Text,
    meeting_date: date,
    members: list[Text],
    summary: str,
    raw_text: str,
    tasks: list[Task],
) -> dict:
    """创建会议草稿。日期用 YYYY-MM-DD，未知字段留空，前置序号从1开始。"""
    if not 1 <= len(tasks) <= 100:
        raise ValueError("请提供 1 到 100 个任务")
    pending = {i: set(t.depends_on) for i, t in enumerate(tasks, 1)}
    while pending:
        ready = {i for i, deps in pending.items() if not deps}
        if not ready:
            raise ValueError("前置任务序号无效或存在循环依赖")
        pending = {i: deps - ready for i, deps in pending.items() if i not in ready}
    with connect() as db:
        mid = db.execute(
            """INSERT INTO meetings(title,meeting_date,members,summary,raw_text)
            VALUES(?,?,?,?,?)""",
            (title, meeting_date.isoformat(), json.dumps(members), summary, raw_text),
        ).lastrowid
        ids = {}
        for i, t in enumerate(tasks, 1):
            ids[i] = db.execute(
                """INSERT INTO tasks(meeting_id,title,assignee,due_date,description)
                VALUES(?,?,?,?,?)""",
                (
                    mid,
                    t.title,
                    t.assignee,
                    t.due_date and t.due_date.isoformat(),
                    t.description,
                ),
            ).lastrowid
        db.executemany(
            "INSERT INTO task_dependencies VALUES(?,?)",
            [
                (ids[i], ids[d])
                for i, t in enumerate(tasks, 1)
                for d in set(t.depends_on)
            ],
        )
    return {"meeting_id": mid, "status": "draft", "tasks": snapshot(mid)[1]}


def save_meeting(meeting_id: int) -> dict:
    """将整批草稿任务原子发布，重复确认不复制。"""
    with connect() as db:
        if not db.execute(
            "UPDATE meetings SET status='confirmed' WHERE id=?", (meeting_id,)
        ).rowcount:
            raise ValueError("会议不存在")
    return {"meeting_id": meeting_id, "status": "confirmed"}


def list_tasks(
    meeting_id: int,
    assignee: str = "",
    status: str = "",
    keyword: str = "",
    task_id: int | None = None,
) -> dict:
    """按负责人、状态或标题片段查找任务。仅在用户明确指定任务编号时用task_id。"""
    return {
        "tasks": [
            t
            for t in snapshot(meeting_id)[1]
            if keyword in t["title"]
            and (task_id is None or t["id"] == task_id)
            and (not status or t["status"] == status)
            and (not assignee or t["assignee"] == assignee)
        ]
    }


def update_task(meeting_id: int, task_id: int, changes: Changes) -> dict:
    """更新唯一目标。changes 只传用户要求修改的字段，显式 null 清空负责人或日期。"""
    fields = changes.model_dump(mode="json", exclude_unset=True)
    if not fields or any(
        v is None and k not in ("assignee", "due_date") for k, v in fields.items()
    ):
        raise ValueError("修改字段无效")
    with connect() as db:
        sql = (
            "UPDATE tasks SET "
            + ",".join(f"{k}=?" for k in fields)
            + " WHERE id=? AND meeting_id=?"
        )
        if not db.execute(sql, (*fields.values(), task_id, meeting_id)).rowcount:
            raise ValueError("当前会议没有该任务")
    return next(t for t in snapshot(meeting_id)[1] if t["id"] == task_id)
