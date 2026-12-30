| 这个作业属于哪个课程 | [软件工程](https://edu.cnblogs.com/campus/gdgy/Class78-Grade2024-CS) |
|---|---|
| 这个作业要求在哪里 | [AI 智能体开发作业](https://edu.cnblogs.com/campus/gdgy/Class78-Grade2024-CS/homework/16761) |
| 这个作业的目标 | 让智能体从会议中找出任务和依赖，在多轮对话中调用工具修改分工，并用数据库记录与导出文件验证执行结果。 |
| 学号 | 学号见课程提交稿（公开仓库不展示） |
| 小组公共仓库 | [Huahetai-cell / MeetAction](https://github.com/Huahetai-cell/MeetAction) |

# 基于 MCP 的智能会议协作助手「会后见」MeetAction

> **后端接口 23 日交付，前后端联调却要在 22 日完成。**
>
> 如果把这两句话原样抄进分工表，会议记录整理完了，问题却留给了 22 日的小林。我们想做的，是让助手在散会前就指出这一天的差距，并在大家商量好之后，把新安排写进分工表。

[在线体验](https://huahetai-cell.github.io/MeetAction/) · [DeepSeek 实测回放](https://huahetai-cell.github.io/MeetAction/#replay) · [下载示例分工表](https://github.com/Huahetai-cell/MeetAction/raw/refs/heads/main/examples/tasks.xlsx)

---

## 一、选题与需求描述

### 1.1 为什么从会议记录入手？

一次小组讨论结束后，群里通常会多出一份会议纪要。几天后，大家又开始翻聊天记录。

- “谁负责写博客？”会上只提到要写，没人认领。
- “我 22 号能开始联调吗？”自己的截止时间很明确，接口什么时候交付却写在另一位同学的待办里。
- “博客换人了，日期也跟着改吗？”群里只说了换人，表格里还有旧的分工。

这三个问题分别对应我们的三个需求，**保留未定事项、检查任务依赖、按对话准确修改已有分工**。

### 1.2 怎样算「能说会做」？

| 用户怎么说 | 助手要做什么 | 怎么验证 |
|---|---|---|
| 帮我把刚才的会议整理一下 | 提取任务、负责人、日期和前置关系 | 草稿里能看到空缺信息，确认后才能进入看板 |
| 联调推迟到 24 号，再看看还有没有冲突 | 查询目标、改期、重新检测 | 联调卡片日期更新，时间冲突从 1 变为 0 |
| 刚才的博客交给小陈，日期保留 | 沿用上文，更新负责人 | 新表里负责人变了，截止日仍是 25 日 |
| 发我一份最新的分工表 | 从数据库读取最新任务，生成工作簿 | 文件能打开，关键单元格与看板一致 |

### 1.3 本次作业的范围

我们把工作集中在 **会后整理、确认、跟进、交付** 四个环节。用户可以导入已有材料，检查任务草稿，再用对话或看板调整分工。系统不会自动加入腾讯会议，也不会在成员没有表态时替他们认领任务。

---

## 二、业务流描述

### 2.1 一场会议如何变成一份分工表

```text
会议邀请 + 讨论记录 / 文档 / 录音
                ↓
       预览并核对人名、日期
                ↓
    DeepSeek 提取任务和前置关系
                ↓
     MCP 创建草稿 → 规则检查 → 显示疑点
                ↓
            用户确认
                ↓
 对话修改 ──→ SQLite ←── 看板编辑
                ↓
       重新检查排期、计算进度
                ↓
       Excel 分工表 + Markdown 纪要
```

### 2.2 一句话改两项任务，系统实际做了几步？

> 把联调截止日期改为2026年12月24日，博客交给小林，截止2026年12月25日。请检查冲突。

下面是[这次真实运行记录](https://github.com/Huahetai-cell/MeetAction/blob/main/web/session.js)里的第 3 轮。助手先分别找出两项任务，再执行修改。

| 顺序 | MCP 工具 | 执行结果 | 耗时 |
|---|---|---|---:|
| 1 | `list_tasks` | 定位前后端联调 | 5 ms |
| 2 | `list_tasks` | 定位撰写博客 | 4 ms |
| 3 | `update_task` | 联调由 22 日改到 24 日 | 21 ms |
| 4 | `update_task` | 博客交给小林，25 日截止 | 15 ms |
| 5 | `check_conflicts` | 检查结果为空 | 2 ms |
| 6 | `get_statistics` | 小陈还有 2 项，小林还有 3 项 | 2 ms |

这六次调用共耗时 **49 ms**，只统计 MCP 请求和返回。等待模型理解指令、决定下一步以及启动服务的时间另计。

![图 1 真实模型验收中的第三轮操作，右侧按顺序列出六次调用](images/replay.png)

### 2.3 在看板上改了状态，助手知道吗？

在卡片上点「保存修改」，页面直接调用 `update_task`。下次提问时，控制器会重新读取当前会议的任务快照。即使上一条聊天记录还写着“数据库设计待处理”，用户刚刚在看板上完成的任务也会计入进度。

---

## 三、实现说明

### 3.1 技术选型

| 模块 | 采用的技术 | 在项目中的作用 |
|---|---|---|
| 交互 | Streamlit、Plotly | 会议导入、聊天、看板、成员分布和截止时间轴 |
| 语言理解 | DeepSeek、OpenAI Python SDK | 提取口语中的任务，根据工具结果继续判断 |
| 工具调用 | Python MCP SDK、FastMCP | 通过标准输入输出连接控制器和工具服务 |
| 数据校验与存储 | Pydantic、SQLite | 校验结构化参数，保存会议、任务、依赖、消息和修改记录 |
| 导入与交付 | python-docx、pypdf、faster-whisper、openpyxl | 读取文档、转写录音、生成分工表 |
| 验证 | pytest、Playwright | 检查业务规则、浏览器交互和下载文件 |

### 3.2 关键代码一 · 把业务函数注册成 MCP 工具

[服务端入口](https://github.com/Huahetai-cell/MeetAction/blob/main/mcp_server/server.py)将八个 Python 函数注册到同一个服务。

```python
server = FastMCP("MeetAction", log_level="ERROR")
for tool in (
    preview_meeting,
    save_meeting,
    list_tasks,
    update_task,
    get_statistics,
    check_conflicts,
    export_report,
    undo_edit,
):
    server.tool()(tool)

if __name__ == "__main__":
    init()
    server.run(transport="stdio")
```

这八个工具有不同的使用时机。录入会议时，模型只能请求生成草稿。用户确认后，助手才能查询、修改和导出。**确认分工与撤销修改都需要用户主动点击。**

### 3.3 关键代码二 · 助手如何知道「那个任务」指哪一个？

控制器会读取最近 10 轮对话、上次操作的任务编号和当前数据库快照。[在线模型模块](https://github.com/Huahetai-cell/MeetAction/blob/main/agent/llm.py)还记录了本轮通过查询唯一定位的任务。

```python
if tc.function.name == "list_tasks" and len(result["tasks"]) == 1:
    matched.add(result["tasks"][0]["id"])
```

例如，“小陈的任务”可能同时命中数据库设计和后端接口。此时直接请求修改其中一项会被拦下，助手需要进一步明确目标。每轮最多调用 8 次工具，避免在同一条指令上反复尝试。

### 3.4 关键代码三 · 找出被排反的两个日期

模型负责理解“联调要等接口完成”。具体哪一天有冲突，交给 [Python 检查函数](https://github.com/Huahetai-cell/MeetAction/blob/main/services/conflicts.py)判断。

```python
prev = by_id[dep]
end = prev["due_date"]
if end and due and end > due:
    advice = (
        (date.fromisoformat(end) + timedelta(days=1)).isoformat()
        if end != "9999-12-31"
        else "重新排期"
    )
    add(
        "时间冲突",
        t,
        f"依赖「{prev['title']}」({end})，建议调整至 {advice}",
    )
```

日期统一保存为 `YYYY-MM-DD`。当前置任务 23 日截止、后续任务 22 日截止时，程序建议将后者顺延到 24 日。两个日期相同则不会触发这一条规则，因为会议只提供了日期，无法确定当天的先后顺序。

同一次检查还会识别逾期、重复、负责人缺失、日期缺失，以及成员未完成任务数相差至少两项的情况。任务数量只能提醒大家核对分工，无法直接衡量工时。

### 3.5 关键代码四 · 一句话改了两项，撤销时怎么办？

我们在 [任务服务](https://github.com/Huahetai-cell/MeetAction/blob/main/services/tasks.py) 中给同一轮修改分配相同的 `turn_id`，逐项保存变化前后的值。撤销时先核对版本，再按相反顺序恢复。如果某个字段已被其他操作修改，整个撤销事务都会回滚。

这个设计可以用上面的例子验证。撤销“联调改期、博客分配”这一轮，联调应当回到 22 日，博客也应同时恢复为待分配、日期待定。

### 3.6 作业加分项对照

| 加分方向 | 完成情况 |
|---|---|
| 多轮对话记忆 | 支持连续改派、保留日期，按会议保存上下文 |
| 语音输入或输出 | 支持上传获准使用的录音并转写，尚未实现语音播报 |
| 外部 API 或数据库 | 已接入 DeepSeek 和 SQLite。腾讯会议授权同步使用模拟响应测试 |
| 前端界面 | 提供智能工作台、任务看板、会议历史和导出中心 |

---

## 四、团队协作

### 4.1 一次看板功能的合并

我们在 [Issue #1](https://github.com/Huahetai-cell/MeetAction/issues/1) 中整理了看板需求。@jingmo2005 在独立分支开发筛选和时间轴，通过 [PR #2](https://github.com/Huahetai-cell/MeetAction/pull/2) 提交。合并前，我们在独立副本中运行测试，检查切换会议、清空筛选和无匹配结果三种情形，最后[保留原提交记录合并到主分支](https://github.com/Huahetai-cell/MeetAction/commit/9823372)。

### 4.2 我们怎样判断筛选结果是否正确？

联调是小林的任务，接口是小陈的任务。如果先过滤掉小陈，再检查依赖，就可能把产生冲突的依据一起过滤掉。我们用下面这张表统一了看板和统计口径。

| 用户操作 | 应当变化 | 应当保留 |
|---|---|---|
| 只看小林 | 任务卡片从 5 张变为 2 张 | 联调仍依赖小陈的接口 |
| 再勾选「仅看时间冲突」 | 只剩联调 1 张卡片 | 整场会议仍有 5 项任务 |
| 清空筛选 | 恢复全部卡片和成员分布 | 数据库中的分工不变 |

因此，程序先检查整场会议，再按出现冲突的任务编号筛选。时间轴也只画会议明确给出的截止日，未指定日期的博客单独列出。

![图 2 看板中的截止时间轴，橙色描边表示时间冲突](images/board-timeline.png)

---

## 五、使用示例与功能演示

### 5.1 如何运行

**一分钟体验**　打开[浏览器工作台](https://huahetai-cell.github.io/MeetAction/)，依次点击「解决冲突」「改派博客」「完成设计」「导出成果」。网页使用浏览器规则，左侧「智能体回放」可以查看真实模型在样例上的调用过程。当前网页指令不会发送给 DeepSeek。

**现场自由对话**　运行 Python 完整版。Windows 用户可以双击 `start.cmd`，也可以在已安装 Python 3.12 或 3.13 的环境下执行以下命令。

```powershell
git clone https://github.com/Huahetai-cell/MeetAction.git
cd MeetAction
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py --server.address=127.0.0.1
```

按 [README](https://github.com/Huahetai-cell/MeetAction#在线模型) 配置本机 `.env` 并重启即可使用在线模型。无密钥时可用内置课堂样例和快捷指令，MCP 工具、数据库读写和文件生成仍会实际执行。

![图 3 浏览器体验版的初始工作台](images/demo.png)

### Demo 1 · 从腾讯会议带入信息

在完整版点击「新建会议 → 链接导入」，粘贴整段腾讯会议邀请。程序从邀请中读取主题、时间和会议号。只有入会链接时，系统会提示补充讨论记录。

![图 4 腾讯会议邀请信息的识别与预览](images/import.png)

如果已经有逐字稿，可以选择「文档上传」导入 TXT、Markdown、DOCX 或文字型 PDF，也可以选择「录音转写」。腾讯同步需要第三方应用和回顾访问权限，本次演示使用虚构的[课堂会议原文](https://github.com/Huahetai-cell/MeetAction/blob/main/examples/meeting.txt)。

### Demo 2 · 从一段口语中提取五项任务

> 今天是2026年12月19日，我们讨论了一下智能体作业。小陈先把数据库设计好，21号之前完成。小林做前端，22号之前完成。后端接口也是小陈负责，23号完成。小林需要等接口完成后才能联调，不过之前计划22号就完成联调。最后博客也需要有人写，暂时还没有决定谁来负责。

点击「生成任务草稿」，先核对负责人和日期，再确认保存。

| 任务 | 负责人 | 原截止日 | 草稿检查 |
|---|---|---|---|
| 数据库设计 | 小陈 | 12 月 21 日 | 正常 |
| 前端页面开发 | 小林 | 12 月 22 日 | 正常 |
| 后端接口开发 | 小陈 | 12 月 23 日 | 联调的前置任务 |
| 前后端联调 | 小林 | 12 月 22 日 | 早于接口交付 |
| 撰写博客 | 待分配 | 待确定 | 缺负责人、缺日期 |

这里一个容易看错的数字是 **1**。它表示有一项时间冲突。博客还缺两处信息，这两条提醒单独列出，不计入时间冲突数。

![图 5 本机模拟模式下的草稿与提醒](images/draft.png)

### Demo 3 · 连续两轮修改，看看哪一项没变

```text
第一轮   把联调推迟到 24 号，博客交给小林，25 号完成。
结果     联调 12 月 24 日，博客由小林负责，12 月 25 日截止。

第二轮   刚才的博客任务改由小陈负责，保留日期。
结果     博客负责人由小林变为小陈，截止日仍是 12 月 25 日。
```

我们特意保留了第一轮定下来的日期。第二轮如果只改对了姓名，却把日期清空，这个用例仍然算失败。

### Demo 4 · 完成一项任务，再撤销

输入“数据库设计已经完成，请更新并统计总进度”。五项任务完成一项，完成率变为 **20%**。此时小陈还剩后端接口和博客，小林还剩前端页面和联调，两人各有两项待办。

展开「最近一次修改」，核对数据库设计的状态变化。点击「确认撤销本轮」后，进度回到 0%，博客仍由小陈负责。演示导出前，再把数据库设计标记为已完成。

![图 6 修改记录中可以查看字段差异并撤销](images/revision.png)

### Demo 5 · 打开导出文件验收

> 导出最新 Excel 分工表和 Markdown 会议纪要。

![图 7 导出中心生成的两个文件](images/export.png)

打开[分工表样例](https://github.com/Huahetai-cell/MeetAction/blob/main/examples/tasks.xlsx)和[纪要样例](https://github.com/Huahetai-cell/MeetAction/blob/main/examples/minutes.md)，核对三处结果。

1. 数据库设计的状态为已完成。
2. 接口仍是 23 日交付，联调已改为 24 日。
3. 博客负责人为小陈，截止日仍是 25 日。

---

## 六、测试与验证

### 6.1 我们怎样复现测试

```powershell
python -m pytest -q
python qa/browser.py
```

第一条命令运行 Python 回归测试。浏览器验收另需 Playwright 和 Edge。真实模型测试需要显式启用，具体命令见[测试说明](https://github.com/Huahetai-cell/MeetAction#测试)。

| 验证方式 | 本次结果 |
|---|---|
| Python 回归测试 | 37 项通过，默认跳过 1 项在线用例，包含两个云端会话的隔离测试 |
| 单独运行 DeepSeek 验收 | 1 项通过，样例共 6 步、18 次工具调用，包含手动确认和程序复查 |
| 浏览器自动化 | 检查邀请域名、文档识别、看板筛选、撤销、手机宽度布局和文件下载 |
| 文件内容验证 | 用 openpyxl 重新打开工作簿，读取 Markdown，对照任务状态、负责人和截止日 |

### 6.2 一次「导出成功」却找不到文件的故障

第一次接入 DeepSeek 跑完整流程时，助手回复两份文件已经生成。我们打开测试目录，里面只有数据库。再往回查，发现这一轮连一次 `export_report` 都没有执行。

修复后，程序会记录用户明确要求的格式，逐一检查实际执行过的导出工具，补调缺少的格式，再检查文件是否存在、大小是否大于零。测试还要重新打开文件。至此，“导出成功”才有了可以复查的依据。

### 6.3 目前还有哪些限制？

录音转写使用合成语音测试过，真实多人会议中的人名和重叠发言仍需要人工核对。腾讯会议授权接口使用模拟响应验证，尚未使用真实授权账号完成同步。固定会议样例能够重复验证流程，更多会议类型的提取准确率还需要另外评估。

---

## 七、GitHub 仓库

**项目地址**　[Huahetai-cell/MeetAction](https://github.com/Huahetai-cell/MeetAction)

```text
MeetAction/
├── app.py                本机 Streamlit 工作台
├── cloud.py              独立会话的云端入口
├── agent/                模型、对话记忆和调用控制
├── mcp_server/           MCP 工具注册
├── services/             会议导入、任务、冲突、统计与导出
├── db/                   SQLite 表结构和连接管理
├── ui/                   导入向导和任务看板
├── web/                  免登录浏览器体验版与实测回放
├── examples/             虚构会议原文与导出样例
├── tests/                Python 测试
├── qa/                   浏览器验收
└── docs/                 设计说明、演示手册及截图
```

[架构与数据流](https://github.com/Huahetai-cell/MeetAction/blob/main/docs/design.md) · [三分钟演示手册](https://github.com/Huahetai-cell/MeetAction/blob/main/docs/demo.md) · [测试源码](https://github.com/Huahetai-cell/MeetAction/tree/main/tests)

---

## 八、小组分工

| 成员 | 主要工作 | 可以核对的成果 |
|---|---|---|
| @Huahetai-cell | DeepSeek 接入、MCP 服务、会议导入、SQLite、导出、整轮撤销与部署验证 | [智能体控制器](https://github.com/Huahetai-cell/MeetAction/blob/main/agent/controller.py)、[变更记录](https://github.com/Huahetai-cell/MeetAction/commit/0726df6)、[浏览器演示](https://github.com/Huahetai-cell/MeetAction/commit/bf81084) |
| @jingmo2005 | 看板组合筛选、截止时间轴、成员分布联动、业务测试、项目结构说明和截图 | [看板 PR](https://github.com/Huahetai-cell/MeetAction/pull/2)、[14 项业务测试](https://github.com/Huahetai-cell/MeetAction/commit/143e220)、[文档整理](https://github.com/Huahetai-cell/MeetAction/commit/fd4570d) |

两人围绕同一份样例核对业务结果。开发过程中使用 Codex 辅助代码实现、排查问题、运行测试和整理文档。

---

## 九、小组成员心得

### @Huahetai-cell

这次最让我印象深刻的是，助手说“已经导出”，我却在目录里找不到文件。之前调试聊天功能时，我习惯盯着最后一条回复，觉得它能完整复述我的要求，就算听懂了。这次沿着调用记录往回查，才发现理解意图和完成操作之间还有好几步。

后来我给每个动作都加了一个可以核对的结果。改期后重新查日期，撤销后检查旧值，导出后把文件再打开。现在演示到最后，我最想给大家看的就是 Excel 里博客那一行。短短三个单元格，能看出前面几轮对话究竟有没有生效。

### @jingmo2005

开始做看板时，我觉得筛选只要把不符合条件的卡片隐藏起来就行。直到我试着只看小林的任务，才发现一个矛盾。接口归小陈负责，理应从列表里消失。可它比联调晚一天交付，这条提醒恰好是小林最需要看到的。

后来我把问题拆成两步，先用整场会议的数据判断冲突，再决定当前显示哪些卡片。画时间轴时也遇到了类似的取舍。大家只说了哪天交付，没有说从哪天开始，我就只标出截止日，把日期未定的任务另外列出。这次经历让我学会在测试界面时多问一句，筛掉一些内容之后，用户做决定需要的依据还在不在？
