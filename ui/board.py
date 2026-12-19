import plotly.graph_objects as go
import streamlit as st

from services.tasks import LABEL


def board(tasks, issues, execute, draft):
    def card(t):
        tid = t["id"]
        with st.container(border=True):
            st.caption(f"T{tid:02}　·　{t['due_date'] or '日期待定'}")
            st.write("**" + t["title"] + "**")
            st.write(t["assignee"] or "待分配")
            for issue in issues:
                if issue["task_id"] == tid:
                    st.caption("🟠 " + issue["kind"])
            if t["depends_on"]:
                st.caption("前置 " + "、".join(f"T{i:02}" for i in t["depends_on"]))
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
                        f"修改 T{tid:02}",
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

    for col, (key, name) in zip(st.columns(3), LABEL.items()):
        group = [t for t in tasks if t["status"] == key]
        with col:
            st.subheader(f"{name}　{len(group)}")
            for task in group:
                card(task)
    if not draft:
        st.subheader("成员任务分布")
        names = list(dict.fromkeys(t["assignee"] or "待分配" for t in tasks))
        fig = go.Figure()
        for (key, name), color in zip(LABEL.items(), ["#a5b4fc", "#4f46e5", "#10b981"]):
            fig.add_bar(
                x=names,
                y=[
                    sum(
                        (t["assignee"] or "待分配") == n and t["status"] == key
                        for t in tasks
                    )
                    for n in names
                ],
                name=name,
                marker_color=color,
            )
        fig.update_layout(
            barmode="stack", height=260, margin={"t": 15, "b": 12}, yaxis_dtick=1
        )
        st.plotly_chart(fig, width="stretch")
