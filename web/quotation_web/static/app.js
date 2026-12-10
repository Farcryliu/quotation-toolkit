"use strict";

const $ = (id) => document.getElementById(id);
const form = $("input-form");
const articleTabs = [...$("article-tabs").querySelectorAll('[role="tab"]')];
const keyInput = $("key");
const baseInput = $("base-url");
const modelInput = $("model");
const manualInput = $("model-id");
const maxArticles = 40;
const maxUploadArticles = 1000;

/* ---------------- i18n ---------------- */

const I18N = {
  zh: {
    "app.title": "搜信源 · 美国新闻引述与信源分析",
    "brand.name": "搜信源",
    "brand.sub": "美国新闻引述与信源分析",
    "lang.enLabel": "EN",
    "lang.zhLabel": "中文",
    "lang.toEn": "切换到英文",
    "lang.toZh": "切换到中文",
    "lang.toEnAria": "切换到英文",
    "lang.toZhAria": "切换到中文",
    "hero.title": "谁在新闻中发声？",
    "hero.sub": "提取美国英文新闻中的引述，查看原文、信源和可查证的党籍。",
    "actions.demo": "运行离线样例",
    "actions.wikiCheck": "重测信源库",
    "actions.run": "提取引述",
    "aria.searchKeyword": "搜索关键词",
    "aria.newsLink": "新闻链接",
    "model.title": "模型连接",
    "model.intro": "支持 OpenAI 兼容的聊天补全接口。",
    "model.apiUrl": "API 地址",
    "model.addressHelp": "可粘贴 Base URL 或完整的 /chat/completions 地址。OpenCode Go 请用 https://opencode.ai/inference/go/openai/v1",
    "model.apiKey": "API Key",
    "model.keyPlaceholder": "粘贴 API Key",
    "model.keyNote": "密钥只保存在本页内存，刷新即清除；不会写入日志或磁盘，也不会发给所选模型服务以外的任何地方。",
    "model.availableModels": "可用模型",
    "model.modelId": "模型 ID",
    "model.modelIdPlaceholder": "填入服务商提供的模型 ID",
    "model.advanced": "高级设置",
    "model.maxTokens": "单次输出上限（tokens）",
    "model.maxTokensHelp": "不要超过模型上下文与账户限额。界面默认 2048，长文或多篇时再调大。",
    "model.connect": "连接模型",
    "model.verify": "验证模型",
    "model.reconnect": "重新连接",
    "model.connecting": "正在连接…",
    "model.chooseModel": "选择一个可用模型",
    "model.destination": "连接至 {host}",
    "key.show": "显示",
    "key.hide": "隐藏",
    "key.showAria": "显示 API Key",
    "key.hideAria": "隐藏 API Key",
    "fetch.fetching": "正在抓取网页…",
    "fetch.done": "已抓取 {n} 字符",
    "fetch.truncated": "已截断至 50,000 字符",
    "badge.none": "未连接",
    "badge.connected": "已连接",
    "badge.failed": "连接失败",
    "badge.invalid": "检查地址",
    "badge.working": "连接中",
    "badge.manual": "待验证模型",
    "badge.select": "待选择模型",
    "conn.verifyingModel": "正在验证模型…",
    "conn.readingModels": "正在读取模型列表…",
    "conn.manualHint": "此接口未返回模型列表。填写服务商提供的模型 ID 后验证。",
    "conn.selectModel": "请选择用于提取引述的模型。",
    "conn.serverKeyReady": "服务端密钥已就绪，请连接模型。",
    "conn.badAddress": "请填写有效的 HTTPS 地址，或使用内网 IP 的 HTTP 地址。",
    "conn.serverKeyIntro": "本站已配置服务端密钥：密钥不经过浏览器，填好地址即可连接。",
    "batch.title": "关键词批量检索",
    "batch.meta": "美国新闻 · Bing + Google",
    "batch.linkHint": "标题都是链接：点一下就能前往原文网页查阅。",
    "batch.clear": "清空",
    "batch.search": "检索",
    "batch.placeholder": "英文关键词，如 tariff、Senate vote",
    "batch.count6": "6 条",
    "batch.count10": "10 条",
    "batch.count15": "15 条",
    "batch.resultCount": "结果数量",
    "batch.selectAria": "选择 {title}",
    "batch.needsBrowser": "需在浏览器打开",
    "batch.runChosen": "添加选中的 {n} 篇",
    "batch.runDefault": "添加选中文章",
    "batch.collapse": "收起列表",
    "batch.expand": "展开全部 {n} 条",
    "batch.emptyKeyword": "请先输入关键词。",
    "batch.searching": "正在检索美国新闻…",
    "batch.found": "找到 {n} 条相关新闻（{engine}，按媒体重要性排序）。",
    "batch.noResults": "没有找到相关新闻，换个关键词试试。",
    "batch.fetchStatus": "抓取正文 {index}/{total} · {title}",
    "batch.fetchDone": "已添加 {n} 篇{failed}，可在下面确认正文。",
    "batch.fetchFailedSuffix": "，{n} 篇失败",
    "batch.fetchFailed": "所选文章都没能抓取到正文，请换几篇试试。",
    "articles.title": "文章",
    "articles.tabText": "文本",
    "articles.tabFiles": "文件上传",
    "articles.tabSearch": "搜索",
    "articles.uploadNote": "上传文件后，点「提取引述」开始分析。",
    "upload.ready": "上传成功 · {n} 篇待分析",
    "upload.untitled": "未命名文章",
    "upload.more": "还有 {n} 篇…",
    "upload.replace": "更换文件",
    "upload.clear": "清除文件",
    "upload.articleLimit": "每批最多可分析 {n} 篇文章。",
    "upload.mixed": "上传 {files} 篇 · 文本区 {text} 篇",
    "upload.queued": "已上传 {n} 篇待分析",
    "articles.sample": "填入示例",
    "articles.import": "导入文件",
    "import.chooseFiles": "选择文件",
    "import.noFiles": "未选择文件",
    "import.close": "关闭",
    "import.formatsLabel": "支持格式",
    "import.requiredLabel": "必填字段",
    "import.requiredFields": "CSV 和 JSON 必须用 text 提供正文。",
    "import.optionalLabel": "可选字段",
    "import.optionalFields": "title（标题）、outlet（媒体）、date（YYYY-MM-DD）。",
    "import.paste": "批量粘贴",
    "import.pasteLabel": "粘贴文本",
    "import.pastePlaceholder": "粘贴一篇或多篇文章",
    "import.splitHelp": "粘贴、TXT 和 Markdown 可用独占一行的 ---ARTICLE--- 分篇。每篇可用 # 标题 或 标题：… 指定标题。",
    "import.preview": "预览文章",
    "import.parsing": "正在读取并拆分文章…",
    "import.ready": "已导入 {n} 篇，可在下面检查和编辑标题与正文。",
    "import.empty": "请选择文件或粘贴正文。",
    "import.invalid": "导入格式有误。",
    "import.size": "本次导入最多 64 MB。",
    "import.extension": "{name} 的文件格式不受支持。",
    "import.noArticles": "{name} 中没有文章。",
    "import.csvHeader": "{name} 需要带有 text 列的 CSV 表头，各列名须非空且唯一。",
    "import.csvRow": "{name} 的第 {row} 条数据与表头的列数不一致。",
    "import.csvSyntax": "{name} 第 {line} 行附近的 CSV 格式有误。",
    "import.jsonSyntax": "{name} 不是有效的 JSON。",
    "import.jsonRows": "{name} 需要包含一篇文章对象、文章数组或带 articles 数组的对象。",
    "import.textRequired": "{name} 的第 {row} 篇须提供非空的正文 text。",
    "import.fieldType": "{name} 的第 {row} 篇的 {field} 必须为字符串。",
    "import.date": "{name} 的第 {row} 篇发布日期须符合 YYYY-MM-DD。",
    "import.timestamp": "{name} 的第 {row} 篇的 published_at 须为 ISO 8601 时间。",
    "import.textTooLong": "{name} 的第 {row} 篇正文超过 50,000 个字符。",
    "articles.urlPlaceholder": "粘贴新闻链接，自动抓取标题、媒体、日期和正文",
    "articles.fetch": "抓取",
    "articles.add": "＋ 添加文章",
    "field.optional": "可选",
    "field.title": "标题",
    "field.outlet": "媒体 / 出处",
    "field.date": "发布日期",
    "field.datePlaceholder": "YYYY-MM-DD",
    "field.text": "英文正文",
    "article.number": "文章 {n}",
    "article.removeAria": "移除文章 {n}",
    "article.placeholder": "在这里粘贴一篇英文新闻的正文",
    "action.remove": "移除",
    "chars.count": "{n} 字符",
    "source.label": "来源：",
    "fetchNote.chars": " · 抓取 {n} 字符",
    "tz.label": "时间显示",
    "tz.both": "美东 + 北京",
    "tz.eastern": "美国东部",
    "tz.beijing": "北京时间",
    "tz.easternShort": "美东",
    "tz.beijingShort": "北京",
    "state.waiting": "等待分析",
    "results.title": "分析结果",
    "pending.title": "正在分析文章…",
    "pending.preparing": "准备中",
    "pending.loadingDemo": "正在加载离线样例…",
    "pending.submitting": "正在提交分析…",
    "pending.progress": "正在分析 {n} 篇文章…",
    "badge.submitting": "正在提交分析…",
    "badge.finished": "本批分析完成",
    "badge.finishedFailed": "处理结束 · {n} 篇失败",
    "progress.extracting": "正在提取引述",
    "progress.demoAffiliations": "正在加载示例党籍",
    "progress.wikidata": "正在查询 Wikidata",
    "status.withTitle": "{phase} · {title}",
    "report.title": "引述与信源报告",
    "report.demoNote": "离线样例使用示意文本和预置的 Wikidata 记录，未调用模型或外部 API。",
    "report.articles": "已处理文章",
    "report.quotes": "引述总数",
    "report.sources": "信源分组",
    "report.coverage": "党籍匹配覆盖率",
    "report.disclaimer": "党籍标签仅代表外部 API 返回的公开资料及其自动匹配结果，未经人工核验，请人工验证。",
    "dist.title": "引述信源的党派分布",
    "dist.colParty": "党籍",
    "dist.colQuotes": "引述数",
    "dist.colTagged": "占已确认党籍",
    "dist.colAll": "占全部引述",
    "dist.matched": "已匹配 {tagged} / {total} 条引述",
    "dist.empty": "运行分析后显示党籍分布。",
    "report.unconfirmedItem": "{label} {n} 条",
    "chart.title": "批量对比图",
    "chart.partyTitle": "① 党派引述数量 / 占比",
    "chart.outletTitle": "② 按媒体分布",
    "chart.sourceTitle": "③ 信源人物 Top 8",
    "chart.helper": "① 仅统计已确认党籍的引述；② 中灰色段与 ③ 的灰色胶囊代表未确认党籍。",
    "chart.legendAria": "党派图例",
    "chart.base": "已确认党籍 {tagged} 条 · 共 {total} 条引述",
    "chart.partyValue": "{n} 条 · {pct}",
    "chart.outletTotal": "{n} 条",
    "chart.segTitle": "{party} {n} 条",
    "chart.sourceValue": "{n} 条",
    "sources.title": "信源汇总",
    "sources.sorted": "按引述数排序",
    "sources.legendSource": "信息源",
    "sources.legendCue": "引述动词",
    "sources.legendObject": "宾语",
    "sources.emptyInitial": "运行分析后显示信源和原文。",
    "sources.emptyReport": "本批引述尚无可显示的信源。",
    "sources.emptyOutlet": "这个媒体范围内暂无可显示的信源。",
    "party.headingParts": "{people} · {quotes}",
    "party.peopleOne": "1 人",
    "party.peopleMany": "{n} 人",
    "party.quoteOne": "1 条引述",
    "party.quoteMany": "{n} 条引述",
    "party.democratic": "民主党",
    "party.republican": "共和党",
    "party.independent": "独立人士",
    "party.other": "其他党派",
    "party.none": "未确认党籍",
    "chip.unconfirmed": "未确认",
    "source.undisclosed": "身份未披露",
    "source.articlesCount": "{n} 篇文章",
    "source.status": "{label} {n} 条",
    "source.statedParty": "{party}（原文标注）",
    "source.cueTitle": "原文依据：{cue}",
    "source.wikidataLink": "Wikidata 信源条目",
    "outlet.unknown": "未注明媒体",
    "outlet.filter": "按媒体查看",
    "outlet.all": "全部媒体",
    "outlet.oneArticle": "1 篇文章",
    "quote.direct": "直接",
    "quote.indirect": "间接",
    "quote.mixed": "混合",
    "quote.suffix": "引述",
    "quote.typeSuffix": "引述",
    "quote.alignMissing": "{list}未能对齐原文。",
    "quote.pendingReview": "部分原文位置待核对。",
    "join.and": "和",
    "role.source": "信息源",
    "role.cue": "引述动词",
    "role.object": "宾语",
    "link.affiliation": "党籍记录",
    "link.evidence": "证据 {n}",
    "download.title": "下载处理结果",
    "download.default": "分析结束后可下载。",
    "download.ready": "{n} 条引述可下载。",
    "download.htmlOnly": "可下载已显示的 HTML。",
    "download.csv": "CSV 数据表",
    "download.json": "JSON 数据",
    "download.html": "HTML 报告",
    "download.enrichedHelp": "导入的原始字段及新增的分析列，一篇文章一行。",
    "download.enrichedCsv": "增强版 CSV",
    "download.enrichedJson": "增强版 JSON",
    "wiki.checking": "Wikidata 检测中",
    "wiki.available": "Wikidata 可用 · {ms} ms",
    "wiki.timeout": "Wikidata 超时",
    "wiki.down": "Wikidata 不可用",
    "wiki.checkFailed": "Wikidata 检测失败",
    "wiki.proxyTitle": "已通过代理连接 Wikidata",
    "wiki.directTitle": "已直连 Wikidata",
    "error.server": "服务器请求失败。",
    "error.analyze": "分析请求失败。",
    "error.noStream": "浏览器无法读取分析进度。",
    "error.interrupted": "连接中断，页面保留已经返回的分析结果。",
    "error.reportStyles": "无法读取报告样式。",
    "error.tooMany": "每批最多 40 篇文章。",
    "error.cannotRead": "无法以 UTF-8 读取 {name}。",
    "status.confirmed": "已确认",
    "status.conflict": "范围冲突",
    "status.ambiguous": "同名待确认",
    "status.identity": "身份待确认",
    "status.stated": "文章已述",
    "status.absent": "无对应记录",
    "status.unmatched": "未匹配",
    "status.unidentified": "未识别",
    "status.undated": "党籍时间待确认",
    "status.notApplicable": "机构或其他非个人信源",
    "status.anonymous": "身份未披露",
    "status.unavailable": "Wikidata 暂不可用",
    "status.pending": "正在查询",
    "status.unverifiedAnchor": "原文信源定位待确认",
    "status.timeout": "Wikidata 连接超时",
    "status.ratelimited": "Wikidata 请求被限流"
  },
  en: {
    "app.title": "NewsQuote · US News Quotations & Source Analysis",
    "brand.name": "NewsQuote",
    "brand.sub": "US news quotations & source analysis",
    "lang.enLabel": "EN",
    "lang.zhLabel": "中文",
    "lang.toEn": "Switch to English",
    "lang.toZh": "切换到中文",
    "lang.toEnAria": "Switch to English",
    "lang.toZhAria": "Switch to Chinese",
    "hero.title": "Who gets to speak in the news?",
    "hero.sub": "Extract quotations from US English-language news and review their sources and verifiable party affiliations.",
    "actions.demo": "Run offline sample",
    "actions.wikiCheck": "Recheck source directory",
    "actions.run": "Extract quotations",
    "aria.searchKeyword": "Search keyword",
    "aria.newsLink": "News link",
    "model.title": "Model connection",
    "model.intro": "Works with OpenAI-compatible chat completion endpoints.",
    "model.apiUrl": "API endpoint",
    "model.addressHelp": "Paste a base URL or a full /chat/completions URL. For OpenCode Go use https://opencode.ai/inference/go/openai/v1",
    "model.apiKey": "API key",
    "model.keyPlaceholder": "Paste API key",
    "model.keyNote": "The key stays in this page's memory and is cleared on refresh. It is never written to logs or disk, and never sent anywhere except the model service you choose.",
    "model.availableModels": "Available models",
    "model.modelId": "Model ID",
    "model.modelIdPlaceholder": "Enter the model ID from your provider",
    "model.advanced": "Advanced settings",
    "model.maxTokens": "Max output per request (tokens)",
    "model.maxTokensHelp": "Stay within the model's context window and your account limit. The interface defaults to 2048; raise it for long articles or many at once.",
    "model.connect": "Connect model",
    "model.verify": "Verify model",
    "model.reconnect": "Reconnect",
    "model.connecting": "Connecting…",
    "model.chooseModel": "Choose an available model",
    "model.destination": "Connecting to {host}",
    "key.show": "Show",
    "key.hide": "Hide",
    "key.showAria": "Show API key",
    "key.hideAria": "Hide API key",
    "fetch.fetching": "Fetching the page…",
    "fetch.done": "{n} characters fetched",
    "fetch.truncated": "truncated to 50,000 characters",
    "badge.none": "Not connected",
    "badge.connected": "Connected",
    "badge.failed": "Connection failed",
    "badge.invalid": "Check the address",
    "badge.working": "Connecting",
    "badge.manual": "Model to verify",
    "badge.select": "Select a model",
    "conn.verifyingModel": "Verifying model…",
    "conn.readingModels": "Loading the model list…",
    "conn.manualHint": "This endpoint returned no model list. Enter the model ID from your provider, then verify.",
    "conn.selectModel": "Select the model to use for extraction.",
    "conn.serverKeyReady": "Server key is configured. Connect the model.",
    "conn.badAddress": "Enter a valid HTTPS URL, or an HTTP URL on a private network.",
    "conn.serverKeyIntro": "This site uses a server-side key: it never reaches the browser—just enter the endpoint and connect.",
    "batch.title": "Batch keyword search",
    "batch.meta": "US news · Bing + Google",
    "batch.linkHint": "Every title is a link — click one to read the original article.",
    "batch.clear": "Clear",
    "batch.search": "Search",
    "batch.placeholder": "English keywords, e.g. tariff, Senate vote",
    "batch.count6": "6 results",
    "batch.count10": "10 results",
    "batch.count15": "15 results",
    "batch.resultCount": "Number of results",
    "batch.selectAria": "Select {title}",
    "batch.needsBrowser": "Open in browser to read",
    "batch.runChosen": "Add selected ({n})",
    "batch.runDefault": "Add selected articles",
    "batch.collapse": "Collapse list",
    "batch.expand": "Show all {n}",
    "batch.emptyKeyword": "Enter a keyword first.",
    "batch.searching": "Searching US news…",
    "batch.found": "Found {n} related stories ({engine}), ranked by outlet importance.",
    "batch.noResults": "No related stories found—try another keyword.",
    "batch.fetchStatus": "Fetching article {index}/{total} · {title}",
    "batch.fetchDone": "Added to the editor ({n}{failed}). Review the articles below.",
    "batch.fetchFailedSuffix": "; {n} failed",
    "batch.fetchFailed": "None of the selected articles could be fetched—try a few others.",
    "articles.title": "Articles",
    "articles.tabText": "Text",
    "articles.tabFiles": "Upload files",
    "articles.tabSearch": "Search",
    "articles.uploadNote": "Upload your files, then select Extract quotations.",
    "upload.ready": "Upload complete · {n} ready for analysis",
    "upload.untitled": "Untitled article",
    "upload.more": "{n} more…",
    "upload.replace": "Replace files",
    "upload.clear": "Clear files",
    "upload.articleLimit": "A batch can contain up to {n} articles.",
    "upload.mixed": "From files {files} · From text editor {text}",
    "upload.queued": "Ready from uploaded files ({n})",
    "articles.sample": "Fill with sample",
    "articles.import": "Import files",
    "import.chooseFiles": "Choose files",
    "import.noFiles": "No files selected",
    "import.close": "Close",
    "import.formatsLabel": "Supported formats",
    "import.requiredLabel": "Required",
    "import.requiredFields": "For CSV and JSON, use text for the article body.",
    "import.optionalLabel": "Optional",
    "import.optionalFields": "title, outlet and date (YYYY-MM-DD)",
    "import.paste": "Paste a batch",
    "import.pasteLabel": "Pasted articles",
    "import.pastePlaceholder": "Paste one or more articles",
    "import.splitHelp": "In pasted text, TXT and Markdown, use ---ARTICLE--- on its own line to separate articles. Start with # Title or Title: … to set a title.",
    "import.preview": "Preview articles",
    "import.parsing": "Reading and splitting articles…",
    "import.ready": "Import complete ({n}). Review the titles and text below.",
    "import.empty": "Select files or paste article text.",
    "import.invalid": "This import request is invalid.",
    "import.size": "The import is limited to 64 MB.",
    "import.extension": "The file format of {name} is unsupported.",
    "import.noArticles": "No articles were found in {name}.",
    "import.csvHeader": "{name} needs a CSV header with a text column and unique, nonempty column names.",
    "import.csvRow": "Record {row} in {name} has a different number of fields from the header.",
    "import.csvSyntax": "Invalid CSV near line {line} in {name}.",
    "import.jsonSyntax": "{name} is not valid JSON.",
    "import.jsonRows": "{name} needs an article object, an array of articles or an object with an articles array.",
    "import.textRequired": "Article {row} in {name} needs nonempty text.",
    "import.fieldType": "The {field} field of article {row} in {name} must be a string.",
    "import.date": "The date of article {row} in {name} must use YYYY-MM-DD.",
    "import.timestamp": "The published_at field of article {row} in {name} must use ISO 8601.",
    "import.textTooLong": "Article {row} in {name} exceeds 50,000 characters.",
    "articles.urlPlaceholder": "Paste a news link to fetch the title, outlet, date and body automatically",
    "articles.fetch": "Fetch",
    "articles.add": "＋ Add article",
    "field.optional": "Optional",
    "field.title": "Title",
    "field.outlet": "Outlet / publication",
    "field.date": "Publication date",
    "field.datePlaceholder": "YYYY-MM-DD",
    "field.text": "Article text",
    "article.number": "Article {n}",
    "article.removeAria": "Remove article {n}",
    "article.placeholder": "Paste the body of an English news article",
    "action.remove": "Remove",
    "chars.count": "{n} characters",
    "source.label": "Source: ",
    "fetchNote.chars": " · {n} characters fetched",
    "tz.label": "Times shown",
    "tz.both": "US Eastern + Beijing",
    "tz.eastern": "US Eastern",
    "tz.beijing": "Beijing time",
    "tz.easternShort": "ET",
    "tz.beijingShort": "Beijing",
    "state.waiting": "Waiting to start",
    "results.title": "Analysis results",
    "pending.title": "Analyzing articles…",
    "pending.preparing": "Preparing",
    "pending.loadingDemo": "Loading the offline sample…",
    "pending.submitting": "Submitting for analysis…",
    "pending.progress": "Analyzing {n} articles…",
    "badge.submitting": "Submitting for analysis…",
    "badge.finished": "Batch complete",
    "badge.finishedFailed": "Finished · {n} failed",
    "progress.extracting": "Extracting quotations",
    "progress.demoAffiliations": "Loading sample affiliations",
    "progress.wikidata": "Querying Wikidata",
    "status.withTitle": "{phase}: {title}",
    "report.title": "Quotations & Sources Report",
    "report.demoNote": "The offline sample uses illustrative text and preloaded Wikidata records. No model or external API was called.",
    "report.articles": "Articles processed",
    "report.quotes": "Quotations",
    "report.sources": "Source groups",
    "report.coverage": "Affiliation coverage",
    "report.disclaimer": "Affiliation labels reflect public records returned by external APIs and automated matching. They are not human-verified—please confirm before citing.",
    "dist.title": "Party distribution of quoted sources",
    "dist.colParty": "Party",
    "dist.colQuotes": "Quotations",
    "dist.colTagged": "Share of confirmed",
    "dist.colAll": "Share of all",
    "dist.matched": "{tagged} of {total} quotations matched",
    "dist.empty": "Party distribution appears after analysis.",
    "report.unconfirmedItem": "{label}: {n}",
    "chart.title": "Batch comparison charts",
    "chart.partyTitle": "① Quotations by party",
    "chart.outletTitle": "② Distribution by outlet",
    "chart.sourceTitle": "③ Top 8 sources",
    "chart.helper": "① Counts only quotations with a confirmed affiliation; ② medium-gray segments and ③ gray chips mark unconfirmed affiliations.",
    "chart.legendAria": "Party legend",
    "chart.base": "{tagged} with confirmed affiliation · {total} quotations",
    "chart.partyValue": "{n} · {pct}",
    "chart.outletTotal": "{n}",
    "chart.segTitle": "{party}: {n}",
    "chart.sourceValue": "{n}",
    "sources.title": "Source summary",
    "sources.sorted": "Sorted by quotation count",
    "sources.legendSource": "Source",
    "sources.legendCue": "Reporting verb",
    "sources.legendObject": "Object",
    "sources.emptyInitial": "Sources and source text appear after analysis.",
    "sources.emptyReport": "No sources to display for this batch.",
    "sources.emptyOutlet": "No sources to display for this outlet.",
    "party.headingParts": "{people} · {quotes}",
    "party.peopleOne": "1 source",
    "party.peopleMany": "{n} sources",
    "party.quoteOne": "1 quotation",
    "party.quoteMany": "{n} quotations",
    "party.democratic": "Democratic",
    "party.republican": "Republican",
    "party.independent": "Independent",
    "party.other": "Other",
    "party.none": "Unconfirmed affiliation",
    "chip.unconfirmed": "Unconfirmed",
    "source.undisclosed": "Identity undisclosed",
    "source.articlesCount": "{n} articles",
    "source.status": "{label}: {n}",
    "source.statedParty": "{party} (stated in article)",
    "source.cueTitle": "Evidence: {cue}",
    "source.wikidataLink": "Wikidata entity",
    "outlet.unknown": "Unspecified outlet",
    "outlet.filter": "View by outlet",
    "outlet.all": "All outlets",
    "outlet.oneArticle": "1 article",
    "quote.direct": "Direct",
    "quote.indirect": "Indirect",
    "quote.mixed": "Mixed",
    "quote.suffix": " quotation",
    "quote.typeSuffix": " quotation",
    "quote.alignMissing": "{list} could not be aligned with the source text.",
    "quote.pendingReview": "Some passages still need verification.",
    "join.and": " and ",
    "role.source": "Source",
    "role.cue": "Reporting verb",
    "role.object": "Object",
    "link.affiliation": "Affiliation record",
    "link.evidence": "Evidence {n}",
    "download.title": "Download results",
    "download.default": "Downloads unlock after analysis.",
    "download.ready": "{n} quotations ready to download.",
    "download.htmlOnly": "The displayed HTML is ready to download.",
    "download.csv": "CSV table",
    "download.json": "JSON data",
    "download.html": "HTML report",
    "download.enrichedHelp": "Original CSV/JSON columns with analysis added. One row per imported article.",
    "download.enrichedCsv": "Enriched CSV",
    "download.enrichedJson": "Enriched JSON",
    "wiki.checking": "Checking Wikidata",
    "wiki.available": "Wikidata available · {ms} ms",
    "wiki.timeout": "Wikidata timed out",
    "wiki.down": "Wikidata unavailable",
    "wiki.checkFailed": "Wikidata check failed",
    "wiki.proxyTitle": "Connected to Wikidata via proxy",
    "wiki.directTitle": "Connected to Wikidata directly",
    "error.server": "Server request failed.",
    "error.analyze": "Analysis request failed.",
    "error.noStream": "This browser cannot read the analysis stream.",
    "error.interrupted": "Connection interrupted. Results already received remain on the page.",
    "error.reportStyles": "Could not load the report stylesheet.",
    "error.tooMany": "You can add up to 40 articles per batch.",
    "error.cannotRead": "Could not read {name} as UTF-8.",
    "status.confirmed": "Confirmed",
    "status.conflict": "Conflicting records",
    "status.ambiguous": "Ambiguous match",
    "status.identity": "Identity unconfirmed",
    "status.stated": "Stated in article",
    "status.absent": "No record",
    "status.unmatched": "Unmatched",
    "status.unidentified": "Unidentified",
    "status.undated": "Affiliation date unconfirmed",
    "status.notApplicable": "Institution or non-personal source",
    "status.anonymous": "Identity undisclosed",
    "status.unavailable": "Wikidata unavailable",
    "status.pending": "Querying Wikidata",
    "status.unverifiedAnchor": "Source anchor unconfirmed",
    "status.timeout": "Wikidata timed out",
    "status.ratelimited": "Wikidata rate-limited"
  }
};

const LANG_STORAGE_KEY = "quotation.lang.v2";

function readStoredLang() {
  try {
    const query = new URLSearchParams(location.search).get("lang");
    if (query === "en" || query === "zh") return query;
  } catch {}
  try {
    return localStorage.getItem(LANG_STORAGE_KEY) === "zh" ? "zh" : "en";
  } catch {
    return "en";
  }
}

let lang = readStoredLang();

function t(key, params) {
  const table = I18N[lang] || I18N.zh;
  let text = Object.hasOwn(table, key) ? table[key] : (Object.hasOwn(I18N.zh, key) ? I18N.zh[key] : key);
  if (params) {
    for (const [name, value] of Object.entries(params)) {
      text = text.replaceAll("{" + name + "}", String(value));
    }
  }
  return text;
}

function formatNum(value) {
  return Number(value).toLocaleString(lang === "en" ? "en-US" : "zh-CN");
}

const partyKeys = { democratic: "party.democratic", republican: "party.republican",
  independent: "party.independent", other: "party.other", unconfirmed: "party.none", "": "party.none" };
const sectionKeys = { democratic: "party.democratic", republican: "party.republican",
  independent: "party.independent", other: "party.other", "": "party.none" };
const roleKeys = { source: "role.source", cue: "role.cue", object: "role.object" };
const quoteTypeKeys = { direct: "quote.direct", indirect: "quote.indirect", mixed: "quote.mixed" };
const statusKeys = {
  "民主党": "party.democratic", "共和党": "party.republican",
  "独立人士": "party.independent", "其他党派": "party.other",
  "已确认": "status.confirmed", "API 资料匹配": "status.confirmed", "原文标注": "status.stated",
  "党籍记录冲突": "status.conflict", "范围冲突": "status.conflict",
  "同名待确认": "status.ambiguous", "身份待确认": "status.unmatched",
  "无公开党籍记录": "status.absent", "无对应记录": "status.absent",
  "党籍时间待确认": "status.undated", "机构或其他非个人信源": "status.notApplicable",
  "身份未披露": "status.anonymous", "文章已述": "status.stated",
  "未匹配": "status.unmatched", "未识别": "status.unidentified", "未确认": "chip.unconfirmed",
  "未确认党籍": "party.none",
  "Wikidata 暂不可用": "status.unavailable", "正在查询": "status.pending",
  "原文信源定位待确认": "status.unverifiedAnchor",
  "Wikidata 连接超时": "status.timeout", "Wikidata 请求被限流": "status.ratelimited"
};

function localizeStatus(label) {
  return Object.hasOwn(statusKeys, label) ? t(statusKeys[label]) : label;
}

// A network hiccup is operational noise for the reader: the quote is still
// shown, so do not decorate the card with "Wikidata unavailable".
const quietStatusKeys = new Set(["status.unavailable", "status.timeout", "status.ratelimited", "status.pending"]);

function isQuietStatus(label) {
  return quietStatusKeys.has(statusKeys[label] || "");
}

function localizeSourceUpdate(label) {
  const statedSuffix = "（原文标注）";
  if (!label.endsWith(statedSuffix)) return localizeStatus(label);
  return t("source.statedParty", { party: localizeStatus(label.slice(0, -statedSuffix.length)) });
}

// The API replies in Chinese. Translate the common messages so the English UI never shows Chinese.
const EN_SERVER_EXACT = [
  ["这个页面不存在。", "This page does not exist."],
  ["请在本地演示页面提交请求。", "Submit requests from the local demo page."],
  ["请求需要使用 JSON。", "Requests must use JSON."],
  ["请求格式无效。", "Invalid request format."],
  ["请先粘贴新闻链接。", "Paste a news link first."],
  ["请求内容无法解析。", "The request body could not be parsed."],
  ["这个接口不存在。", "This endpoint does not exist."],
  ["请先连接 API 并选择模型。", "Connect an API and choose a model first."],
  ["请粘贴有效的 API key。", "Paste a valid API key."],
  ["连接配置无效。", "Invalid connection configuration."],
  ["请先调用 discover_models 查看可用模型，并传入明确的 model ID。",
    "Call discover_models first, then pass an explicit model ID."],
  ["请填写服务方给的 API 地址（Base URL）。", "Enter the API base URL from your provider."],
  ["API 地址格式无效。", "Invalid API URL."],
  ["请填写有效的 HTTPS 地址，或使用内网 IP 的 HTTP 地址。",
    "Enter a valid HTTPS URL, or an HTTP URL on a private IP."],
  ["API 地址只需包含协议、主机和路径。", "The API URL should contain only protocol, host and path."],
  ["预设接口地址未配置。请填写 API 地址。", "No preset endpoint is configured. Enter an API URL."],
  ["API 服务配置无效。", "Invalid API service configuration."],
  ["模型 ID 格式无效。", "Invalid model ID."],
  ["GEMMA_JSON_MODE 必须是 auto、schema、json 或 prompt。", "GEMMA_JSON_MODE must be auto, schema, json or prompt."],
  ["模型的输出 token 上限设置无效。", "Invalid max output token setting."],
  ["此地址拒绝了 API key。请核对地址和 key 是否来自同一个服务，或 key 是否已过期。",
    "The endpoint rejected the API key. Check that the URL and key come from the same service and that the key has not expired."],
  ["该 API key 没有访问该接口或模型的权限。", "This API key cannot access that endpoint or model."],
  ["未找到 API 路径或模型 ID。请按服务方说明核对地址和模型全名。",
    "API path or model ID not found. Check the URL and the full model name."],
  ["模型接口请求过多，请稍后重试。", "The model endpoint is rate-limited. Try again later."],
  ["无法连接所选模型接口，或等待响应超时。", "Could not reach the model endpoint, or the response timed out."],
  ["模型接口返回了无法解析的响应。", "The model endpoint returned an unparsable response."],
  ["所选接口未返回有效的 Chat Completions 响应。", "The endpoint did not return a valid Chat Completions response."],
  ["模型输出达到 token 上限。请缩短该篇正文，或调整模型输出上限。",
    "The model hit its token limit. Shorten the article or raise the max output tokens."],
  ["所选模型未返回有效的引述 JSON。", "The model did not return valid quotation JSON."],
  ["模型未返回该篇文章的引述记录。", "The model returned no quotation record for this article."],
  ["模型返回的引述 JSON 结构无效。", "The quotation JSON structure is invalid."],
  ["模型连接失败，未提交。", "Model connection failed; not submitted."],
  ["请输入搜索关键词。", "Enter a search keyword."],
  ["Bing 新闻返回了无法解析的内容。", "Bing News returned content that could not be parsed."],
  ["Google 新闻返回了无法解析的内容。", "Google News returned content that could not be parsed."],
  ["每次检索 1 至 30 条新闻。", "Request between 1 and 30 results per search."],
  ["链接缺少主机名。", "The link is missing a hostname."],
  ["出于安全考虑，只允许抓取公网新闻链接。", "For safety, only public news links can be fetched."],
  ["链接必须以 http:// 或 https:// 开头。", "The link must start with http:// or https://."],
  ["链接不能包含用户名或密码。", "The link must not contain a username or password."],
  ["只支持 80 或 443 端口。", "Only ports 80 and 443 are supported."],
  ["链接过长。", "The link is too long."],
  ["这是 Google 新闻的跳转页，无法直接抓取正文；请点“打开原文”用浏览器阅读。",
    "This is a Google News redirect page; open the original article in a browser instead."],
  ["该网站暂时限流（HTTP 429），请稍后再试或手动粘贴正文。",
    "The site temporarily rate-limited the request (HTTP 429). Try again later or paste the body manually."],
  ["抓取网页超时，请检查链接或稍后再试。", "Fetching timed out. Check the link or try again later."],
  ["无法访问这个链接，请检查网络或地址。", "Could not reach the link. Check the network or URL."],
  ["这个页面没有抓到足够的正文，可能不是新闻正文页。请手动粘贴正文。",
    "Not enough body text was found; this may not be an article page. Paste the body manually."]
];
const EN_SERVER_PATTERNS = [
  [/^本批文本为空，或超过 (\d+) MB。$/, (m) => `The batch is empty or exceeds ${m[1]} MB.`],
  [/^请输入 1 至 (\d+) 篇文章。$/, (m) => `Enter between 1 and ${m[1]} articles.`],
  [/^无法解析域名：(.*)$/, (m) => `Could not resolve host: ${m[1]}`],
  [/^关键词不能超过 (\d+) 个字符。$/, (m) => `Keywords cannot exceed ${m[1]} characters.`],
  [/^网页返回 HTTP (\d+)。$/, (m) => `The page returned HTTP ${m[1]}.`],
  [/^该网站拒绝自动抓取（HTTP (\d+)），请手动粘贴正文。$/,
    (m) => `The site blocked automated fetching (HTTP ${m[1]}). Paste the body manually.`],
  [/^这个链接返回的是 (.+)，不是新闻网页。$/, (m) => `The link returned ${m[1]}, not a news page.`],
  [/^第 (\d+) 篇文章的格式无效。$/, (m) => `Article ${m[1]} has an invalid format.`],
  [/^第 (\d+) 篇正文需要包含 1 至 50,000 个字符。$/, (m) => `Article ${m[1]} body must contain 1 to 50,000 characters.`],
  [/^第 (\d+) 篇的发布时间格式无效。$/, (m) => `Article ${m[1]} has an invalid publish time.`],
  [/^第 (\d+) 篇的日期格式无效。$/, (m) => `Article ${m[1]} has an invalid date.`],
  [/^检索失败，请稍后重试或换个关键词。(.*)$/,
    (m) => `Search failed. Try again later or use another keyword.${m[1] ? " " + m[1].replace(/^（|）$/g, "") : ""}`],
  [/^网络超时。中国大陆网络通常需要代理.*$/s,
    "Network timeout. A proxy is often required in mainland China: set WIKIDATA_HTTPS_PROXY (use host.docker.internal inside Docker) and make sure the container can reach it; you can also raise WIKIDATA_TIMEOUT."],
  [/^Wikidata 返回 429.*$/s,
    "Wikidata returned 429: too many requests or the egress IP is rate-limited. Retry later, lower the batch size, or raise WIKIDATA_TIMEOUT."],
  [/^无法访问 Wikidata。.*$/s,
    "Cannot reach Wikidata. Check DNS, firewall and proxy; inside Docker the host proxy must be passed into the container."],
  [/^该地址按余额计费但余额为空。.*$/s,
    "This endpoint bills by balance but the balance is empty. OpenCode users should switch to the Go gateway URL."]
];

function localizeServerMessage(text) {
  if (!text || lang !== "en") return text || "";
  for (const [source, english] of EN_SERVER_EXACT) if (text === source) return english;
  for (const [pattern, english] of EN_SERVER_PATTERNS) {
    const match = pattern.exec(text);
    if (match) return typeof english === "function" ? english(match) : english;
  }
  return text;
}

function partyLabel(key, fallback) {
  return Object.hasOwn(partyKeys, key) ? t(partyKeys[key]) : (fallback || "");
}

const partyOrder = ["democratic", "republican", "independent", "other", ""];
const sectionClasses = { democratic: "party-democratic", republican: "party-republican", independent: "party-independent",
  other: "party-other", "": "party-none" };
const articles = new Map();
const outletViews = new Map();
const downloadButtons = [...document.querySelectorAll("[data-format]")];
const maxImportBytes = 64 * 1024 * 1024;
let uploadedRows = [];
let availableModels = [];
let verified = false;
let busy = false;
let checking = false;
let fetching = false;
let importing = false;
let serverKey = false;
let totalArticles = 0;
let batchMode = "";
let batchReport = null;
let submittedRows = [];
let enrichedRows = [];
let lastSummary = null;
let selectedOutlet = null;
let lastChartSummary = null;
let lastReportMeta = null;
let disclaimerRaw = "";
let downloadsEnabled = false;
const timeZones = { eastern: "America/New_York", beijing: "Asia/Shanghai" };

function locale() {
  return lang === "en" ? "en-US" : "zh-CN";
}

function zoneLabel(mode) {
  return mode === "eastern" ? t("tz.easternShort") : t("tz.beijingShort");
}

function zoneTime(publishedAt, mode) {
  return new Intl.DateTimeFormat(locale(), {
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
    if (mode === "both") return `${eastern} ${zoneLabel("eastern")} / ${beijing} ${zoneLabel("beijing")}`;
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

const fieldKeys = ["field.title", "field.outlet", "field.date", "field.text"];

function translateCard(card, index) {
  const name = card.querySelector(".article-name strong");
  if (name) name.textContent = t("article.number", { n: index + 1 });
  const remove = card.querySelector(".remove");
  if (remove) {
    remove.textContent = t("action.remove");
    remove.setAttribute("aria-label", t("article.removeAria", { n: index + 1 }));
  }
  card.querySelectorAll("label.field").forEach((label, position) => {
    const first = label.childNodes && label.childNodes[0];
    if (fieldKeys[position] && first && "nodeValue" in first) first.nodeValue = t(fieldKeys[position]);
  });
  const title = card.querySelector("[name=title]");
  const outlet = card.querySelector("[name=outlet]");
  const area = card.querySelector("textarea");
  if (title) title.placeholder = t("field.optional");
  if (outlet) outlet.placeholder = t("field.optional");
  const date = card.querySelector("[name=date]");
  if (date) date.placeholder = t("field.datePlaceholder");
  if (area) area.placeholder = t("article.placeholder");
  const counter = card.querySelector(".char-count");
  if (counter && area) counter.textContent = t("chars.count", { n: formatNum(area.value.length) });
  translateNote(card);
}

function translateNote(card) {
  const note = card.querySelector(".fetch-note");
  if (!note) return;
  if (!card.dataset.url) {
    note.hidden = true;
    return;
  }
  note.hidden = false;
  const text = card.dataset.noteTitle || card.dataset.url;
  const parts = [t("source.label"), link(text, card.dataset.url)];
  if (Number(card.dataset.chars || 0)) parts.push(t("fetchNote.chars", { n: formatNum(card.dataset.chars) }));
  note.replaceChildren(...parts);
}

function retranslateCards() {
  [...$("inputs").children].forEach((card, index) => translateCard(card, index));
}

function selectArticleTab(active, focus = false) {
  for (const tab of articleTabs) {
    const selected = tab === active;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !selected;
  }
  $("add").hidden = active.id !== "article-tab-text";
  updateForm();
  if (focus) active.focus();
}

function addArticle(article = {}) {
  if ($("inputs").children.length >= maxArticles) return;
  const card = el("article", null, "article-card");
  const heading = el("div", null, "article-name");
  const number = el("strong");
  const remove = el("button", t("action.remove"), "remove");
  remove.type = "button";
  remove.addEventListener("click", () => {
    card.remove();
    if (!$("inputs").children.length) addArticle();
    updateForm();
  });
  heading.append(number, remove);
  const title = input("text", "title", article.title, t("field.optional"));
  title.maxLength = 200;
  const outlet = input("text", "outlet", article.outlet, t("field.optional"));
  outlet.maxLength = 160;
  const date = input("text", "date", article.date, t("field.datePlaceholder"));
  date.autocomplete = "off";
  const fields = el("div", null, "article-fields");
  fields.append(field(t("field.title"), title), field(t("field.outlet"), outlet), field(t("field.date"), date));
  const note = el("p", null, "helper fetch-note");
  note.hidden = true;
  const text = el("textarea");
  text.name = "text";
  text.value = article.text || "";
  text.maxLength = 50000;
  text.placeholder = t("article.placeholder");
  const counter = el("p", t("chars.count", { n: formatNum(text.value.length) }), "helper char-count");
  const countChars = () => {
    counter.textContent = t("chars.count", { n: formatNum(text.value.length) });
  };
  text.addEventListener("input", countChars);
  card.dataset.publishedAt = article.published_at || "";
  card.dataset.url = article.url || "";
  card.dataset.chars = article.chars ? String(article.chars) : "";
  card.dataset.noteTitle = article.title || article.url || "";
  if (article.url) {
    note.hidden = false;
    const parts = [t("source.label"), link(article.title || article.url, article.url)];
    if (article.chars) parts.push(t("fetchNote.chars", { n: formatNum(article.chars) }));
    note.replaceChildren(...parts);
  }
  card.append(heading, note, fields, field(t("field.text"), text), counter);
  $("inputs").append(card);
  updateForm();
}

function renderUploadState(textCount, inputLocked) {
  const n = uploadedRows.length;
  const hasUpload = n > 0;
  const status = $("uploaded-status");
  status.hidden = !hasUpload;
  const message = t("upload.ready", { n: formatNum(n) });
  if (status.textContent !== message) status.textContent = message;
  $("open-import").textContent = t(hasUpload ? "upload.replace" : "articles.import");
  $("clear-upload").hidden = !hasUpload;
  $("clear-upload").disabled = inputLocked;
  renderUploadedList();

  const summary = $("run-summary");
  const overLimit = n + textCount > maxUploadArticles;
  summary.hidden = !hasUpload || (!textCount && !$("article-files").hidden);
  summary.classList.toggle("inline-error", overLimit);
  if (overLimit) summary.textContent = t("upload.articleLimit", { n: formatNum(maxUploadArticles) });
  else if (textCount) summary.textContent = t("upload.mixed", { files: formatNum(n), text: formatNum(textCount) });
  else summary.textContent = t("upload.queued", { n: formatNum(n) });
}

function renderUploadedList() {
  const list = $("uploaded-list");
  if (!list) return;
  list.hidden = !uploadedRows.length;
  if (!uploadedRows.length) {
    list.replaceChildren();
    return;
  }
  const items = uploadedRows.slice(0, 8).map((row) => {
    const item = el("li", null, "uploaded-item");
    const title = row.article.title || t("upload.untitled");
    const name = el("span", title, "uploaded-title");
    name.title = title;
    item.append(name);
    const meta = [row.article.outlet, row.article.date].filter(Boolean).join(" · ");
    if (meta) item.append(el("span", meta, "uploaded-meta"));
    return item;
  });
  if (uploadedRows.length > 8) {
    items.push(el("li", t("upload.more", { n: formatNum(uploadedRows.length - 8) }), "uploaded-more"));
  }
  list.replaceChildren(...items);
}

function updateForm() {
  const cards = [...$("inputs").children];
  cards.forEach((card, index) => {
    card.querySelector(".article-name strong").textContent = t("article.number", { n: index + 1 });
    const remove = card.querySelector(".remove");
    remove.hidden = cards.length <= 1;
    remove.setAttribute("aria-label", t("article.removeAria", { n: index + 1 }));
  });
  const textCount = cards.filter((card) => card.querySelector("textarea").value.trim()).length;
  const articleCount = textCount + uploadedRows.length;
  const keyReady = serverKey || Boolean(keyInput.value.trim());
  const inputLocked = busy || fetching || importing;
  $("key-field").hidden = serverKey;
  $("add").disabled = inputLocked || cards.length >= maxArticles;
  $("fetch-url").disabled = inputLocked;
  const chosenBatch = $("batch-results").querySelectorAll("input:checked").length;
  const searchLocked = inputLocked || batchSearching;
  $("batch-search").disabled = searchLocked;
  $("batch-keyword").disabled = searchLocked;
  $("batch-count").disabled = searchLocked;
  $("batch-clear").disabled = searchLocked;
  $("batch-toggle").disabled = searchLocked;
  for (const box of $("batch-results").querySelectorAll("input")) {
    box.disabled = searchLocked || batchItems[Number(box.dataset.index)]?.analyzable === false;
  }
  $("batch-run").disabled = inputLocked || batchSearching || !chosenBatch;
  $("batch-run").textContent = chosenBatch ? t("batch.runChosen", { n: chosenBatch }) : t("batch.runDefault");
  $("run").disabled = inputLocked || checking || !verified || !articleCount || articleCount > maxUploadArticles;
  const connectionLocked = inputLocked || checking;
  baseInput.disabled = manualInput.disabled = modelInput.disabled = connectionLocked;
  keyInput.disabled = serverKey || connectionLocked;
  $("key-toggle").disabled = connectionLocked || serverKey || !keyInput.value;
  const endpoint = parsedAddress(baseInput.value);
  $("destination").hidden = !endpoint || !keyReady;
  $("destination").textContent = endpoint ? t("model.destination", { host: endpoint.host }) : "";
  const manual = !$("manual-field").hidden;
  $("verify").textContent = checking ? t("model.connecting") : manual ? t("model.verify") : verified ? t("model.reconnect") : t("model.connect");
  $("verify").disabled = connectionLocked || !endpoint || !keyReady || (manual && !manualInput.value.trim());
  $("demo").disabled = inputLocked || checking;
  $("sample").disabled = inputLocked;
  $("files").disabled = $("choose-files").disabled = inputLocked;
  $("file-picker-empty").hidden = importing;
  $("open-import").disabled = inputLocked;
  $("preview-paste").disabled = inputLocked || !$("paste-batch").value.trim();
  renderUploadState(textCount, inputLocked);
}

let connectionView = { key: "", params: null, state: "", raw: "" };
let badgeView = { state: "", key: "state.waiting", params: null, raw: "" };
let pendingView = { key: "pending.preparing", params: null };
let batchStatusView = { key: "", params: null, cls: "", raw: "" };
let fetchStatusView = { key: "", params: null, cls: "", raw: "" };
let importStatusView = { key: "", params: null, cls: "", raw: "" };
let formErrorView = { key: "", params: null, raw: "" };
let wikiView = { state: "working", key: "wiki.checking", params: null, raw: "" };

function renderConnection() {
  const view = connectionView;
  $("connection").textContent = view.raw || (view.key ? t(view.key, view.params) : "");
  $("connection").className = "helper connection" + (view.state ? " " + view.state : "");
  const badge = $("connection-status");
  badge.dataset.state = view.state;
  const key = { good: "badge.connected", bad: "badge.failed", invalid: "badge.invalid", working: "badge.working",
    manual: "badge.manual", select: "badge.select" }[view.state];
  badge.textContent = key ? t(key) : t("badge.none");
}

function connection(key = "", params = null, state = "", raw = "") {
  connectionView = { key: key || "", params, state, raw: raw || "" };
  renderConnection();
}

function renderBadge() {
  $("progress").textContent = badgeView.raw || (badgeView.key ? t(badgeView.key, badgeView.params) : "");
  $("state-dot").className = "state-dot" + (badgeView.state ? " " + badgeView.state : "");
}

function setBadge(state, key = "", params = null, raw = "") {
  badgeView = { state, key: key || "", params, raw: raw || "" };
  renderBadge();
}

function renderPendingStep() {
  const node = $("pending-step");
  if (node) node.textContent = t(pendingView.key, pendingView.params);
}

function renderBatchStatus() {
  const node = $("batch-status");
  node.textContent = localizeServerMessage(batchStatusView.raw) || (batchStatusView.key ? t(batchStatusView.key, batchStatusView.params) : "");
  node.className = "helper fetch-status" + (batchStatusView.cls ? " " + batchStatusView.cls : "");
}

function setBatchStatus(key = "", params = null, cls = "", raw = "") {
  batchStatusView = { key: key || "", params, cls: cls || "", raw: raw || "" };
  renderBatchStatus();
}

function renderFetchStatus() {
  const node = $("fetch-status");
  node.textContent = localizeServerMessage(fetchStatusView.raw) || (fetchStatusView.key ? t(fetchStatusView.key, fetchStatusView.params) : "");
  node.className = "helper fetch-status" + (fetchStatusView.cls ? " " + fetchStatusView.cls : "");
}

function setFetchStatus(key = "", params = null, cls = "", raw = "") {
  fetchStatusView = { key: key || "", params, cls: cls || "", raw: raw || "" };
  renderFetchStatus();
}

function renderFormError() {
  $("form-error").textContent = localizeServerMessage(formErrorView.raw) || (formErrorView.key ? t(formErrorView.key, formErrorView.params) : "");
}

function setFormError(key = "", params = null, raw = "") {
  formErrorView = { key: key || "", params, raw: raw || "" };
  renderFormError();
}

function renderWiki() {
  const badge = $("wiki-health");
  badge.dataset.state = wikiView.state;
  badge.textContent = wikiView.key ? t(wikiView.key, wikiView.params) : "";
  badge.title = localizeServerMessage(wikiView.raw) || "";
}

function renderReportMeta() {
  $("report-meta").textContent = lastReportMeta
    ? lastReportMeta.model + " · " + lastReportMeta.generatedAt.toLocaleString(locale())
    : "";
}

function renderDisclaimer() {
  const node = $("disclaimer");
  node.textContent = disclaimerRaw
    ? (lang === "en" && disclaimerRaw === I18N.zh["report.disclaimer"] ? t("report.disclaimer") : disclaimerRaw)
    : t("report.disclaimer");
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
  if (!response.ok) throw new Error(localizeServerMessage(data.error) || t("error.server"));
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
  connection(useManual ? "conn.verifyingModel" : "conn.readingModels", null, "working");
  try {
    const result = await fetchJSON("/api/check", payload);
    if (result.manual) {
      $("model-field").hidden = true;
      $("manual-field").hidden = false;
      manualInput.value = result.suggestion || "";
      connection("conn.manualHint", null, "manual");
      return;
    }
    availableModels = result.models;
    if (!useManual) {
      modelInput.replaceChildren();
      if (!result.selected) {
        const placeholder = new Option(t("model.chooseModel"), "");
        placeholder.disabled = true;
        modelInput.append(placeholder);
      }
      for (const id of availableModels) modelInput.append(new Option(id, id));
      modelInput.value = result.selected || "";
      $("model-field").hidden = false;
    }
    verified = result.verified;
    connection(result.selected ? "" : "conn.selectModel", null, result.selected ? "good" : "select");
  } catch (error) {
    connection("", null, "bad", error.message);
  } finally {
    checking = false;
    updateForm();
  }
}

function emptyArticleCard() {
  const inputs = $("inputs");
  const first = inputs.firstElementChild;
  if (inputs.children.length !== 1 || first.dataset.url) return null;
  return [...first.querySelectorAll("input, textarea")].some((field) => field.value.trim()) ? null : first;
}

function renderImportStatus() {
  const { key, params, cls, raw } = importStatusView;
  const modal = $("file-import").open;
  const status = $(modal ? "file-import-status" : "import-status");
  $(modal ? "import-status" : "file-import-status").textContent = "";
  status.className = "helper fetch-status" + (cls ? ` ${cls}` : "");
  status.textContent = key ? t(key, { ...params, name: params?.name || t("import.pasteLabel") }) : localizeServerMessage(raw);
}

function setImportStatus(key, params = null, cls = "", raw = "") {
  importStatusView = { key, params, cls, raw };
  renderImportStatus();
}

async function readUpload(file) {
  try {
    return { name: file.name, text: new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()) };
  } catch {
    throw new Error(t("error.cannotRead", { name: file.name }));
  }
}

async function importInput(files, pastedText = "") {
  if (busy || fetching || importing) return;
  if (files?.length > maxUploadArticles) {
    setImportStatus("upload.articleLimit", { n: formatNum(maxUploadArticles) }, "bad");
    return;
  }
  if (files?.reduce((bytes, file) => bytes + file.size, 0) >= maxImportBytes) {
    setImportStatus("import.size", null, "bad");
    return;
  }
  importing = true;
  setImportStatus("import.parsing");
  updateForm();
  try {
    const sources = files ? await Promise.all(files.map(readUpload)) : [{ name: "", text: pastedText }];
    if (files && !$("file-import").open) return;
    const body = JSON.stringify({ files: sources });
    if (new TextEncoder().encode(body).length > maxImportBytes) {
      setImportStatus("import.size", null, "bad");
      return;
    }
    const response = await fetch("/api/import", {
      method: "POST", headers: { "Content-Type": "application/json" }, body,
    });
    const data = await response.json();
    if (files && !$("file-import").open) return;
    if (!response.ok) {
      setImportStatus(data.error_key || "", data.error_params, "bad", data.error || t("error.server"));
      return;
    }
    if (files) {
      uploadedRows = data.records;
      $("file-import").close();
      setImportStatus("");
      return;
    }
    const placeholder = emptyArticleCard();
    if ($("inputs").children.length - Number(Boolean(placeholder)) + data.records.length > maxArticles) {
      setImportStatus("error.tooMany", null, "bad");
      return;
    }
    placeholder?.remove();
    for (const { article } of data.records) addArticle(article);
    $("paste-batch").value = "";
    $("paste-import").open = false;
    setImportStatus("import.ready", { n: data.records.length }, "good");
  } catch (error) {
    if (!files || $("file-import").open) setImportStatus("", null, "bad", error.message);
  } finally {
    importing = false;
    updateForm();
  }
}

function importFiles(event) {
  const files = [...event.target.files];
  event.target.value = "";
  if (files.length) importInput(files);
}

async function fillSample() {
  try {
    const result = await fetchJSON("/api/example");
    if (busy || fetching || importing) return;
    emptyArticleCard()?.remove();
    for (const article of result.articles.slice(0, maxArticles - $("inputs").children.length)) addArticle(article);
  } catch (error) {
    setFormError("", null, error.message);
  }
}

function addFetchedArticle(data, result) {
  if (!data.text?.trim()) throw new Error(t("batch.fetchFailed"));
  if ($("inputs").children.length >= maxArticles) throw new Error(t("error.tooMany"));
  emptyArticleCard()?.remove();
  addArticle({ title: data.title || result.title, outlet: data.outlet || result.outlet,
    text: data.text.slice(0, 50000), date: data.published || result.date,
    published_at: data.published_at || result.published_at, url: data.url || result.url, chars: data.chars });
}

async function importUrl() {
  const raw = $("article-url").value.trim();
  if (!raw || fetching || busy || importing) return;
  fetching = true;
  setFetchStatus("fetch.fetching");
  updateForm();
  try {
    const data = await fetchJSON("/api/fetch", { url: raw });
    addFetchedArticle(data, { url: raw });
    $("article-url").value = "";
    let detail = t("fetch.done", { n: formatNum(data.chars || 0) });
    if (data.outlet) detail += " · " + data.outlet;
    if (data.published) detail += " · " + formatWhen(data.published, data.published_at);
    if (data.text.length > 50000) detail += " · " + t("fetch.truncated");
    setFetchStatus("", null, "good", detail);
    setImportStatus("", null, "good", detail);
    selectArticleTab($("article-tab-text"), true);
  } catch (error) {
    setFetchStatus("", null, "bad", error.message);
  } finally {
    fetching = false;
    updateForm();
  }
}

const batchItems = [];
let batchSearching = false;

function renderBatchResults(resetSelection = false) {
  const list = $("batch-results");
  const selection = new Map(resetSelection ? [] : [...list.querySelectorAll("input")].map((box) => [Number(box.dataset.index), box.checked]));
  list.hidden = !batchItems.length;
  list.replaceChildren(...batchItems.map((item, index) => {
    const row = el("li", null, "batch-item");
    const check = el("input");
    check.type = "checkbox";
    check.checked = item.analyzable !== false && (selection.get(index) ?? true);
    check.disabled = item.analyzable === false;
    check.dataset.index = String(index);
    check.setAttribute("aria-label", t("batch.selectAria", { title: item.title || item.url }));
    const body = el("div", null, "batch-copy");
    body.append(link(item.title || item.url, item.url),
      el("span", [item.outlet, formatWhen(item.date, item.published_at),
        item.analyzable === false ? t("batch.needsBrowser") : ""].filter(Boolean).join(" · "), "meta"));
    row.append(check, body);
    return row;
  }));
  $("batch-run").hidden = !batchItems.length;
  const toggle = $("batch-toggle");
  toggle.hidden = !batchItems.length;
  const expanded = list.classList.contains("expanded");
  toggle.textContent = expanded ? t("batch.collapse") : t("batch.expand", { n: batchItems.length });
  toggle.setAttribute("aria-expanded", String(expanded));
  $("batch-clear").hidden = !batchItems.length;
  $("batch-hint").hidden = !batchItems.length;
  updateForm();
}

async function searchBatch() {
  const keyword = $("batch-keyword").value.trim();
  if (!keyword) {
    setBatchStatus("batch.emptyKeyword");
    return;
  }
  if (batchSearching || busy || fetching || importing) return;
  batchSearching = true;
  updateForm();
  setBatchStatus("batch.searching");
  try {
    const limit = encodeURIComponent($("batch-count").value);
    const data = await fetchJSON(`/api/news-search?keyword=${encodeURIComponent(keyword)}&limit=${limit}`);
    batchItems.splice(0, batchItems.length, ...data.items);
    $("batch-results").classList.remove("expanded");
    renderBatchResults(true);
    if (data.items.length) {
      const engine = data.source === "bing" ? "Bing" : data.source === "google" ? "Google" : "Bing + Google";
      setBatchStatus("batch.found", { n: data.items.length, engine }, "good");
    } else {
      setBatchStatus("batch.noResults");
    }
  } catch (error) {
    setBatchStatus("", null, "bad", error.message);
  } finally {
    batchSearching = false;
    updateForm();
  }
}

async function importSearchResults() {
  const boxes = [...$("batch-results").querySelectorAll("input:checked")];
  if (!boxes.length || busy || fetching || importing || batchSearching) return;
  const available = maxArticles - $("inputs").children.length + Number(Boolean(emptyArticleCard()));
  if (boxes.length > available) {
    setBatchStatus("error.tooMany", null, "bad");
    return;
  }
  fetching = true;
  updateForm();
  let ok = 0;
  let failed = 0;
  for (const [index, box] of boxes.entries()) {
    const item = batchItems[Number(box.dataset.index)];
    const step = { index: index + 1, total: boxes.length, title: item.outlet || item.title };
    setBatchStatus("batch.fetchStatus", step);
    try {
      const data = await fetchJSON("/api/fetch", { url: item.url });
      addFetchedArticle(data, item);
      box.checked = false;
      ok += 1;
    } catch {
      failed += 1;
    }
  }
  fetching = false;
  updateForm();
  if (ok) {
    const result = { n: ok, failed: failed ? t("batch.fetchFailedSuffix", { n: failed }) : "" };
    setBatchStatus("batch.fetchDone", result, "good");
    setImportStatus("batch.fetchDone", result, "good");
    selectArticleTab($("article-tab-text"), true);
  } else {
    setBatchStatus("batch.fetchFailed", null, "bad");
  }
}

let pendingTimer = 0;
let pendingStart = 0;

function formatDuration(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return String(minutes).padStart(2, "0") + ":" + String(seconds).padStart(2, "0");
}

function startPending(key, params) {
  const panel = $("pending-panel");
  if (!panel) return;
  panel.hidden = false;
  pendingStart = performance.now();
  pendingView = { key: key || "pending.preparing", params: params || null };
  renderPendingStep();
  $("pending-timer").textContent = "00:00";
  $("pending-fill").style.width = "4%";
  clearInterval(pendingTimer);
  pendingTimer = setInterval(() => {
    $("pending-timer").textContent = formatDuration(Math.floor((performance.now() - pendingStart) / 1000));
  }, 500);
}

function updatePending(key, params, ratio) {
  if (!pendingStart) return;
  if (key) {
    pendingView = { key, params: params || null };
    renderPendingStep();
  }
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
    if (Object.hasOwn(roleKeys, segment.role)) {
      const mark = el("mark", segment.text, "mark-" + segment.role);
      mark.title = t(roleKeys[segment.role]);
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
  const chip = el("span", partyLabel(category, affiliation.party), "party-chip " + category);
  if (affiliation.cue) chip.title = t("source.cueTitle", { cue: affiliation.cue });
  return chip;
}

function quoteCard(article, quote) {
  const source = article.sources[quote.source];
  const affiliation = source.affiliation;
  const evidence = el("article", null, "evidence-item party-" + (affiliation.category || "none"));
  const heading = el("header", null, "evidence-header");
  heading.append(el("strong", article.outlet || t("outlet.unknown"), "evidence-outlet"),
    el("span", [article.title, formatWhen(article.date, article.published_at)].filter(Boolean).join(" · "), "meta"));
  evidence.append(heading);
  for (const sentence of quote.sentences) evidence.append(markedSentence(sentence));
  if (quote.needs_alignment || !quote.sentences.length) {
    const missing = [];
    if (!quote.signals.length && quote.signal_basis !== "omitted") missing.push(t("role.cue"));
    if (!quote.content.length) missing.push(t("role.object"));
    const message = missing.length
      ? t("quote.alignMissing", { list: missing.join(t("join.and")) })
      : t("quote.pendingReview");
    evidence.append(el("p", message, "inline-error"));
  }
  const footer = el("div", null, "evidence-footer");
  if (Object.hasOwn(quoteTypeKeys, quote.type)) {
    footer.append(el("span", t(quoteTypeKeys[quote.type]) + t("quote.suffix"), "meta"));
  }
  const chip = partyChip(affiliation);
  if (chip) footer.append(chip);
  if (affiliation.status_label && !isQuietStatus(affiliation.status_label)) footer.append(el("span", localizeStatus(affiliation.status_label), "meta status-note"));
  if (affiliation.evidence_url) footer.append(link(t("link.affiliation"), affiliation.evidence_url));
  for (const [index, url] of (affiliation.references || []).entries()) footer.append(link(t("link.evidence", { n: index + 1 }), url));
  evidence.append(footer);
  return evidence;
}

function sourceEvidence(group, isOpen) {
  const details = el("details", null, "source-group" + (group.category ? " party-" + group.category : ""));
  details.dataset.sourceKey = group.key;
  details.open = isOpen;
  const summary = el("summary");
  const caption = el("span", null, "source-heading");
  const label = group.name === "UNKNOWN" ? t("source.undisclosed") : group.name;
  const statuses = Object.entries(group.updates)
    .filter(([name]) => !isQuietStatus(name))
    .map(([name, value]) => t("source.status", { label: localizeSourceUpdate(name), n: formatNum(value) }));
  if (group.category) caption.append(el("span", partyLabel(group.category), "party-chip " + group.category));
  caption.append(el("strong", label),
    el("span", [quotationCountLabel(group.quotes), articleCountLabel(group.articles),
      ...statuses].join(" · "), "meta"));
  summary.append(caption);
  details.append(summary);
  const body = el("div", null, "source-body");
  if (totalArticles <= maxArticles || isOpen) {
    renderSourceBody(body, group);
  } else {
    details.addEventListener("toggle", () => {
      if (details.open && !body.childElementCount) renderSourceBody(body, group);
    });
  }
  details.append(body);
  return details;
}

function renderSourceBody(body, group) {
  if (group.url) {
    const identity = link(t("source.wikidataLink"), group.url);
    identity.classList.add("identity-link");
    body.append(identity);
  }
  for (const [articleId, quoteId] of group.quote_refs) {
    const article = articles.get(articleId);
    const quote = article?.quotes.find((item) => item.id === quoteId);
    if (quote) body.append(quoteCard(article, quote));
  }
}

function renderSummary(data) {
  $("article-count").textContent = data.done + " / " + totalArticles;
  $("quote-count").textContent = data.total_quotes;
  $("source-count").textContent = data.sources.length;
  $("coverage").textContent = percent(data.coverage);
  renderBreakdowns(data);
}

function outletName(outlet) {
  return outlet.label || t("outlet.unknown");
}

function renderOutletPicker() {
  $("outlet-filter").hidden = !outletViews.size;
  const picker = $("outlet-view");
  const first = el("option", t("outlet.all"));
  first.value = "";
  const outlets = [...outletViews.values()].sort((left, right) => outletName(left).localeCompare(outletName(right), locale()));
  picker.replaceChildren(first, ...outlets.map((outlet) => {
    const option = el("option", outletName(outlet));
    option.value = "outlet:" + outlet.key;
    return option;
  }));
  picker.value = selectedOutlet === null ? "" : "outlet:" + selectedOutlet;
}

function renderBreakdowns(batch) {
  const outlet = outletViews.get(selectedOutlet);
  const data = outlet?.summary || batch;
  const count = outlet?.article_count ?? articles.size;
  $("outlet-caption").textContent = [articleCountLabel(count), quotationCountLabel(data.total_quotes)].join(" · ");
  $("distribution-base").textContent = t("dist.matched", { tagged: data.tagged_quotes, total: data.total_quotes });
  $("distribution").replaceChildren(...data.distribution.map((party) => {
    const row = el("tr");
    row.append(el("td", partyLabel(party.key, party.label)), el("td", party.count), statCell(party.tagged_share, party.key),
      statCell(party.all_share, party.key));
    return row;
  }));
  $("unconfirmed").textContent = data.unconfirmed.map(({ label, count }) =>
    t("report.unconfirmedItem", { label: localizeStatus(label), n: count })).join(" · ");
  $("source-summary").textContent = data.sources.length ? t("sources.sorted") : "";
  renderSources(data.sources);
}

function articleCountLabel(count) {
  return count === 1 ? t("outlet.oneArticle") : t("source.articlesCount", { n: formatNum(count) });
}

function quotationCountLabel(count) {
  return count === 1 ? t("party.quoteOne") : t("party.quoteMany", { n: formatNum(count) });
}

function partyHeading(people, quotes) {
  const peopleText = people === 1 ? t("party.peopleOne") : t("party.peopleMany", { n: people });
  return t("party.headingParts", { people: peopleText, quotes: quotationCountLabel(quotes) });
}

function renderSources(groups) {
  const container = $("sources");
  if (!groups.length) {
    container.replaceChildren(el("p", t(selectedOutlet === null ? "sources.emptyReport" : "sources.emptyOutlet"), "empty"));
    return;
  }
  const sectionState = new Map([...container.querySelectorAll(".party-section")]
    .map((item) => [item.dataset.partyKey, item.open]));
  const current = [...container.querySelectorAll(".source-group")];
  const expanded = new Map(current.map((item) => [item.dataset.sourceKey, item.open]));
  const matchingOpen = groups.some((group) => expanded.get(group.key));
  const defaultOpenKey = matchingOpen || totalArticles > maxArticles ? null : groups[0].key;
  const buckets = new Map(partyOrder.map((key) => [key, []]));
  for (const group of groups) {
    const key = Object.hasOwn(sectionKeys, group.category || "") ? (group.category || "") : "";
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
    heading.append(el("span", t(sectionKeys[key]), "party-chip " + (key || "unconfirmed")),
      el("span", partyHeading(members.length, quoteTotal), "meta"));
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
  return Object.hasOwn(sectionKeys, category || "") ? (category || "") : "";
}

function outletRows() {
  const outlets = new Map();
  for (const article of articles.values()) {
    const name = article.outlet || t("outlet.unknown");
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
    row.append(el("span", partyLabel(party.key, party.label), "chart-label"), track,
      el("strong", t("chart.partyValue", { n: party.count, pct: percent(party.all_share) }), "chart-value"));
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
      segment.title = t("chart.segTitle", { party: partyLabel(key), n: count });
      track.append(segment);
    }
    line.append(name, track, el("strong", t("chart.outletTotal", { n: entry.total }), "outlet-total"));
    return line;
  }));
  $("outlet-legend").replaceChildren(...partyOrder.map((key) => {
    const item = el("span", null, "chart-legend-item");
    item.append(el("span", null, "legend-swatch " + (key || "unconfirmed")), document.createTextNode(partyLabel(key)));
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
      ? el("span", partyLabel(group.category, group.category), "party-chip " + group.category)
      : el("span", t("chip.unconfirmed"), "party-chip unconfirmed");
    row.append(el("span", group.name === "UNKNOWN" ? t("source.undisclosed") : group.name, "chart-label"),
      track, el("strong", t("chart.sourceValue", { n: group.quotes }), "chart-value"), chip);
    return row;
  }));
}

function renderChart(summary) {
  lastChartSummary = summary;
  const panel = $("chart-panel");
  if (!summary || !summary.total_quotes) {
    panel.hidden = true;
    return;
  }
  $("chart-base").textContent = t("chart.base", { tagged: summary.tagged_quotes, total: summary.total_quotes });
  renderPartyChart(summary);
  renderOutletChart();
  renderSourceChart(summary);
  panel.hidden = $("chart-party-block").hidden && $("chart-outlet-block").hidden
    && $("chart-source-block").hidden;
}

function renderIssues() {
  const failures = [...articles.values()].filter((article) => article.error && (selectedOutlet === null || selectedOutlet === article.outletKey));
  $("batch-issues").hidden = !failures.length;
  $("batch-issues").replaceChildren(...failures.map((article) =>
    el("li", [article.outlet, article.title, localizeServerMessage(article.error)].filter(Boolean).join(" · "))));
}

function handle(message) {
  if (message.summary) lastSummary = message.summary;
  if (message.outlet) {
    const outlet = message.outlet;
    const isNew = !outletViews.has(outlet.key);
    outletViews.set(outlet.key, { ...outlet, summary: outlet.summary || message.summary });
    if (isNew) renderOutletPicker();
  }
  if (message.event === "start") {
    articles.clear();
    outletViews.clear();
    selectedOutlet = null;
    renderOutletPicker();
    batchReport = null;
    enrichedRows = [];
    batchMode = message.mode;
    totalArticles = message.total;
    $("chart-panel").hidden = true;
    lastChartSummary = null;
    $("demo-note").hidden = message.mode !== "demo";
    disclaimerRaw = message.disclaimer || "";
    renderDisclaimer();
    lastReportMeta = { model: message.model, generatedAt: new Date(message.generated_at) };
    renderReportMeta();
    renderIssues();
    renderSummary(message.summary);
    updatePending("pending.progress", { n: message.total }, 0.1);
  } else if (message.event === "progress") {
    const extracting = message.stage === "extracting";
    const phaseKey = extracting ? "progress.extracting" :
      (batchMode === "demo" ? "progress.demoAffiliations" : "progress.wikidata");
    const fraction = (message.current - 1) / Math.max(1, totalArticles);
    const step = extracting ? 0.1 + 0.45 * fraction : 0.55 + 0.4 * fraction;
    const phase = `${t(phaseKey)} ${formatNum(message.current)} / ${formatNum(totalArticles)}`;
    if (message.title) {
      const args = { phase, title: message.title };
      setBadge("running", "status.withTitle", args);
      updatePending("status.withTitle", args, step);
    } else {
      setBadge("running", phaseKey);
      updatePending(phaseKey, null, step);
    }
  } else if (message.event === "article") {
    articles.set(message.article.id, { ...message.article, outletKey: message.outlet?.key ?? message.outlet_key });
    if (message.summary) {
      renderIssues();
      renderSummary(message.summary);
    }
  } else if (message.event === "source") {
    const article = articles.get(message.article_id);
    article.sources[message.source.id] = message.source;
    renderSummary(message.summary);
  } else if (message.event === "done") {
    for (const outlet of message.outlets || []) {
      outletViews.set(outlet.key, { ...outlet, summary: outlet.summary || message.summary });
    }
    renderOutletPicker();
    batchReport = message.report;
    enrichedRows = buildEnrichedRows(submittedRows, batchReport);
    renderIssues();
    renderSummary(message.summary);
    renderChart(message.summary);
    const failed = message.summary.failed;
    stopPending();
    if (failed) setBadge("error", "badge.finishedFailed", { n: failed });
    else setBadge("done", "badge.finished");
  }
}

async function readEvents(response) {
  if (!response.ok) {
    const data = await response.json();
    throw new Error(localizeServerMessage(data.error) || t("error.analyze"));
  }
  if (!response.body) throw new Error(t("error.noStream"));
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let finished = false;
  for (;;) {
    const result = await reader.read();
    if (result.done) break;
    const lines = result.value.split("\n");
    if (lines.length === 1) {
      buffer += lines[0];
      continue;
    }
    lines[0] = buffer + lines[0];
    buffer = lines.pop();
    for (const line of lines) {
      if (!line) continue;
      const data = JSON.parse(line);
      handle(data);
      finished ||= data.event === "done";
    }
  }
  if (!finished) throw new Error(t("error.interrupted"));
}

async function run(demo) {
  if (busy || fetching || importing || $("file-import").open || (!demo && !verified)) return;
  const cards = [...$("inputs").children].filter((card) => card.querySelector("textarea").value.trim());
  const entered = cards.map((card) => ({
    title: card.querySelector("[name=title]").value,
    outlet: card.querySelector("[name=outlet]").value,
    text: card.querySelector("textarea").value,
    date: card.querySelector("[name=date]").value,
    published_at: card.dataset.publishedAt || "",
  }));
  const items = [...uploadedRows.map((row) => row.article), ...entered];
  if (!demo && (!items.length || items.length > maxUploadArticles)) return;
  submittedRows = demo ? [] : uploadedRows.map((row, index) => ({ index: index + 1, original: row.original }))
    .filter((row) => row.original);
  const payload = demo ? { mode: "demo" } : { mode: "live", ...connectionPayload(selectedModel()), articles: items };
  const limit = Number($("max-tokens").value);
  if (!demo && limit >= 256 && limit <= 8192) payload.max_tokens = Math.round(limit);
  setDownloads(false);
  setFormError();
  setBusy(true);
  if ($("pending-panel").hidden) startPending(demo ? "pending.loadingDemo" : "pending.submitting");
  setBadge("running", "badge.submitting");
  $("results-title").focus({ preventScroll: true });
  $("analysis-results").scrollIntoView({
    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
  try {
    const response = await fetch("/api/analyze", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    await readEvents(response);
  } catch (error) {
    stopPending();
    setBadge("error", "", null, error.message);
  } finally {
    setBusy(false);
    setDownloads(articles.size > 0);
  }
}

function setDownloads(enabled) {
  downloadsEnabled = enabled;
  $("row-downloads").hidden = !enabled || !enrichedRows.length;
  for (const button of downloadButtons) {
    const format = button.dataset.format;
    button.disabled = !enabled || (format !== "html" && !batchReport)
      || (format.startsWith("enriched-") && !enrichedRows.length);
  }
  const count = [...articles.values()].reduce((total, article) => total + article.quotes.length, 0);
  let message;
  if (!enabled) message = t("download.default");
  else if (batchReport) message = t("download.ready", { n: formatNum(count) });
  else message = t("download.htmlOnly");
  $("download-state").textContent = message;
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

function buildEnrichedRows(imports, report) {
  if (!imports.length) return [];
  const inputFields = new Set(imports.flatMap(({ original }) => Object.keys(original)));
  const resultFields = ["status", "quotation_count", "alignment_issues", "sources", "quotations", "error"];
  let prefix = "newsquote_";
  for (let attempt = 2; resultFields.some((field) => inputFields.has(prefix + field)); attempt++) {
    prefix = `newsquote_${attempt}_`;
  }
  const metadata = new Map(report.articles.map((article) => [article.article_index, article]));
  const byArticle = new Map();
  for (const quote of report.quotations) {
    if (!byArticle.has(quote.article_index)) byArticle.set(quote.article_index, []);
    byArticle.get(quote.article_index).push(quote);
  }
  return imports.map(({ index, original }) => {
    const article = metadata.get(index);
    const quotations = byArticle.get(index) || [];
    const sources = [...new Set(quotations.map((quote) => quote.source_name).filter(Boolean))];
    return { ...original, [prefix + "status"]: article.status,
      [prefix + "quotation_count"]: article.quotation_count, [prefix + "alignment_issues"]: article.alignment_issues,
      [prefix + "sources"]: sources, [prefix + "quotations"]: quotations, [prefix + "error"]: article.error };
  });
}

function exportEnrichedCsv(rows) {
  const columns = [...new Set(rows.flatMap(Object.keys))];
  const data = rows.map((row) => columns.map((key) => {
    const value = Object.hasOwn(row, key) ? row[key] : "";
    return csvCell(value !== null && typeof value === "object" ? JSON.stringify(value) : value);
  }).join(","));
  return "\uFEFF" + [columns.map(csvCell).join(","), ...data].join("\r\n") + "\r\n";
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
    if (format === "enriched-csv") {
      saveFile(exportEnrichedCsv(enrichedRows), "newsquote-articles.csv", "text/csv;charset=utf-8");
      return;
    }
    if (format === "enriched-json") {
      saveFile(JSON.stringify(enrichedRows, null, 2) + "\n", "newsquote-articles.json", "application/json;charset=utf-8");
      return;
    }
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
    if (!response.ok) throw new Error(t("error.reportStyles"));
    const styles = await response.text();
    const copy = $("report").cloneNode(true);
    copy.querySelector(".report-header").hidden = false;
    const outletFilter = copy.querySelector("#outlet-filter");
    if (!outletFilter.hidden) {
      const caption = outletFilter.querySelector("#outlet-caption");
      const outlet = outletViews.get(selectedOutlet);
      caption.prepend(document.createTextNode((outlet ? outletName(outlet) : t("outlet.all")) + " · "));
      outletFilter.replaceChildren(caption);
    }
    const currentSummary = outletViews.get(selectedOutlet)?.summary || lastSummary;
    const sources = new Map((currentSummary?.sources || []).map((source) => [source.key, source]));
    for (const item of copy.querySelectorAll("[data-source-key]")) {
      const body = item.querySelector(".source-body");
      const source = sources.get(item.dataset.sourceKey);
      if (source && !body.childElementCount) renderSourceBody(body, source);
      item.removeAttribute("data-source-key");
    }
    const html = '<!doctype html><html lang="' + (lang === "en" ? "en" : "zh-CN") + '"><head><meta charset="utf-8">' +
      '<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer">' +
      "<title>" + t("report.title") + "</title><style>" + styles + '</style></head><body class="export">' +
      copy.outerHTML + "</body></html>";
    saveFile(html, "quotation-report.html", "text/html;charset=utf-8");
  } catch (error) {
    setBadge("error", "", null, error.message);
  }
}

function showKey(visible) {
  keyInput.type = visible ? "text" : "password";
  $("key-toggle").textContent = visible ? t("key.hide") : t("key.show");
  $("key-toggle").setAttribute("aria-label", visible ? t("key.hideAria") : t("key.showAria"));
}

function renderEmptyDistribution() {
  tableText($("distribution"), t("dist.empty"));
}

function renderEmptySources() {
  $("sources").replaceChildren(el("p", t("sources.emptyInitial"), "empty"));
}

function retranslateModelOptions() {
  const placeholder = modelInput.querySelector("option[disabled]");
  if (placeholder) placeholder.textContent = t("model.chooseModel");
}

function applyLang(next) {
  lang = next === "en" ? "en" : "zh";
  try {
    localStorage.setItem(LANG_STORAGE_KEY, lang);
  } catch {}
  document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
  document.title = t("app.title");
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t(node.dataset.i18n);
  for (const node of document.querySelectorAll("[data-i18n-placeholder]")) node.placeholder = t(node.dataset.i18nPlaceholder);
  for (const node of document.querySelectorAll("[data-i18n-aria]")) node.setAttribute("aria-label", t(node.dataset.i18nAria));
  if (serverKey) $("connection-intro").textContent = t("conn.serverKeyIntro");
  const toggle = $("lang-toggle");
  toggle.textContent = lang === "en" ? t("lang.zhLabel") : t("lang.enLabel");
  toggle.setAttribute("aria-label", t(lang === "en" ? "lang.toZhAria" : "lang.toEnAria"));
  toggle.title = t(lang === "en" ? "lang.toZh" : "lang.toEn");
  retranslateCards();
  renderOutletPicker();
  if (lastSummary) {
    renderSummary(lastSummary);
    if (lastChartSummary) renderChart(lastChartSummary);
  } else {
    renderEmptyDistribution();
    renderEmptySources();
  }
  if (batchItems.length) renderBatchResults();
  renderIssues();
  updateForm();
  renderConnection();
  renderBadge();
  renderPendingStep();
  renderBatchStatus();
  renderFetchStatus();
  renderImportStatus();
  renderFormError();
  renderWiki();
  renderReportMeta();
  renderDisclaimer();
  setDownloads(downloadsEnabled);
  retranslateModelOptions();
  showKey(keyInput.type === "text");
}

$("verify").addEventListener("click", verify);
$("key-toggle").addEventListener("click", () => showKey(keyInput.type === "password"));
$("lang-toggle").addEventListener("click", () => applyLang(lang === "zh" ? "en" : "zh"));
keyInput.addEventListener("input", resetConnection);
baseInput.addEventListener("input", resetConnection);
baseInput.addEventListener("blur", () => {
  if (baseInput.value.trim() && !parsedAddress(baseInput.value)) connection("conn.badAddress", null, "invalid");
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
  connection("", null, "manual");
  updateForm();
});
modelInput.addEventListener("change", () => {
  verified = availableModels.includes(modelInput.value);
  connection("", null, verified ? "good" : "select");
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
$("outlet-view").addEventListener("change", (event) => {
  const value = event.target.value;
  selectedOutlet = value ? value.slice("outlet:".length) : null;
  if (lastSummary) renderBreakdowns(lastSummary);
  renderIssues();
});
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !$("run").disabled) {
    event.preventDefault();
    run(false);
  }
});
$("choose-files").addEventListener("click", () => $("files").click());
$("files").addEventListener("change", importFiles);
$("open-import").addEventListener("click", () => {
  setImportStatus("");
  $("file-import").showModal();
});
$("close-import").addEventListener("click", () => {
  setImportStatus("");
  $("file-import").close();
});
$("clear-upload").addEventListener("click", () => {
  uploadedRows = [];
  updateForm();
  $("open-import").focus();
});
$("file-import").addEventListener("cancel", () => setImportStatus(""));
$("preview-paste").addEventListener("click", () => importInput(null, $("paste-batch").value));
for (const tab of articleTabs) tab.addEventListener("click", () => selectArticleTab(tab));
$("article-tabs").addEventListener("keydown", (event) => {
  const index = articleTabs.indexOf(event.target);
  if (index < 0) return;
  const count = articleTabs.length;
  const next = { ArrowLeft: (index + count - 1) % count, ArrowRight: (index + 1) % count, Home: 0, End: count - 1 };
  if (!Object.hasOwn(next, event.key)) return;
  event.preventDefault();
  selectArticleTab(articleTabs[next[event.key]], true);
});
$("sample").addEventListener("click", fillSample);
$("batch-search").addEventListener("click", searchBatch);
$("batch-run").addEventListener("click", importSearchResults);
$("batch-results").addEventListener("change", updateForm);
$("batch-toggle").addEventListener("click", () => {
  $("batch-results").classList.toggle("expanded");
  renderBatchResults();
});
$("batch-clear").addEventListener("click", () => {
  batchItems.splice(0, batchItems.length);
  $("batch-keyword").value = "";
  setBatchStatus();
  renderBatchResults();
  updateForm();
  $("batch-keyword").focus();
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
renderEmptyDistribution();
applyLang(lang);
fetchJSON("/api/config").then((data) => {
  disclaimerRaw = data.disclaimer || "";
  renderDisclaimer();
  if (Number(data.max_tokens) >= 256) $("max-tokens").value = Number(data.max_tokens);
  if (data.server_key) {
    serverKey = true;
    keyInput.value = "";
    $("connection-intro").textContent = t("conn.serverKeyIntro");
    connection("conn.serverKeyReady", null, "manual");
  }
  updateForm();
}).catch(() => {});

const wikiBadge = $("wiki-health");
async function checkWikidata() {
  wikiView = { state: "working", key: "wiki.checking", params: null, raw: "" };
  renderWiki();
  try {
    const data = await fetchJSON("/api/wikidata-health");
    if (data.ok) {
      wikiView = { state: "good", key: "wiki.available", params: { ms: data.latency_ms },
        raw: data.proxied ? t("wiki.proxyTitle") : t("wiki.directTitle") };
    } else {
      wikiView = { state: "bad", key: data.status === "timeout" ? "wiki.timeout" : "wiki.down",
        params: null, raw: data.hint || data.detail || "" };
    }
    renderWiki();
  } catch {
    wikiView = { state: "bad", key: "wiki.checkFailed", params: null, raw: "" };
    renderWiki();
  }
}
$("wiki-check").addEventListener("click", checkWikidata);
checkWikidata();
