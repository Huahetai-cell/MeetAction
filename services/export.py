from html import escape
from typing import Literal
from unicodedata import east_asian_width
from uuid import uuid4

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from db.database import folder, snapshot
from services.conflicts import inspect_tasks
from services.tasks import LABEL


def export_report(meeting_id: int, format: Literal["xlsx", "md"]) -> dict:
    """根据已确认会议当前状态生成 xlsx 分工表或 md 纪要。"""
    m, tasks = snapshot(meeting_id)
    if m["status"] != "confirmed":
        raise ValueError("请先确认草稿")
    issues = inspect_tasks(m, tasks)
    path = folder() / f"{uuid4().hex}.{format}"
    rows = [["编号", "任务", "负责人", "截止日期", "状态", "前置任务", "提醒"]]
    for t in tasks:
        rows.append(
            [
                f"T{t['id']:02}",
                t["title"],
                t["assignee"] or "待分配",
                t["due_date"] or "待确定",
                LABEL[t["status"]],
                ", ".join(f"T{i:02}" for i in t["depends_on"]) or "—",
                "、".join(i["kind"] for i in issues if i["task_id"] == t["id"]),
            ]
        )
    if format == "md":

        def clean(s):
            return escape(s).replace("|", r"\|").replace("\n", " ")

        lines = [
            "# " + clean(m["title"]),
            "",
            m["meeting_date"] + " · " + clean("、".join(m["members"])),
            "",
            "## 摘要与决策",
            clean(m["summary"]),
            "",
            "## 最新分工",
            "",
        ]
        for n, row in enumerate(rows):
            lines.append("|" + "|".join(map(clean, row)) + "|")
            if n == 0:
                lines.append("|" + "---|" * len(row))
        lines += ["", "## 未解决问题与建议"] + (
            ["- " + clean(i["note"]) for i in issues] or ["暂无异常"]
        )
        lines += ["", "## 后续行动"] + (
            [
                "- [ ] " + clean(r[2] + " · " + r[1] + " · " + r[3])
                for r in rows[1:]
                if r[4] != "已完成"
            ]
            or ["已全部完成"]
        )
        path.write_text("\n".join(lines), "utf8")
    else:
        book = Workbook()
        ws = book.active
        ws.title = "团队分工"
        ws.freeze_panes = "A2"
        for n, row in enumerate(rows):
            color = (
                "4338CA"
                if not n
                else "DCFCE7"
                if row[4] == "已完成"
                else "FEE2E2"
                if "逾期" in row[-1]
                else "FFEDD5"
                if row[-1]
                else "F8FAFC"
            )
            for col, value in enumerate(row, 1):
                cell = ws.cell(n + 1, col, value)
                cell.data_type = "s"
                cell.fill = PatternFill("solid", fgColor="FF" + color)
                cell.font = Font(bold=not n, color="FFFFFFFF" if not n else "FF172340")
                cell.alignment = Alignment(wrap_text=True, vertical="center")
                dim = ws.column_dimensions[cell.column_letter]
                dim.width = min(
                    55,
                    max(
                        dim.width,
                        4 + sum(1 + (east_asian_width(c) in "WF") for c in value),
                    ),
                )
        ws.auto_filter.ref = ws.dimensions
        book.save(path)
    return {
        "file": path.name,
        "name": "会议纪要.md" if format == "md" else "团队任务分工表.xlsx",
    }
