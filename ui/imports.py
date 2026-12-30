import secrets

import streamlit as st

from agent.mock import SAMPLE
from services import tencent
from services.imports import document, identify, public_notes, transcribe


def sync(s):
    st.caption(
        "仅限有回顾权限的腾讯会议应用及账号。查询本人近 30 天的会议，选择一份逐字稿导入。"
    )
    if not all(tencent.config().values()):
        st.info(
            "尚未配置腾讯会议第三方应用。可直接上传导出的 DOCX、PDF、TXT 或录音。配置方法见 README。"
        )
        st.link_button(
            "查看腾讯会议授权说明",
            "https://cloud.tencent.com/document/product/1095/51257",
        )
        return
    if not s.get("tc_auth"):
        state = s.setdefault("tc_state", secrets.token_hex(16))
        st.link_button("前往腾讯会议授权", tencent.authorize(state))
        callback = st.text_input(
            "授权后，将浏览器跳转的完整回调地址粘贴到这里",
            type="password",
            key="callback" + state,
        )
        if st.button("完成授权"):
            s.tc_auth = tencent.exchange(callback, state)
            s.pop("tc_state", None)
            st.rerun()
        return
    if st.button("断开当前会话"):
        s.pop("tc_auth", None)
        s.pop("tc_results", None)
        st.rerun()
    code = st.text_input("会议号（可选）")
    kind = st.selectbox(
        "回顾类型",
        [0, 1, 3, 5],
        format_func={0: "全部", 1: "云录制", 3: "逐字稿", 5: "录音"}.get,
    )
    page = st.number_input("页码", min_value=1, value=1)
    if st.button("查询我的会议"):
        s.pop("tc_results", None)
        s.tc_results = tencent.records(
            s.tc_auth, kind, page, code.replace(" ", "").replace("-", "")
        )
    if "tc_results" in s:
        if not s.tc_results:
            st.info("本页未找到可用文件，请核对会议号、页码和权限。")
            return
        choice = st.selectbox(
            "选择回顾文件", s.tc_results, format_func=lambda r: f"{r[0]} · {r[2]}"
        )
        if st.button("读取逐字稿"):
            return tencent.transcript(s.tc_auth, choice)


def source(mode, s):
    if mode == "文字输入":
        if st.button("加载课堂示例", icon=":material/auto_stories:"):
            return SAMPLE
    elif mode == "链接导入":
        text = st.text_area(
            "腾讯会议链接或整段邀请",
            key=f"share{s.seed}",
            placeholder="https://meeting.tencent.com/…",
        )
        if text:
            url, kind, meta = identify(text)
            st.caption("识别类型 · " + kind)
            if kind == "入会邀请":
                st.info(
                    "入会邀请不含会议正文。可带入主题、时间、会议号，再补充讨论记录。"
                )
                if meta:
                    st.text(meta)
                    if st.button("带入会议信息"):
                        return meta
            elif st.button("解析公开纪要", icon=":material/link:"):
                with st.spinner("读取公开页面…"):
                    return public_notes(url)
            st.link_button("在腾讯会议中打开", url)
        st.caption(
            "仅提取无需登录即可直接读取的正文。动态页面请复制文字、上传文档或使用腾讯同步。"
        )
    elif mode == "文档上传":
        upload = st.file_uploader(
            "选择文档 · 最大 20 MB",
            type=["txt", "md", "docx", "pdf"],
            key=f"doc{s.seed}",
        )
        if upload and st.button("提取文档内容"):
            return document(upload.name, upload.getvalue())
        st.caption(
            "支持 Word 正文和表格、文字版 PDF、TXT、Markdown。旧版 .doc 请另存为 .docx。"
        )
    elif mode == "录音转写":
        st.caption(
            "请仅上传已获同意的录音。Whisper 在应用服务器转写，首次使用可能下载模型。"
        )
        upload = st.file_uploader(
            "会议录音 · 最大 100 MB，60 分钟",
            type=["wav", "m4a", "mp3"],
            key=f"audio{s.seed}",
        )
        lang = st.radio("语音语言", ["中文", "自动识别", "英语"], horizontal=True)
        if upload:
            st.audio(
                upload.getvalue(),
                format={"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4"}[
                    upload.name.split(".")[-1].lower()
                ],
            )
            if st.button("开始转写" if "_workspace" in s else "开始本地转写"):
                with st.spinner("正在识别语音，长录音可能需要几分钟…"):
                    return transcribe(
                        upload.getvalue(),
                        {"中文": "zh", "英语": "en", "自动识别": None}[lang],
                    )
    else:
        return sync(s)


def new_meeting(s, online, execute):
    st.subheader("导入会议内容")
    mode = (
        st.segmented_control(
            "导入方式",
            ["文字输入", "链接导入", "文档上传", "录音转写", "腾讯同步"],
            default="文字输入",
            key=f"source{s.seed}",
            label_visibility="collapsed",
        )
        or "文字输入"
    )
    key = f"notes{s.seed}"
    s.setdefault(key, "" if online else SAMPLE)
    try:
        imported = source(mode, s)
    except ValueError as error:
        st.warning(
            str(error)
            if type(error) is ValueError
            else "内容无法识别，请检查文件或分享地址。"
        )
    except Exception:  # noqa: BLE001 - keep private links and tokens out of the UI
        st.error("导入未完成。请检查文件格式、网络连接或授权状态，原有文字已保留。")
    else:
        if imported:
            if s[key].strip() and s[key] != SAMPLE and s[key] != imported:
                s[f"pending{s.seed}"] = imported
            else:
                s[key] = imported
    pending = f"pending{s.seed}"
    if pending in s:
        st.info("已有编辑内容，选择如何放入新导入的文字。")
        replace, append, cancel = st.columns(3)
        if replace.button("替换原文"):
            s[key] = s.pop(pending)
        elif append.button("追加到末尾"):
            s[key] += "\n" + s.pop(pending)
        elif cancel.button("取消导入"):
            s.pop(pending)
    st.divider()
    notes = st.text_area(
        "会议内容预览 · 可编辑",
        height=210,
        key=key,
        placeholder="在此输入会议记录，或从上方导入…",
    )
    if len(notes) > 24000:
        st.warning("内容超过 24,000 字，请分段整理后再分析。原文没有截断。")
    if not online:
        st.info("模拟模式只能分析课堂示例，分析自定义内容请开启在线模型。")
    else:
        st.caption(
            "确认后，仅将预览文字提交给在线模型。请先核对人名、日期，并移除敏感信息。"
        )
    if st.button(
        "生成任务草稿",
        type="primary",
        icon=":material/auto_awesome:",
        disabled=not notes.strip()
        or len(notes) > 24000
        or pending in s
        or (not online and notes.strip() != SAMPLE),
    ):
        execute(notes)
