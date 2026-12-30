"use strict";
const $ = (s) => document.querySelector(s);
const icons = {
  plus: "M12 5v14M5 12h14",
  menu: "M4 6h16M4 12h16M4 18h16",
  out: "M6 18 18 6M7 6h11v11",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  check: "m5 12 4 4L19 6",
  done: "m8 12 3 3 10-11M21 12a9 9 0 1 1-8-9",
  send: "M12 19V5m-6 6 6-6 6 6",
  close: "m6 6 12 12M6 18 18 6",
  home: "M3 3h7v9H3zM14 3h7v5h-7zM3 16h7v5H3zM14 12h7v9h-7z",
  board: "M3 4h18v16H3zM9 4v16M15 4v16",
  list: "m3 6 1 1 2-3M10 6h11m-18 6 1 1 2-3m4 2h11M3 18l1 1 2-3m4 2h11",
  time: "M4 4h16v17H4zM4 9h16M8 2v4m8-4v4m-8 7h4m0 4h4",
  trace: "M3 11a9 9 0 1 1 2 7M3 4v7h6m3-4v6l3 2",
  undo: "M3 10h11a6 6 0 0 1 0 12h-3M8 5l-5 5 5 5",
  code: "m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
  info: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5M12 7.5v.1",
  warn: "M12 3 2 20h20L12 3zm0 6v4m0 3v.15",
  spark: "M10 4q0 9-8 9 8 0 8 9 0-9 8-9-8 0-8-9zm9-2v6m-3-3h6",
  doc: "M5 3h10l4 4v14H5zM14 3v6h5M9 13h6m-6 4h4",
  users:
    "M14 20v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0m4-4a4 4 0 0 1 0 8m1 3q5 0 5 6",
  download: "M4 15v5h16v-5m-8 0V3m-5 7 5 5 5-5",
};
function icon(k) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[k]}"/></svg>`;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((n) => (n.innerHTML = icon(n.dataset.icon)));
const esc = (v) =>
  String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const days = (d) => "2026-12-" + d;
const example = {
  title: "软件工程小组周会",
  date: days(19),
  notes:
    "今天是 2026 年 12 月 19 日，我们讨论了智能体作业。小陈先把数据库设计好，21 号之前完成。小林做前端，22 号完成。后端接口也是小陈负责，23 号完成。小林需要等接口完成后才能联调，不过之前计划 22 号完成联调。最后博客也需要有人写，暂时还没有决定谁来负责。",
  tasks: [
    ["数据库设计", "小陈", 21],
    ["前端页面开发", "小林", 22],
    ["后端接口开发", "小陈", 23],
    ["前后端联调", "小林", 22, 3],
    ["撰写博客", "", null],
  ].map(([title, owner, d, dep], i) => ({
    id: i + 1,
    title,
    owner,
    due: d ? days(d) : "",
    dep: dep || 0,
    state: 0,
  })),
  sample: true,
  log: [],
  focus: 0,
};
const labels = ["待处理", "进行中", "已完成"];
const tabs = [
  ["home", "智能工作台"],
  ["board", "任务看板"],
  ["time", "截止时间轴"],
  ["trace", "执行记录"],
  ["spark", "智能体回放"],
];
const storeKey = "meetaction-v1";
function load() {
  try {
    const m = JSON.parse(sessionStorage.getItem(storeKey));
    if (m?.tasks?.length) return m;
  } catch {}
  return structuredClone(example);
}
let m = load(),
  page = 0,
  filter = {},
  undo = [],
  timer;
const task = (id) => m.tasks.find((t) => t.id === Number(id));
const people = () => [...new Set(m.tasks.map((t) => t.owner).filter(Boolean))];
const tid = (t) => "T" + String(t.id).padStart(2, "0");
const name = (t) => t.owner || "待分配";
function conflict(t) {
  const p = task(t.dep);
  return Boolean(t.due && p?.due && p.due > t.due);
}
function trouble(t) {
  return [
    conflict(t) ? "时间冲突" : "",
    !t.owner ? "待分配" : "",
    !t.due ? "日期待定" : "",
  ].filter(Boolean);
}
function report() {
  const list = m.tasks.filter(conflict),
    missing = m.tasks.filter((t) => !t.owner || !t.due);
  return [
    list.length
      ? list
          .map(
            (t) =>
              `「${t.title}」计划在 ${t.due} 完成，但前置任务「${task(t.dep).title}」要到 ${task(t.dep).due} 才截止。`,
          )
          .join("\n")
      : "没有排期冲突。",
    ...missing.map(
      (t) =>
        `「${t.title}」${trouble(t)
          .filter((x) => x !== "时间冲突")
          .join("、")}。`,
    ),
  ].join("\n");
}
function save() {
  try {
    sessionStorage.setItem(storeKey, JSON.stringify(m));
  } catch {
    toast("当前浏览器无法保存，刷新前请导出。");
  }
}
function toast(msg) {
  clearTimeout(timer);
  $("#toast").textContent = msg;
  timer = setTimeout(() => ($("#toast").textContent = ""), 3200);
}
function display(t) {
  return `${tid(t)} · ${name(t)} · ${t.due || "日期待定"} · ${labels[t.state]}`;
}
function stats() {
  const done = m.tasks.filter((t) => t.state === 2).length,
    n = m.tasks.length,
    clashes = m.tasks.filter(conflict).length,
    pct = Math.round((100 * done) / n);
  $("#metrics").innerHTML = [
    ["list", "全部任务", n, ""],
    ["done", "已完成", done, "green"],
    ["warn", "时间冲突", clashes, "orange"],
    ["", "完成进度", pct + "%", ""],
  ]
    .map(
      ([k, label, value, c]) =>
        `<div class="metric">${k ? `<span class="tile ${c}">${icon(k)}</span>` : `<span class="ring" style="--progress:${pct}%"></span>`}<div><small>${label}</small><strong>${value}</strong></div></div>`,
    )
    .join("");
}
const btn = (act, txt, cls = "", id = "") =>
  `<button type="button" class="${cls}" data-act="${act}" data-id="${id}">${txt}</button>`;
function badge(t) {
  const reason = trouble(t)[0];
  return `<span class="badge ${reason ? "orange" : t.state === 2 ? "green" : ""}">${reason || labels[t.state]}</span>`;
}
function row(t) {
  return `<div class="row"><button data-act="check" data-id="${t.id}" class="check ${["", "doing", "done"][t.state]}" title="切换完成状态" aria-label="切换${esc(t.title)}的完成状态">${t.state === 2 ? icon("check") : ""}</button>
    <button class="task" data-act="edit" data-id="${t.id}"><span class="${t.state === 2 ? "strike" : ""}">${esc(t.title)}</span><small>${t.due || "日期待定"} ${t.dep ? " · 前置 " + tid(task(t.dep)) : ""}</small></button>
    ${badge(t)}<span class="avatar a${t.owner ? people().indexOf(t.owner) % 2 : 2}" title="${esc(name(t))}">${esc(t.owner.slice(-1) || "？")}</span></div>`;
}
const examples = ["解决冲突", "改派博客", "完成设计", "导出成果"];
const commands = [
  "把联调推迟到24号，博客交给小林，25号完成",
  "刚才的博客任务还是交给小陈吧",
  "数据库设计已完成，统计进度",
  "导出成果",
];
function intro() {
  if (!m.log.length && m.sample)
    return "我从周会里整理出 5 项任务，有两处需要你决定。\\n\\n联调排在 22 日，但后端接口 23 日才交付。建议把联调推迟到 24 日。博客还缺负责人和截止日期。\n\n点击「解决冲突」可一并将博客分给小林，25 日交付。".replaceAll(
      "\\n",
      "\n",
    );
  return `已整理 ${m.tasks.length} 项任务。可以按标题改期、分配负责人或查询进度。`;
}
function workspace() {
  const c = m.tasks.find(conflict);
  const suggest = m.sample
    ? examples.map((v, i) => btn("cmd", v, "", i)).join("")
    : ["检查冲突", "查看进度", "导出成果"].map((v) => btn("query", v)).join("");
  return `<div class="workspace"><section class="panel"><div class="panelhead"><h2>${icon("list")}任务清单</h2>${btn("tab", "查看看板 " + icon("arrow"), "link", 1)}</div>
    <div class="tasklist">${m.tasks.map(row).join("")}</div>
    ${c ? `<div class="alert">${icon("warn")}<div>${esc(c.title)}的截止日早于前置任务「${esc(task(c.dep).title)}」。</div></div>` : ""}</section>
    <section class="panel chat"><div class="panelhead"><h2><span class="tile">${icon("spark")}</span>会议助手</h2><button class="link" data-act="undo" ${undo.length ? "" : "disabled"}>${icon("undo")}撤销</button></div>
    <div id="messages" aria-live="polite"><div class="reply">${esc(intro())}</div>${m.log
      .slice(-12)
      .map(
        (l) =>
          `<div class="user">${esc(l.input)}</div><div class="reply">${esc(l.output)}</div><details><summary>查看执行记录 · ${l.ops.length} 步</summary><p>${esc(l.ops.join(" → "))}</p></details>`,
      )
      .join("")}</div>
    <form id="ask"><div class="suggest">${suggest}</div><div class="composer"><input aria-label="输入会议指令" maxlength="300" placeholder="试试「谁的任务比较多？」" autocomplete="off" required><button class="primary" aria-label="发送">${icon("send")}</button></div></form></section></div>`;
}
function board() {
  return `<section class="bar panel"><select id="owner" aria-label="按负责人筛选"><option value="">全部成员</option>${people()
    .map((n) => `<option>${esc(n)}</option>`)
    .join(
      "",
    )}<option value="0">待分配</option></select><input type="search" id="search" placeholder="搜索任务标题" aria-label="搜索任务标题"><label><input id="conflict" type="checkbox">仅看时间冲突</label>${btn("clear", "清空筛选", "link")}<small id="total"></small></section><div class="board" id="lanes"></div>`;
}
function lanes() {
  filter = {
    owner: $("#owner").value,
    q: $("#search").value,
    only: $("#conflict").checked,
  };
  const shown = m.tasks.filter(
    (t) =>
      (!filter.owner ||
        (filter.owner === "0" ? !t.owner : t.owner === filter.owner)) &&
      (!filter.only || conflict(t)) &&
      t.title.toLowerCase().includes(filter.q.trim().toLowerCase()),
  );
  $("#total").textContent = `当前 ${shown.length} / 共 ${m.tasks.length} 项`;
  $("#lanes").innerHTML = labels
    .map((v, i) => {
      const items = shown.filter((t) => t.state === i);
      return `<section class="lane"><h3>${v}　<small>${items.length}</small></h3>${items.map((t) => btn("edit", `<span class="spread"><small>${tid(t)}</small>${badge(t)}</span><b>${esc(t.title)}</b><small>${esc(name(t))} · ${t.due || "日期待定"}${t.dep ? " · 前置 " + tid(task(t.dep)) : ""}</small>`, "card", t.id)).join("") || '<div class="empty">暂无任务</div>'}</section>`;
    })
    .join("");
}
function timeline() {
  return `<section class="panel"><div class="panelhead"><h2>${icon("time")}截止时间轴</h2><small>点击任务可修改排期</small></div>${[
    ...m.tasks,
  ]
    .sort((a, b) => (a.due || "z").localeCompare(b.due || "z") || a.id - b.id)
    .map((t) =>
      btn(
        "edit",
        `<b>${t.due || "日期待定"}</b><span class="dot ${conflict(t) ? "orange" : ""}"></span><span>${esc(t.title)} · ${esc(name(t))}<br><small>${t.dep ? "依赖 " + esc(task(t.dep).title) : "无前置任务"}</small></span>${badge(t)}`,
        "lineitem",
        t.id,
      ),
    )
    .join("")}</section>`;
}
function trace() {
  return (
    `<p class="muted" style="margin-bottom:15px">本标签页最近 30 条操作，按时间倒序排列。以下步骤在浏览器中执行。</p>` +
    ([...m.log]
      .reverse()
      .map(
        (l) =>
          `<article class="event"><div class="spread"><b>${esc(l.input)}</b><small>${esc(l.at)}</small></div><p>${esc(l.output)}</p><small>${esc(l.ops.join(" → "))}</small></article>`,
      )
      .join("") ||
      '<div class="panel empty">还没有操作。先在工作台试试「解决冲突」。</div>')
  );
}
let phase = 0;
function playback() {
  const steps = [
    "提取草稿",
    "人工确认",
    "调整排期",
    "改派博客",
    "统计进度",
    "导出文件",
  ];
  const record = replay[phase];
  const reply = esc(record.reply)
    .replaceAll("**", "")
    .replaceAll("`", "")
    .split("\n")
    .filter((line) => !line.startsWith("|---"))
    .map((line) =>
      line.startsWith("|") ? line.slice(1, -1).replaceAll("|", " · ") : line,
    )
    .join("\n");
  return `<div class="panel">
    <div class="panelhead"><h2>${icon("spark")}DeepSeek × MCP</h2><small>完整版实测回放</small></div>
    <div class="playback">
    <p class="muted">以下为内置周会的真实验收记录。共 ${replay.length} 步，调用工具 ${replay.reduce((n, r) => n + r.tools.length, 0)} 次。切换步骤不会改动当前会议。</p>
    <div class="suggest">${steps.map((v, i) => btn("step", i + 1 + " " + v, i === phase ? "active" : "", i)).join("")}</div>
    <div class="workspace"><article><h3>输入</h3><p>${esc(record.query)}</p><h3>会议助手回复</h3><p>${reply}</p></article>
    <article><h3>工具执行顺序</h3>${record.tools.map(([name, ms, ok], i) => `<div class="row"><span class="badge ${ok ? "green" : "orange"}">${i + 1}</span><code>${esc(name)}</code><small>${ms} ms</small></div>`).join("")}
    <small>耗时只计算本次 MCP 工具往返，不包含模型推理与服务启动。</small></article></div>
    <div class="spread">${btn("step", phase ? "上一步" : "回到工作台", "outline", phase - 1)}${btn("step", phase === 5 ? "从头回放" : "下一步 " + icon("arrow"), "primary", (phase + 1) % 6)}</div>
    </div></div>`;
}
function render() {
  $("#nav").innerHTML = tabs
    .map(([i, n], idx) =>
      btn("tab", icon(i) + n, page === idx ? "on" : "", idx),
    )
    .join("");
  $("#page").textContent = tabs[page][1];
  $("#title").textContent = m.title;
  $("#meta").innerHTML =
    icon("time") +
    m.date +
    icon("users") +
    esc(people().join("、") || "待分配") +
    (m.sample ? "　·　示例会议" : "");
  stats();
  $(".titleline").hidden = page === 4;
  $("#metrics").hidden = page === 4;
  $("#view").innerHTML = [workspace, board, timeline, trace, playback][page]();
  if (page === 1) {
    $("#owner").value = filter.owner || "";
    $("#search").value = filter.q || "";
    $("#conflict").checked = !!filter.only;
    for (const node of [$("#owner"), $("#search"), $("#conflict")])
      node.oninput = lanes;
    lanes();
  }
  if (page === 0) {
    const chat = $("#messages");
    chat.scrollTop = chat.scrollHeight;
    $("#ask").onsubmit = (e) => {
      e.preventDefault();
      command($(".composer input").value.trim());
    };
  }
}

const modal = $("#modal");
function openDialog(title, body) {
  modal.innerHTML =
    `<div class="spread"><h2 id="dialogtitle">${title}</h2><button data-act="close" aria-label="关闭">${icon("close")}</button></div>` +
    body;
  if (!modal.open) modal.showModal();
}
function log(input, output, ops) {
  m.log.push({
    input,
    output,
    ops,
    at: new Date().toLocaleTimeString("zh-CN"),
  });
  m.log = m.log.slice(-30);
  save();
  render();
}
function patch(input, edits) {
  const old = structuredClone(m.tasks),
    previous = m.focus;
  const notes = [];
  for (const [id, values] of edits) {
    const t = task(id);
    const changes = [];
    for (const [key, value] of Object.entries(values)) {
      const show = (v) => (key === "state" ? labels[v] : v || "未定");
      if (t[key] !== value) changes.push(show(t[key]) + " → " + show(value));
    }
    if (changes.length) notes.push(t.title + " · " + changes.join("，"));
    Object.assign(t, values);
    m.focus = id;
  }
  if (notes.length) {
    undo.push({ tasks: old, focus: previous });
    undo = undo.slice(-10);
  }
  const pct = Math.round(
    (100 * m.tasks.filter((t) => t.state === 2).length) / m.tasks.length,
  );
  log(
    input,
    (notes.join("\n") || "内容相同，无需修改。") +
      `\n时间冲突 ${m.tasks.filter(conflict).length} 项，完成率 ${pct}%。`,
    [
      "定位任务",
      ...(notes.length ? ["更新 " + notes.length + " 项"] : []),
      "复查依赖",
      "统计进度",
    ],
  );
}
function validDate(s) {
  const d = new Date(s + "T00:00:00Z");
  return !Number.isNaN(d.valueOf()) && d.toISOString().slice(0, 10) === s;
}
function command(text) {
  if (!text) return;
  const answer = (reply, op = "解析指令") => log(text, reply, [op]);
  if (/^(撤销|撤回|还原)/.test(text)) return revert();
  if (text.includes("导出")) return downloads();
  if (text === commands[0] && m.sample)
    return patch(text, [
      [4, { due: days(24) }],
      [5, { owner: "小林", due: days(25) }],
    ]);
  if (/不要|取消|不改|别改|无需/.test(text)) return answer("已保留当前分工。");
  const hits = m.tasks.filter(
    (t) =>
      text.includes(t.title) ||
      text.toUpperCase().includes(tid(t)) ||
      (m.sample &&
        text.includes(
          ["", "数据库", "前端页面", "后端", "联调", "博客"][t.id],
        ) &&
        !(t.id === 3 && text.includes("前后端联调"))),
  );
  const target =
    hits.length === 1
      ? hits[0]
      : !hits.length && /刚才|这个|那个|上个/.test(text)
        ? task(m.focus)
        : null;
  const owner = text.match(
    /(?:交给|分配给|改由|指派给|转给)\s*([\p{L}0-9_·]{1,16}?)(?:吧|负责|[.，。,\s！!]|$)/u,
  );
  const due = text.match(
    /(?:(\d{4})[-年])?(?:(\d{1,2})[-月])?(\d{1,2})(?:日|号|(?<=\d{4}-\d{2}-\d{2}))/,
  );
  const state = /未完成|待处理/.test(text)
    ? 0
    : /进行中|开始做/.test(text)
      ? 1
      : /已(经)?完成|完成了|标记完成/.test(text)
        ? 2
        : null;
  const changing =
    owner ||
    (due && /推迟|改到|改为|提前|移到|延到|调整|截止|定在/.test(text)) ||
    state !== null;
  if (changing && !/[?？吗]|谁的|哪些/.test(text)) {
    if (!target || hits.length > 1)
      return answer(
        "请指定一个任务名称或编号，例如「T01 标记完成」。没有修改任何任务。",
        "核对目标",
      );
    const values = {};
    if (owner) values.owner = owner[1];
    if (state !== null) values.state = state;
    if (due) {
      const base = target.due || m.date;
      values.due = [
        due[1] || base.slice(0, 4),
        (due[2] || base.slice(5, 7)).padStart(2, "0"),
        due[3].padStart(2, "0"),
      ].join("-");
      if (!validDate(values.due))
        return answer("这个日期不存在，请核对年月日。");
    }
    return patch(text, [[target.id, values]]);
  }
  if (/冲突|排期|风险/.test(text))
    return answer(report(), "检查依赖与缺失信息");
  const who = people().find((p) => text.includes(p));
  if (who || /待分配|哪些|清单/.test(text)) {
    const list = m.tasks.filter((t) =>
      who ? t.owner === who : text.includes("待分配") ? !t.owner : true,
    );
    m.focus = list.length === 1 ? list[0].id : 0;
    return answer(
      list.map((t) => t.title + " · " + display(t)).join("\n") ||
        "没有匹配的任务。",
      "查询任务",
    );
  }
  if (/进度|统计|任务|较多|谁|工作量/.test(text)) {
    const n = m.tasks.filter((t) => t.state === 2).length;
    return answer(
      `已完成 ${n} / ${m.tasks.length} 项，进度 ${Math.round((100 * n) / m.tasks.length)}%。\n` +
        [...new Set(m.tasks.map(name))]
          .map(
            (p) =>
              p +
              "还有 " +
              m.tasks.filter((t) => name(t) === p && t.state !== 2).length +
              " 项未完成",
          )
          .join("，") +
        "。",
      "统计进度",
    );
  }
  if (target) {
    m.focus = target.id;
    return answer(display(target), "查询任务");
  }
  answer(
    "体验版支持查进度、查冲突、按任务名或编号改期和改派。试试「T01 交给小林」或点击任务手动编辑。",
  );
}
function revert() {
  if (!undo.length) return toast("本次打开页面后，还没有可撤销的修改");
  Object.assign(m, undo.pop());
  filter = {};
  log("撤销上次修改", "已恢复上一步的任务和分工。已下载文件保持不变。", [
    "恢复任务快照",
    "重新统计",
  ]);
  toast("已撤销修改");
}
function edit(t) {
  openDialog(
    "编辑任务 · " + tid(t),
    `<form id="edit"><label>任务名称<input required maxlength="64" name="title" value="${esc(t.title)}"></label>
  <label>负责人<input name="owner" maxlength="16" value="${esc(t.owner)}" placeholder="待分配"></label>
  <label>截止日期<input type="date" name="due" min="1900-01-01" max="9999-12-31" value="${t.due}"></label>
  <label>状态<select name="state">${labels.map((l, i) => `<option value="${i}" ${t.state === i ? "selected" : ""}>${l}</option>`).join("")}</select></label>
  <label>前置任务<select name="dep"><option value="0">无</option>${m.tasks
    .filter((x) => x.id !== t.id)
    .map(
      (x) =>
        `<option value="${x.id}" ${t.dep === x.id ? "selected" : ""}>${tid(x)} · ${esc(x.title)}</option>`,
    )
    .join("")}</select></label>
  <p id="err" role="alert"></p><div class="buttons"><button type="button" data-act="close">取消</button><button class="primary">保存修改</button></div></form>`,
  );
  $("#edit").onsubmit = (e) => {
    e.preventDefault();
    const v = Object.fromEntries(new FormData(e.target));
    v.dep = Number(v.dep);
    v.state = Number(v.state);
    v.title = v.title.trim();
    v.owner = v.owner.trim();
    if (!v.title) return ($("#err").textContent = "请输入任务名称。");
    for (let p = task(v.dep); p; p = task(p.dep))
      if (p === t) return ($("#err").textContent = "前置任务不能循环依赖。");
    modal.close();
    patch("编辑 " + tid(t), [[t.id, v]]);
    toast("任务已更新");
  };
}
function downloads() {
  openDialog(
    "导出最新成果",
    `<p>${esc(m.title)} · ${m.tasks.length} 项任务</p><p class="muted">文件将包含当前负责人、状态、截止日期及冲突提醒，修改后请重新下载。</p>
    <div class="buttons">${btn("file", "Excel 分工表", "primary", "xlsx")}${btn("file", "Markdown 纪要", "outline", "md")}</div>`,
  );
}
function reset(next) {
  m = structuredClone(next);
  undo = [];
  page = 0;
  filter = {};
  modal.close();
  save();
  render();
  window.scrollTo(0, 0);
}
function newMeeting() {
  openDialog(
    "新建会议",
    `<p class="muted">在本页解析，保存后替换当前会议。请先导出需要保留的内容。</p><form id="create">
    <div class="sources"><button type="button" id="invite" class="outline">腾讯会议链接</button>
    <button type="button" id="document" class="outline">文档上传</button>
    <button type="button" id="advanced" class="outline">录音与腾讯同步</button></div>
    <section id="importer" hidden>
    <p id="hint" class="muted"></p>
    <input id="file" type="file" accept=".txt,.md" hidden>
    <textarea aria-label="导入内容" rows="4" maxlength="24000" id="source"></textarea>
    <button type="button" id="apply" class="primary">识别并带入</button>
    <p role="status" id="feedback"></p></section>
    <label>会议标题<input name="title" maxlength="50" required placeholder="例如 课程设计周会"></label>
    <label>会议日期<input type="date" name="date" required min="1900-01-01" max="9999-12-31" value="${new Date().toLocaleDateString("sv-SE")}"></label>
    <label>每行一项，最多 30 项<textarea name="notes" required maxlength="4000" rows="5" placeholder="任务 | 负责人 | 截止日期 | 前置行号&#10;编写接口 | 小陈 | 2026-12-23&#10;联调 | 小林 | 2026-12-22 | 1&#10;撰写博客"></textarea></label>
    <p class="muted">用 | 分隔，日期格式 YYYY-MM-DD。只有任务名称必填。前置行号从 1 开始，指向前面的任务。</p><p id="err" role="alert"></p><div class="buttons"><button class="primary">检查并创建</button></div></form>`,
  );
  bindImport($("#create"));
  $("#create").onsubmit = (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target)),
      tasks = [];
    data.title = data.title.trim();
    const lines = data.notes
      .trim()
      .split(/\r?\n/)
      .filter((x) => x.trim());
    if (!data.title || !lines.length || lines.length > 30)
      return ($("#err").textContent = "请提供会议标题和 1 至 30 项任务。");
    for (const line of lines) {
      const [title, owner = "", due = "", ref = "", ...other] = line
          .split(/[|｜]/)
          .map((s) => s.trim()),
        dep = Number(ref);
      if (
        other.length ||
        !title ||
        title.length > 64 ||
        owner.length > 16 ||
        (due && (!/^\d{4}-\d{2}-\d{2}$/.test(due) || !validDate(due))) ||
        !Number.isInteger(dep) ||
        dep < 0 ||
        dep > tasks.length
      )
        return ($("#err").textContent =
          "第 " +
          (tasks.length + 1) +
          " 项有误，请检查标题、日期、分隔符或前置行号。");
      tasks.push({ title, owner, due, id: tasks.length + 1, dep, state: 0 });
    }
    if (e.target.dataset.source)
      data.notes = e.target.dataset.source + "\n\n" + data.notes;
    reset({ ...data, tasks, log: [], focus: 0, sample: false });
    log("创建会议", report(), ["按行解析", "检查排期"]);
  };
}
function menu(show) {
  $("#side").classList.toggle("open", show);
  $("#veil").hidden = !show;
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") menu(false);
});
document.addEventListener("click", (e) => {
  const el = e.target.closest("button[data-act]");
  if (!el) return;
  e.preventDefault();
  const { act, id } = el.dataset;
  if (act === "menu") return menu($("#veil").hidden);
  menu(false);
  switch (act) {
    case "step":
      if (Number(id) < 0) page = 0;
      phase = Math.max(0, Number(id));
      render();
      window.scrollTo(0, 0);
      break;
    case "tab":
      page = Number(id);
      render();
      window.scrollTo(0, 0);
      break;
    case "close":
      modal.close();
      break;
    case "cmd":
      command(commands[Number(id)]);
      break;
    case "query":
      command(el.textContent);
      break;
    case "clear":
      filter = {};
      render();
      break;
    case "edit":
      edit(task(id));
      break;
    case "check":
      patch("切换 " + tid(task(id)) + " 状态", [
        [Number(id), { state: task(id).state === 2 ? 0 : 2 }],
      ]);
      break;
    case "undo":
      revert();
      break;
    case "new":
      newMeeting();
      break;
    case "reset":
      openDialog(
        "恢复课堂示例",
        '<p>这会替换当前标签页的任务和对话。下载过的文件不受影响。</p><div class="buttons">' +
          btn("close", "取消") +
          btn("confirm", "重置示例", "primary") +
          "</div>",
      );
      break;
    case "confirm":
      reset(example);
      break;
    case "notes":
      openDialog(
        "会议原文",
        `<p>${esc(m.notes)}</p><p class="muted">原文保留会议当时的讨论。当前分工请查看任务清单。</p>`,
      );
      break;
    case "export":
      downloads();
      break;
    case "file":
      downloadReport(m, id, labels, trouble);
      log("导出 " + id, "已生成当前会议的 " + id + " 文件。", [
        "读取当前任务",
        "生成文件",
      ]);
      toast("文件已生成");
      break;
    case "help":
      openDialog(
        "如何体验会后见",
        `<p>先点「解决冲突」，观察截止日期和冲突数。接着点「改派博客」「完成设计」，最后下载成果。可以在工作台撤销最近 10 次编辑。</p><p>也可以输入「小林有哪些任务」「联调推迟到24号」「刚才那个任务交给小陈」等指令，或点任务名编辑。</p><p>公网版在当前标签页使用本地规则处理指令，不调用云端模型。刷新会保留本次会议，关闭标签页前请下载需要保留的成果。</p><p><a target="_blank" rel="noopener" href="https://github.com/Huahetai-cell/MeetAction/blob/main/docs/blog.md">查看 DeepSeek 与 MCP 完整版演示 ↗</a></p>`,
      );
      break;
  }
});
if (location.hash === "#replay") page = 4;
render();
