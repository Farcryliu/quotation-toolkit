# Quotation Toolkit

当前版本 `0.1.5`。项目接受英文新闻正文，从模型返回的文本定位信息中恢复原文引述，再用 Wikidata 补充可查证的信源身份和党籍资料。Python 包和 Docker 网页共用同一套提取、对齐、汇总和 JSON 导出代码。网页另外提供实时进度、原文三色高亮、CSV 和独立 HTML 报告。

党籍标签表示外部公开资料与文章发布日期的自动匹配结果，未经人工核验，请人工验证。

## Docker 快速开始

1. 安装并打开 [Docker Desktop](https://docs.docker.com/desktop/)。
2. 在 GitHub 仓库点 **Code → Download ZIP**，解压后在包含 `compose.yaml` 的文件夹打开终端。
3. 运行一条命令，等待 Docker 构建并启动网页。

   ```bash
   docker compose up --build
   ```

4. 打开 [http://localhost:8080](http://localhost:8080)，点击「运行离线样例」查看效果。处理自己的文章时，导入文件或粘贴正文，再连接模型并开始分析。

使用完毕，在启动服务的终端按 `Ctrl+C` 停止。下次在同一文件夹运行 `docker compose up` 即可。

## 网页输入和导出

在页面上方左侧连接模型，右侧通过「文本」「文件上传」「搜索」添加文章。上传文件后，页面显示待分析数量，可以更换或清除文件。搜索结果进入「文本」页供编辑。点击「提取引述」后，页面会移到下方的分析进度和结果。

点击「导入文件」即可打开文件选择框，并查看支持格式和字段。**只有正文 `text` 必填。** `title`（标题）、`outlet`（媒体或出处）、`date`（发布日期，`YYYY-MM-DD`）可选。网页每批最多 1,000 篇，每篇正文最多 50,000 字符。上传使用 UTF-8，单次导入或分析请求上限 64 MB。文本页可编辑最多 40 篇，文件则直接加入待分析批次。页脚会提示文件与文本区合并后的文章范围。只有点击「提取引述」后，系统才向模型发送正文。

| 输入 | 如何准备 |
| --- | --- |
| CSV | 第一行是列名，必须有 `text` 列。一行数据是一篇，可保留 `story_id` 等附加列。正文中的逗号、双引号和换行按 CSV 规则转义。 |
| JSON | 接受文章对象数组、`{"articles":[...]}` 或单个文章对象。字段与 CSV 相同。附加数据可以是对象或数组，需精确保存的长编号请用字符串。 |
| TXT / Markdown | 一份文件默认一篇。需要在一个文件里放多篇时，在文章之间加一行 `---ARTICLE---`。 |
| 复制粘贴 | 单篇可以直接填文章卡片。多篇用「批量粘贴」并沿用 TXT 和 Markdown 的分篇规则。 |

CSV 示例：

```csv
text,title,outlet,date,story_id
"The mayor said, ""The station will reopen in June.""",Station reopening,Example News,2026-12-09,001
```

JSON 示例：

```json
[
  {"text": "The mayor said the station would reopen in June.", "title": "Station reopening", "story_id": "001"}
]
```

TXT、Markdown 和批量粘贴优先使用每篇第一行的 `# 标题` 或 `Title: …`（也支持 `标题：…`）。如果没有显式标记，程序根据首行独立成段、最多 160 字符、结尾没有句末标点这几个条件推测标题。其余情况用文件名作为标题并保留整段正文，粘贴时标题留空。批量粘贴可以在文章卡片上预览和调整。例如：

```text
# Station reopening
The mayor said the station would reopen in June.

---ARTICLE---

Title: Hospital expansion
The hospital reported that a new wing would open next year.
```

**增强版 CSV / JSON** 按导入记录导出，一篇一行或一个对象。保留上传时的字段和值，新增 `newsquote_status`、`newsquote_quotation_count`、`newsquote_alignment_issues`、`newsquote_sources`、`newsquote_quotations`、`newsquote_error`。有同名列时使用下一组可用前缀，例如 `newsquote_2_`。引述和信源列表在 JSON 中是数组，在 CSV 中是同一个单元格内的 JSON。常规报告仍可下载逐条引述 CSV、标准 JSON 或 HTML。

结果区的「按媒体查看」控制党派分布和信源汇总。选中媒体后，两种党派占比以该媒体的对应引述数为分母，信源展开后显示该媒体的引述。空 `outlet` 归入「未注明媒体」，只差大小写或空格的名称视为同一媒体。页首指标、批量对比图、CSV 和 JSON 展示或导出整批结果。HTML 保存页面当前的媒体视图。

## 1. Python 包与进阶配置

### Python 包

需要 Python 3.10 或更高版本。在仓库根目录从源码安装。安装后的运行无需第三方 Python 依赖。

```bash
python -m pip install .
quotation-analyze --demo -o demo-report.json
quotation-analyze --schema -o report.schema.json
```

构建 wheel 和源码发行包可使用 `uv build`。如果已有 wheel，可用 `python -m pip install ./quotation_toolkit-0.1.5-py3-none-any.whl` 安装。也可以用 `python -m quotation_toolkit` 运行同样的 CLI 参数。

在线模式可先向指定供应商查询模型列表，再运行提取。`--provider` 支持 `openai`、`deepseek`、`school` 和 `custom`。`custom` 需要提供服务方的 OpenAI 兼容 API Base URL。CLI 在交互式终端会隐藏输入的 API key，也可从 `QUOTATION_API_KEY` 读取。

```bash
quotation-analyze --list-models --provider deepseek
quotation-analyze --provider deepseek --model deepseek-flash \
  --input-json examples/articles.json -o quotation-data.json
```

也可将一篇或多篇 UTF-8 文本路径作为参数。单独的 `.txt` 文件以文件名作为标题，媒体和日期留空。需要信源党籍时间匹配时，使用带日期的 JSON 输入。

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

公开入口包括 `analyze()`、`discover_models()`、`demo_report()`、`report_schema()` 和 `write_report()`。只有一个可用模型，或已配置的预设模型出现在列表中时，`analyze()` 可自动选中它。其余情况下请传入明确的模型 ID。CLI 以退出码 0 表示批次无文章失败，1 表示已生成报告但有文章失败，2 表示输入、连接配置或文件操作有错误。

### Docker 后台运行和模型连接

需要在后台启动时，在仓库根目录运行以下命令。

```bash
docker compose up --build -d
```

后台服务可用 `docker compose stop` 停止。

打开 [http://localhost:8080](http://localhost:8080)。在线分析时粘贴同一服务提供的 **API 地址** 和 **API Key**，再点「连接模型」。接口须兼容 OpenAI Chat Completions，可粘贴 Base URL 或完整的 `/chat/completions` 地址。连接后页面列出可用模型。接口未返回列表时，填写服务方给的模型 ID 再验证。可通过上面的输入方式准备文章，或用「运行离线样例」浏览结果。

连接支持 HTTPS、本机 HTTP 与私有 IPv4 地址上的 HTTP（`10/8`、`172.16/12`、`192.168/16`）。使用内网 HTTP 时，运行 Docker 的电脑和容器需要能访问该内网，模型请求以未加密的 HTTP 发送。

用预构建镜像交付时，从仓库根目录运行以下命令。预构建镜像的目标平台为 Linux ARM64。其他平台可通过上面的 Compose 命令从源码构建本机架构镜像。

```bash
docker load -i /path/to/quotation-web-0.1.5-linux-arm64.tar.gz
docker compose up --no-build -d
```

Compose 默认将服务绑定到本机端口 8080。可用 `QUOTATION_PORT=8081 docker compose up -d` 更换外部端口。网页根据地址在后台选用相应的接口参数。

| 配置项 | 作用 |
| --- | --- |
| `GEMMA_API_BASE_URL`、`GEMMA_MODEL` | 用于已部署的 CLI 私有网关预设 |
| `GEMMA_JSON_MODE` | Gemma 的输出约束，可选 `auto`、`schema`、`json`、`prompt` |
| `GEMMA_DISABLE_THINKING` | 默认 `1`，在接口支持时关闭 Gemma thinking |
| `GEMMA_MAX_TOKENS`、`GEMMA_RETRY_TOKENS`、`GEMMA_TIMEOUT` | 默认输出预算 2048、截断重试预算 8192、模型 HTTP 超时 120 秒；页面“高级设置”里也可按本次请求覆盖 |
| `WIKIDATA_USER_AGENT`、`WIKIDATA_HTTPS_PROXY` | 设置 Wikimedia 客户端标识和 Wikidata 专用的可选 HTTPS 代理 |
| `WIKIDATA_API_URL`、`WIKIDATA_TIMEOUT` | 覆盖 Wikidata API 地址（默认 `https://www.wikidata.org/w/api.php`）和单次请求超时（默认 12 秒） |

如果党籍一栏长期显示“Wikidata 暂不可用”“连接超时”或“请求被限流”，先打开页面右上角的信源库状态，或直接访问 `/api/wikidata-health` 查看延迟和原因。Docker 内的容器走独立网络：宿主机上的代理要写成 `http://host.docker.internal:10808` 这类容器可达的地址，而不是 `127.0.0.1`。容器访问被阻断时，可在 `.env` 中设置 `WIKIDATA_HTTPS_PROXY` 后重启。

在线模式把正文发送给选定的模型服务，只将姓名或实体 ID 用于查询 Wikidata。API key 仅用于模型请求。离线样例使用示意文本和预置数据，不发外部请求。容器默认只对本机开放，应用没有账户、数据库或持久化作业队列。

## 2. 从输入文本到模型返回

```text
文章正文 → 段落编号 → Chat Completions → 模型定位器 JSON
         → 回到原文对齐 → 生成三色句子 → Wikidata 查信源与党籍
         → 汇总 → 版本化 JSON
```

Python 包每批接受 1–40 篇，网页每批接受 1–1,000 篇，每篇正文均以上限 50,000 字符处理。输入对象的必填字段是 `text`，可选字段是 `title`、`outlet`、`date`。日期填写 `YYYY-MM-DD`。空行划分段落，在请求中添加 `[P1]`、`[P2]` 等编号。系统消息使用修订后的 [v4.1 英文 prompt](src/quotation_toolkit/data/quotation_extraction_v4_1_model_en.md)。模型的用户消息包含内部文章 ID 和带段落编号的正文，标题、媒体与日期留给程序做展示和后续查询。

v4.1 对同一归因链只提取最外层，内层引述保留在引述内容中。文章并列转述的独立发言分别提取。`according to` 归因给人物、媒体或文件时，整个短语写入 `signals`。新版报告用 `rule_version: "quotation_extraction_v4_1"` 标识该规则。

### API 外层

使用 `POST /chat/completions`，每次提交一篇文章。程序从 `choices[0].message.content` 读取 JSON 字符串，检查 `choices[0].finish_reason`，并校验模型响应中的文章 ID。供应商可能附带 `model`、`id`、`usage` 或单独的推理字段，最终报告不保存这些原始 API 包装字段。报告顶层 `model` 记录实际请求时选择的模型 ID。

Gemma 默认尝试 `json_schema`。接口明确拒绝该约束时，自动尝试 JSON 对象模式，再退到 prompt 约束。DeepSeek 默认用 JSON 对象模式。遇到网络错误、截断或无效 JSON 时做有限重试。接口认证或模型地址错误会记录失败并停止后续模型请求。完整的模拟 HTTP 响应见 [model-response.json](examples/model-response.json)。

### `message.content` 内的 `quote_compact_v1`

| 层级 | 字段 | 用途 |
| --- | --- | --- |
| 顶层 | `article_id` | 对应本次请求的文章 ID |
| 顶层 | `entities` | 文章级实体表。每个实体含 `id`、`name`、`anchor`，可含 `descriptions` |
| 顶层 | `quotes` | 按正文顺序排列的引述记录 |
| 顶层 | `review` | 模型提出的复核项，每项含 `quote`、`evidence`、`question` |
| `quotes[]` | `id`、`type`、`source` | 记录 ID、类型 `direct / indirect / mixed`，以及对应的实体 ID |
| `quotes[]` | `mention`、`signals`、`content` | 信源原文、引述动词或短语、被引述内容的定位器，后两项可以有多个片段 |
| `quotes[]` | `context` | 与记录相关的原文段落编号 |
| `quotes[]` | `coref`、`signal_basis` | 可选。前者记录指代表达和目标实体。后者说明引述动词是沿用前文 `inherited`，还是原文省略 `omitted` |

短定位器写成 `["P1","said"]`。如果同一段内文字重复，可加第几次出现的序号，序号从 1 开始。范围定位器写成 `{"from":["P1","first words"],"to":["P2","last words"]}`。匿名信源仍可保留引述。没有可定位的内容时，模型可以输出空引述数组并提交复核项。

## 3. Python 包的处理与 JSON 标准

1. **定位原文。** `selector_recovery.py` 提取可唯一匹配的定位器，兼容单个定位器省略外层列表、空格和直弯引号差异。仍有必需的动词或宾语缺失时，`model.py` 向同一模型发送一次只补缺项的请求，接受能在原文定位且保留已有有效位置的结果。`_v4.py` 将定位器转为从零开始的 Unicode 字符区间 `[start, end)`，检查文章 ID、引用关系、锚点唯一性、片段顺序和上下文段落。`analysis.py` 恢复信源原文、归因词和引述内容。`evidence.py` 裁出原文句子，保留间隔文字、引号和标点。跨句或跨段可返回多个原文片段。缺项仍保留在报告中，并带复核标记。
2. **识别信源。** `affiliations.py` 用 Wikidata `wbsearchentities` 搜索姓名及别名，通过原文中的职位等描述区分同名实体。使用 `wbgetentities` 读取人物类别与党籍记录。匿名、非个人、无法定位或有歧义的信源各有状态。
3. **查询时间对应的党籍。** 程序以文章发布日期匹配 `P102` 和 `P580 / P582 / P585` 时间限定符。时间证据不足时标为 `undated`，记录冲突时标为 `conflict`。仅 `confirmed` 进入已确认党籍分布。信源按 Wikidata QID 跨篇合并，未确认身份的信源按文章保留。Wikidata 超时会重试一次，失败不会删掉引述。
4. **生成报告。** `report.py` 由同一份对齐结果生成逐篇状态、逐条引述和聚合表，并给 Python 调用与网页 JSON 下载使用。

正式格式是 [report.schema.json](src/quotation_toolkit/data/report.schema.json)（JSON Schema Draft 2020-12），完整输出示例是 [demo-report.json](examples/demo-report.json)。当前 `schema_version` 为 `1.0.0`，`rule_version` 为 `quotation_extraction_v4_1`，`model_output_format` 为 `quote_compact_v1`。三者分别标记导出格式、提取规则和模型内部结构。

| JSON 位置 | 字段和含义 |
| --- | --- |
| 顶层 | `mode` 区分真实在线处理 `live` 与离线样例 `demo`。另有模型 ID、UTC 生成时间 `generated_at` 和党籍说明 `disclaimer` |
| `articles[]` | `article_index`、`title`、`outlet`、`published`、`status`、`quotation_count`、`alignment_issues`、`error`。即使处理失败或没有引述，文章条目仍保留 |
| `quotations[]` | `article_index` 关联文章，同时附标题、媒体、日期。该数字仅作数据关联。页面不显示内部文章或引述编号 |
| `quotations[]` | `source_name` 是归一后的信源名。原文信源、引述动词和宾语分别在 `source_mention`、`reporting_cues[]`、`quote_segments[]` |
| `quotations[]` | `quotation_type`、`signal_basis` 描述引述类型和归因方式。`alignment_needs_review` 标记引述内容或必需的归因词定位不完整 |
| `quotations[].sentences[]` | `text` 是原文句子或涉及的原文片段。`segments[]` 依次给出 `role` 和 `text`。角色 `source`、`cue`、`object`、`plain` 分别是信源、引述动词、宾语和其余原文。拼接各段应等于 `text` |
| `quotations[]` | `party`、`party_id`、`party_category`、`party_status`、`party_as_of` 给出党籍、分类、状态与核对日期 |
| `quotations[]` | `wikidata_id`、`entity_url`、`evidence_url`、`reference_urls[]`、`statement_ids[]` 保留身份与党籍证据 |
| `summary` | 文章提交、完成和失败数，引述总数 `total_quotes`、已匹配党籍数 `tagged_quotes`、覆盖率 `coverage` |
| `summary.distribution[]` | `count` 是类别引述数。`tagged_share` 以已匹配党籍引述为分母，`all_share` 以全部引述为分母。百分比取值为 0–100，分母为 0 时为 `null` |
| `summary.unconfirmed[]` | 按状态汇总未确认党籍的引述，从分析缺失中区分匿名、歧义、无记录、网络异常等情况 |
| `summary.sources[]` | 每个信源组的名称、QID、链接、引述数、文章数、类型和「党派或状态」分布。`quotation_indexes` 从 1 开始，指向 `quotations[]` 的位置 |

缺失的文本值用空字符串，缺失的列表用 `[]`。能识别的党派类别为 `democratic`、`republican`、`independent`、`other`。有党名但日期不匹配或存疑时可保留党名，统计仍依赖 `party_status == "confirmed"`。

## 4. 网页从哪些字段继续处理

网页前端在 [web/quotation_web/static/app.js](web/quotation_web/static/app.js)。`POST /api/check` 通过 `base_url` 和 `key` 请求模型列表。手动验证时还会提交 `model`。用户开始分析后，`POST /api/analyze` 以 NDJSON 逐行返回事件。流中的中间数据服务于实时展示，只有 `done.report` 是上节定义的正式导出 JSON。

`POST /api/import` 在本地解析 `{ "files": [{ "name": "articles.csv", "text": "…" }] }`。空文件名表示批量粘贴。它返回规范化的文章字段，以及 CSV/JSON 对应的原始数据。浏览器把上传结果加入待分析批次，按提交顺序与 `done.report` 的 `article_index` 对应，在下载增强版时合并字段。附加列用于导出，模型只接收分析所需的文章内容。

超过 40 篇的批次逐篇更新进度，在完成后生成整批统计和媒体筛选结果。信源原文在展开时加载，HTML 下载包含所选视图的完整引述。

| NDJSON 字段 | 网页用途 |
| --- | --- |
| `start.total / mode / model / generated_at / disclaimer` | 设置批次文章数、模式提示、模型和报告说明，清空上批结果 |
| `progress.stage / title` | 显示提取或查询进度。内部文章 ID 只用于事件关联 |
| `article.article.id / title / outlet / date / status / error` | 保存文章结果、显示媒体与日期、呈现文章失败 |
| `article.article.quotes[] / sources{}` | 通过 `quote.source` 关联信源并为信源卡片定位各条引述 |
| `source.article_id / source.id / source.affiliation` | 单个信源查完即刷新已缓存文章中的身份与党籍 |
| `article.outlet / source.outlet / done.outlets` | 常规批次随事件更新媒体结果，单一媒体时复用批次 `summary`。超过 40 篇时在 `done.outlets` 中返回媒体汇总 |
| `summary.sources[].quote_refs` | 将信源汇总指向每篇的内部引述记录。跨篇合并由 Python 完成，浏览器按引用展开原文 |
| `quotes[].sentences[].segments[]` | 逐片段渲染原文。绿色为信息源，黄色为引述动词，蓝色为宾语。缺失或冲突的定位不会生成假的高亮 |
| `article.article.sources[source_id].affiliation` | 显示党名、查询状态、Wikidata 条目、党籍记录及证据链接。`sources` 是以信源 ID 为键的对象 |
| `summary.distribution / total_quotes / tagged_quotes / coverage / done / failed` | 渲染顶部指标、两种分母的党派条形分布和处理状态 |
| `done.report` | JSON 直接下载后端报告。CSV 从其中的 `quotations[]` 投影，一条引述一行，原文片段展开为多行单元格。HTML 保存当前展示及内嵌样式 |

`coref`、`context` 和模型的 `review` 主要用于定位校验。复核结果通过错误数和定位标记体现，网页和最终 JSON 不逐项输出模型复核问题。浏览器连接中断时，已显示的内容可作为 HTML 保存。CSV 和标准 JSON 等待后端生成 `done.report`。

## 5. 维护和提交到 GitHub

| 路径 | 修改入口 |
| --- | --- |
| `src/quotation_toolkit/model.py` | 接入供应商、模型发现、JSON 约束和模型响应解析 |
| `src/quotation_toolkit/data/quotation_extraction_v4_1_model_en.md`、`_v4.py` | 提取规则、原文定位和结构校验 |
| `src/quotation_toolkit/analysis.py`、`evidence.py`、`affiliations.py` | 引述展开、高亮、实体匹配、党籍判定和汇总 |
| `src/quotation_toolkit/pipeline.py`、`report.py` | 批次编排、进度事件和正式导出格式 |
| `src/quotation_toolkit/data/report.schema.json` | Python 和网页统一的导出契约 |
| `web/quotation_web/__main__.py`、`web/quotation_web/static/` | 本地 HTTP 接口，以及网页和导出操作 |
| `tests/`、`examples/` | 测试、模拟模型返回和可对照的输入输出 |

从项目根目录运行回归测试。测试使用本机临时端口和模拟上游，覆盖模型发现、输出降级、原文对齐、党籍时间区间、网络超时和网页流式输出。

```bash
PYTHONPATH=src:web python -m unittest discover -s tests
uv build
docker compose config --quiet
```

改动模型字段时，同时检查 prompt、`model.py` 内的模型约束、`_v4.py` 的对齐规则和示例响应。改动导出字段时，同时更新 `report.py`、JSON Schema、本文字段表和 CSV 列映射。改动党籍逻辑时，用缺日期、同名、换党、匿名和网络失败的样例回归。

源码压缩包解开后的这一层就是 GitHub 仓库根目录。提交源码、测试、示例和 Compose 配置。研究语料、导出结果、凭证和构建缓存应留在仓库之外。wheel 和 Docker 预构建镜像可以作为 Release 附件单独发布。网页需要 Python 后端，运行位置是本机 Docker 或其他容器运行环境。

如果使用空的 GitHub 仓库，在交付目录里初始化 Git，并将下面的占位地址换成自己的远端地址。

```bash
git init -b main
git add .
git commit -m "Initial Quotation Toolkit release"
git remote add origin https://github.com/OWNER/REPOSITORY.git
git push -u origin main
```
