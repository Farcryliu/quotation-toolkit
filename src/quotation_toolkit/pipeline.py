"""Shared model, alignment, Wikidata and report pipeline."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
import time

from .affiliations import DISCLAIMER, Wikidata, environment_number
from .analysis import annotate_sources, article_result, extracted_article, normalize_name, summarize
from .example import example_articles, example_draft, example_wikidata
from .model import MAX_ARTICLES, ModelClient, ModelError, prepare_articles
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


def _outlet_key(article):
    return " ".join(article["outlet"].split()).casefold()


def _wikidata_concurrency():
    return environment_number("WIKIDATA_CONCURRENCY", 4, 1, 8)


def _prewarm_sources(results, wiki, cache):
    """Resolve distinct source names concurrently before streaming article events."""
    pending = []
    seen = set()
    for result in results:
        if result["status"] != "enriching":
            continue
        for source in result.get("sources", {}).values():
            key = normalize_name(source["name"])
            if not key or key in seen or key in cache:
                continue
            seen.add(key)
            pending.append((key, source, result["date"]))
    workers = _wikidata_concurrency()
    if len(pending) <= 1 or workers <= 1:
        return
    with ThreadPoolExecutor(max_workers=min(workers, len(pending))) as pool:
        futures = [(key, pool.submit(wiki.resolve, source, published)) for key, source, published in pending]
        for key, future in futures:
            cache[key] = future.result()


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
    by_outlet = {}
    compact = len(articles) > MAX_ARTICLES

    def outlet_snapshot(key):
        group = by_outlet[key]
        outlet = {"key": key, "label": group[0]["outlet"], "article_count": len(group)}
        if len(group) != len(results):
            outlet["summary"] = summarize(group)
        return outlet

    def send(event, *, snapshot=False, updated_article=None, **fields):
        if emit is None:
            return
        if snapshot:
            fields["summary"] = summarize(results)
        if updated_article is not None:
            key = _outlet_key(updated_article)
            if snapshot:
                fields["outlet"] = outlet_snapshot(key)
            else:
                fields["outlet_key"] = key
        emit({"event": event, **fields})

    def record_article(result):
        results.append(result)
        by_outlet.setdefault(_outlet_key(result), []).append(result)
        send("article", snapshot=not compact, updated_article=result, article=result)

    send("start", snapshot=True, total=len(articles), **metadata)
    for index, article in enumerate(articles, 1):
        send("progress", stage="extracting", current=index, article_id=article["article_id"], title=article["title"])
        try:
            if demo_delay:
                time.sleep(demo_delay)
            draft = example_draft(article) if demo else client.extract(article)
            result = extracted_article(article, draft)
        except ModelError as error:
            result = {**article_result(article), "status": "failed", "error": str(error)}
            record_article(result)
            if error.status in {401, 403, 404}:
                for pending in articles[len(results):]:
                    failure = {**article_result(pending), "status": "failed", "error": "模型连接失败，未提交。"}
                    record_article(failure)
                break
            continue
        record_article(result)
    best = best_anchors(results)
    for result in results:
        if result["status"] == "enriching":
            _apply_best_anchors(result, best)
    cache = {}
    if not demo:
        _prewarm_sources(results, wiki, cache)
    for index, result in enumerate(results, 1):
        if result["status"] != "enriching":
            continue
        send("progress", stage="enriching", current=index, article_id=result["id"], title=result["title"])
        if demo_delay:
            time.sleep(demo_delay)
        for source in annotate_sources(result, wiki, cache):
            if not compact:
                send("source", snapshot=True, updated_article=result, article_id=result["id"], source=source)
        send("article", snapshot=not compact, updated_article=result, article=result)
    summary = summarize(results)
    report = build_report(results, summary, metadata)
    final_outlets = {"outlets": [outlet_snapshot(key) for key in by_outlet]} if compact and emit is not None else {}
    send("done", summary=summary, report=report, **final_outlets)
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
