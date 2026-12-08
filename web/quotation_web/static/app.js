"use strict";

const $ = (id) => document.getElementById(id);
const form = $("input-form");
const keyInput = $("key");
const baseInput = $("base-url");
const modelInput = $("model");
const manualInput = $("model-id");
const maxArticles = 40;
const typeNames = { direct: "直接", indirect: "间接", mixed: "混合" };
const roleNames = { source: "信息源", cue: "引述动词", object: "宾语" };
const articles = new Map();
const downloadButtons = [...document.querySelectorAll("[data-format]")];
let availableModels = [];
let verified = false;
let busy = false;
let checking = false;
let totalArticles = 0;
let batchMode = "";
let batchReport = null;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function link(text, href) {
  const safe = el("span", text);
  try {
    const url = new URL(href);
    if (!["http:", "https:"].includes(url.protocol)) return safe;
    const anchor = el("a", text);
    anchor.href = url.href;
    anchor.target = "_blank";
    anchor.rel = "noreferrer noopener";
    return anchor;
  } catch {
    return safe;
  }
}

function percent(value) {
  return value === null || value === undefined ? "—" : value.toFixed(1) + "%";
}

function pluralCount(n, unit) {
  return n + " " + unit;
}

function tableText(body, message) {
  const cell = el("td", message, "empty");
  cell.colSpan = 4;
  const row = el("tr");
  row.append(cell);
  body.replaceChildren(row);
}

function field(labelText, input) {
  const label = el("label", labelText, "field");
  label.append(input);
  return label;
}

function input(type, name, value, placeholder) {
  const node = el("input");
  node.type = type;
  node.name = name;
  node.value = value || "";
  node.placeholder = placeholder || "";
  return node;
}

function addArticle(article = {}) {
  if ($("inputs").children.length >= maxArticles) return;
  const card = el("article", null, "article-card");
  const heading = el("div", null, "article-name");
  const number = el("strong");
  const remove = el("button", "移除", "remove");
  remove.type = "button";
  remove.addEventListener("click", () => {
    card.remove();
    if (!$("inputs").children.length) addArticle();
    updateForm();
  });
  heading.append(number, remove);
  const title = input("text", "title", article.title, "可选");
  title.maxLength = 200;
  const outlet = input("text", "outlet", article.outlet, "可选");
  outlet.maxLength = 160;
  const date = input("date", "date", article.date);
  const fields = el("div", null, "two-fields");
  fields.append(field("标题", title), field("媒体 / 出处", outlet));
  const text = el("textarea");
  text.name = "text";
  text.value = article.text || "";
  text.maxLength = 50000;
  text.placeholder = "在这里粘贴一篇英文新闻正文";
  card.append(heading, fields, field("发布日期", date), field("英文正文", text));
  $("inputs").append(card);
  updateForm();
}

function updateForm() {
  const cards = [...$("inputs").children];
  cards.forEach((card, index) => {
    card.querySelector(".article-name strong").textContent = "文章 " + (index + 1);
    const remove = card.querySelector(".remove");
    remove.hidden = cards.length <= 1;
    remove.setAttribute("aria-label", "移除文章 " + (index + 1));
  });
  const hasText = cards.some((card) => card.querySelector("textarea").value.trim());
  $("add").disabled = busy || cards.length >= maxArticles;
  $("run").disabled = busy || checking || !verified || !hasText;
  const connectionLocked = busy || checking;
  keyInput.disabled = baseInput.disabled = manualInput.disabled = modelInput.disabled = connectionLocked;
  $("key-toggle").disabled = connectionLocked || !keyInput.value;
  const endpoint = parsedAddress(baseInput.value);
  $("destination").hidden = !endpoint || !keyInput.value.trim();
  $("destination").textContent = endpoint ? "连接至 " + endpoint.host : "";
  const manual = !$("manual-field").hidden;
  $("verify").textContent = checking ? "正在连接…" : manual ? "验证模型" : verified ? "重新连接" : "连接模型";
  $("verify").disabled = connectionLocked || !endpoint || !keyInput.value.trim() || (manual && !manualInput.value.trim());
  $("demo").disabled = busy || checking;
  $("sample").disabled = busy;
  $("files").disabled = busy;
  $("file-label").setAttribute("aria-disabled", String(busy));
}

function connection(message = "", state = "") {
  $("connection").textContent = message;
  $("connection").className = "helper connection" + (state ? " " + state : "");
  const badge = $("connection-status");
  badge.dataset.state = state;
  badge.textContent = { good: "已连接", bad: "连接失败", invalid: "检查地址", working: "连接中",
    manual: "待验证模型", select: "待选择模型" }[state] || "未连接";
}

function localHttpHost(hostname) {
  if (["localhost", "127.0.0.1", "[::1]", "host.docker.internal"].includes(hostname)) return true;
  const address = /^(\d{1,3})\.(\d{1,3})\.\d{1,3}\.\d{1,3}$/.exec(hostname);
  if (!address) return false;
  const first = Number(address[1]);
  const second = Number(address[2]);
  return first === 10 || (first === 172 && second >= 16 && second <= 31) || (first === 192 && second === 168);
}

function parsedAddress(text) {
  if (!text.trim()) return null;
  try {
    const value = text.trim();
    const url = new URL(/^[a-z][a-z0-9+.-]*:\/\//i.test(value) ? value : "https://" + value);
    if (url.username || url.password || url.search || url.hash) return null;
    return url.protocol === "https:" || (url.protocol === "http:" && localHttpHost(url.hostname)) ? url : null;
  } catch {
    return null;
  }
}

function resetConnection() {
  verified = false;
  availableModels = [];
  $("model-field").hidden = true;
  $("manual-field").hidden = true;
  modelInput.replaceChildren();
  manualInput.value = "";
  connection();
  updateForm();
}

function selectedModel() {
  return $("manual-field").hidden ? modelInput.value : manualInput.value.trim();
}

function connectionPayload(model) {
  return { key: keyInput.value.trim(), base_url: parsedAddress(baseInput.value)?.href || "", model };
}

async function fetchJSON(url, payload) {
  const options = payload ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  } : undefined;
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "服务器请求失败。");
  return data;
}

async function verify() {
  if ($("verify").disabled) return;
  const useManual = !$("manual-field").hidden;
  const payload = connectionPayload(useManual ? manualInput.value.trim() : "");
  checking = true;
  verified = false;
  updateForm();
  showKey(false);
  connection(useManual ? "正在验证模型…" : "正在读取模型列表…", "working");
  try {
    const result = await fetchJSON("/api/check", payload);
    if (result.manual) {
      $("model-field").hidden = true;
      $("manual-field").hidden = false;
      manualInput.value = result.suggestion || "";
      connection("此接口未返回模型列表。填写服务商提供的模型 ID 后验证。", "manual");
      return;
    }
    availableModels = result.models;
    if (!useManual) {
      modelInput.replaceChildren();
      if (!result.selected) {
        const placeholder = new Option("选择一个可用模型", "");
        placeholder.disabled = true;
        modelInput.append(placeholder);
      }
      for (const id of availableModels) modelInput.append(new Option(id, id));
      modelInput.value = result.selected || "";
      $("model-field").hidden = false;
    }
    verified = result.verified;
    connection(result.selected ? "" : "请选择用于提取引述的模型。", result.selected ? "good" : "select");
  } catch (error) {
    connection(error.message, "bad");
  } finally {
    checking = false;
    updateForm();
  }
}

async function importFiles(event) {
  const files = [...event.target.files];
  event.target.value = "";
  $("form-error").textContent = "";
  for (const file of files) {
    if ($("inputs").children.length >= maxArticles) {
      $("form-error").textContent = "每批最多 40 篇文章。";
      break;
    }
    if (file.size > 200000) {
      $("form-error").textContent = "文件过大，每篇最多 50,000 个字符。";
      continue;
    }
    let text;
    try {
      text = await file.text();
    } catch {
      $("form-error").textContent = "无法读取 " + file.name;
      continue;
    }
    if (!text.trim() || text.length > 50000) {
      $("form-error").textContent = "文件为空或超过 50,000 个字符。";
      continue;
    }
    if (busy) break;
    const first = $("inputs").firstElementChild;
    if ($("inputs").children.length === 1 && !first.querySelector("textarea").value.trim() &&
        !first.querySelector("[name=title]").value && !first.querySelector("[name=date]").value &&
        !first.querySelector("[name=outlet]").value) first.remove();
    addArticle({ title: file.name.replace(/\.txt$/i, ""), text });
  }
  updateForm();
}

async function fillSample() {
  try {
    const result = await fetchJSON("/api/example");
    if (busy) return;
    const first = $("inputs").firstElementChild;
    if ($("inputs").children.length === 1 && !first.querySelector("textarea").value.trim() &&
        !first.querySelector("[name=title]").value && !first.querySelector("[name=date]").value &&
        !first.querySelector("[name=outlet]").value) first.remove();
    for (const article of result.articles.slice(0, maxArticles - $("inputs").children.length)) addArticle(article);
  } catch (error) {
    $("form-error").textContent = error.message;
  }
}

function setBadge(state, message) {
  $("progress").textContent = message;
  $("state-dot").className = "state-dot" + (state ? " " + state : "");
}

function setBusy(value) {
  busy = value;
  for (const control of form.querySelectorAll("input, select, textarea, button")) control.disabled = value;
  updateForm();
}

function statCell(value, party) {
  const cell = el("td", percent(value), "stat-cell " + party);
  if (value !== null) {
    const bar = el("span", null, "bar");
    bar.setAttribute("aria-hidden", "true");
    const fill = el("span");
    fill.style.width = value + "%";
    bar.append(fill);
    cell.append(bar);
  }
  return cell;
}

function markedSentence(sentence) {
  const block = el("blockquote", null, "sentence");
  for (const segment of sentence.segments) {
    if (Object.hasOwn(roleNames, segment.role)) {
      const mark = el("mark", segment.text, "mark-" + segment.role);
      mark.title = roleNames[segment.role];
      block.append(mark);
    } else {
      block.append(document.createTextNode(segment.text));
    }
  }
  return block;
}

function quoteCard(article, quote) {
  const source = article.sources[quote.source];
  const affiliation = source.affiliation;
  const evidence = el("article", null, "evidence-item");
  const heading = el("header", null, "evidence-header");
  heading.append(el("strong", article.outlet || "未注明媒体", "evidence-outlet"),
    el("span", [article.title, article.date].filter(Boolean).join(" · "), "meta"));
  evidence.append(heading);
  for (const sentence of quote.sentences) evidence.append(markedSentence(sentence));
  if (quote.needs_alignment || !quote.sentences.length) {
    const missing = [];
    if (!quote.signals.length && quote.signal_basis !== "omitted") missing.push("引述动词");
    if (!quote.content.length) missing.push("宾语");
    evidence.append(el("p", missing.length ? `${missing.join("和")}未能对齐原文。` : "部分原文位置待核对。", "inline-error"));
  }
  const footer = el("div", null, "evidence-footer");
  const party = [affiliation.party, affiliation.status_label].filter(Boolean).join(" · ");
  footer.append(el("span", [typeNames[quote.type] ? typeNames[quote.type] + "引述" : "", party]
    .filter(Boolean).join(" · "), "meta"));
  if (affiliation.evidence_url) footer.append(link("党籍记录", affiliation.evidence_url));
  for (const [index, url] of (affiliation.references || []).entries()) footer.append(link("证据 " + (index + 1), url));
  evidence.append(footer);
  return evidence;
}

function sourceEvidence(group, isOpen) {
  const details = el("details", null, "source-group");
  details.dataset.sourceKey = group.key;
  details.open = isOpen;
  const summary = el("summary");
  const caption = el("span", null, "source-heading");
  const label = group.name === "UNKNOWN" ? "身份未披露" : group.name;
  const statuses = Object.entries(group.updates).map(([name, value]) => name + " " + value + " 条");
  caption.append(el("strong", label),
    el("span", [group.quotes + " 条引述", group.articles + " 篇文章", ...statuses].join(" · "), "meta"));
  summary.append(caption);
  details.append(summary);
  const body = el("div", null, "source-body");
  if (group.url) {
    const identity = link("Wikidata 信源条目", group.url);
    identity.classList.add("identity-link");
    body.append(identity);
  }
  for (const [articleId, quoteId] of group.quote_refs) {
    const article = articles.get(articleId);
    const quote = article?.quotes.find((item) => item.id === quoteId);
    if (quote) body.append(quoteCard(article, quote));
  }
  details.append(body);
  return details;
}

function renderSummary(data) {
  $("article-count").textContent = data.done + " / " + totalArticles;
  $("quote-count").textContent = data.total_quotes;
  $("source-count").textContent = data.sources.length;
  $("coverage").textContent = percent(data.coverage);
  $("distribution-base").textContent = "已匹配 " + data.tagged_quotes + " / " + data.total_quotes + " 条引述";
  $("distribution").replaceChildren(...data.distribution.map((party) => {
    const row = el("tr");
    row.append(el("td", party.label), el("td", party.count), statCell(party.tagged_share, party.key),
      statCell(party.all_share, party.key));
    return row;
  }));
  $("unconfirmed").textContent = data.unconfirmed.map(({ label, count }) => label + " " + count + " 条").join(" · ");
  $("source-summary").textContent = data.sources.length ? "按引述数排序" : "";
  if (!data.sources.length) {
    $("sources").replaceChildren(el("p", "本批引述尚无可显示的信源。", "empty"));
    return;
  }
  const current = [...$("sources").querySelectorAll(".source-group")];
  const expanded = new Map(current.map((item) => [item.dataset.sourceKey, item.open]));
  const matchingOpen = data.sources.some((group) => expanded.get(group.key));
  $("sources").replaceChildren(...data.sources.map((group, index) =>
    sourceEvidence(group, expanded.get(group.key) ?? (index === 0 && !matchingOpen && (current[0]?.open ?? true)))));
}

function renderIssues() {
  const failures = [...articles.values()].filter((article) => article.error);
  $("batch-issues").hidden = !failures.length;
  $("batch-issues").replaceChildren(...failures.map((article) =>
    el("li", [article.outlet, article.title, article.error].filter(Boolean).join(" · "))));
}

function handle(message) {
  if (message.event === "start") {
    articles.clear();
    batchReport = null;
    batchMode = message.mode;
    totalArticles = message.total;
    $("demo-note").hidden = message.mode !== "demo";
    $("disclaimer").textContent = message.disclaimer;
    $("report-meta").textContent = message.model + " · " + new Date(message.generated_at).toLocaleString("zh-CN");
    renderIssues();
    renderSummary(message.summary);
  } else if (message.event === "progress") {
    const phase = message.stage === "extracting" ? "正在提取引述" :
      (batchMode === "demo" ? "正在加载示例党籍" : "正在查询 Wikidata");
    setBadge("running", [phase, message.title].filter(Boolean).join(" · "));
  } else if (message.event === "article") {
    articles.set(message.article.id, message.article);
    renderIssues();
    renderSummary(message.summary);
  } else if (message.event === "source") {
    const article = articles.get(message.article_id);
    article.sources[message.source.id] = message.source;
    renderSummary(message.summary);
  } else if (message.event === "done") {
    batchReport = message.report;
    renderSummary(message.summary);
    const failed = message.summary.failed;
    setBadge(failed ? "error" : "done", failed ? "处理结束 · " + failed + " 篇失败" : "本批分析完成");
  }
}

async function readEvents(response) {
  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.error || "分析请求失败。");
  }
  if (!response.body) throw new Error("浏览器无法读取分析进度。");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let finished = false;
  for (;;) {
    const result = await reader.read();
    if (result.done) break;
    buffer += result.value;
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      if (!line) continue;
      const data = JSON.parse(line);
      handle(data);
      finished ||= data.event === "done";
    }
  }
  if (!finished) throw new Error("连接中断，页面保留已经返回的分析结果。");
}

async function run(demo) {
  if (busy || (!demo && !verified)) return;
  const items = [...$("inputs").children].map((card) => ({
    title: card.querySelector("[name=title]").value,
    outlet: card.querySelector("[name=outlet]").value,
    text: card.querySelector("textarea").value,
    date: card.querySelector("[name=date]").value,
  })).filter((item) => item.text.trim());
  const payload = demo ? { mode: "demo" } : { mode: "live", ...connectionPayload(selectedModel()), articles: items };
  setDownloads(false);
  $("form-error").textContent = "";
  setBusy(true);
  setBadge("running", "正在提交分析…");
  try {
    const response = await fetch("/api/analyze", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    await readEvents(response);
  } catch (error) {
    setBadge("error", error.message);
  } finally {
    setBusy(false);
    setDownloads(articles.size > 0);
  }
}

function setDownloads(enabled) {
  for (const button of downloadButtons) {
    button.disabled = !enabled || (button.dataset.format !== "html" && !batchReport);
  }
  const count = [...articles.values()].reduce((total, article) => total + article.quotes.length, 0);
  $("download-state").textContent = enabled
    ? (batchReport ? pluralCount(count, "条引述可下载。") : "可下载已显示的 HTML。")
    : "分析结束后可下载。";
}

function csvCell(value) {
  let text = String(value ?? "");
  if (/^[\t\r\n]|^[\s]*[=+@-]/.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}

function exportCsv(report) {
  const columns = ["outlet", "title", "published", "source_name", "source_mention", "reporting_cues",
    "signal_basis", "quote_segments", "quotation_type", "sentences", "alignment_needs_review",
    "party", "party_id", "party_category", "party_status", "party_as_of", "wikidata_id",
    "entity_url", "evidence_url", "reference_urls", "statement_ids", "mode"];
  const rows = report.quotations.map((record) => columns.map((column) => {
    if (column === "mode") return csvCell(report.mode);
    if (column === "sentences") return csvCell(record.sentences.map((sentence) => sentence.text).join("\n"));
    const value = record[column];
    return csvCell(Array.isArray(value) ? value.join("\n") : value);
  }).join(","));
  return "\uFEFF" + [columns.join(","), ...rows].join("\r\n") + "\r\n";
}

function saveFile(text, name, type) {
  const url = URL.createObjectURL(new Blob([text], {type}));
  const anchor = el("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function download(format) {
  try {
    if (format === "csv") {
      saveFile(exportCsv(batchReport), "quotation-data.csv", "text/csv;charset=utf-8");
      return;
    }
    if (format === "json") {
      const json = JSON.stringify(batchReport, null, 2);
      saveFile(json + "\n", "quotation-data.json", "application/json;charset=utf-8");
      return;
    }
    const response = await fetch("/style.css");
    if (!response.ok) throw new Error("无法读取报告样式。");
    const styles = await response.text();
    const copy = $("report").cloneNode(true);
    copy.querySelector(".report-header").hidden = false;
    for (const item of copy.querySelectorAll("[data-source-key]")) item.removeAttribute("data-source-key");
    const html = '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">' +
      '<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer">' +
      "<title>引述与信源报告</title><style>" + styles + '</style></head><body class="export">' +
      copy.outerHTML + "</body></html>";
    saveFile(html, "quotation-report.html", "text/html;charset=utf-8");
  } catch (error) {
    setBadge("error", error.message);
  }
}

function showKey(visible) {
  keyInput.type = visible ? "text" : "password";
  $("key-toggle").textContent = visible ? "隐藏" : "显示";
  $("key-toggle").setAttribute("aria-label", visible ? "隐藏 API Key" : "显示 API Key");
}

$("verify").addEventListener("click", verify);
$("key-toggle").addEventListener("click", () => showKey(keyInput.type === "password"));
keyInput.addEventListener("input", resetConnection);
baseInput.addEventListener("input", resetConnection);
baseInput.addEventListener("blur", () => {
  if (baseInput.value.trim() && !parsedAddress(baseInput.value)) connection("请填写有效的 HTTPS 地址，或使用内网 IP 的 HTTP 地址。", "invalid");
});
for (const input of [baseInput, keyInput, manualInput]) {
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      verify();
    }
  });
}
manualInput.addEventListener("input", () => {
  verified = false;
  connection("", "manual");
  updateForm();
});
modelInput.addEventListener("change", () => {
  verified = availableModels.includes(modelInput.value);
  connection("", verified ? "good" : "select");
  updateForm();
});
$("add").addEventListener("click", () => addArticle());
$("files").addEventListener("change", importFiles);
$("sample").addEventListener("click", fillSample);
$("demo").addEventListener("click", () => run(true));
for (const button of downloadButtons) button.addEventListener("click", () => download(button.dataset.format));
form.addEventListener("input", updateForm);
form.addEventListener("submit", (event) => {
  event.preventDefault();
  run(false);
});
addArticle();
tableText($("distribution"), "运行分析后显示党籍分布。");
fetchJSON("/api/config").then((data) => {
  $("disclaimer").textContent = data.disclaimer;
}).catch(() => {});
