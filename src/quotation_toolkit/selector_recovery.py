"""Recover reporting cues and quoted content from the submitted article."""

from collections import Counter
import re


FIELDS = ("signals", "content")
ALIASES = {"signals": ("signal", "reporting_cue", "reporting_verb"),
           "content": ("quoted_content", "quote_content", "object")}
PARAGRAPH_ID = re.compile(r"P[1-9][0-9]*\Z")

# Entity anchors name a person or institution once, so a wider tolerance than the
# quotation fields is safe: case, full-width forms, hyphen family, smart quotes and
# NBSP are all things a model may normalize away when copying text verbatim.
ANCHOR_PUNCTUATION = {
    "'": "['’‘]", "’": "['’‘]", "‘": "['’‘]",
    '"': '["“”]', '“': '["“”]', '”': '["“”]',
    "-": "[-‐‑–—]", "‐": "[-‐‑–—]", "‑": "[-‐‑–—]", "–": "[-‐‑–—]", "—": "[-‐‑–—]",
}


def located(selector, article, runner):
    try:
        return runner.locate(selector, article)
    except runner.AlignmentError:
        return None


def selector_list(value):
    if not isinstance(value, list):
        return [] if value is None else [value]
    if (len(value) in (2, 3) and isinstance(value[0], str) and PARAGRAPH_ID.fullmatch(value[0])
            and isinstance(value[1], str)):
        return [value]
    return value


def exact_selector(needle, paragraph_ids, article):
    """Tolerate whitespace and smart punctuation differences, retaining the exact original."""
    needle = needle.strip()
    if not needle:
        return None
    punctuation = {"'": "['’‘]", "’": "['’‘]", "‘": "['’‘]",
                   '"': '["“”]', '“': '["“”]', '”': '["“”]'}
    pattern = "".join(r"\s+" if part.isspace() else punctuation.get(part, re.escape(part))
                      for part in re.findall(r"\s+|\S", needle))
    if re.match(r"\w", needle[0]):
        pattern = r"(?<!\w)" + pattern
    if re.match(r"\w", needle[-1]):
        pattern += r"(?!\w)"
    found = None
    for paragraph in article["paragraphs"]:
        if paragraph["id"] not in paragraph_ids:
            continue
        original = article["text"][slice(*paragraph["span"])]
        for match in re.finditer(pattern, original):
            if found is not None:
                return None
            exact = match.group()
            occurrence, offset = 1, original.find(exact)
            while offset < match.start():
                occurrence += 1
                offset = original.find(exact, offset + 1)
            found = [paragraph["id"], exact, occurrence]
    return found


def _char_pattern(char):
    variants = {char}
    if char == "\u3000":
        variants.add(" ")
    elif "\uff01" <= char <= "\uff5e":
        variants.add(chr(ord(char) - 0xFEE0))
    elif "!" <= char <= "~":
        variants.add(chr(ord(char) + 0xFEE0))
    return "(?:" + "|".join(re.escape(value) for value in sorted(variants)) + ")"


def _anchor_pattern(needle):
    pattern = "".join(r"\s+" if part.isspace() else ANCHOR_PUNCTUATION.get(part, _char_pattern(part))
                      for part in re.findall(r"\s+|\S", needle))
    if re.match(r"\w", needle[0]):
        pattern = r"(?<!\w)" + pattern
    if re.match(r"\w", needle[-1]):
        pattern += r"(?!\w)"
    return pattern


def _anchor_needle(selector):
    if isinstance(selector, str):
        return selector
    if isinstance(selector, list) and len(selector) in (2, 3) and isinstance(selector[1], str):
        return selector[1]
    if isinstance(selector, dict) and isinstance(selector.get("text"), str):
        return selector["text"]
    return ""


def anchor_selector(needle, article):
    """Recover an entity anchor or description; commit to the first occurrence.

    Unlike quotation fields an entity anchor is evidence of identity, so an
    ambiguous phrase is still usable: pick the first location and pin it with an
    explicit occurrence number.
    """
    needle = _anchor_needle(needle).strip()
    if not needle:
        return None
    pattern = _anchor_pattern(needle)
    for paragraph in article["paragraphs"]:
        original = article["text"][slice(*paragraph["span"])]
        match = re.search(pattern, original, re.IGNORECASE)
        if not match:
            continue
        exact = match.group()
        occurrence, offset = 1, original.find(exact)
        while offset != -1 and offset < match.start():
            occurrence += 1
            offset = original.find(exact, offset + 1)
        return [paragraph["id"], exact, occurrence]
    return None


def normalize_entity(entity, article, runner):
    """Align an entity anchor/descriptions, falling back to the bare name.

    A model can expand or retitle an anchor ("New York Gov. Kathy Hochul" for a
    text that only says "Gov. Kathy Hochul") or normalize its typography. Either
    way the anchor used to become the empty string, and the quotation then showed
    "Source anchor unconfirmed" even though the article clearly names the source.
    """
    paragraph_ids = {paragraph["id"] for paragraph in article["paragraphs"]}
    anchor = normalize_selector(entity.get("anchor"), paragraph_ids, article, runner)
    if not located(anchor, article, runner):
        anchor = anchor_selector(entity.get("anchor"), article) or anchor
    name = entity.get("name")
    if not located(anchor, article, runner) and isinstance(name, str) and name.strip():
        anchor = anchor_selector(name, article) or anchor
    normalized = {**entity, "anchor": anchor}
    descriptions = []
    for item in selector_list(entity.get("descriptions")):
        value = normalize_selector(item, paragraph_ids, article, runner)
        if not located(value, article, runner):
            value = anchor_selector(item, article) or value
        descriptions.append(value)
    normalized["descriptions"] = descriptions
    return normalized




def located(selector, article, runner):
    try:
        return runner.locate(selector, article)
    except runner.AlignmentError:
        return None


def selector_list(value):
    if not isinstance(value, list):
        return [] if value is None else [value]
    if (len(value) in (2, 3) and isinstance(value[0], str) and PARAGRAPH_ID.fullmatch(value[0])
            and isinstance(value[1], str)):
        return [value]
    return value


def exact_selector(needle, paragraph_ids, article):
    """Tolerate whitespace and smart punctuation differences, retaining the exact original."""
    needle = needle.strip()
    if not needle:
        return None
    punctuation = {"'": "['’‘]", "’": "['’‘]", "‘": "['’‘]",
                   '"': '["“”]', '“': '["“”]', '”': '["“”]'}
    pattern = "".join(r"\s+" if part.isspace() else punctuation.get(part, re.escape(part))
                      for part in re.findall(r"\s+|\S", needle))
    if re.match(r"\w", needle[0]):
        pattern = r"(?<!\w)" + pattern
    if re.match(r"\w", needle[-1]):
        pattern += r"(?!\w)"
    found = None
    for paragraph in article["paragraphs"]:
        if paragraph["id"] not in paragraph_ids:
            continue
        original = article["text"][slice(*paragraph["span"])]
        for match in re.finditer(pattern, original):
            if found is not None:
                return None
            exact = match.group()
            occurrence, offset = 1, original.find(exact)
            while offset < match.start():
                occurrence += 1
                offset = original.find(exact, offset + 1)
            found = [paragraph["id"], exact, occurrence]
    return found


def normalize_selector(selector, paragraph_ids, article, runner):
    if located(selector, article, runner):
        return selector
    if isinstance(selector, list) and len(selector) == 2:
        paragraph, needle = selector
        if isinstance(paragraph, str) and isinstance(needle, str):
            return exact_selector(needle, {paragraph}, article) or selector
    if isinstance(selector, str):
        return exact_selector(selector, paragraph_ids, article) or selector
    if isinstance(selector, dict) and set(selector) == {"from", "to"}:
        return {key: normalize_selector(value, paragraph_ids, article, runner)
                for key, value in selector.items()}
    if isinstance(selector, dict) and isinstance(selector.get("text"), str) and "occurrence" not in selector:
        paragraph = selector.get("paragraph_id", selector.get("paragraph"))
        if isinstance(paragraph, str):
            return exact_selector(selector["text"], {paragraph}, article) or selector
    return selector


def normalize_quote(quote, article, runner):
    context = quote.get("context")
    paragraph_ids = {pid for pid in context if isinstance(pid, str)} if isinstance(context, list) else set()
    mention = located(quote.get("mention"), article, runner)
    if mention:
        paragraph_ids.update(p["id"] for p in article["paragraphs"]
                             if p["span"][0] <= mention[0] < p["span"][1])
    normalized = dict(quote)
    for field in FIELDS:
        value = quote.get(field)
        if not value and not (field == "signals" and quote.get("signal_basis") == "omitted"):
            aliases = [key for key in ALIASES[field] if quote.get(key)]
            if len(aliases) == 1:
                value = normalized.pop(aliases[0])
        normalized[field] = [normalize_selector(item, paragraph_ids, article, runner)
                             for item in selector_list(value)]
    return normalized


def normalize_locations(draft, article, runner):
    return {**draft,
            "entities": [normalize_entity(entity, article, runner) if isinstance(entity, dict) else entity
                         for entity in draft["entities"]],
            "quotes": [normalize_quote(quote, article, runner) for quote in draft["quotes"]]}


def missing_locations(quote, article, runner):
    return [field for field in FIELDS
            if (field != "signals" or quote.get("signal_basis") != "omitted")
            and (not quote[field] or not all(located(item, article, runner) for item in quote[field]))]


def overlaps(left, right):
    return left[0] < right[1] and right[0] < left[1]


def apply_repairs(draft, requests, response, article, runner):
    repairs = response.get("repairs") if isinstance(response, dict) else None
    if not isinstance(repairs, list):
        return draft
    indexed = [row for row in repairs if isinstance(row, dict) and type(row.get("quote_index")) is int]
    counts = Counter(row["quote_index"] for row in indexed)
    quotes = draft["quotes"][:]
    for row in indexed:
        index = row["quote_index"]
        if index not in requests or counts[index] != 1:
            continue
        quote = quotes[index - 1]
        updates = {field: row[field] for field in requests[index] if field in row}
        candidate = normalize_quote({**quote, **updates}, article, runner)
        original = {field: [span for item in quote[field] if (span := located(item, article, runner))]
                    for field in FIELDS}
        mention = located(quote.get("mention"), article, runner)
        accepted = {}
        for field in updates:
            spans = [located(item, article, runner) for item in candidate[field]]
            other_spans = [span for key in FIELDS if key != field for span in original[key]]
            if mention:
                other_spans.append(mention)
            if (spans and all(spans) and all(span in spans for span in original[field])
                    and all(left[1] <= right[0] for left, right in zip(spans, spans[1:]))
                    and not any(overlaps(span, other) for span in spans for other in other_spans)):
                accepted[field] = spans
        if any(overlaps(cue, content) for cue in accepted.get("signals", [])
               for content in accepted.get("content", [])):
            continue
        quotes[index - 1] = {**quote, **{field: candidate[field] for field in accepted}}
    return {**draft, "quotes": quotes}
