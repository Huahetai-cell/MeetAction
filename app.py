import os
from secrets import compare_digest

import streamlit as st
from dotenv import load_dotenv

from agent.controller import run
from agent.memory import recent
from agent.mock import COMMANDS, SAMPLE
from db.database import ROOT, folder, history, init, snapshot, today, workspace
from services.conflicts import inspect_tasks
from services.statistics import statistics
from services.tasks import LABEL, latest_edit
from ui.board import board
from ui.imports import new_meeting

st.set_page_config(page_title="会后见 · MeetAction", page_icon="◈", layout="wide")
cloud = workspace.get() is not None
if not cloud:
    load_dotenv(ROOT / ".env")
else:
    st.caption(
        "云端独立会话 · 刷新或断线后可能丢失记录，请及时导出。仅使用已获授权的演示材料。"
    )
    code = os.getenv("MEET_ACCESS_CODE", "")
    if not code:
        st.error(
            "尚未设置课堂访问码。请管理员在 Secrets 配置 MEET_ACCESS_CODE 后重启。"
        )
        st.stop()
    if not st.session_state.get("_admitted"):
        st.title("会后见 · 智能会议助手")
        st.write("输入课堂访问码，使用腾讯会议导入、录音转写和智能工作台。")
        with st.form("access", clear_on_submit=True):
            entered = st.text_input("课堂访问码", type="password")
            if st.form_submit_button("进入工作台", type="primary"):
                if compare_digest(entered.encode(), code.encode()):
                    st.session_state["_admitted"] = True
                    st.rerun()
                st.error("访问码有误，请重新输入。")
        st.link_button("免码体验示例", "https://huahetai-cell.github.io/MeetAction/")
        st.stop()
init()
st.markdown(
    """<style>
.block-container{max-width:1420px;padding-top:3rem;padding-bottom:3rem}
[data-testid=stSidebar]{background:#fff;border-right:1px solid #e2e8f0}
[data-testid=stMetric], [data-testid=stVerticalBlockBorderWrapper], [data-testid=stLayoutWrapper]:has(> [data-testid=stVerticalBlock]){background:white;border-radius:16px}
[data-testid=stMetric]{padding:14px 22px;border:1px solid #e2e8f0}
[data-testid=stMetricValue]{color:#4338ca;font-weight:650}
[data-testid=stChatMessage]{background:#f8faff;border-radius:14px}
.stButton button,.stDownloadButton button{border-radius:10px}
h1,h2,h3{letter-spacing:-.03em}
.brand{color:#4338ca;font-weight:750;font-size:22px;margin-bottom:4px}
.kicker{color:#6366f1;font-size:12px;font-weight:700;letter-spacing:.15em}
.hero{background:linear-gradient(110deg,#241d67,#5040db 70%,#685ef1);color:white;padding:32px clamp(22px,4vw,52px);border-radius:20px;position:relative;overflow:hidden}
.hero:after{content:"";width:220px;aspect-ratio:1;border:35px solid #ffffff15;position:absolute;right:-40px;bottom:-110px;border-radius:50%;box-shadow:0 0 0 35px #ffffff09,0 0 0 70px #ffffff09}
.hero strong{display:block;font-size:clamp(23px,2.4vw,36px);margin:10px 0}
.hero span{font-size:12px;letter-spacing:.15em;color:#d4d6ff}
[data-testid=stMetricLabel] p{color:#525e7e}
@media(max-width:700px){.block-container{padding:3rem 1rem 2rem}[data-testid=stHorizontalBlock]:has([data-testid=stMetric]) > [data-testid=stColumn]{min-width:42%!important;flex:1 1 42%!important}}
</style>""",
    unsafe_allow_html=True,
)
s = st.session_state
meetings = history()
s.setdefault("mid", meetings[0]["id"] if meetings else None)
s.setdefault("page", "智能工作台")
s.setdefault("seed", 0)
mid = s.mid
TOOL_NAMES = {
    "list_tasks": "查询任务",
    "update_task": "修改任务",
    "check_conflicts": "检查排期",
    "get_statistics": "统计进度",
    "preview_meeting": "创建草稿",
    "save_meeting": "确认分工",
    "export_report": "生成文件",
    "undo_edit": "撤销修改",
}


def navigate(target, page="智能工作台"):
    s.mid = target
    s.page = page
    s.pop("retry", None)
    s.seed += 1
    st.rerun()


with st.sidebar:
    st.markdown('<div class="brand">◈　会后见</div>', unsafe_allow_html=True)
    st.caption("MEETACTION　 /　团队协作")
    if st.button("＋　新建会议", type="primary", width="stretch"):
        navigate(None)
    for p, icon in zip(
        ["智能工作台", "任务看板", "会议历史", "导出中心"],
        ["space_dashboard", "view_kanban", "history", "download"],
    ):
        if st.button(
            p,
            disabled=not mid and p in ("任务看板", "导出中心"),
            icon=f":material/{icon}:",
            width="stretch",
            type="secondary" if s.page == p else "tertiary",
        ):
            navigate(mid, p)
    st.divider()
    st.caption("最近会议")
    for row in meetings[:5]:
        if st.button(
            ("○ " if row["status"] == "draft" else "· ") + row["title"],
            key=f"m{row['id']}",
            type="tertiary",
        ):
            navigate(row["id"])
    st.divider()
    st.link_button(
        "浏览器体验版 ↗", "https://huahetai-cell.github.io/MeetAction/", width="stretch"
    )
    if cloud and st.button("清空本次会话"):
        s["_workspace"].cleanup()
        s.clear()
        st.rerun()
    configured = bool(os.getenv("OPENAI_API_KEY"))
    online = st.toggle("在线模型", value=configured, disabled=not configured)
    st.caption(
        f"在线模式 · {os.getenv('OPENAI_MODEL') or 'gpt-4.1-mini'} · 内容将发送给模型服务"
        if online
        else "模拟模式 · 固定样例，真实本地工具"
    )
    with st.expander("连接设置"):
        st.write(
            "模型由部署者在 Secrets 中配置。请勿输入私人密钥。"
            if cloud
            else "在项目 .env 中配置 OPENAI_API_KEY、OPENAI_MODEL、OPENAI_BASE_URL，重启服务后启用。"
        )
        st.caption("北京时间 · " + str(today()))


def execute(text, action=None):
    if cloud and online and not action:
        if len(text) > 24000 or s.get("_turns", 0) >= 20:
            st.error(
                "每条消息最多 24000 字，每个课堂会话最多 20 轮在线请求。请先导出成果。"
            )
            st.stop()
        s["_turns"] = s.get("_turns", 0) + 1
    with st.status("正在连接会议助手…", expanded=True) as status:

        def progress(name, number):
            status.write(f"{number}. {TOOL_NAMES.get(name, name)} · `{name}`")

        try:
            new, answer, _trace, failed = run(
                text, mid, online, action, on_tool=progress
            )
        except (ExceptionGroup, OSError, TimeoutError) as exc:
            new, answer, failed = (
                mid,
                f"MCP 连接中断（{type(exc).__name__}），请检查服务和会议历史。",
                True,
            )
    s.mid = new
    s.pop("retry", None)
    if failed:
        s.retry = (text, action, answer)
    st.rerun()


if "retry" in s:
    text, action, answer = s.retry
    st.error(answer)
    st.text(text)
    if st.button("重试上次操作"):
        execute(text, action)

if s.page == "会议历史":
    st.title("会议历史")
    if not meetings:
        st.info("还没有会议，点击左侧新建会议。")
    for r in meetings:
        with st.container(border=True):
            st.subheader(r["title"])
            st.caption(
                r["meeting_date"]
                + ("　·　草稿" if r["status"] == "draft" else "　·　已确认")
            )
            if st.button("打开会议", key=f"h{r['id']}"):
                navigate(r["id"])
    st.stop()

if not mid:
    st.markdown(
        '<div class="hero"><span>MEETACTION　 /　新建会议</span><strong>让每一次会议，都有下文。</strong>导入记录 → 核对任务与冲突 → 确认分工 → 导出成果</div>',
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        new_meeting(s, online, execute)
    st.stop()

m, tasks = snapshot(mid)
issues = inspect_tasks(m, tasks)
stats = statistics(m, tasks)
draft = m["status"] == "draft"
st.markdown(
    f'<div class="kicker">{s.page}　 /　{m["meeting_date"]}　 /　{"待确认" if draft else "已确认"}</div>',
    unsafe_allow_html=True,
)
st.title(m["title"])
st.text(m["summary"])
if m["raw_text"].strip() == SAMPLE and m["meeting_date"] == "2026-12-19":
    st.caption("课堂样例 · 按会议日 2026-12-19 检查逾期，便于随时复演。")
for col, label, val in zip(
    st.columns(4),
    ["全部任务", "已完成", "时间冲突", "完成进度"],
    [
        len(tasks),
        stats["done"],
        sum(i["kind"] == "时间冲突" for i in issues),
        f"{stats['percent']}%",
    ],
):
    col.metric(label, val)
with st.expander(f"检查结果　·　{len(issues)} 条提醒", expanded=draft and bool(issues)):
    for i in issues:
        st.text(f"{i['kind']}　{i['note']}")
    if not issues:
        st.success("当前未发现冲突或缺失信息")
with st.expander("查看原始会议记录"):
    st.text(m["raw_text"])

edits = latest_edit(mid)
if edits:
    with st.expander("最近一次修改 · 查看差异或撤销"):
        names = {
            "title": "标题",
            "assignee": "负责人",
            "due_date": "截止日期",
            "status": "状态",
            "description": "说明",
        }
        for edit in edits:
            for field, old in edit["before"].items():
                value = edit["after"][field]
                if field == "status":
                    old, value = LABEL[old], LABEL[value]
                st.text(
                    f"T{edit['task_id']:02}　{names[field]}　{old or '未定'} → {value or '未定'}"
                )
        st.caption("撤销将恢复上面列出的整轮修改。历史导出文件不会改变。")
        if st.button("确认撤销本轮", key=f"undo{mid}-{edits[-1]['id']}"):
            execute("撤销上次修改", [("undo_edit", {"revision": edits[-1]["id"]})])
if draft:
    st.subheader("核对分工草稿")
    st.dataframe(
        [
            {
                "编号": f"T{t['id']:02}",
                "任务": t["title"],
                "负责人": t["assignee"] or "待分配",
                "截止日期": t["due_date"] or "待确定",
                "前置任务": " ".join(f"T{i:02}" for i in t["depends_on"]),
            }
            for t in tasks
        ],
        hide_index=True,
        width="stretch",
    )
    if st.button("确认并创建看板", type="primary"):
        s.page = "任务看板"
        execute("确认分工", [("save_meeting", {})])
    with st.expander("修正草稿"):
        board(tasks, issues, execute, True)
elif s.page == "任务看板":
    board(tasks, issues, execute, False)
    if st.button("回到智能工作台"):
        navigate(mid)
    st.stop()
elif s.page == "导出中心":
    st.subheader("生成最新文件")
    st.caption("文件按生成时的数据保存。调整任务后，请重新生成。")
    if st.button("导出 Excel 与 Markdown", type="primary"):
        execute("导出文件", [("export_report", {"format": f}) for f in ["xlsx", "md"]])


def show_trace(records):
    if not records:
        return
    for rec in records:
        if rec["name"] == "export_report" and rec["ok"]:
            result = rec["result"]
            path = folder() / result["file"]
            if path.is_file():
                st.download_button(
                    "下载 " + result["name"],
                    path.read_bytes(),
                    file_name=result["name"],
                    key=path.stem,
                )
    with st.expander(f"工具执行记录 · {len(records)} 次"):
        for rec in records:
            timing = f" · {rec['ms']} ms" if "ms" in rec else ""
            st.write(
                ("✓ " if rec["ok"] else "✗ ")
                + TOOL_NAMES.get(rec["name"], "")
                + " · "
                + rec["name"]
                + timing
            )
            st.json(rec, expanded=False)


messages = recent(mid)
if s.page == "导出中心" and not draft:
    for msg in reversed(messages):
        if any(r["name"] == "export_report" for r in msg["trace"]):
            st.caption("最近一次导出")
            show_trace(msg["trace"])
            break
    st.stop()
if draft:
    for msg in messages:
        show_trace(msg["trace"])
    st.stop()
left, right = st.columns([1.55, 1])
with left, st.container(border=True):
    st.subheader("会议助手")
    with st.container(height=385, autoscroll=True):
        for msg in messages:
            with st.chat_message(msg["role"]):
                st.text(msg["content"])
                show_trace(msg["trace"])
    if prompt := st.chat_input("问进度、调整分工或导出纪要…"):
        execute(prompt)
    if m["raw_text"].strip() == SAMPLE:
        st.caption(
            "课堂快捷指令 · 建议依次执行" + ("，每次均调用在线模型" if online else "")
        )
        for col, label, cmd in zip(
            st.columns(4), ["解决冲突", "改派博客", "完成设计", "导出成果"], COMMANDS
        ):
            if col.button(label, width="stretch"):
                execute(cmd)
with right, st.container(border=True):
    st.subheader("当前任务")
    for t in tasks:
        symbol = (
            "🟢"
            if t["status"] == "done"
            else "🟠"
            if any(i["task_id"] == t["id"] for i in issues)
            else "🔵"
        )
        st.text(symbol + "　" + t["title"])
        st.caption(
            f"{t['assignee'] or '待分配'}　·　{t['due_date'] or '日期待定'}　·　{LABEL[t['status']]}"
        )
    if st.button("查看任务看板", width="stretch"):
        navigate(mid, "任务看板")
