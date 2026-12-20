"""任务看板的纯函数：组合筛选、截止日期排序与缺失分组。

只读取任务字典，返回新列表，不改原任务数据，也不访问数据库。
"""

ALL_ASSIGNEES = "全部"
UNASSIGNED = "待分配"
CONFLICT_KIND = "时间冲突"

# 与成员任务分布图共用的状态颜色，按 services.tasks.LABEL 的顺序对应
STATUS_COLORS = {
    "todo": "#a5b4fc",
    "doing": "#4f46e5",
    "done": "#10b981",
}


def assignee_options(tasks):
    """负责人下拉选项：「全部」+ 会议实际负责人（按首次出现顺序）+「待分配」。"""
    people = list(
        dict.fromkeys(t["assignee"] for t in tasks if t.get("assignee"))
    )
    return [ALL_ASSIGNEES, *people, UNASSIGNED]


def conflict_task_ids(issues):
    """只取「时间冲突」提醒对应的任务编号；同一任务多条提醒只算一次。"""
    return {
        issue["task_id"]
        for issue in issues
        if issue.get("kind") == CONFLICT_KIND and issue.get("task_id") is not None
    }


def filter_tasks(
    tasks,
    issues,
    assignee=ALL_ASSIGNEES,
    keyword="",
    only_conflicts=False,
):
    """三个条件同时生效：负责人、标题关键词（去首尾空格、忽略大小写、部分匹配）、仅看时间冲突。"""
    term = keyword.strip().casefold()
    conflicts = conflict_task_ids(issues) if only_conflicts else set()
    shown = []
    for task in tasks:
        if assignee == UNASSIGNED:
            if task.get("assignee") is not None:
                continue
        elif assignee != ALL_ASSIGNEES and task.get("assignee") != assignee:
            continue
        if term and term not in task["title"].casefold():
            continue
        if only_conflicts and task["id"] not in conflicts:
            continue
        shown.append(task)
    return shown


def timeline_groups(tasks):
    """分成「有截止日期（按日期、任务编号升序）」与「日期待定（保持原顺序）」两组。"""
    dated = sorted(
        (task for task in tasks if task.get("due_date")),
        key=lambda task: (task["due_date"], task["id"]),
    )
    pending = [task for task in tasks if not task.get("due_date")]
    return dated, pending
