"""Expand v4 anchors and aggregate the current batch."""

from collections import Counter
import re

from .affiliations import CATEGORY_LABELS, STATUS_LABELS, outcome, strip_titles
from .evidence import article_sentences, quote_sentences
from .model import runner, validate_draft
from .selector_recovery import normalize_locations


def normalize_name(name):
    """Canonical identity key so one spelling of a name is resolved only once."""
    text = strip_titles(str(name or "").strip())
    text = re.sub(r"[“”‘’\"'`«»]", "", text)
    text = re.sub(r"[\.,;:!?()\[\]]", " ", text)
    return " ".join(text.casefold().split())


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
        windows = quote_sentences(article["text"], sentences, quote)
        quotes.append({
            "id": f"Q{index}", "type": quote["type"] if isinstance(quote["type"], str) else "",
            "source": source_id, "mention": mentioned,
            "signals": [runner.span_text(article, span) for span in signal_spans if span],
            "signal_basis": quote["signal_basis"],
            "content": [runner.span_text(article, span) for span in content_spans if span],
            "sentences": windows,
            "needs_alignment": cue_missing or not content_spans or not all(content_spans),
        })
        # The sentence that names the source often states the party too
        # ("Sen. Charles Schumer, a Democrat, said ..."), so hand it to the
        # affiliation step and an explicit party label never needs Wikidata.
        tokens = {token for token in normalize_name(source["name"]).split() if len(token) > 3}
        if tokens:
            context = source.setdefault("context", [])
            for window in windows:
                text = window["text"]
                if text in context or not any(token in text.casefold() for token in tokens):
                    continue
                if len(context) < 4:
                    context.append(text)
    used_sources = {quote["source"] for quote in quotes}
    return {**article_result(article), "status": "enriching", "quotes": quotes,
            "sources": {key: value for key, value in entities.items() if key in used_sources},
            "alignment_issues": len(aligned["validation_issues"])}


def article_result(article):
    return {"id": article["article_id"], "title": article["title"], "date": article["date"],
            "published_at": article.get("published_at", ""), "outlet": article["outlet"], "quotes": [],
            "sources": {}, "alignment_issues": 0}


def annotate_sources(article, wikidata, cache=None):
    """Resolve every source once per distinct name across the whole batch.

    ``cache`` is shared by the caller between articles. The first matching name
    keeps the outcome, so a person named in ten articles costs one lookup.
    """
    for source in article["sources"].values():
        key = normalize_name(source["name"])
        if cache is not None and key in cache:
            source["affiliation"] = cache[key]
            yield source
            continue
        source["affiliation"] = wikidata.resolve(source, article["date"])
        if cache is not None and key:
            cache[key] = source["affiliation"]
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
            if status == "anonymous":
                key = f"anonymous:{article['id']}:{source['id']}"
                group = ""
            else:
                group = "" if status == "unmatched" else match.get("qid") or ""
                key = group or "name:" + normalize_name(match.get("name") or source["name"])
            name = match.get("name") or source["name"]
            aggregate = sources.setdefault(key, {
                "key": key, "name": name, "qid": group,
                "url": match.get("entity_url") if group else None, "quotes": 0, "articles": set(),
                "category": match.get("category") if status in tagged_statuses else "",
                "updates": Counter(), "types": Counter(), "quote_refs": [],
                "tokens": set(normalize_name(name).split()), "tail": normalize_name(name).split()[-1:],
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
    sources = _merge_aliases(sources.values())
    tagged = sum(parties.values())
    distribution = [{"label": label, "key": key, "count": parties[key], "tagged_share": pct(parties[key], tagged),
                     "all_share": pct(parties[key], total)} for key, label in CATEGORY_LABELS.items()]
    distribution.append({"label": "未确认党籍", "key": "unconfirmed", "count": total - tagged,
                         "tagged_share": None, "all_share": pct(total - tagged, total)})
    ranked = sorted(sources, key=lambda group: (-group["quotes"], group["name"].casefold()))
    return {"total_quotes": total, "tagged_quotes": tagged, "coverage": pct(tagged, total),
            "done": article_states["complete"] + article_states["failed"], "failed": article_states["failed"],
            "sources": [{**{key: value for key, value in group.items() if key not in ("tokens", "tail")},
                         "articles": len(group["articles"])} for group in ranked],
            "distribution": distribution,
            "unconfirmed": [{"label": STATUS_LABELS[key], "count": count} for key, count in unresolved.most_common()]}


def _merge_aliases(groups):
    """Fold "Jimmy Wu" into "Jiming “Jimmy” Wu" so one person gets one row.

    Only unresolved, name-keyed groups are folded, and only when the shorter
    name is a token subset of the longer one that ends with the same surname.
    Resolved groups already merge on their Wikidata id.
    """
    ordered = sorted(groups, key=lambda group: -len(group["tokens"]))
    merged = []
    for group in ordered:
        target = None
        if not group["qid"] and len(group["tokens"]) >= 2 and group["tail"]:
            for candidate in merged:
                if candidate["qid"] or len(candidate["tokens"]) < 2:
                    continue
                if group["tokens"] <= candidate["tokens"] and group["tail"] == candidate["tail"]:
                    target = candidate
                    break
        if target is None:
            merged.append(group)
            continue
        target["quotes"] += group["quotes"]
        target["articles"] |= group["articles"]
        target["quote_refs"].extend(group["quote_refs"])
        target["updates"] += group["updates"]
        target["types"] += group["types"]
        if len(group["name"]) > len(target["name"]):
            target["name"] = group["name"]
    return merged
