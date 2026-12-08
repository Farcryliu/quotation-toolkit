"""Show original sentences with their aligned attribution and quotation spans."""

import re


ENDING = re.compile(r"""[.!?]+["'”’»)]*(?=\s|$)""")
ABBREVIATION = re.compile(r"(?:\b(?:Mr|Mrs|Ms|Dr|Prof|Sen|Rep|Gov|St|Jr|Sr|vs|etc)\.|\b[a-z]\.|\b(?:[a-z]\.){2,})$", re.I)


def article_sentences(article):
    """Find sentence windows inside the article's existing paragraphs."""
    body = article["text"]
    result = []
    for paragraph in article["paragraphs"]:
        left, right = paragraph["span"]
        text = body[left:right]
        start = 0
        bounds = []
        for match in ENDING.finditer(text):
            end, next_text = match.end(), text[match.end():].lstrip()
            if next_text:
                following = next_text.lstrip("\"'“‘«(")
                if following and following[0].islower():
                    continue
                if match.group() == "." and ABBREVIATION.search(text[start:end]):
                    continue
            segment = text[start:end]
            trimmed_left = start + len(segment) - len(segment.lstrip())
            bounds.append((left + trimmed_left, left + end))
            start = end
        tail = text[start:]
        if tail.strip():
            bounds.append((left + start + len(tail) - len(tail.lstrip()), left + len(text.rstrip())))
        result.append(bounds)
    return result


def quote_sentences(body, sentences, quote):
    roles = {
        "source": [quote["mention_span"]],
        "cue": quote["signal_spans"],
        "object": quote["content_spans"],
    }
    anchors = [(span[0], span[1], role) for role, ranges in roles.items() for span in ranges if span]
    windows = []
    for paragraph in sentences:
        runs = []
        for left, right in paragraph:
            if not any(start < right and end > left for start, end, _ in anchors):
                continue
            if runs and not body[runs[-1][1]:left].strip():
                runs[-1] = (runs[-1][0], right)
            else:
                runs.append((left, right))
        windows.extend(runs)
    return [highlight(body, span, anchors) for span in windows]


def highlight(body, window, anchors):
    left, right = window
    overlaps = [(max(left, start), min(right, end), role)
                for start, end, role in anchors if start < right and end > left]
    edges = sorted({left, right, *(point for start, end, _ in overlaps for point in (start, end))})
    segments = []
    for start, end in zip(edges, edges[1:]):
        roles = {role for first, last, role in overlaps if first <= start < last}
        role = next(iter(roles)) if len(roles) == 1 else "plain"
        if segments and segments[-1]["role"] == role:
            segments[-1]["text"] += body[start:end]
        else:
            segments.append({"role": role, "text": body[start:end]})
    return {"text": body[left:right], "segments": segments}
