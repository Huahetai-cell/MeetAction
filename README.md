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

## 项目结构

| 路径 | 职责 |
|---|---|
| `app.py` | Streamlit 页面入口：侧栏导航（智能工作台、任务看板、会议历史、导出中心）与对话执行 |
| `agent/` | `controller.py` 对话控制器与工具调用循环，`llm.py` 在线模型客户端，`memory.py` 会话记忆，`mock.py` 无密钥时的预设样例与指令 |
| `mcp_server/server.py` | FastMCP 服务入口，以标准输入输出方式暴露七个工具 |
| `services/` | 业务逻辑：`tasks.py` 草稿与任务查询修改，`conflicts.py` 冲突、遗漏、重复与负载检查，`statistics.py` 完成率统计，`imports.py` 文档解析与录音转写，`tencent.py` 腾讯会议只读同步，`export.py` 生成 Excel 与 Markdown |
| `db/` | `schema.sql` 建表脚本（会议、任务、依赖、对话四张表）与 `database.py` 连接、建库及一致性快照 |
| `ui/` | `board.py` 任务看板，`imports.py` 新建会议的导入向导 |
| `tests/` | `test_app.py` 业务流程与 MCP 演示，`test_business.py` 导出与任务修改边界，`test_imports.py` 文档、链接与授权模拟，`test_live.py` 真实模型验收 |
| `docs/` | `design.md` 实现设计，`blog.md` 博客公开稿，`images/` 界面截图 |
| `examples/` | 课堂示例会议、示例分工表与纪要 |
| `data/` | 运行时生成：`meet.sqlite`、导出文件与转写模型，已在 `.gitignore` 中忽略，可用环境变量 `MEET_DATA` 改到其他目录 |

## 导入真实会议

点击「新建会议」，选择来源，预览可编辑的内容。已有文字时可以选择替换、追加或取消。新会议只在点击「生成任务草稿」时向在线模型提交预览文字，单次上限 24,000 字。模拟模式可试用导入，但只能分析课堂样例。

![邀请导入示例](docs/images/import.png)

| 来源 | 使用说明 |
|---|---|
| 文字输入 | 粘贴发言、讨论、待办与会议日期。 |
| 链接导入 | 粘贴整段腾讯会议邀请，可带入主题、时间及会议号，需补充讨论内容。纪要或回顾链接仅尝试读取官方域名下无需登录的静态正文，不调用浏览器登录状态。页面需脚本渲染或授权时，请改用文档上传或腾讯同步。 |
| 文档上传 | TXT、MD、DOCX（含表格）及文本型 PDF，最大 20 MB、PDF 至多 150 页。扫描件先做 OCR。 |
| 录音转写 | 仅导入已获同意的 WAV、MP3、M4A，最大 100 MB、60 分钟。使用 faster-whisper 在 CPU 本地转写，首用下载 tiny 到 data/whisper。可用 WHISPER_MODEL 指定本地模型目录。支持中文、英语或自动识别，请核对人名、日期及专有词。 |
| 腾讯同步 | 按账号权限查询近 30 天的回顾，按会议号、类型和页码选择文件，读取逐字稿。只读，按需导入，非后台自动同步。 |

### 可选配置 · 腾讯会议

使用已获回顾相关权限的腾讯会议第三方 OAuth 应用，在本机 .env 中补充 TENCENT_CORP_ID、TENCENT_SDK_ID、TENCENT_SECRET、TENCENT_REDIRECT_URI。回调地址必须是应用方控制且在平台登记的 HTTPS 地址。重启后进入「腾讯同步」，在新窗口完成授权，再将跳转后的完整地址粘贴到原窗口，在授权码有效期内完成绑定。授权码、回调地址与密钥请勿分享。令牌仅保存在当前会话，过期后断开重连。

逐字稿接口受商业版、企业版、教育版及账号权限限制。参考腾讯官方 [第三方应用鉴权](https://cloud.tencent.com/document/product/1095/51257)、[回顾列表](https://cloud.tencent.com/document/product/1095/51189)、[逐字稿详情](https://cloud.tencent.com/document/product/1095/65111)。普通个人账号建议直接上传导出的会议文件。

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
