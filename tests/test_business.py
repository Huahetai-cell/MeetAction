from datetime import date

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from db.database import folder, init, snapshot
from services.conflicts import check_conflicts, inspect_tasks
from services.export import export_report
from services.statistics import get_statistics, statistics
from services.tasks import (
    Changes,
    Task,
    list_tasks,
    preview_meeting,
    save_meeting,
    update_task,
)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("MEET_DATA", str(tmp_path))
    monkeypatch.setenv("OPENAI_API_KEY", "")
    init()


def create(tasks=None, summary="摘要", raw_text="原文"):
    tasks = tasks or [
        Task(title="数据库设计", assignee="小陈", due_date=date(2099, 1, 5)),
        Task(
            title="接口开发",
            assignee="小林",
            due_date=date(2099, 1, 8),
            depends_on=[1],
        ),
        Task(title="写博客"),
    ]
    return preview_meeting(
        "周会", date(2026, 12, 19), ["小陈", "小林"], summary, raw_text, tasks
    )["meeting_id"]


def test_preview_rejects_bad_tasks():
    with pytest.raises(ValueError, match="1 到 100"):
        preview_meeting("空", date(2026, 12, 19), [], "", "", [])
    many = [Task(title=f"任务{i}") for i in range(101)]
    with pytest.raises(ValueError, match="1 到 100"):
        preview_meeting("超量", date(2026, 12, 19), [], "", "", many)
    with pytest.raises(ValueError, match="无效或存在循环"):
        preview_meeting(
            "越界",
            date(2026, 12, 19),
            [],
            "",
            "",
            [Task(title="A"), Task(title="B", depends_on=[5])],
        )
    with pytest.raises(ValueError, match="无效或存在循环"):
        preview_meeting(
            "自依赖",
            date(2026, 12, 19),
            [],
            "",
            "",
            [Task(title="A"), Task(title="B", depends_on=[2])],
        )


def test_preview_deduplicates_dependencies():
    mid = create(
        [
            Task(title="A"),
            Task(title="B", depends_on=[1, 1]),
        ]
    )
    first, second = snapshot(mid)[1]
    assert second["depends_on"] == [first["id"]]


def test_update_keeps_untouched_fields():
    mid = create()
    target = snapshot(mid)[1][1]
    changed = update_task(mid, target["id"], Changes(assignee="小周"))
    assert changed["assignee"] == "小周"
    assert changed["title"] == "接口开发"
    assert changed["due_date"] == "2099-01-08"
    assert changed["status"] == "todo"
    assert changed["depends_on"] == target["depends_on"]


def test_update_clears_nullable_fields_only():
    mid = create()
    first = snapshot(mid)[1][0]
    cleared = update_task(mid, first["id"], Changes(due_date=None))
    assert cleared["due_date"] is None and cleared["assignee"] == "小陈"
    cleared = update_task(mid, first["id"], Changes(assignee=None))
    assert cleared["assignee"] is None and cleared["title"] == "数据库设计"


def test_update_rejects_invalid_changes():
    mid = create()
    other = create()
    task = snapshot(mid)[1][0]
    with pytest.raises(ValueError, match="修改字段无效"):
        update_task(mid, task["id"], Changes())
    with pytest.raises(ValueError, match="修改字段无效"):
        update_task(mid, task["id"], Changes(title=None))
    with pytest.raises(ValidationError):
        Changes(status="finished")
    with pytest.raises(ValidationError):
        Changes(note="备注")
    with pytest.raises(ValueError, match="当前会议没有该任务"):
        update_task(mid, 999999, Changes(status="done"))
    with pytest.raises(ValueError, match="当前会议没有该任务"):
        update_task(other, task["id"], Changes(status="done"))
    assert snapshot(mid)[1][0]["status"] == "todo"


def test_list_tasks_filters():
    mid = create()
    tasks = snapshot(mid)[1]
    assert len(list_tasks(mid)["tasks"]) == 3
    assert [t["title"] for t in list_tasks(mid, assignee="小陈")["tasks"]] == [
        "数据库设计"
    ]
    assert [t["title"] for t in list_tasks(mid, keyword="博客")["tasks"]] == [
        "写博客"
    ]
    assert list_tasks(mid, status="doing")["tasks"] == []
    assert [t["title"] for t in list_tasks(mid, task_id=tasks[1]["id"])["tasks"]] == [
        "接口开发"
    ]
    assert list_tasks(mid, assignee="小陈", keyword="接口")["tasks"] == []
    update_task(mid, tasks[1]["id"], Changes(status="done"))
    assert [t["title"] for t in list_tasks(mid, status="done")["tasks"]] == [
        "接口开发"
    ]


def test_statistics_recounts_after_updates():
    mid = create()
    stats = get_statistics(mid)
    assert stats == {
        "total": 3,
        "done": 0,
        "percent": 0,
        "remaining": {"小陈": 1, "小林": 1, "待分配": 1},
    }
    tasks = snapshot(mid)[1]
    update_task(mid, tasks[0]["id"], Changes(status="done"))
    update_task(mid, tasks[2]["id"], Changes(assignee="小陈"))
    stats = get_statistics(mid)
    assert stats["done"] == 1 and stats["percent"] == 33
    assert stats["remaining"] == {"小陈": 1, "小林": 1}
    empty = statistics({"members": ["小陈"]}, [])
    assert empty == {"total": 0, "done": 0, "percent": 0, "remaining": {"小陈": 0}}


def test_conflict_rules_and_suggestions():
    mid = create(
        [
            Task(title="前置", assignee="小陈", due_date=date(2099, 1, 10)),
            Task(
                title="后续",
                assignee="小林",
                due_date=date(2099, 1, 8),
                depends_on=[1],
            ),
            Task(title="远期前置", assignee="小陈", due_date=date(9999, 12, 31)),
            Task(
                title="被远期阻塞",
                assignee="小林",
                due_date=date(2099, 1, 8),
                depends_on=[3],
            ),
        ]
    )
    m, tasks = snapshot(mid)
    issues = inspect_tasks(m, tasks, date(2026, 12, 19))
    conflict = next(i for i in issues if i["task_id"] == tasks[1]["id"])
    assert conflict["kind"] == "时间冲突"
    assert "2099-01-10" in conflict["note"] and "2099-01-11" in conflict["note"]
    far = next(i for i in issues if i["task_id"] == tasks[3]["id"])
    assert far["kind"] == "时间冲突" and "重新排期" in far["note"]


def test_conflict_detects_overdue_duplicate_and_load():
    mid = create(
        [
            Task(title="写文档", assignee="小陈", due_date=date(2026, 12, 18)),
            Task(title="写文档", assignee="小陈", due_date=date(2026, 12, 18)),
            Task(title="第三个任务", assignee="小陈", due_date=date(2026, 12, 18)),
            Task(title="小林的任务", assignee="小林", due_date=date(2026, 12, 18)),
        ]
    )
    m, tasks = snapshot(mid)
    issues = inspect_tasks(m, tasks, date(2026, 12, 19))
    kinds = [i["kind"] for i in issues]
    assert kinds.count("逾期") == 4
    assert kinds.count("重复") == 1
    workload = next(i for i in issues if i["kind"] == "工作量")
    assert "小陈" in workload["note"] and "小林" in workload["note"]
    update_task(mid, tasks[0]["id"], Changes(status="done"))
    kinds = [i["kind"] for i in inspect_tasks(*snapshot(mid), date(2026, 12, 19))]
    assert kinds.count("逾期") == 3
    assert check_conflicts(mid)["issues"] == inspect_tasks(*snapshot(mid))


def test_export_requires_confirmed_meeting():
    mid = create()
    for fmt in ("xlsx", "md"):
        with pytest.raises(ValueError, match="请先确认草稿"):
            export_report(mid, fmt)
    assert not list(folder().glob("*.xlsx")) and not list(folder().glob("*.md"))


def test_export_writes_fresh_snapshot_each_time():
    mid = create()
    save_meeting(mid)
    first = export_report(mid, "md")
    second = export_report(mid, "md")
    assert first["file"] != second["file"]
    assert first["name"] == "会议纪要.md"
    first_path = folder() / first["file"]
    assert "数据库设计|小陈|2099-01-05" in first_path.read_text("utf8")
    target = snapshot(mid)[1][0]
    update_task(mid, target["id"], Changes(assignee="小周"))
    export_report(mid, "md")
    newest = max(folder().glob("*.md"), key=lambda p: p.stat().st_mtime_ns)
    assert "数据库设计|小周|2099-01-05" in newest.read_text("utf8")
    assert "小周" not in first_path.read_text("utf8")


def test_export_markdown_sections_and_escaping():
    mid = create(
        [
            Task(title="A|B", assignee="小陈", due_date=date(2099, 1, 5)),
            Task(title="写博客"),
        ],
        summary="第一行\n第二行",
    )
    save_meeting(mid)
    tasks = snapshot(mid)[1]
    update_task(mid, tasks[0]["id"], Changes(status="done"))
    report = folder() / export_report(mid, "md")["file"]
    text = report.read_text("utf8")
    assert "# 周会" in text and "2026-12-19 · 小陈、小林" in text
    for heading in ("## 摘要与决策", "## 最新分工", "## 未解决问题与建议", "## 后续行动"):
        assert heading in text
    assert "第一行 第二行" in text
    assert "|A\\|B|小陈|2099-01-05|已完成|—|" in text
    follow = text.split("## 后续行动")[1]
    assert "- [ ] 待分配 · 写博客 · 待确定" in follow
    assert "A\\|B" not in follow


def test_export_markdown_all_done():
    mid = create(
        [
            Task(title="完成项", assignee="小陈", due_date=date(2099, 1, 5)),
        ]
    )
    save_meeting(mid)
    update_task(mid, snapshot(mid)[1][0]["id"], Changes(status="done"))
    text = (folder() / export_report(mid, "md")["file"]).read_text("utf8")
    assert "暂无异常" in text
    follow = text.split("## 后续行动")[1]
    assert "已全部完成" in follow and "完成项" not in follow


def test_export_excel_layout_and_colors():
    mid = create()
    save_meeting(mid)
    tasks = snapshot(mid)[1]
    update_task(mid, tasks[0]["id"], Changes(status="done"))
    path = folder() / export_report(mid, "xlsx")["file"]
    assert export_report(mid, "xlsx")["name"] == "团队任务分工表.xlsx"
    sheet = load_workbook(path).active
    assert sheet.title == "团队分工" and sheet.freeze_panes == "A2"
    assert [c.value for c in sheet[1]] == [
        "编号",
        "任务",
        "负责人",
        "截止日期",
        "状态",
        "前置任务",
        "提醒",
    ]
    assert sheet["A1"].data_type == "s" and sheet["A1"].fill.fgColor.rgb == "FF4338CA"
    assert [c.value for c in sheet[2]] == [
        f"T{tasks[0]['id']:02d}",
        "数据库设计",
        "小陈",
        "2099-01-05",
        "已完成",
        "—",
        None,
    ]
    assert sheet["B2"].fill.fgColor.rgb == "FFDCFCE7"
    assert sheet["C4"].value == "待分配" and sheet["D4"].value == "待确定"
    assert sheet["G4"].value == "负责人缺失、日期缺失"
    assert sheet["B4"].fill.fgColor.rgb == "FFFFEDD5"
    assert sheet["B3"].fill.fgColor.rgb == "FFF8FAFC"
    assert sheet["C3"].value == "小林" and sheet["F3"].value == f"T{tasks[0]['id']:02d}"
