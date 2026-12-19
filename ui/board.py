import plotly.graph_objects as go
import streamlit as st

from services.board_filters import (
    ALL_ASSIGNEES,
    STATUS_COLORS,
    UNASSIGNED,
    assignee_options,
    conflict_task_ids,
    filter_tasks,
    timeline_groups,
)
from services.tasks import LABEL


def _reset_filters():
    st.session_state["board_assignee"] = ALL_ASSIGNEES
    st.session_state["board_search"] = ""
    st.session_state["board_conflict"] = False


def _card(t, issues, execute):
    tid = t["id"]
    with st.container(border=True):
        st.caption(f"T{tid:02d}　·　{t['due_date'] or '日期待定'}")
        st.write("**" + t["title"] + "**")
        st.write(t["assignee"] or "待分配")
        for issue in issues:
            if issue["task_id"] == tid:
                st.caption("🟠 " + issue["kind"])
        if t["depends_on"]:
            st.caption("前置 " + "、".join(f"T{i:02d}" for i in t["depends_on"]))
        with st.expander("编辑任务"), st.form(f"edit{tid}"):
            title = st.text_input("任务名称", t["title"])
            name = st.text_input("负责人", t["assignee"] or "")
            due = st.date_input("截止日期", value=t["due_date"] or None)
            state = st.selectbox(
                "状态",
                list(LABEL),
                index=list(LABEL).index(t["status"]),
                format_func=LABEL.get,
            )
            if st.form_submit_button("保存修改"):
                execute(
                    f"修改 T{tid:02d}",
                    [
                        (
                            "update_task",
                            {
                                "task_id": tid,
                                "changes": {
                                    "title": title,
                                    "assignee": name.strip() or None,
                                    "due_date": due and due.isoformat(),
                                    "status": state,
                                },
                            },
                        )
                    ],
                )


def _columns(tasks, issues, execute):
    for col, (key, name) in zip(st.columns(3), LABEL.items()):
        group = [t for t in tasks if t["status"] == key]
        with col:
            st.subheader(f"{name}　{len(group)}")
            for task in group:
                _card(task, issues, execute)


def _distribution(tasks):
    st.subheader("成员任务分布")
    names = list(dict.fromkeys(t["assignee"] or UNASSIGNED for t in tasks))
    fig = go.Figure()
    for key, name in LABEL.items():
        fig.add_bar(
            x=names,
            y=[
                sum(
                    (t["assignee"] or UNASSIGNED) == n and t["status"] == key
                    for t in tasks
                )
                for n in names
            ],
            name=name,
            marker_color=STATUS_COLORS[key],
        )
    fig.update_layout(
        barmode="stack", height=260, margin={"t": 15, "b": 12}, yaxis_dtick=1
    )
    st.plotly_chart(fig, width="stretch")


def _timeline(tasks, issues):
    dated, pending = timeline_groups(tasks)
    with st.expander("截止时间轴"):
        if not dated:
            st.caption("所有任务都没有截止日期，暂不绘制时间轴。")
        else:
            conflicts = conflict_task_ids(issues)
            labels = [f"T{t['id']:02d} {t['title']}" for t in dated]
            fig = go.Figure()
            for key, name in LABEL.items():
                rows = [t for t in dated if t["status"] == key]
                if not rows:
                    continue
                fig.add_scatter(
                    x=[t["due_date"] for t in rows],
                    y=[f"T{t['id']:02d} {t['title']}" for t in rows],
                    mode="markers",
                    name=name,
                    marker={
                        "size": 11,
                        "color": STATUS_COLORS[key],
                        "line": {"width": 1, "color": "#ffffff"},
                    },
                    customdata=[
                        (
                            t["assignee"] or UNASSIGNED,
                            LABEL[t["status"]],
                            t["due_date"],
                            "、".join(f"T{i:02d}" for i in t["depends_on"]) or "无",
                        )
                        for t in rows
                    ],
                    hovertemplate=(
                        "<b>%{y}</b><br>负责人：%{customdata[0]}"
                        "<br>状态：%{customdata[1]}<br>截止日期：%{customdata[2]}"
                        "<br>前置任务：%{customdata[3]}<extra></extra>"
                    ),
                )
            clashes = [t for t in dated if t["id"] in conflicts]
            if clashes:
                fig.add_scatter(
                    x=[t["due_date"] for t in clashes],
                    y=[f"T{t['id']:02d} {t['title']}" for t in clashes],
                    mode="markers",
                    name="时间冲突",
                    marker={
                        "size": 18,
                        "color": "rgba(0,0,0,0)",
                        "line": {"width": 2.5, "color": "#f97316"},
                    },
                    hoverinfo="skip",
                )
            tick_dates = sorted({t["due_date"] for t in dated})
            if len(tick_dates) > 8:
                step = -(-len(tick_dates) // 8)
                tick_dates = list(dict.fromkeys(tick_dates[::step] + [tick_dates[-1]]))
            fig.update_layout(
                height=max(240, 42 * len(dated) + 100),
                margin={"t": 15, "b": 30, "l": 10, "r": 10},
                legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
                xaxis={
                    "title": "截止日期",
                    "type": "date",
                    "tickvals": tick_dates,
                    "ticktext": tick_dates,
                },
                yaxis={
                    "title": None,
                    "type": "category",
                    "categoryorder": "array",
                    "categoryarray": labels[::-1],
                },
                hovermode="closest",
            )
            st.plotly_chart(fig, width="stretch")
        if pending:
            st.markdown("**日期待定**")
            for t in pending:
                st.write(
                    f"T{t['id']:02d} · {t['title']} · "
                    f"{t['assignee'] or UNASSIGNED} · {LABEL[t['status']]}"
                )


def board(tasks, issues, execute, draft):
    if draft:
        # 草稿编辑区保持原样：三列卡片与编辑表单，不启用筛选和时间轴
        _columns(tasks, issues, execute)
        return

    mid = tasks[0]["meeting_id"] if tasks else None
    if st.session_state.get("_board_filter_mid") != mid:
        st.session_state["_board_filter_mid"] = mid
        _reset_filters()
    st.session_state.setdefault("board_assignee", ALL_ASSIGNEES)
    st.session_state.setdefault("board_search", "")
    st.session_state.setdefault("board_conflict", False)

    options = assignee_options(tasks)
    if st.session_state["board_assignee"] not in options:
        st.session_state["board_assignee"] = ALL_ASSIGNEES

    with st.container(border=True):
        col_a, col_b, col_c, col_d = st.columns([1.4, 1.8, 1.1, 0.9])
        with col_a:
            st.selectbox("负责人", options, key="board_assignee")
        with col_b:
            st.text_input(
                "搜索任务标题", key="board_search", placeholder="输入标题关键词"
            )
        with col_c:
            st.checkbox("仅看时间冲突", key="board_conflict")
        with col_d:
            st.write("")
            st.button("清空筛选", on_click=_reset_filters, width="stretch")

    shown = filter_tasks(
        tasks,
        issues,
        st.session_state["board_assignee"],
        st.session_state["board_search"],
        st.session_state["board_conflict"],
    )
    st.caption(f"当前 {len(shown)} / 共 {len(tasks)} 项")
    if not shown:
        st.info("没有符合筛选条件的任务，可以调整条件或清空筛选。")
    _columns(shown, issues, execute)
    if shown:
        _distribution(shown)
        _timeline(shown, issues)
