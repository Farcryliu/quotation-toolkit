"""Shared model, alignment, Wikidata and report pipeline."""

from datetime import datetime, timezone
import time

from .affiliations import DISCLAIMER, Wikidata
from .analysis import annotate_sources, article_result, extracted_article, normalize_name, summarize
from .example import example_articles, example_draft, example_wikidata
from .model import ModelClient, ModelError, prepare_articles
from .report import build_report


def connect(api_key, *, provider, base_url="", model="", factory=ModelClient):
    if not isinstance(api_key, str) or len(api_key) > 1024:
        raise ValueError("请粘贴有效的 API key。")
    key = api_key.strip()
    if not key or not key.isascii() or any(char.isspace() for char in key):
        raise ValueError("请粘贴有效的 API key。")
    if (not isinstance(provider, str) or not all(isinstance(value, str) for value in (base_url, model))
            or len(base_url) > 2048 or len(model) > 251):
        raise ValueError("连接配置无效。")
    return factory(key, provider=provider, base_url=base_url.strip(), model=model.strip())


def _anchor_score(source):
    anchor = source.get("anchor") or ""
    descriptions = source.get("descriptions") or []
    return (sum(len(str(text).split()) for text in descriptions), len(anchor.split()))


def best_anchors(results):
    """The most descriptive context each distinct source name has in the batch."""
    best = {}
    for result in results:
        for source in result.get("sources", {}).values():
            key = normalize_name(source.get("name", ""))
            if not key or key == "unknown":
                continue
            if key not in best or _anchor_score(source) > _anchor_score(best[key]):
                best[key] = source
    return best


def _apply_best_anchors(result, best):
    for source in result.get("sources", {}).values():
        richer = best.get(normalize_name(source.get("name", "")))
        if richer is None or richer is source:
            continue
        if richer.get("anchor"):
            source["anchor"] = richer["anchor"]
        if richer.get("descriptions"):
            source["descriptions"] = richer["descriptions"]
        if richer.get("mentions"):
            source["mentions"] = richer["mentions"]


def run_batch(articles, client=None, *, wikidata=None, emit=None, demo=False, demo_delay=0):
    """Run prepared articles; send optional incremental events to the local web UI.

    Extraction runs first for the whole batch, then Wikidata enrichment resolves
    each distinct source name once, using the most descriptive anchor the batch
    found for that name.
    """
    wiki = Wikidata(example_wikidata) if demo else wikidata if wikidata is not None else Wikidata()
    metadata = {
        "mode": "demo" if demo else "live",
        "model": "内置样例" if demo else client.model,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "disclaimer": DISCLAIMER,
    }
    results = []

    def send(event, *, snapshot=False, **fields):
        if emit is not None:
            if snapshot:
                fields["summary"] = summarize(results)
            emit({"event": event, **fields})

    send("start", snapshot=True, total=len(articles), **metadata)
    for article in articles:
        send("progress", stage="extracting", article_id=article["article_id"], title=article["title"])
        try:
            if demo_delay:
                time.sleep(demo_delay)
            draft = example_draft(article) if demo else client.extract(article)
            result = extracted_article(article, draft)
        except ModelError as error:
            result = {**article_result(article), "status": "failed", "error": str(error)}
            results.append(result)
            send("article", snapshot=True, article=result)
            if error.status in {401, 403, 404}:
                for pending in articles[len(results):]:
                    failure = {**article_result(pending), "status": "failed", "error": "模型连接失败，未提交。"}
                    results.append(failure)
                    send("article", snapshot=True, article=failure)
                break
            continue
        results.append(result)
        send("article", snapshot=True, article=result)
    best = best_anchors(results)
    cache = {}
    for result in results:
        if result["status"] != "enriching":
            continue
        send("progress", stage="enriching", article_id=result["id"], title=result["title"])
        if demo_delay:
            time.sleep(demo_delay)
        _apply_best_anchors(result, best)
        for source in annotate_sources(result, wiki, cache):
            send("source", snapshot=True, article_id=result["id"], source=source)
        send("article", snapshot=True, article=result)
    summary = summarize(results)
    report = build_report(results, summary, metadata)
    send("done", summary=summary, report=report)
    return report


def discover_models(api_key, *, provider="custom", base_url=""):
    """Return model IDs offered by the selected API endpoint."""
    return connect(api_key, provider=provider, base_url=base_url).discover()


def analyze(articles, *, api_key, provider="custom", base_url="", model=""):
    """Extract and enrich articles, returning a report matching the bundled schema."""
    prepared = prepare_articles(articles)
    client = connect(api_key, provider=provider, base_url=base_url, model=model)
    if not client.model:
        selected = client.discover().get("selected", "")
        if not selected:
            raise ValueError("请先调用 discover_models 查看可用模型，并传入明确的 model ID。")
        client = connect(api_key, provider=provider, base_url=base_url, model=selected)
    return run_batch(prepared, client)


def demo_report():
    """Generate a sample report entirely from bundled demonstration data."""
    return run_batch(prepare_articles(example_articles()), demo=True)
