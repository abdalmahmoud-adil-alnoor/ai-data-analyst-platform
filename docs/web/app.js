/* AI Data Analyst Platform frontend.
   Developed by Abdalmahmoud Adil Alnoor Suliman, Data Analyst in Riyadh.
   No external libraries: charts are drawn on canvas so the app works offline. */
"use strict";
let lang = "en";
let currentBody = null;   // {filename, content_base64} or {sample:true}
let lastResult = null;

const $ = (id) => document.getElementById(id);
const t = (en, ar) => (lang === "ar" ? ar : en);

function setLang(next) {
  lang = next;
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-en]").forEach((el) => {
    el.textContent = el.dataset[lang];
  });
  $("langToggle").textContent = lang === "ar" ? "English" : "العربية";
  if (lastResult) render(lastResult);
}
$("langToggle").addEventListener("click", () => setLang(lang === "en" ? "ar" : "en"));

function status(msg, isError) {
  const el = $("status");
  el.textContent = msg || "";
  el.className = "status" + (isError ? " error" : "");
}

async function post(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const text = await res.text();
  let data;
  try { data = JSON.parse(text); } catch { data = text; }
  if (!res.ok) throw new Error((data && data.error) || text || res.status);
  return data;
}

async function analyze(body, label) {
  status(t("Analysing...", "جارٍ التحليل..."));
  try {
    const result = await post("/api/analyze", body);
    currentBody = body;
    lastResult = result;
    $("fileName").textContent = label || result.filename;
    status(t("Done. Analysis by Abdalmahmoud Adil Alnoor Suliman platform.",
             "تم. تحليل من منصة عبدالمحمود عادل النور سليمان."));
    render(result);
  } catch (err) {
    status(err.message, true);
  }
}

function fileToBody(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({
      filename: file.name,
      content_base64: String(reader.result).split(",")[1],
    });
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

$("fileInput").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (file) analyze(await fileToBody(file), file.name);
});
$("sampleBtn").addEventListener("click", () =>
  analyze({ sample: true }, t("Synthetic sample data", "بيانات تجريبية صناعية")));

const zone = $("dropZone");
["dragenter", "dragover"].forEach((ev) =>
  zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("drag"); }));
["dragleave", "drop"].forEach((ev) =>
  zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("drag"); }));
zone.addEventListener("drop", async (e) => {
  const file = e.dataTransfer.files[0];
  if (file) analyze(await fileToBody(file), file.name);
});

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function render(r) {
  $("results").hidden = false;
  const kpis = [
    [r.rows.toLocaleString(), t("Rows", "صف")],
    [r.columns, t("Columns", "عمود")],
    [r.quality.score + "/100", t("Data quality", "جودة البيانات")],
    [r.quality.duplicate_rows, t("Duplicate rows", "صفوف مكررة")],
    [r.quality.missing_pct + "%", t("Missing cells", "خلايا ناقصة")],
  ];
  $("kpis").innerHTML = kpis.map(([v, l]) =>
    `<div class="kpi"><b>${esc(v)}</b>${esc(l)}</div>`).join("");
  $("insights").innerHTML = r.insights.map((i) => `<li>${esc(i[lang])}</li>`).join("");
  const notes = lang === "ar" ? r.quality.notes_ar : r.quality.notes_en;
  $("qualityNotes").textContent = notes.join(" · ");

  drawBars($("histChart"), r.charts.histogram?.counts || [],
           (r.charts.histogram?.edges || []).map((e) => Math.round(e)));
  $("histTitle").textContent = r.charts.histogram
    ? t("Distribution of ", "توزيع ") + r.charts.histogram.column : "";
  drawBars($("barChart"), r.charts.bar?.values || [], r.charts.bar?.labels || []);
  $("barTitle").textContent = r.charts.bar
    ? t("Top values in ", "أعلى قيم في ") + r.charts.bar.column : "";
  drawLine($("trendChart"), r.charts.trend?.values || [], r.charts.trend?.labels || []);
  $("trendTitle").textContent = r.charts.trend
    ? t("Monthly average ", "المتوسط الشهري ") + r.charts.trend.value_column : "";
  drawScatter($("scatterChart"), r.charts.scatter?.points || []);
  $("scatterTitle").textContent = r.charts.scatter
    ? `${r.charts.scatter.x} / ${r.charts.scatter.y} (r = ${r.charts.scatter.r})` : "";

  const head = [t("Column", "العمود"), t("Type", "النوع"), t("Missing %", "الناقص %"),
                t("Unique", "الفريد"), t("Mean", "المتوسط"), t("Median", "الوسيط"),
                t("Min", "الأدنى"), t("Max", "الأعلى")];
  $("profileTable").innerHTML =
    "<tr>" + head.map((h) => `<th>${esc(h)}</th>`).join("") + "</tr>" +
    r.profiles.map((p) => "<tr>" + [p.name, p.type, p.missing_pct, p.unique,
      p.mean ?? "", p.median ?? "", p.min ?? "", p.max ?? ""]
      .map((v) => `<td>${esc(v)}</td>`).join("") + "</tr>").join("");

  $("previewTable").innerHTML =
    "<tr>" + r.column_names.map((c) => `<th>${esc(c)}</th>`).join("") + "</tr>" +
    r.preview.map((row) => "<tr>" + r.column_names
      .map((c) => `<td>${esc(row[c] ?? "")}</td>`).join("") + "</tr>").join("");
  $("results").scrollIntoView({ behavior: "smooth" });
}

function setupCanvas(canvas) {
  const ratio = window.devicePixelRatio || 1;
  const w = canvas.clientWidth || 520, h = 220;
  canvas.width = w * ratio; canvas.height = h * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  ctx.clearRect(0, 0, w, h);
  return [ctx, w, h];
}

function drawBars(canvas, values, labels) {
  const [ctx, w, h] = setupCanvas(canvas);
  if (!values.length) return;
  const max = Math.max(...values), pad = 34, bw = (w - pad * 2) / values.length;
  ctx.fillStyle = "#0b6e6e";
  values.forEach((v, i) => {
    const bh = (h - 60) * (v / max);
    ctx.fillRect(pad + i * bw + 2, h - 34 - bh, bw - 4, bh);
  });
  ctx.fillStyle = "#5b6b78"; ctx.font = "11px system-ui"; ctx.textAlign = "center";
  labels.forEach((l, i) => {
    if (labels.length <= 12 || i % Math.ceil(labels.length / 10) === 0) {
      ctx.fillText(String(l).slice(0, 10), pad + i * bw + bw / 2, h - 18);
    }
  });
}

function drawLine(canvas, values, labels) {
  const [ctx, w, h] = setupCanvas(canvas);
  if (values.length < 2) return;
  const min = Math.min(...values), max = Math.max(...values), pad = 36;
  const x = (i) => pad + (w - pad * 2) * i / (values.length - 1);
  const y = (v) => h - 34 - (h - 64) * ((v - min) / Math.max(max - min, 1e-9));
  ctx.strokeStyle = "#0b6e6e"; ctx.lineWidth = 2.5; ctx.beginPath();
  values.forEach((v, i) => (i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v))));
  ctx.stroke();
  ctx.fillStyle = "#0b6e6e";
  values.forEach((v, i) => { ctx.beginPath(); ctx.arc(x(i), y(v), 3, 0, 7); ctx.fill(); });
  ctx.fillStyle = "#5b6b78"; ctx.font = "11px system-ui"; ctx.textAlign = "center";
  labels.forEach((l, i) => {
    if (i % Math.ceil(labels.length / 6) === 0) ctx.fillText(l, x(i), h - 16);
  });
}

function drawScatter(canvas, points) {
  const [ctx, w, h] = setupCanvas(canvas);
  if (!points.length) return;
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const [xmin, xmax, ymin, ymax] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const pad = 36;
  ctx.fillStyle = "rgba(11,110,110,.55)";
  points.forEach(([px, py]) => {
    const x = pad + (w - pad * 2) * ((px - xmin) / Math.max(xmax - xmin, 1e-9));
    const y = h - 30 - (h - 56) * ((py - ymin) / Math.max(ymax - ymin, 1e-9));
    ctx.beginPath(); ctx.arc(x, y, 2.6, 0, 7); ctx.fill();
  });
}

$("askBtn").addEventListener("click", async () => {
  if (!currentBody) return;
  const question = $("question").value.trim();
  if (!question) return;
  try {
    const ans = await post("/api/ask", { ...currentBody, question });
    let html = `<p>${esc(ans[lang] || ans.en)}</p>`;
    if (ans.rows) {
      html += "<table>" + ans.rows.map((r) =>
        `<tr><td>${esc(r.group)}</td><td>${esc(r.value)}</td></tr>`).join("") + "</table>";
    }
    $("answer").innerHTML = html;
  } catch (err) {
    $("answer").textContent = err.message;
  }
});
$("question").addEventListener("keydown", (e) => { if (e.key === "Enter") $("askBtn").click(); });

function download(name, content, type) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}
async function fetchReport(format) {
  if (!currentBody) return;
  const res = await fetch("/api/report", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...currentBody, lang, format }),
  });
  const text = await res.text();
  download(`data-report.${format === "md" ? "md" : "html"}`, text,
           format === "md" ? "text/markdown" : "text/html");
}
$("reportHtml").addEventListener("click", () => fetchReport("html"));
$("reportMd").addEventListener("click", () => fetchReport("md"));
$("reportJson").addEventListener("click", () => {
  if (lastResult) download("analysis-results.json",
    JSON.stringify({ developer: "Abdalmahmoud Adil Alnoor Suliman", ...lastResult }, null, 2),
    "application/json");
});
