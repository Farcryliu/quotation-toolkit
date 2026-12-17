# NewsQuote (`quotation-toolkit`)

从英文美国新闻正文中提取直接、间接与混合引述，将说话人、引述动词和引述内容精确对齐回原文字符位置，并结合文章发布日期从 Wikidata 查询可核验的信源身份与党籍。

Python 包、CLI 和 Docker 网页共用同一套核心代码，运行时**零第三方 Python 依赖**（仅需 Python ≥ 3.10）。

> **说明**：党籍标签来自原文显式标注或 Wikidata 公开记录的自动时间匹配，未经人工核验，用于正式研究或引用前请对照附带的证据链接复核。

---

## 快速开始（Docker 网页版）

需要本地已安装并启动 [Docker Desktop](https://docs.docker.com/desktop/)：

```bash
docker compose up --build
```

启动后打开 [http://localhost:8080](http://localhost:8080)（界面默认英文，右上角可一键切换中文）：

- **离线体验**：直接点击 **Run offline sample** 查看示例文章、三色原文高亮、党派分布和导出效果，无需 API Key。
- **在线分析**：填入任意兼容 OpenAI Chat Completions 的 API 地址与 Key（仅保存在当前页面内存，不落盘），导入或粘贴文章后点击提取即可。
- 后台运行可用 `docker compose up --build -d`，停止用 `docker compose stop`，换端口用 `QUOTATION_PORT=8081 docker compose up -d`。

---

## 支持的输入与导出

网页端支持单篇/批量粘贴（多篇用独占一行的 `---ARTICLE---` 分隔）、上传文件、抓取公网新闻链接以及关键词检索。单批上限 1,000 篇、单篇上限 50,000 字符、单次请求上限 64 MB。

- **输入格式**：`CSV`（须含 `text` 列）、`JSON`（对象数组或 `{"articles":[...]}`）、`TXT` / `Markdown`。只有 `text` 必填，`title`、`outlet`、`date`（`YYYY-MM-DD`）均可选。
- **导出格式**：
  - 逐条引述 `CSV`、版本化 `JSON`（遵循 [report.schema.json](src/quotation_toolkit/data/report.schema.json)）、单文件可分享 `HTML`；
  - **增强版 CSV / JSON**：保留原始上传的所有自定义列（如 `story_id`），按篇追加 `newsquote_*` 分析字段。

---

## Python 包与 CLI

源码安装（无需额外依赖）：

```bash
python -m pip install .
```

命令行示例：

```bash
# 离线样例与导出 Schema
quotation-analyze --demo -o demo-report.json
quotation-analyze --schema -o report.schema.json

# 查询可用模型并分析本地 JSON（API Key 可通过 QUOTATION_API_KEY 传入）
quotation-analyze --list-models --provider deepseek
quotation-analyze --provider deepseek --model deepseek-flash \
  --input-json examples/articles.json -o quotation-data.json
```

Python 调用：

```python
from getpass import getpass
from quotation_toolkit import analyze, write_report

report = analyze(
    [{
        "title": "Example article",
        "outlet": "Example News",
        "date": "2022-11-15",
        "text": "Senator Kyrsten Sinema said that a vote was expected that week.",
    }],
    api_key=getpass("Model API key: "),
    provider="deepseek",
    model="deepseek-flash",
)
write_report(report, "quotation-data.json")
```

---

## 核心流程

```text
原文分段 ([P1], [P2]...) -> LLM 输出紧凑定位器 (quote_compact_v1, v4.1)
  -> 定位恢复与原文字符对齐 -> 原文党派线索 + Wikidata 并发/缓存时间匹配
  -> 跨篇信源合并与媒体汇总 -> JSON / CSV / HTML
```

1. **原文对齐**：模型不重写长引述，只输出段落编号与原文锚点，由 `selector_recovery.py` 与 `_v4.py` 还原为 `[start, end)` 字符区间；缺失必需动词或宾语时仅针对缺项重试一次，无法定位的片段标为待复核而不伪造高亮。
2. **信源与党籍查询**：优先匹配原文显式党派标注（如 `D-Va.`）；其余个人信源经 Wikidata `wbsearchentities` / `wbgetentities` 结合职位描述消歧，并按发布日期核对 `P102`（`P580/P582/P585`）。批处理默认开启 **4 路并发预热**与 **本地 SQLite 持久化缓存**（仅缓存成功响应，不缓存超时/限流错误）。

---

## 常用环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `WIKIDATA_CONCURRENCY` | `4` | 批量查询 Wikidata 的并发线程数（范围 `1–8`） |
| `WIKIDATA_CACHE_PATH` | `~/.cache/quotation_toolkit/wikidata_cache.sqlite3` | 本地 SQLite 缓存路径；设为 `none` 可关闭磁盘缓存 |
| `WIKIDATA_CACHE_TTL` | `604800`（7 天） | 缓存过期时间（秒） |
| `WIKIDATA_HTTPS_PROXY` | 空 | Wikidata 专用代理（Docker 容器内访问宿主机代理请用 `host.docker.internal`） |
| `WIKIDATA_TIMEOUT` | `8` | Wikidata 单次请求超时（秒） |
| `GEMMA_MAX_TOKENS` / `GEMMA_RETRY_TOKENS` | `2048` / `8192` | 模型输出上限与截断重试上限 |
| `GEMMA_JSON_MODE` | `auto` | 输出约束降级策略：`auto`、`schema`、`json`、`prompt` |

---

## 目录结构与测试

```text
src/quotation_toolkit/
  model.py              # OpenAI 兼容模型连接、JSON 约束与重试
  selector_recovery.py  # 定位器规整与原文锚点恢复
  _v4.py                # 字符区间对齐与结构校验
  affiliations.py       # 原文党派线索、Wikidata 消歧、SQLite 缓存
  pipeline.py           # 批处理编排、并发预热与进度事件流
  analysis.py / report.py / evidence.py / fetch.py / batch.py / imports.py
  data/                 # v4.1 英文 prompt 与 report.schema.json
web/quotation_web/      # 本地 HTTP 服务与双语前端（HTML/CSS/JS）
tests/                  # 单元测试（48 项）
```

运行测试与配置检查：

```bash
PYTHONPATH=src:web python -m unittest discover -s tests
docker compose config --quiet
```
