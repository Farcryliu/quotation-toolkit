"""Normalize web uploads for analysis and retain structured rows for export."""

import csv
from datetime import date, datetime
import io
import json
from pathlib import PurePath
import re

from .model import MAX_ARTICLE_CHARS, MAX_WEB_ARTICLES


ARTICLE_BREAK = re.compile(r"^[ \t]*---ARTICLE---[ \t]*\r?$", re.MULTILINE)
TITLE_LINE = re.compile(r"^(?:#[ \t]+|(?:Title|标题)[ \t]*[:：][ \t]*)(.+)$", re.IGNORECASE)
OPTIONAL_FIELDS = ("title", "outlet", "date", "published_at")


class InputError(ValueError):
    def __init__(self, code, **details):
        super().__init__(code)
        self.code = code
        self.details = details


def csv_rows(text, name):
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        headers = next(reader, [])
        if "text" not in headers or any(not header.strip() for header in headers) or len(set(headers)) != len(headers):
            raise InputError("import.csvHeader", name=name)
        for index, cells in enumerate(reader, 1):
            if not any(cell.strip() for cell in cells):
                continue
            if len(cells) != len(headers):
                raise InputError("import.csvRow", name=name, row=index)
            yield index, dict(zip(headers, cells))
    except csv.Error as error:
        raise InputError("import.csvSyntax", name=name, line=reader.line_num) from error


def json_rows(text, name):
    try:
        value = json.loads(text)
        # Reject nonfinite numbers, which cannot be read as JSON in the browser.
        json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError) as error:
        raise InputError("import.jsonSyntax", name=name) from error
    if isinstance(value, dict):
        value = value["articles"] if "articles" in value and "text" not in value else [value]
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise InputError("import.jsonRows", name=name)
    yield from enumerate(value, 1)


def structured_article(row, name, index):
    details = {"name": name, "row": index}
    text = row.get("text")
    if not isinstance(text, str) or not text.strip():
        raise InputError("import.textRequired", **details)
    article = {"text": text}
    for field in OPTIONAL_FIELDS:
        value = row.get(field)
        if value is not None and not isinstance(value, str):
            raise InputError("import.fieldType", field=field, **details)
        article[field] = (value or "").strip()
    if article["date"]:
        try:
            day = date.fromisoformat(article["date"]).isoformat()
            if day != article["date"]:
                raise ValueError
        except ValueError as error:
            raise InputError("import.date", **details) from error
    if article["published_at"]:
        try:
            moment = datetime.fromisoformat(article["published_at"].replace("Z", "+00:00"))
        except ValueError as error:
            raise InputError("import.timestamp", **details) from error
        article["published_at"] = moment.isoformat()
        article["date"] = article["date"] or moment.date().isoformat()
    return article


def text_articles(text, filename):
    blocks = [block.strip() for block in ARTICLE_BREAK.split(text) if block.strip()]
    for index, block in enumerate(blocks, 1):
        first, _, rest = block.partition("\n")
        first = first.strip()
        heading = TITLE_LINE.fullmatch(first)
        plain_heading = (first[0].isalnum() and not rest.partition("\n")[0].strip()
                         and len(first) <= 160 and bool(rest.strip())
                         and not first.endswith((".", "?", "!", "。", "？", "！", "…")))
        fallback = PurePath(filename).stem if filename else ""
        if fallback and len(blocks) > 1:
            fallback += f" ({index})"
        if heading:
            article = {"title": heading[1].strip(), "text": rest.strip()}
        elif plain_heading:
            article = {"title": first, "text": rest.strip()}
        else:
            article = {"title": fallback, "text": block}
        yield index, article


def import_articles(files):
    if not isinstance(files, list) or not files:
        raise InputError("import.empty")
    if len(files) > MAX_WEB_ARTICLES:
        raise InputError("upload.articleLimit", n=MAX_WEB_ARTICLES)
    records = []
    for file in files:
        if not isinstance(file, dict) or not isinstance(file.get("name"), str) or not isinstance(file.get("text"), str):
            raise InputError("import.invalid")
        filename = file["name"]
        name = filename
        text = file["text"].removeprefix("\ufeff")
        suffix = PurePath(filename).suffix.casefold()
        start = len(records)
        if suffix in {".csv", ".json"}:
            rows = csv_rows(text, name) if suffix == ".csv" else json_rows(text, name)
            entries = ((index, structured_article(row, name, index), row) for index, row in rows)
        elif not filename or suffix in {".txt", ".md", ".markdown"}:
            entries = ((index, article, None) for index, article in text_articles(text, filename))
        else:
            raise InputError("import.extension", name=name)
        for index, article, original in entries:
            if not article["text"].strip():
                raise InputError("import.textRequired", name=name, row=index)
            if len(article["text"]) > MAX_ARTICLE_CHARS:
                raise InputError("import.textTooLong", name=name, row=index)
            if len(records) == MAX_WEB_ARTICLES:
                raise InputError("upload.articleLimit", n=MAX_WEB_ARTICLES)
            records.append({"article": article, "original": original})
        if len(records) == start:
            raise InputError("import.noArticles", name=name)
    return records
