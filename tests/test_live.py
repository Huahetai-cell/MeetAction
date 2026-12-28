import json
import os

import pytest
from dotenv import load_dotenv

from agent.controller import run
from agent.memory import recent
from agent.mock import SAMPLE
from db.database import ROOT, folder, init, snapshot


@pytest.mark.skipif(os.getenv("MEET_LIVE") != "1", reason="需显式启用真实模型")
def test_live(tmp_path, monkeypatch):
    load_dotenv(ROOT / ".env")
    assert os.getenv("OPENAI_API_KEY"), "请先配置真实模型密钥"
    monkeypatch.setenv("MEET_DATA", str(tmp_path))
    init()
    mid, msg, _, failed = run(SAMPLE, online=True)
    assert not failed and len(snapshot(mid)[1]) == 5, msg
    assert not run("确认", mid, action=[("save_meeting", {})])[3]
    for text in (
        "把联调截止日期改为2026年12月24日，博客交给小林，截止2026年12月25日。请检查冲突。",
        "刚才的博客任务改由小陈负责，保留日期。",
        "数据库设计已经完成，请更新并统计总进度。",
        "导出最新 Excel 分工表和 Markdown 会议纪要。",
    ):
        _, msg, _trace, failed = run(text, mid, True)
        assert not failed, msg
    tasks = snapshot(mid)[1]
    assert any(
        "博客" in t["title"]
        and t["assignee"] == "小陈"
        and t["due_date"] == "2026-12-25"
        for t in tasks
    )
    assert any("联调" in t["title"] and t["due_date"] == "2026-12-24" for t in tasks)
    assert sum(t["status"] == "done" for t in tasks) == 1
    assert {p.suffix for p in folder().iterdir()} >= {".xlsx", ".md"}
    if os.getenv("MEET_CAPTURE") == "1":
        # Only export this isolated synthetic fixture. No tokens, paths or raw model payloads.
        messages = recent(mid)
        capture = []
        for user, answer in zip(messages[::2], messages[1::2], strict=True):
            capture.append(
                {
                    "query": user["content"],
                    "reply": answer["content"],
                    "tools": [
                        [item["name"], item["ms"], item["ok"]]
                        for item in answer["trace"]
                    ],
                }
            )
        (ROOT / "web" / "session.js").write_text(
            "const replay = "
            + json.dumps(capture, ensure_ascii=False, indent=2)
            + ";\n",
            "utf8",
        )
