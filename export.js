"use strict";
// OOXML uses ZIP. Store uncompressed XML so the classroom demo runs without a CDN.
function pack(entries) {
  const enc = new TextEncoder(),
    files = [],
    directory = [];
  const words = (...values) =>
    new Uint8Array(values.flatMap((n) => [n & 255, (n >>> 8) & 255]));
  const dword = (n) => words(n, n >>> 16);
  let offset = 0,
    dirSize = 0;
  for (const [filename, xml] of Object.entries(entries)) {
    const name = enc.encode(filename),
      data = enc.encode(xml);
    let crc = -1;
    for (const byte of data) {
      crc ^= byte;
      for (let i = 0; i < 8; i++)
        crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
    }
    const info = [
      words(20, 0, 0, 0, 33),
      dword(~crc),
      dword(data.length),
      dword(data.length),
      words(name.length, 0),
    ];
    const header = new Blob([dword(0x04034b50), ...info, name]);
    const entry = new Blob([
      dword(0x02014b50),
      words(20),
      ...info,
      words(0, 0, 0, 0, 0),
      dword(offset),
      name,
    ]);
    directory.push(entry);
    dirSize += entry.size;
    files.push(header, data);
    offset += header.size + data.length;
  }
  return new Blob(
    [
      ...files,
      ...directory,
      dword(0x06054b50),
      words(0, 0, directory.length, directory.length),
      dword(dirSize),
      dword(offset),
      words(0),
    ],
    {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    },
  );
}
function workbook(rows) {
  const schema = "http://schemas.openxmlformats.org/",
    rel = schema + "officeDocument/2006/relationships",
    main = schema + "spreadsheetml/2006/main";
  function link(type, target) {
    return `<Relationships xmlns="${schema}package/2006/relationships"><Relationship Id="rId1" Type="${rel}/${type}" Target="${target}"/></Relationships>`;
  }
  const body = rows
    .map(
      (r, i) =>
        '<row r="' +
        (i + 1) +
        '">' +
        r
          .map(
            (v) =>
              '<c t="inlineStr"><is><t>' +
              esc(v).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "") +
              "</t></is></c>",
          )
          .join("") +
        "</row>",
    )
    .join("");
  return pack({
    "[Content_Types].xml": `<Types xmlns="${schema}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`,
    "_rels/.rels": link("officeDocument", "xl/workbook.xml"),
    "xl/workbook.xml": `<workbook xmlns="${main}" xmlns:r="${rel}"><sheets><sheet name="分工表" sheetId="1" r:id="rId1"/></sheets></workbook>`,
    "xl/_rels/workbook.xml.rels": link("worksheet", "worksheets/sheet1.xml"),
    "xl/worksheets/sheet1.xml": `<worksheet xmlns="${main}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="1" width="10" customWidth="1"/><col min="2" max="2" width="32" customWidth="1"/><col min="3" max="6" width="18" customWidth="1"/><col min="7" max="7" width="34" customWidth="1"/></cols><sheetData>${body}</sheetData><autoFilter ref="A1:G${rows.length}"/></worksheet>`,
  });
}
function downloadReport(model, fmt, states, issues) {
  const rows = [
    ["编号", "任务", "负责人", "截止日期", "状态", "前置任务", "提醒"],
    ...model.tasks.map((t) => [
      tid(t),
      t.title,
      t.owner || "待分配",
      t.due || "待确定",
      states[t.state],
      t.dep ? tid(task(t.dep)) : "—",
      issues(t).join("、"),
    ]),
  ];
  const safe = (s) => esc(s).replace(/([\\|[\]*_!])/g, "\\$1");
  const table = rows.map((row) => "|" + row.map(safe).join("|") + "|");
  table.splice(1, 0, "|" + "---|".repeat(7));
  const md = [
    "# " + safe(model.title),
    model.date,
    "## 会议原文",
    safe(model.notes),
    "## 最新分工",
    table.join("\n"),
    "## 排期检查",
    safe(report()),
  ].join("\n\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    fmt === "xlsx"
      ? workbook(rows)
      : new Blob([md], { type: "text/markdown;charset=utf-8" }),
  );
  a.download = fmt === "xlsx" ? "团队任务分工表.xlsx" : "会议纪要.md";
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
