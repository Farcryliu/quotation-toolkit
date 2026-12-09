"""The versioned report shared by the Python API and the web export."""

import json
from importlib.resources import files
from pathlib import Path

from ._v4 import OUTPUT_FORMAT, RULE_VERSION


SCHEMA_VERSION = "1.0.0"


def report_schema():
    """Return the bundled JSON Schema for a completed analysis report."""
    return json.loads(files("quotation_toolkit").joinpath("data", "report.schema.json").read_text(encoding="utf-8"))


def write_report(report, path):
    """Write a UTF-8 JSON report and return its path."""
    result = Path(path)
    result.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def quotation_row(article, index, quote):
    source = article["sources"][quote["source"]]
    party = source["affiliation"]
    kind = quote["type"] if quote["type"] in ("direct", "indirect", "mixed") else "unknown"
    basis = quote["signal_basis"]
    if basis not in ("explicit", "inherited", "omitted"):
        basis = "unknown"
    return {
        "article_index": index,
        "outlet": article["outlet"],
        "title": article["title"],
        "published": article["date"],
        "published_at": article.get("published_at", ""),
        "source_name": party.get("name") or source["name"],
        "source_mention": quote["mention"],
        "reporting_cues": quote["signals"],
        "signal_basis": basis,
        "quote_segments": quote["content"],
        "quotation_type": kind,
        "sentences": quote["sentences"],
        "alignment_needs_review": quote["needs_alignment"],
        "party": party.get("party", ""),
        "party_id": party.get("party_id", ""),
        "party_category": party.get("category", ""),
        "party_status": party["status"],
        "party_as_of": party.get("as_of", ""),
        "wikidata_id": party.get("qid", ""),
        "entity_url": party.get("entity_url", ""),
        "evidence_url": party.get("evidence_url", ""),
        "reference_urls": party.get("references", []),
        "statement_ids": party.get("statement_ids", []),
    }


def build_report(results, summary, metadata):
    articles, quotations, indexes = [], [], {}
    for index, article in enumerate(results, 1):
        articles.append({
            "article_index": index,
            "title": article["title"],
            "outlet": article["outlet"],
            "published": article["date"],
            "published_at": article.get("published_at", ""),
            "status": article["status"],
            "quotation_count": len(article["quotes"]),
            "alignment_issues": article["alignment_issues"],
            "error": article.get("error", ""),
        })
        for quote in article["quotes"]:
            quotations.append(quotation_row(article, index, quote))
            indexes[(article["id"], quote["id"])] = len(quotations)
    sources = []
    for group in summary["sources"]:
        sources.append({
            "source_name": group["name"],
            "wikidata_id": group.get("qid") or "",
            "entity_url": group.get("url") or "",
            "quotation_count": group["quotes"],
            "article_count": group["articles"],
            "counts_by_type": dict(group["types"]),
            "counts_by_party_or_status": dict(group["updates"]),
            "quotation_indexes": [indexes[tuple(ref)] for ref in group["quote_refs"]],
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "rule_version": RULE_VERSION,
        "model_output_format": OUTPUT_FORMAT,
        **metadata,
        "summary": {
            "articles_submitted": len(articles),
            "articles_completed": summary["done"] - summary["failed"],
            "articles_failed": summary["failed"],
            "total_quotes": summary["total_quotes"],
            "tagged_quotes": summary["tagged_quotes"],
            "coverage": summary["coverage"],
            "distribution": summary["distribution"],
            "unconfirmed": summary["unconfirmed"],
            "sources": sources,
        },
        "articles": articles,
        "quotations": quotations,
    }
