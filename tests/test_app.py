import json
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from agent.controller import run
from agent.mock import COMMANDS, SAMPLE, sample_args
from db.database import ROOT, folder, init, snapshot
from services.conflicts import inspect_tasks
from services.tasks import Changes, Task, preview_meeting, save_meeting, update_task


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("MEET_DATA", str(tmp_path))
    monkeypatch.setenv("OPENAI_API_KEY", "")
    init()


def create():
    args = sample_args()
    args["tasks"] = [Task(**t) for t in args["tasks"]]
    args["meeting_date"] = date(2026, 12, 19)
    return preview_meeting(**args)["meeting_id"]


def test_draft():
    mid = create()
    m, t = snapshot(mid)
    assert len(t) == 5 and m["status"] == "draft" and t[-1]["assignee"] is None
    issues = inspect_tasks(m, t, date(2026, 12, 19))
    assert [i["kind"] for i in issues] == ["时间冲突", "负责人缺失", "日期缺失"]
    save_meeting(mid)
    save_meeting(mid)
    assert len(snapshot(mid)[1]) == 5


def test_rules():
    mid = create()
    update_task(mid, 5, Changes(title="数据库设计", assignee="小陈"))
    update_task(mid, 4, Changes(status="done"))
    kinds = [i["kind"] for i in inspect_tasks(*snapshot(mid), date(2026, 12, 31))]
    assert "重复" in kinds and "工作量" in kinds and kinds.count("逾期") == 3
    with pytest.raises(ValueError):
        update_task(create(), 4, Changes(status="done"))


def test_cycle():
    with pytest.raises(ValueError):
        preview_meeting(
            "测试", date(2026, 12, 19), [], "", "", [Task(title="A", depends_on=[1])]
        )


def test_mcp_demo():
    mid, _, trace, error = run(SAMPLE)
    assert not error and len(trace) == 2
    save_meeting(mid)
    _, reply, _, _ = run("刚才那个任务交给小林", mid)
    assert "请明确" in reply and snapshot(mid)[1][-1]["assignee"] is None
    for cmd in (COMMANDS[0], "刚才那个任务交给小陈", *COMMANDS[2:]):
        _, answer, trace, error = run(cmd, mid)
        assert not error, answer
    init()
    m, t = snapshot(mid)
    assert not any(i["kind"] == "时间冲突" for i in inspect_tasks(m, t))
    assert t[-1]["assignee"] == "小陈" and t[-1]["due_date"] == "2026-12-25"
    assert t[0]["status"] == "done"
    xlsx, md = [folder() / r["result"]["file"] for r in trace]
    sheet = load_workbook(xlsx).active
    assert sheet.freeze_panes == "A2" and sheet["E2"].value == "已完成"
    assert sheet["C6"].value == "小陈" and sheet["D5"].value == "2026-12-24"
    assert "撰写博客|小陈|2026-12-25" in md.read_text("utf8")


def test_ui():
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=35).run()

    def click(label):
        next(b for b in a.button if b.label == label).click().run()
        assert not a.exception

    click("生成任务草稿")
    assert a.metric[2].value == "1"
    click("确认并创建看板")
    click("回到智能工作台")
    click("解决冲突")
    assert a.metric[2].value == "0"
    click("完成设计")
    assert a.metric[3].value == "20%"
    click("导出成果")
    assert len(a.get("download_button")) == 2
    click("会议历史")
    click("打开会议")
    assert a.metric[3].value == "20%"


def test_online_protocol(monkeypatch):
    # Exercise the SDK and tool dispatch against a local OpenAI-compatible fixture.
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(req)
            msg = {"role": "assistant", "content": "共 5 项"}
            if len(requests) == 1:
                msg["tool_calls"] = [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "get_statistics",
                            "arguments": '{"meeting_id":999}',
                        },
                    }
                ]
            body = json.dumps(
                {
                    "id": "fixture",
                    "created": 1,
                    "model": "fixture",
                    "object": "chat.completion",
                    "choices": [{"index": 0, "finish_reason": "stop", "message": msg}],
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    mid = create()
    save_meeting(mid)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setenv(
            "OPENAI_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1"
        )
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            _, answer, trace, error = run("任务总数", mid, True)
            assert not error and trace[0]["result"]["total"] == 5, answer
            assert requests[-1]["messages"][-1]["role"] == "tool"
        finally:
            server.shutdown()
    assert run("查看进度", mid, True)[3]
