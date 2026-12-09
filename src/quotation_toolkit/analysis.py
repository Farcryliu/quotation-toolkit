"""Expand v4 anchors and aggregate the current batch."""

from collections import Counter

from .affiliations import CATEGORY_LABELS, STATUS_LABELS, outcome
from .evidence import article_sentences, quote_sentences
from .model import runner, validate_draft
from .selector_recovery import normalize_locations


def extracted_article(article, draft):
    validate_draft(draft, article)
    draft = normalize_locations(draft, article, runner)
    # A broken optional review reference must not discard the extracted quotes.
    draft = {**draft, "review": [item for item in draft["review"] if item.get("quote") is None
                                or isinstance(item.get("quote"), str)]}
    aligned = runner.align_draft(draft, article)
    sentences = article_sentences(article)
    entities = {}
    for entity in aligned["entities"]:
        if not isinstance(entity["id"], str):
            continue
        entities[entity["id"]] = {
            "id": entity["id"], "name": entity["name"] if isinstance(entity["name"], str) else "UNKNOWN",
            "anchor": runner.span_text(article, entity["anchor_span"]),
            "mentions": [],
            "descriptions": [runner.span_text(article, span) for span in entity["description_spans"] if span],
            "affiliation": outcome("pending"),
        }
    quotes = []
    for index, quote in enumerate(aligned["quotes"], 1):
        source_id = quote["source"] if isinstance(quote["source"], str) else None
        source = entities.get(source_id)
        if not source:
            source_id = f"UNKNOWN-{index}"
            source = entities[source_id] = {"id": source_id, "name": "UNKNOWN", "anchor": "", "descriptions": [],
                                            "affiliation": outcome("anonymous")}
        mentioned = runner.span_text(article, quote["mention_span"])
        source.setdefault("mentions", []).append(mentioned)
        signal_spans = quote["signal_spans"]
        content_spans = quote["content_spans"]
        cue_missing = quote["signal_basis"] != "omitted" and (not signal_spans or not all(signal_spans))
        quotes.append({
            "id": f"Q{index}", "type": quote["type"] if isinstance(quote["type"], str) else "",
            "source": source_id, "mention": mentioned,
            "signals": [runner.span_text(article, span) for span in signal_spans if span],
            "signal_basis": quote["signal_basis"],
            "content": [runner.span_text(article, span) for span in content_spans if span],
            "sentences": quote_sentences(article["text"], sentences, quote),
            "needs_alignment": cue_missing or not content_spans or not all(content_spans),
        })
    used_sources = {quote["source"] for quote in quotes}
    return {**article_result(article), "status": "enriching", "quotes": quotes,
            "sources": {key: value for key, value in entities.items() if key in used_sources},
            "alignment_issues": len(aligned["validation_issues"])}


def article_result(article):
    return {"id": article["article_id"], "title": article["title"], "date": article["date"],
            "published_at": article.get("published_at", ""), "outlet": article["outlet"], "quotes": [],
            "sources": {}, "alignment_issues": 0}


def annotate_sources(article, wikidata):
    for source in article["sources"].values():
        source["affiliation"] = wikidata.resolve(source, article["date"])
        yield source
    article["status"] = "complete"


def pct(part, total):
    return round(100 * part / total, 1) if total else None


def summarize(articles):
    tagged_statuses = {"confirmed", "stated"}
    parties, sources, unresolved = Counter(), {}, Counter()
    article_states = Counter(article["status"] for article in articles)
    total = 0
    for article in articles:
        for quote in article["quotes"]:
            total += 1
            source = article["sources"][quote["source"]]
            match = source["affiliation"]
            status = match["status"]
            if status in tagged_statuses:
                parties[match["category"]] += 1
            else:
                unresolved[status] += 1
            group = match.get("qid") if status != "unmatched" else None
            key = group or f"{article['id']}:{source['id']}"
            aggregate = sources.setdefault(key, {
                "key": key, "name": match.get("name", source["name"]), "qid": group,
                "url": match.get("entity_url") if group else None, "quotes": 0, "articles": set(),
                "category": match.get("category") if status in tagged_statuses else "",
                "updates": Counter(), "types": Counter(), "quote_refs": [],
            })
            aggregate["quotes"] += 1
            aggregate["articles"].add(article["id"])
            aggregate["quote_refs"].append([article["id"], quote["id"]])
            if status in tagged_statuses:
                label = CATEGORY_LABELS[match["category"]]
                if status == "stated":
                    label += "（原文标注）"
            else:
                label = STATUS_LABELS[status]
            aggregate["updates"][label] += 1
            if quote["type"] in {"direct", "indirect", "mixed"}:
                aggregate["types"][quote["type"]] += 1
    tagged = sum(parties.values())
    distribution = [{"label": label, "key": key, "count": parties[key], "tagged_share": pct(parties[key], tagged),
                     "all_share": pct(parties[key], total)} for key, label in CATEGORY_LABELS.items()]
    distribution.append({"label": "未确认党籍", "key": "unconfirmed", "count": total - tagged,
                         "tagged_share": None, "all_share": pct(total - tagged, total)})
    ranked = sorted(sources.values(), key=lambda group: (-group["quotes"], group["name"].casefold()))
    return {"total_quotes": total, "tagged_quotes": tagged, "coverage": pct(tagged, total),
            "done": article_states["complete"] + article_states["failed"], "failed": article_states["failed"],
            "sources": [{**group, "articles": len(group["articles"])} for group in ranked],
            "distribution": distribution,
            "unconfirmed": [{"label": STATUS_LABELS[key], "count": count} for key, count in unresolved.most_common()]}
