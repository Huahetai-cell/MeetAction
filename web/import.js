// Browser imports stay in this tab. Never fetch a private invitation or save its URL.
function bindImport(form) {
  const field = form.elements;
  const source = $("#source"), feedback = $("#feedback"), file = $("#file");
  let invite = true;
  function switchTo(mode) {
    invite = mode === "invite";
    const advanced = mode === "advanced";
    $("#importer").hidden = false;
    file.hidden = mode !== "document";
    source.hidden = $("#apply").hidden = advanced;
    feedback.textContent = "";
    const hint = $("#hint");
    hint.textContent = invite
      ? "粘贴整段腾讯会议邀请。入会链接不含讨论正文，带入信息后请补充任务。"
      : "上传 TXT、Markdown 或粘贴纪要。支持逐行分工表和「小林负责联调，2026-12-24 完成」。";
    source.placeholder = invite ? "会议主题：课程设计周会\n会议时间：2026/12/19\nhttps://meeting.tencent.com/dm/…" : "粘贴讨论内容或选择文件";
    if (advanced) {
      hint.textContent = "录音转写、腾讯授权同步、公开纪要抓取、Word、PDF 和 DeepSeek 自由对话需要运行 Python 完整版。";
      const link = document.createElement("a");
      link.href = "https://github.com/Huahetai-cell/MeetAction#导入真实会议";
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = "查看完整版导入指南 ↗";
      hint.append(link);
    }
  }
  for (const name of ["invite", "document", "advanced"])
    $("#" + name).onclick = () => switchTo(name);
  file.onchange = async () => {
    const doc = file.files[0];
    if (!doc) return;
    try {
      if (doc.size > 1024 * 1024 || !/\.(txt|md)$/i.test(doc.name)) throw Error();
      const bytes = await doc.arrayBuffer();
      let text;
      try { text = new TextDecoder("utf-8", {fatal:true}).decode(bytes); }
      catch { text = new TextDecoder("gb18030", {fatal:true}).decode(bytes); }
      if (!text.trim() || text.includes("\0") || text.length > 24000) throw Error();
      source.value = text;
      if (!field.title.value) field.title.value = doc.name.replace(/\.[^.]+$/, "").slice(0,50);
      feedback.textContent = "已读取文件，请核对后点击「识别并带入」。";
    } catch {
      feedback.textContent = "请上传 1 MB、24000 字以内的 TXT 或 Markdown 文本。原有内容已保留。";
    }
  };
  $("#apply").onclick = () => {
    const text = source.value.trim();
    if (invite) {
      const raw = text.match(/https:\/\/[^\s<>“”。，；]+/i)?.[0];
      let u;
      try { u = new URL(raw); } catch { /* Show the validation message below. */ }
      if (!u || u.username || u.password || u.port ||
          !["meeting.tencent.com","meeting.qq.com","voovmeeting.com","www.voovmeeting.com"].includes(u.hostname))
        return feedback.textContent = "请粘贴含腾讯会议官方 HTTPS 链接的邀请。";
      const meta = text.split(/\r?\n/).map(x => x.trim()).filter(x =>
        /^(会议主题|会议时间|会议号|#腾讯会议)\s*[：:]/.test(x) && !/https?:/i.test(x));
      const title = meta.find(x => x.startsWith("会议主题"))?.replace(/^[^：:]+[：:]\s*/, "");
      const date = meta.find(x => x.startsWith("会议时间"))?.match(/(\d{4})[年./-](\d{1,2})[月./-](\d{1,2})/);
      if (title) field.title.value = title.slice(0,50);
      if (date) {
        const day = date.slice(1).map(x => x.padStart(2,"0")).join("-");
        if (validDate(day)) field.date.value = day;
      }
      if (meta.length) form.dataset.source = meta.join("\n");
      feedback.textContent = meta.length ? "已带入会议信息，请核对并补充任务。" : "链接中没有可读取的会议详情。请粘贴完整邀请或上传导出的纪要。";
      return;
    }
    const rows = [];
    for (let line of text.split(/[\n。；]/)) {
      line = line.trim().replace(/^[-*]\s+/, "");
      if (!line || /https?:\/\//i.test(line)) continue;
      if (/[|｜]/.test(line)) {
        const row = line.replace(/^[|｜]|[|｜]$/g,"").trim();
        if (!/^[-:| ]+$/.test(row) && !row.includes("负责人")) rows.push(row);
        continue;
      }
      const m = line.match(/^([\u4e00-\u9fffA-Za-z]{1,12})\s*负责\s*([^，,]+)(.*)$/);
      if (m) rows.push([m[2],m[1],m[3].match(/\d{4}-\d\d-\d\d/)?.[0] || ""].join(" | "));
    }
    if (!rows.length) return feedback.textContent = "未匹配到分工，请参照下方格式手动填写，或使用完整版分析自由文本。";
    const merged = [field.notes.value.trim(), ...rows].filter(Boolean).join("\n");
    if (merged.length > 4000 || merged.split("\n").length > 30)
      return feedback.textContent = "合并后超过 30 行或 4000 字，请分批处理。";
    field.notes.value = merged;
    form.dataset.source = [form.dataset.source,text.replace(/https?:\/\/\S+/g,"")].filter(Boolean).join("\n");
    feedback.textContent = "已追加 " + rows.length + " 项。规则可能遗漏内容，请核对下方任务和前置行号。";
  };
}
