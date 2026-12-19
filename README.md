# 会后见 · MeetAction

让每一次会议，都有下文。

把会议记录整理成可核对的任务草稿，发现排期冲突，再通过对话或看板更新分工。七个 MCP 工具负责操作 SQLite 和生成 Excel、Markdown 文件。

![工作台](docs/images/workspace.png)

## 本地启动

Windows 可双击 `start.cmd`。首次运行需安装 Python 3.12 或 3.13 并联网安装依赖。也可在项目根目录执行以下 PowerShell 命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py
```

在浏览器打开 [本地工作台](http://127.0.0.1:8501)。应用会自动拉起 MCP 服务，无需单独启动。可用 Ctrl+C 结束。

## 三分钟演示

1. 不配置密钥即进入模拟模式。新建会议，使用内置样例生成草稿。检查 5 项任务、联调排在接口之前、博客缺少负责人和日期。
2. 确认并创建看板，点击“回到智能工作台”。按顺序点击“解决冲突”“改派博客”“完成设计”“导出成果”。
3. 检查联调日期为 2026-12-24，博客由小陈负责且截止 2026-12-25，进度为 20%。展开执行记录并下载文件。日期按北京时间动态检查，过了示例日期会额外提示逾期。

模拟模式只适用于课堂样例，使用预设解析和指令，MCP、数据库、冲突检测、文件导出均在本地真实运行。

## 在线模型

复制 `.env.example` 为 `.env`，在本机填写 OPENAI_API_KEY、OPENAI_BASE_URL 和 OPENAI_MODEL。服务须支持 Chat Completions、多轮工具调用和 required 工具选择。重启后检查侧栏开关。可上传 UTF-8 的 TXT、MD 或粘贴会议，支持自由对话。模型调用可能产生费用。请仅使用获准提交给服务商的会议与聊天内容。

本程序面向单机演示，所有访问同一实例的人共享会议。数据、操作日志和历史导出在 data/ 下，未经加密。请勿直接暴露到公网或提交密钥。重新导出会生成新的快照。

## 测试

在安装依赖的解释器中运行 `python -m pytest -q`。默认仅调用本地服务，需允许本机回环连接。单独验收真实模型时配置 .env 后执行以下命令，测试使用独立临时数据库及课堂示例。

```powershell
$env:MEET_LIVE='1'
python -m pytest tests/test_live.py -q
Remove-Item Env:MEET_LIVE
```

[实现设计](docs/design.md) · [博客公开稿](docs/blog.md) · [示例会议](examples/meeting.txt)
