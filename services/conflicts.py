from datetime import date, timedelta

from db.database import reference_day, snapshot
from services.statistics import statistics


def inspect_tasks(m, tasks, now=None):
    now = (now or reference_day(m)).isoformat()
    by_id = {t["id"]: t for t in tasks}
    issues, seen = [], set()

    def add(kind, task, note):
        issues.append(
            {
                "kind": kind,
                "task_id": task and task["id"],
                "note": (task["title"] + " · " if task else "") + note,
            }
        )

    for t in tasks:
        due = t["due_date"]
        if not t["assignee"]:
            add("负责人缺失", t, "请分配负责人")
        if not due:
            add("日期缺失", t, "请确定截止日期")
        elif due < now and t["status"] != "done":
            add("逾期", t, f"原定 {due}，请确认进度")
        key = (t["title"], t["assignee"])
        if key in seen:
            add("重复", t, "请核对同名同负责人的任务")
        seen.add(key)
        for dep in t["depends_on"]:
            prev = by_id[dep]
            end = prev["due_date"]
            if end and due and end > due:
                advice = (
                    (date.fromisoformat(end) + timedelta(days=1)).isoformat()
                    if end != "9999-12-31"
                    else "重新排期"
                )
                add(
                    "时间冲突",
                    t,
                    f"依赖「{prev['title']}」({end})，建议调整至 {advice}",
                )
    counts = statistics(m, tasks)["remaining"]
    counts.pop("待分配", None)
    if counts and max(counts.values()) - min(counts.values()) >= 2:
        add(
            "工作量",
            None,
            f"{max(counts, key=counts.get)} 比 {min(counts, key=counts.get)} 多至少两项待办，建议协商分工",
        )
    return issues


def check_conflicts(meeting_id: int) -> dict:
    """检查时间冲突、逾期、缺失信息、重复和负载差异。"""
    return {"issues": inspect_tasks(*snapshot(meeting_id))}
