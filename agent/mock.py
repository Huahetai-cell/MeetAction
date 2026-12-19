from db.database import ROOT

SAMPLE = (ROOT / "examples/meeting.txt").read_text("utf8").strip()
COMMANDS = [
    "按你的建议，把联调推迟到24号，博客交给小林，25号完成。",
    "刚才那个博客任务还是交给小陈吧。",
    "数据库设计已经完成了，帮我更新一下，顺便统计一下现在的项目进度。",
    "帮我导出最新的团队分工表和会议纪要。",
]


def sample_args():
    tasks = [
        {
            "title": name,
            "assignee": person,
            "due_date": day and f"2026-12-{day}",
            "depends_on": [3] if name == "前后端联调" else [],
        }
        for name, person, day in [
            ("数据库设计", "小陈", 21),
            ("前端页面开发", "小林", 22),
            ("后端接口开发", "小陈", 23),
            ("前后端联调", "小林", 22),
            ("撰写博客", None, None),
        ]
    ]
    return {
        "title": "软件工程 · 智能体作业",
        "meeting_date": "2026-12-19",
        "members": ["小陈", "小林"],
        "summary": "小陈负责数据库和接口，小林负责页面与联调。联调依赖接口，博客分工在会上尚未确定。",
        "raw_text": SAMPLE,
        "tasks": tasks,
    }


async def simulate(call, text, mid, last):
    if not mid:
        if text.strip() != SAMPLE:
            raise ValueError("模拟模式仅支持内置样例，请加载示例或配置在线模型")
        draft = await call("preview_meeting", sample_args())
        issues = await call("check_conflicts")
        return f"已整理 {len(draft['tasks'])} 项任务，请核对后确认。\n\n" + "；".join(
            i["note"] for i in issues["issues"]
        )
    if "导出" in text:
        if "纪要" not in text or "分工" in text or "Excel" in text:
            await call("export_report", {"format": "xlsx"})
        if "纪要" in text or "Markdown" in text:
            await call("export_report", {"format": "md"})
        return "最新文件已生成，请点击下方下载。"
    tasks = (await call("list_tasks"))["tasks"]
    edits = []
    if "联调" in text and "24" in text:
        edits.append(("联调", {"due_date": "2026-12-24"}))
    if "交给" in text and ("小林" in text or "小陈" in text):
        changes = {"assignee": "小林" if "小林" in text else "小陈"}
        if "25" in text:
            changes["due_date"] = "2026-12-25"
        edits.append(("博客" if "博客" in text else last, changes))
    if "数据库" in text and "已" in text and "完成" in text:
        edits.append(("数据库", {"status": "done"}))
    targets = []
    for key, changes in edits:
        matches = [
            t
            for t in tasks
            if (key in t["title"] if isinstance(key, str) else t["id"] == key)
        ]
        if len(matches) != 1:
            return "请明确任务名称。候选任务有 " + "、".join(
                t["title"] for t in matches or tasks
            )
        targets.append((matches[0]["id"], changes))
    lines = []
    for tid, changes in targets:
        t = await call("update_task", {"task_id": tid, "changes": changes})
        lines.append(f"已更新「{t['title']}」 · {t['assignee']} · {t['due_date']}")
    if "哪些" in text or "查询" in text:
        name = next((x for x in ["小林", "小陈"] if x in text), "")
        result = await call("list_tasks", {"assignee": name})
        return "、".join(t["title"] for t in result["tasks"]) or "没有匹配任务"
    if not edits and not any(x in text for x in ["冲突", "进度", "统计", "比较多"]):
        return "模拟模式仅支持演示指令，请使用快捷操作。自由对话需要配置在线模型。"
    issues = (await call("check_conflicts"))["issues"]
    stats = await call("get_statistics")
    lines.append(
        f"时间冲突 {sum(i['kind'] == '时间冲突' for i in issues)} 项，完成率 {stats['percent']}%。"
    )
    lines.extend(i["note"] for i in issues)
    lines.append(
        "未完成任务 · "
        + "，".join(f"{k} {v} 项" for k, v in stats["remaining"].items())
    )
    return "\n\n".join(lines)
