"""Keyword news search for the batch workflow.

The web page uses Bing News' public RSS feed because its items carry the
publisher URL directly, so every hit can be fetched and analysed without a
browser. Google News is used as a fallback, but its links are redirect pages
that only resolve inside a browser, so those hits are marked ``analyzable``
false and are shown for manual reading only.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BING_URL = "https://www.bing.com/news/search?q={query}&format=RSS&setlang=en-US&cc=US"
GOOGLE_URL = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_KEYWORD = 100


class SearchError(ValueError):
    """The keyword search could not be completed."""


def normalize_keyword(value):
    if not isinstance(value, str):
        raise SearchError("请输入搜索关键词。")
    keyword = " ".join(value.split())
    if not keyword:
        raise SearchError("请输入搜索关键词。")
    if len(keyword) > MAX_KEYWORD:
        raise SearchError(f"关键词不能超过 {MAX_KEYWORD} 个字符。")
    return keyword


def _text(node, tag):
    found = node.find(tag)
    return (found.text or "").strip() if found is not None and found.text else ""


def _clean_title(title):
    # Bing occasionally echoes curly quotes in a legacy encoding, which the
    # parser turns into U+FFFD; drop the replacement characters instead of
    # showing mojibake in the list.
    if "\ufffd" in title:
        title = title.replace("\ufffd", "'")
    return " ".join(title.split())


def _published(value):
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return "", ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    moment = moment.astimezone(timezone.utc)
    return moment.date().isoformat(), moment.isoformat(timespec="seconds").replace("+00:00", "Z")


def _outlet_from_url(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    host = host.removeprefix("www.")
    known = {
        "nytimes.com": "The New York Times", "washingtonpost.com": "The Washington Post",
        "wsj.com": "The Wall Street Journal", "apnews.com": "AP News", "reuters.com": "Reuters",
        "bbc.com": "BBC", "bbc.co.uk": "BBC", "theguardian.com": "The Guardian",
        "cnn.com": "CNN", "nbcnews.com": "NBC News", "cbsnews.com": "CBS News",
        "abcnews.go.com": "ABC News", "politico.com": "Politico", "thehill.com": "The Hill",
        "axios.com": "Axios", "npr.org": "NPR", "usatoday.com": "USA TODAY",
        "bloomberg.com": "Bloomberg", "ft.com": "Financial Times", "cnbc.com": "CNBC",
        "foxnews.com": "Fox News", "newsweek.com": "Newsweek", "time.com": "TIME",
        "theatlantic.com": "The Atlantic", "vox.com": "Vox", "slate.com": "Slate",
        "latimes.com": "Los Angeles Times", "sfchronicle.com": "San Francisco Chronicle",
        "chicagotribune.com": "Chicago Tribune", "bostonglobe.com": "The Boston Globe",
        "yahoo.com": "Yahoo News", "msn.com": "MSN", "upi.com": "UPI",
    }
    for domain, name in known.items():
        if host == domain or host.endswith("." + domain):
            return name
    return host


def _news_source(node):
    # Bing namespaces its extra tags per query, so match on the local name.
    for child in node:
        if child.tag.rsplit("}", 1)[-1] == "Source":
            return (child.text or "").strip()
    return ""


def _bing_target(link):
    """Return the publisher URL encoded in a Bing apiclick link."""
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query)
    target = (query.get("url") or [""])[0]
    if not target.startswith(("http://", "https://")):
        return ""
    return target


def parse_bing(xml_bytes, limit=10):
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as error:
        raise SearchError("Bing 新闻返回了无法解析的内容。") from error
    items = []
    for node in root.findall("./channel/item"):
        link = _bing_target(_text(node, "link"))
        if not link:
            continue
        date, published_at = _published(_text(node, "pubDate"))
        outlet = _news_source(node) or _outlet_from_url(link)
        items.append({"title": _clean_title(_text(node, "title"))[:200],
                      "url": link, "outlet": outlet[:160],
                      "date": date, "published_at": published_at,
                      "description": _clean_title(_text(node, "description"))[:400],
                      "analyzable": True})
        if len(items) >= limit:
            break
    return items


def parse_google(xml_bytes, limit=10):
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as error:
        raise SearchError("Google 新闻返回了无法解析的内容。") from error
    items = []
    for node in root.findall("./channel/item"):
        link = _text(node, "link")
        if not link.startswith(("http://", "https://")):
            continue
        date, published_at = _published(_text(node, "pubDate"))
        title = _text(node, "title")
        outlet = _text(node, "source") or _outlet_from_url(link)
        # Google titles end in " - Outlet"; keep the headline only.
        if outlet and title.endswith(" - " + outlet):
            title = title[: -len(outlet) - 3]
        items.append({"title": _clean_title(title)[:200],
                      "url": link, "outlet": outlet[:160],
                      "date": date, "published_at": published_at,
                      "description": "", "analyzable": False})
        if len(items) >= limit:
            break
    return items


def _fetch(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.5"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_FEED_BYTES)


def search_news(keyword, limit=10, timeout=15.0, fetch=None):
    """Search recent US news for a keyword; Bing first, Google as fallback."""
    keyword = normalize_keyword(keyword)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 30:
        raise SearchError("每次检索 1 至 30 条新闻。")
    get = fetch or _fetch
    query = urllib.parse.quote_plus(keyword)
    errors = []
    for name, template, parser in (("bing", BING_URL, parse_bing), ("google", GOOGLE_URL, parse_google)):
        try:
            body = get(template.format(query=query), timeout)
            items = parser(body, limit)
        except (OSError, SearchError, ValueError) as error:
            errors.append(f"{name}: {error}")
            continue
        if items:
            return {"items": items, "source": name, "keyword": keyword}
        errors.append(f"{name}: 没有找到相关新闻")
    raise SearchError("检索失败，请稍后重试或换个关键词。" + ("（" + "；".join(errors) + "）" if errors else ""))
