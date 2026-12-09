"use strict";

const $ = (id) => document.getElementById(id);
const form = $("input-form");
const keyInput = $("key");
const baseInput = $("base-url");
const modelInput = $("model");
const manualInput = $("model-id");
const maxArticles = 40;
const typeNames = { direct: "直接", indirect: "间接", mixed: "混合" };
const partyNames = { democratic: "民主党", republican: "共和党", independent: "独立人士", other: "其他党派" };
const partyOrder = ["democratic", "republican", "independent", "other", ""];
const sectionLabels = { democratic: "民主党", republican: "共和党", independent: "独立人士", other: "其他党派", "": "未确认党籍" };
const sectionClasses = { democratic: "party-democratic", republican: "party-republican", independent: "party-independent",
  other: "party-other", "": "party-none" };
const chartLabels = { democratic: "民主党", republican: "共和党", independent: "独立人士", other: "其他党派", "": "未确认党籍" };
const roleNames = { source: "信息源", cue: "引述动词", object: "宾语" };
const articles = new Map();
const downloadButtons = [...document.querySelectorAll("[data-format]")];
let availableModels = [];
let verified = false;
let busy = false;
let checking = false;
let fetching = false;
let serverKey = false;
let totalArticles = 0;
let batchMode = "";
let batchReport = null;
let lastSummary = null;
const timeZones = { eastern: "America/New_York", beijing: "Asia/Shanghai" };

function zoneLabel(mode) {
  return mode === "eastern" ? "美东" : "北京";
}

function zoneTime(publishedAt, mode) {
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: timeZones[mode], hour12: false, month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit",
  }).format(new Date(publishedAt));
}

function formatWhen(date, publishedAt) {
  const mode = $("timezone").value;
  const fallback = date || "";
  if (!publishedAt) return fallback;
  try {
    if (Number.isNaN(new Date(publishedAt).getTime())) return fallback;
    const eastern = zoneTime(publishedAt, "eastern");
    const beijing = zoneTime(publishedAt, "beijing");
    if (mode === "both") return `${eastern} 美东 / ${beijing} 北京`;
    return `${mode === "eastern" ? eastern : beijing} ${zoneLabel(mode)}`;
  } catch {
    return fallback;
  }
}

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
  const note = el("p", null, "helper fetch-note");
  note.hidden = !article.url;
  const text = el("textarea");
  text.name = "text";
  text.value = article.text || "";
  text.maxLength = 50000;
  text.placeholder = "在这里粘贴一篇英文新闻正文，或用上方的链接自动抓取";
  const counter = el("p", "0 字符", "helper char-count");
  const countChars = () => {
    counter.textContent = text.value.length.toLocaleString("zh-CN") + " 字符";
  };
  countChars();
  text.addEventListener("input", countChars);
  card.dataset.publishedAt = article.published_at || "";
  card.dataset.url = article.url || "";
  if (article.url) {
    note.append("来源：", link(article.title || article.url, article.url));
    if (article.chars) note.append(" · 抓取 " + article.chars.toLocaleString("zh-CN") + " 字符");
  }
  card.append(heading, note, fields, field("发布日期", date), field("英文正文", text), counter);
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
  const keyReady = serverKey || Boolean(keyInput.value.trim());
  $("key-field").hidden = serverKey;
  $("add").disabled = busy || cards.length >= maxArticles;
  $("fetch-url").disabled = busy || fetching;
  const chosenBatch = $("batch-results").querySelectorAll("input:checked").length;
  $("batch-search").disabled = busy || batchSearching;
  $("batch-keyword").disabled = busy || batchSearching;
  $("batch-count").disabled = busy || batchSearching;
  $("batch-run").disabled = busy || fetching || !chosenBatch;
  $("run").disabled = busy || checking || fetching || !verified || !hasText;
  const connectionLocked = busy || checking || fetching;
  baseInput.disabled = manualInput.disabled = modelInput.disabled = connectionLocked;
  keyInput.disabled = serverKey || connectionLocked;
  $("key-toggle").disabled = connectionLocked || serverKey || !keyInput.value;
  const endpoint = parsedAddress(baseInput.value);
  $("destination").hidden = !endpoint || !keyReady;
  $("destination").textContent = endpoint ? "连接至 " + endpoint.host : "";
  const manual = !$("manual-field").hidden;
  $("verify").textContent = checking ? "正在连接…" : manual ? "验证模型" : verified ? "重新连接" : "连接模型";
  $("verify").disabled = connectionLocked || !endpoint || !keyReady || (manual && !manualInput.value.trim());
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

function setFetchNote(card, data) {
  const note = card.querySelector(".fetch-note");
  note.hidden = false;
  note.replaceChildren("来源：", link(data.title || data.site || data.url, data.url),
    " · 抓取 " + Number(data.chars || 0).toLocaleString("zh-CN") + " 字符");
}

async function importUrl() {
  const raw = $("article-url").value.trim();
  if (!raw || fetching || busy) return;
  fetching = true;
  $("fetch-status").textContent = "正在抓取网页…";
  $("fetch-status").className = "helper fetch-status";
  updateForm();
  try {
    const data = await fetchJSON("/api/fetch", { url: raw });
    let card = [...$("inputs").children].find((item) => !item.querySelector("textarea").value.trim());
    if (!card) {
      addArticle();
      card = $("inputs").lastElementChild;
    }
    let text = data.text || "";
    let cut = false;
    if (text.length > 50000) {
      text = text.slice(0, 50000);
      cut = true;
    }
    card.querySelector("[name=title]").value = data.title || "";
    card.querySelector("[name=outlet]").value = data.outlet || "";
    card.querySelector("[name=date]").value = data.published || "";
    const area = card.querySelector("textarea");
    area.value = text;
    area.dispatchEvent(new Event("input"));
    card.dataset.publishedAt = data.published_at || "";
    card.dataset.url = data.url || raw;
    setFetchNote(card, data);
    $("article-url").value = "";
    $("fetch-status").textContent = `已抓取 ${Number(data.chars || 0).toLocaleString("zh-CN")} 字符` +
      (data.outlet ? ` · ${data.outlet}` : "") +
      (data.published ? ` · ${formatWhen(data.published, data.published_at)}` : "") +
      (cut ? " · 已截断至 50,000 字符" : "");
    $("fetch-status").className = "helper fetch-status good";
  } catch (error) {
    $("fetch-status").textContent = error.message;
    $("fetch-status").className = "helper fetch-status bad";
  } finally {
    fetching = false;
    updateForm();
  }
}

const batchItems = [];
let batchSearching = false;

function renderBatchResults() {
  const list = $("batch-results");
  list.hidden = !batchItems.length;
  list.replaceChildren(...batchItems.map((item, index) => {
    const row = el("li", null, "batch-item");
    const check = el("input");
    check.type = "checkbox";
    check.checked = item.analyzable !== false;
    check.disabled = item.analyzable === false;
    check.dataset.index = String(index);
    check.setAttribute("aria-label", "选择 " + (item.title || item.url));
    const body = el("div", null, "batch-copy");
    body.append(link(item.title || item.url, item.url),
      el("span", [item.outlet, formatWhen(item.date, item.published_at), item.analyzable === false ? "需在浏览器打开" : ""]
        .filter(Boolean).join(" · "), "meta"));
    row.append(check, body);
    return row;
  }));
  const chosen = [...list.querySelectorAll("input:checked")].length;
  $("batch-run").hidden = !batchItems.length;
  $("batch-run").disabled = busy || fetching || !chosen;
  $("batch-run").textContent = chosen ? `抓取并分析选中 ${chosen} 篇` : "抓取并分析选中文章";
  const toggle = $("batch-toggle");
  toggle.hidden = !batchItems.length;
  const expanded = list.classList.contains("expanded");
  toggle.textContent = expanded ? "收起列表" : `展开全部 ${batchItems.length} 条`;
  toggle.setAttribute("aria-expanded", String(expanded));
}

async function searchBatch() {
  const keyword = $("batch-keyword").value.trim();
  if (!keyword) {
    $("batch-status").textContent = "请先输入关键词。";
    $("batch-status").className = "helper fetch-status";
    return;
  }
  if (batchSearching || busy) return;
  batchSearching = true;
  updateForm();
  $("batch-status").className = "helper fetch-status";
  $("batch-status").textContent = "正在检索美国新闻…";
  try {
    const limit = encodeURIComponent($("batch-count").value);
    const data = await fetchJSON(`/api/news-search?keyword=${encodeURIComponent(keyword)}&limit=${limit}`);
    batchItems.splice(0, batchItems.length, ...data.items);
    $("batch-results").classList.remove("expanded");
    renderBatchResults();
    $("batch-status").textContent = data.items.length
      ? `找到 ${data.items.length} 条相关新闻（${data.source === "bing" ? "Bing" : "Google"}），勾选后抓取正文并分析。`
      : "没有找到相关新闻，换个关键词试试。";
    $("batch-status").className = "helper fetch-status" + (data.items.length ? " good" : "");
  } catch (error) {
    $("batch-status").textContent = error.message;
    $("batch-status").className = "helper fetch-status bad";
  } finally {
    batchSearching = false;
    renderBatchResults();
    updateForm();
  }
}

async function runBatch() {
  const boxes = [...$("batch-results").querySelectorAll("input:checked")];
  const picked = boxes.map((box) => batchItems[Number(box.dataset.index)]).filter(Boolean);
  if (!picked.length || busy || fetching || !verified) return;
  fetching = true;
  updateForm();
  startPending(`抓取正文 1/${picked.length}…`);
  let ok = 0;
  let failed = 0;
  for (const [index, item] of picked.entries()) {
    $("batch-status").textContent = `抓取正文 ${index + 1}/${picked.length} · ${item.outlet || item.title}`;
    $("batch-status").className = "helper fetch-status";
    updatePending($("batch-status").textContent, (index + 1) / picked.length * 0.3);
    try {
      const data = await fetchJSON("/api/fetch", { url: item.url });
      let text = data.text || "";
      if (text.length > 50000) text = text.slice(0, 50000);
      addArticle({ title: data.title || item.title, outlet: data.outlet || item.outlet,
        text, date: data.published || item.date, published_at: data.published_at || item.published_at,
        url: data.url || item.url, chars: data.chars });
      ok += 1;
    } catch {
      failed += 1;
    }
  }
  fetching = false;
  updateForm();
  $("batch-status").textContent = ok
    ? `已抓取 ${ok} 篇${failed ? `，${failed} 篇失败` : ""}，开始分析…`
    : "所选文章都没能抓取到正文，请换几篇试试。";
  $("batch-status").className = "helper fetch-status " + (ok ? "good" : "bad");
  if (ok) run(false);
  else stopPending();
}

function setBadge(state, message) {
  $("progress").textContent = message;
  $("state-dot").className = "state-dot" + (state ? " " + state : "");
}

let pendingTimer = 0;
let pendingStart = 0;

function formatDuration(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return String(minutes).padStart(2, "0") + ":" + String(seconds).padStart(2, "0");
}

function startPending(step) {
  const panel = $("pending-panel");
  if (!panel) return;
  panel.hidden = false;
  pendingStart = performance.now();
  $("pending-step").textContent = step || "准备中…";
  $("pending-timer").textContent = "00:00";
  $("pending-fill").style.width = "4%";
  clearInterval(pendingTimer);
  pendingTimer = setInterval(() => {
    $("pending-timer").textContent = formatDuration(Math.floor((performance.now() - pendingStart) / 1000));
  }, 500);
}

function updatePending(step, ratio) {
  if (!pendingStart) return;
  if (step) $("pending-step").textContent = step;
  if (typeof ratio === "number") {
    $("pending-fill").style.width = Math.max(4, Math.min(100, Math.round(ratio * 100))) + "%";
  }
}

function stopPending() {
  clearInterval(pendingTimer);
  pendingTimer = 0;
  pendingStart = 0;
  $("pending-panel").hidden = true;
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

function partyChip(affiliation) {
  const category = affiliation?.category || "";
  if (!category) return null;
  const chip = el("span", partyNames[category] || affiliation.party || category, "party-chip " + category);
  if (affiliation.cue) chip.title = "原文依据：" + affiliation.cue;
  return chip;
}

function quoteCard(article, quote) {
  const source = article.sources[quote.source];
  const affiliation = source.affiliation;
  const evidence = el("article", null, "evidence-item party-" + (affiliation.category || "none"));
  const heading = el("header", null, "evidence-header");
  heading.append(el("strong", article.outlet || "未注明媒体", "evidence-outlet"),
    el("span", [article.title, formatWhen(article.date, article.published_at)].filter(Boolean).join(" · "), "meta"));
  evidence.append(heading);
  for (const sentence of quote.sentences) evidence.append(markedSentence(sentence));
  if (quote.needs_alignment || !quote.sentences.length) {
    const missing = [];
    if (!quote.signals.length && quote.signal_basis !== "omitted") missing.push("引述动词");
    if (!quote.content.length) missing.push("宾语");
    evidence.append(el("p", missing.length ? `${missing.join("和")}未能对齐原文。` : "部分原文位置待核对。", "inline-error"));
  }
  const footer = el("div", null, "evidence-footer");
  if (typeNames[quote.type]) footer.append(el("span", typeNames[quote.type] + "引述", "meta"));
  const chip = partyChip(affiliation);
  if (chip) footer.append(chip);
  if (affiliation.status_label) footer.append(el("span", affiliation.status_label, "meta status-note"));
  if (affiliation.evidence_url) footer.append(link("党籍记录", affiliation.evidence_url));
  for (const [index, url] of (affiliation.references || []).entries()) footer.append(link("证据 " + (index + 1), url));
  evidence.append(footer);
  return evidence;
}

function sourceEvidence(group, isOpen) {
  const details = el("details", null, "source-group" + (group.category ? " party-" + group.category : ""));
  details.dataset.sourceKey = group.key;
  details.open = isOpen;
  const summary = el("summary");
  const caption = el("span", null, "source-heading");
  const label = group.name === "UNKNOWN" ? "身份未披露" : group.name;
  const statuses = Object.entries(group.updates).map(([name, value]) => name + " " + value + " 条");
  if (group.category) caption.append(el("span", partyNames[group.category] || "", "party-chip " + group.category));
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
  renderSources(data.sources);
}

function renderSources(groups) {
  const container = $("sources");
  if (!groups.length) {
    container.replaceChildren(el("p", "本批引述尚无可显示的信源。", "empty"));
    return;
  }
  const sectionState = new Map([...container.querySelectorAll(".party-section")]
    .map((item) => [item.dataset.partyKey, item.open]));
  const current = [...container.querySelectorAll(".source-group")];
  const expanded = new Map(current.map((item) => [item.dataset.sourceKey, item.open]));
  const matchingOpen = groups.some((group) => expanded.get(group.key));
  const defaultOpenKey = matchingOpen ? null : groups[0].key;
  const buckets = new Map(partyOrder.map((key) => [key, []]));
  for (const group of groups) {
    const key = Object.hasOwn(sectionLabels, group.category || "") ? (group.category || "") : "";
    buckets.get(key).push(group);
  }
  const sections = [];
  for (const key of partyOrder) {
    const members = buckets.get(key);
    if (!members.length) continue;
    const section = el("details", null, "party-section " + sectionClasses[key]);
    section.dataset.partyKey = key;
    section.open = sectionState.get(key) ?? true;
    const heading = el("summary", null, "party-heading");
    const quoteTotal = members.reduce((total, group) => total + group.quotes, 0);
    heading.append(el("span", sectionLabels[key], "party-chip " + (key || "unconfirmed")),
      el("span", members.length + " 人 · " + quoteTotal + " 条引述", "meta"));
    const list = el("div", null, "party-list");
    for (const group of members) {
      list.append(sourceEvidence(group, expanded.get(group.key) ?? group.key === defaultOpenKey));
    }
    section.append(heading, list);
    sections.push(section);
  }
  container.replaceChildren(...sections);
}

function sourceCategory(article, quote) {
  const category = article.sources?.[quote.source]?.affiliation?.category;
  return Object.hasOwn(sectionLabels, category || "") ? (category || "") : "";
}

function outletRows() {
  const outlets = new Map();
  for (const article of articles.values()) {
    const name = article.outlet || "未注明媒体";
    let entry = outlets.get(name);
    if (!entry) {
      entry = { name, total: 0, counts: new Map(partyOrder.map((key) => [key, 0])) };
      outlets.set(name, entry);
    }
    for (const quote of article.quotes || []) {
      const key = sourceCategory(article, quote);
      entry.total += 1;
      entry.counts.set(key, entry.counts.get(key) + 1);
    }
  }
  return [...outlets.values()].filter((entry) => entry.total > 0)
    .sort((a, b) => b.total - a.total).slice(0, 8);
}

function renderPartyChart(summary) {
  const block = $("chart-party-block");
  const rows = (summary.distribution || []).filter((party) => party.key !== "unconfirmed" && party.count > 0);
  block.hidden = !summary.tagged_quotes || !rows.length;
  if (block.hidden) {
    $("party-chart").replaceChildren();
    return;
  }
  const max = Math.max(...rows.map((party) => party.count));
  $("party-chart").replaceChildren(...rows.map((party) => {
    const row = el("div", null, "chart-row");
    const track = el("span", null, "chart-track");
    const fill = el("span", null, "chart-fill " + party.key);
    fill.style.width = Math.max(6, Math.round((party.count / max) * 100)) + "%";
    track.append(fill);
    row.append(el("span", party.label, "chart-label"), track,
      el("strong", party.count + " 条 · " + percent(party.all_share), "chart-value"));
    return row;
  }));
}

function renderOutletChart() {
  const block = $("chart-outlet-block");
  const rows = outletRows();
  block.hidden = !rows.length;
  if (!rows.length) {
    $("outlet-chart").replaceChildren();
    $("outlet-legend").replaceChildren();
    return;
  }
  $("outlet-chart").replaceChildren(...rows.map((entry) => {
    const line = el("div", null, "outlet-row");
    const name = el("span", entry.name, "outlet-name");
    name.title = entry.name;
    const track = el("span", null, "outlet-track");
    for (const key of partyOrder) {
      const count = entry.counts.get(key);
      if (!count) continue;
      const segment = el("span", null, "outlet-seg " + (key || "unconfirmed"));
      segment.style.width = Math.max(2, (count / entry.total) * 100) + "%";
      segment.title = chartLabels[key] + " " + count + " 条";
      track.append(segment);
    }
    line.append(name, track, el("strong", entry.total + " 条", "outlet-total"));
    return line;
  }));
  $("outlet-legend").replaceChildren(...partyOrder.map((key) => {
    const item = el("span", null, "chart-legend-item");
    item.append(el("span", null, "legend-swatch " + (key || "unconfirmed")), document.createTextNode(chartLabels[key]));
    return item;
  }));
}

function renderSourceChart(summary) {
  const block = $("chart-source-block");
  const rows = (summary.sources || []).slice(0, 8);
  block.hidden = !rows.length;
  if (!rows.length) {
    $("source-chart").replaceChildren();
    return;
  }
  const max = Math.max(1, ...rows.map((group) => group.quotes));
  $("source-chart").replaceChildren(...rows.map((group) => {
    const row = el("div", null, "chart-row source-chart-row");
    const track = el("span", null, "chart-track");
    const fill = el("span", null, "chart-fill " + (group.category || "unconfirmed"));
    fill.style.width = Math.max(6, Math.round((group.quotes / max) * 100)) + "%";
    track.append(fill);
    const chip = group.category
      ? el("span", partyNames[group.category] || group.category, "party-chip " + group.category)
      : el("span", "未确认", "party-chip unconfirmed");
    row.append(el("span", group.name === "UNKNOWN" ? "身份未披露" : group.name, "chart-label"),
      track, el("strong", group.quotes + " 条", "chart-value"), chip);
    return row;
  }));
}

function renderChart(summary) {
  const panel = $("chart-panel");
  if (!summary || !summary.total_quotes) {
    panel.hidden = true;
    return;
  }
  $("chart-base").textContent = `已确认党籍 ${summary.tagged_quotes} 条 · 共 ${summary.total_quotes} 条引述`;
  renderPartyChart(summary);
  renderOutletChart();
  renderSourceChart(summary);
  panel.hidden = $("chart-party-block").hidden && $("chart-outlet-block").hidden
    && $("chart-source-block").hidden;
}

function renderIssues() {
  const failures = [...articles.values()].filter((article) => article.error);
  $("batch-issues").hidden = !failures.length;
  $("batch-issues").replaceChildren(...failures.map((article) =>
    el("li", [article.outlet, article.title, article.error].filter(Boolean).join(" · "))));
}

function handle(message) {
  if (message.summary) lastSummary = message.summary;
  if (message.event === "start") {
    articles.clear();
    batchReport = null;
    batchMode = message.mode;
    totalArticles = message.total;
    $("chart-panel").hidden = true;
    $("demo-note").hidden = message.mode !== "demo";
    $("disclaimer").textContent = message.disclaimer;
    $("report-meta").textContent = message.model + " · " + new Date(message.generated_at).toLocaleString("zh-CN");
    renderIssues();
    renderSummary(message.summary);
    updatePending(`正在分析 ${message.total} 篇文章…`, 0.35);
  } else if (message.event === "progress") {
    const phase = message.stage === "extracting" ? "正在提取引述" :
      (batchMode === "demo" ? "正在加载示例党籍" : "正在查询 Wikidata");
    setBadge("running", [phase, message.title].filter(Boolean).join(" · "));
    updatePending([phase, message.title].filter(Boolean).join(" · "),
      0.35 + 0.6 * articles.size / Math.max(1, totalArticles));
  } else if (message.event === "article") {
    articles.set(message.article.id, message.article);
    renderIssues();
    renderSummary(message.summary);
    updatePending(null, 0.35 + 0.6 * articles.size / Math.max(1, totalArticles));
  } else if (message.event === "source") {
    const article = articles.get(message.article_id);
    article.sources[message.source.id] = message.source;
    renderSummary(message.summary);
  } else if (message.event === "done") {
    batchReport = message.report;
    renderSummary(message.summary);
    renderChart(message.summary);
    const failed = message.summary.failed;
    stopPending();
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
    published_at: card.dataset.publishedAt || "",
  })).filter((item) => item.text.trim());
  const payload = demo ? { mode: "demo" } : { mode: "live", ...connectionPayload(selectedModel()), articles: items };
  const limit = Number($("max-tokens").value);
  if (!demo && limit >= 256 && limit <= 8192) payload.max_tokens = Math.round(limit);
  setDownloads(false);
  $("form-error").textContent = "";
  setBusy(true);
  if ($("pending-panel").hidden) startPending(demo ? "正在加载离线样例…" : "正在提交分析…");
  setBadge("running", "正在提交分析…");
  try {
    const response = await fetch("/api/analyze", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    await readEvents(response);
  } catch (error) {
    stopPending();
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
$("fetch-url").addEventListener("click", importUrl);
$("article-url").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.isComposing) {
    event.preventDefault();
    importUrl();
  }
});
$("timezone").addEventListener("change", () => {
  if (lastSummary && articles.size) renderSummary(lastSummary);
  if (batchItems.length) renderBatchResults();
});
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !$("run").disabled) {
    event.preventDefault();
    run(false);
  }
});
$("files").addEventListener("change", importFiles);
$("sample").addEventListener("click", fillSample);
$("batch-search").addEventListener("click", searchBatch);
$("batch-run").addEventListener("click", runBatch);
$("batch-results").addEventListener("change", renderBatchResults);
$("batch-toggle").addEventListener("click", () => {
  $("batch-results").classList.toggle("expanded");
  renderBatchResults();
});
$("batch-keyword").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.isComposing) {
    event.preventDefault();
    searchBatch();
  }
});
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
  if (Number(data.max_tokens) >= 256) $("max-tokens").value = Number(data.max_tokens);
  if (data.server_key) {
    serverKey = true;
    keyInput.value = "";
    $("connection-intro").textContent = "本站已配置服务端密钥：密钥不经过浏览器，填好地址即可连接。";
    connection("服务端密钥已就绪，请连接模型。", "manual");
  }
  updateForm();
}).catch(() => {});

const wikiBadge = $("wiki-health");
async function checkWikidata() {
  wikiBadge.dataset.state = "working";
  wikiBadge.textContent = "Wikidata 检测中";
  wikiBadge.title = "";
  try {
    const data = await fetchJSON("/api/wikidata-health");
    if (data.ok) {
      wikiBadge.dataset.state = "good";
      wikiBadge.textContent = `Wikidata 可用 · ${data.latency_ms} ms`;
      wikiBadge.title = data.proxied ? "已通过代理连接 Wikidata" : "已直连 Wikidata";
    } else {
      wikiBadge.dataset.state = "bad";
      wikiBadge.textContent = data.status === "timeout" ? "Wikidata 超时" : "Wikidata 不可用";
      wikiBadge.title = data.hint || data.detail || "";
    }
  } catch {
    wikiBadge.dataset.state = "bad";
    wikiBadge.textContent = "Wikidata 检测失败";
  }
}
$("wiki-check").addEventListener("click", checkWikidata);
checkWikidata();
