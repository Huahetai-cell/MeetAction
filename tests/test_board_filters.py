from services.board_filters import (
    assignee_options,
    conflict_task_ids,
    filter_tasks,
    timeline_groups,
)


def make_task(tid, title, assignee=None, due_date="2026-12-20", status="todo"):
    return {
        "id": tid,
        "meeting_id": 1,
        "title": title,
        "assignee": assignee,
        "due_date": due_date,
        "status": status,
        "depends_on": [],
    }


def test_assignee_options_keeps_first_seen_order_and_includes_unassigned():
    tasks = [
        make_task(1, "数据库设计", "小陈"),
        make_task(2, "前端页面开发", "小林"),
        make_task(3, "撰写博客"),
        make_task(4, "后端接口开发", "小陈"),
    ]
    assert assignee_options(tasks) == ["全部", "小陈", "小林", "待分配"]


def test_conflict_task_ids_only_counts_time_conflicts_once():
    issues = [
        {"kind": "时间冲突", "task_id": 2, "note": "第一次"},
        {"kind": "时间冲突", "task_id": 2, "note": "重复提醒"},
        {"kind": "逾期", "task_id": 3, "note": "不算时间冲突"},
        {"kind": "工作量", "task_id": None, "note": "没有任务编号"},
    ]
    assert conflict_task_ids(issues) == {2}


def test_filter_combines_all_three_conditions():
    tasks = [
        make_task(1, "前端页面开发", "小林", "2026-12-22"),
        make_task(2, "前后端联调", "小林", "2026-12-22"),
        make_task(3, "后端接口开发", "小陈", "2026-12-23"),
        make_task(4, "Write Project Blog", "小林", "2026-12-25"),
        make_task(5, "撰写博客"),
    ]
    issues = [
        {"kind": "时间冲突", "task_id": 2, "note": "依赖后端接口"},
        {"kind": "时间冲突", "task_id": 2, "note": "同一任务第二条"},
        {"kind": "逾期", "task_id": 3, "note": "逾期不算冲突筛选"},
    ]

    assert [t["id"] for t in filter_tasks(tasks, issues, "小林")] == [1, 2, 4]
    assert [t["id"] for t in filter_tasks(tasks, issues, "小林", only_conflicts=True)] == [2]
    assert [t["id"] for t in filter_tasks(tasks, issues, "小林", "  blog ")] == [4]
    assert filter_tasks(tasks, issues, "小林", "博客") == []
    assert [t["id"] for t in filter_tasks(tasks, issues, "待分配")] == [5]
    assert [t["id"] for t in filter_tasks(tasks, issues, "全部", "  ")] == [1, 2, 3, 4, 5]


def test_filter_does_not_mutate_inputs():
    tasks = [make_task(1, "A", "小林"), make_task(2, "B", None)]
    issues = [{"kind": "时间冲突", "task_id": 1, "note": ""}]
    original_ids = [t["id"] for t in tasks]

    result = filter_tasks(tasks, issues, "小林", "a", True)

    assert [t["id"] for t in result] == [1]
    assert [t["id"] for t in tasks] == original_ids
    assert issues == [{"kind": "时间冲突", "task_id": 1, "note": ""}]


def test_timeline_groups_sorts_dates_then_ids_and_puts_missing_in_pending():
    tasks = [
        make_task(5, "联调", "小林", "2026-12-24"),
        make_task(2, "前端", "小林", "2026-12-22"),
        make_task(4, "后端", "小陈", "2026-12-22"),
        make_task(9, "博客", None, None),
        make_task(7, "空日期", "小陈", ""),
    ]

    dated, pending = timeline_groups(tasks)

    assert [t["id"] for t in dated] == [2, 4, 5]
    assert [t["id"] for t in pending] == [9, 7]
    assert [t["id"] for t in tasks] == [5, 2, 4, 9, 7]


def test_timeline_groups_without_any_due_dates_returns_only_pending():
    tasks = [make_task(1, "A", None, None), make_task(2, "B", "小林", "")]

    dated, pending = timeline_groups(tasks)

    assert dated == []
    assert [t["id"] for t in pending] == [1, 2]
