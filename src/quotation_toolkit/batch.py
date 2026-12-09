"""Keyword news search for the batch workflow.

Both Bing News and Google News' public RSS feeds are queried and merged, then
ranked so major outlets come first and low-quality aggregators sink. Bing items
carry the publisher URL directly and can be fetched and analysed; Google's
``/rss/articles`` redirects are gated behind a consent wall, so each selected
Google headline is looked up once in Bing News to recover a publisher link.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BING_URL = "https://www.bing.com/news/search?q={query}&format=RSS&setlang=en-US&cc=US"
GOOGLE_URL = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_KEYWORD = 100

# How prominently a hit should be shown. 3 = national agenda-setter, 2 = large
# regional outlet, 1 = ordinary publisher, 0 = aggregator with no own reporting.
MAJOR_OUTLETS = {
    "the new york times", "new york times", "the washington post", "washington post",
    "the wall street journal", "wall street journal", "ap news", "reuters", "bbc", "bbc news",
    "npr", "cnn", "nbc news", "cbs news", "abc news", "politico", "the hill", "axios",
    "bloomberg", "financial times", "cnbc", "fox news", "usa today", "los angeles times",
    "time", "newsweek", "the atlantic", "vox", "slate", "the guardian", "univision",
    "associated press", "the associated press", "new york post", "the new york post",
}
REGIONAL_OUTLETS = {
    "san francisco chronicle", "chicago tribune", "the boston globe", "boston globe",
    "the seattle times", "the denver post", "the dallas morning news", "star tribune",
    "the philadelphia inquirer", "the atlanta journal-constitution", "nj.com", "miami herald",
    "the baltimore sun", "the detroit news", "the plain dealer", "the oregonian",
    "the sacramento bee", "the kansas city star", "the st. louis post-dispatch",
    "the hartford courant", "the buffalo news", "the virginian-pilot",
}
# Portals and cheap aggregation: kept in the list, but never above a real newsroom.
JUNK_OUTLETS = {
    "yahoo", "yahoo news", "msn", "newsbreak", "smartnews", "flipboard", "biztoc",
    "the us sun", "us sun", "oxygen", "oxygen official site", "newsnation", "clarin.com",
    "inkl", "newsnow",
}
# Outlet name -> site domain, used to recover publisher links for Google News hits.
OUTLET_DOMAINS = {
    "the new york times": "nytimes.com", "new york times": "nytimes.com",
    "the washington post": "washingtonpost.com", "washington post": "washingtonpost.com",
    "the wall street journal": "wsj.com", "wall street journal": "wsj.com",
    "ap news": "apnews.com", "associated press": "apnews.com", "associated press news": "apnews.com",
    "reuters": "reuters.com", "bbc": "bbc.com", "bbc news": "bbc.com",
    "npr": "npr.org", "cnn": "cnn.com", "nbc news": "nbcnews.com", "cbs news": "cbsnews.com",
    "abc news": "abcnews.go.com", "politico": "politico.com", "the hill": "thehill.com",
    "axios": "axios.com", "bloomberg": "bloomberg.com", "financial times": "ft.com",
    "cnbc": "cnbc.com", "fox news": "foxnews.com", "usa today": "usatoday.com",
    "los angeles times": "latimes.com", "time": "time.com", "newsweek": "newsweek.com",
    "the atlantic": "theatlantic.com", "vox": "vox.com", "slate": "slate.com",
    "the guardian": "theguardian.com", "univision": "univision.com",
    "new york post": "nypost.com", "the new york post": "nypost.com",
    "nbc new york": "nbcnewyork.com", "abc7 new york": "abc7ny.com",
    "south china morning post": "scmp.com", "the wrap": "thewrap.com",
    "upi": "upi.com", "al jazeera": "aljazeera.com", "axios local": "axios.com",
    "san francisco chronicle": "sfchronicle.com", "chicago tribune": "chicagotribune.com",
    "the boston globe": "bostonglobe.com", "boston globe": "bostonglobe.com",
    "the seattle times": "seattletimes.com", "the denver post": "denverpost.com",
    "the dallas morning news": "dallasnews.com", "star tribune": "startribune.com",
    "miami herald": "miamiherald.com", "the baltimore sun": "baltimoresun.com",
    "the philadelphia inquirer": "inquirer.com", "the atlanta journal-constitution": "ajc.com",
}
HOST_TIERS = {
    "nytimes.com": 3, "washingtonpost.com": 3, "wsj.com": 3, "apnews.com": 3, "reuters.com": 3,
    "bbc.com": 3, "bbc.co.uk": 3, "npr.org": 3, "cnn.com": 3, "nbcnews.com": 3, "cbsnews.com": 3,
    "abcnews.go.com": 3, "politico.com": 3, "thehill.com": 3, "axios.com": 3, "bloomberg.com": 3,
    "ft.com": 3, "cnbc.com": 3, "foxnews.com": 3, "usatoday.com": 3, "latimes.com": 3,
    "time.com": 3, "newsweek.com": 3, "theatlantic.com": 3, "vox.com": 3, "slate.com": 3,
    "theguardian.com": 3, "nypost.com": 3, "univision.com": 2, "upi.com": 2, "huffpost.com": 2,
    "sfchronicle.com": 2, "chicagotribune.com": 2, "bostonglobe.com": 2, "seattletimes.com": 2,
    "denverpost.com": 2, "dallasnews.com": 2, "startribune.com": 2, "inquirer.com": 2,
    "ajc.com": 2, "nj.com": 2, "miamiherald.com": 2, "baltimoresun.com": 2, "detroitnews.com": 2,
    "cleveland.com": 2, "oregonlive.com": 2, "sacbee.com": 2, "kansascity.com": 2,
    "stltoday.com": 2, "courant.com": 2, "buffalonews.com": 2, "pilotonline.com": 2,
    "msn.com": 0, "newsbreak.com": 0, "flipboard.com": 0, "biztoc.com": 0, "smartnews.com": 0,
    "newsnow.co.uk": 0, "inkl.com": 0,
}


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


def _host(url):
    return (urllib.parse.urlsplit(url).hostname or "").lower().removeprefix("www.")


def _tier(item):
    outlet = " ".join((item.get("outlet") or "").casefold().split())
    if outlet in JUNK_OUTLETS:
        return 0
    if outlet in MAJOR_OUTLETS:
        return 3
    if outlet in REGIONAL_OUTLETS:
        return 2
    host = _host(item.get("url", ""))
    if host in {"the-sun.com", "oxygen.com", "newsnationnow.com", "clarin.com",
                "smartnews.com", "flipboard.com", "biztoc.com"}:
        return 0
    for domain, tier in HOST_TIERS.items():
        if host == domain or host.endswith("." + domain):
            return tier
    return 1


def _title_key(item):
    return re.sub(r"[^a-z0-9]+", "", (item.get("title") or "").casefold())


def _recency(item):
    value = item.get("published_at") or ""
    try:
        return -datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _rank(items):
    return sorted(items, key=lambda item: (-_tier(item), 0 if item.get("analyzable") else 1,
                                           _recency(item)))


def _fetch(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.5"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_FEED_BYTES)


def _resolve_google_item(item, get, timeout):
    """Find the publisher page for a Google News redirect.

    Google's consent wall makes its ``/rss/articles`` links unreadable from the
    server, so the headline is looked up in Bing News, which links to publishers
    directly. A site-restricted query is used when the outlet domain is known.
    Best effort: failures leave the item unchanged.
    """
    title = (item.get("title") or "").replace('"', "").strip()
    if len(title) < 8:
        return item
    outlet = (item.get("outlet") or "").strip()
    domain = OUTLET_DOMAINS.get(" ".join(outlet.casefold().split()))
    queries = []
    if domain:
        queries.append(f"site:{domain} {title[:80]}")
    queries.append(f"{title[:80]} {outlet}".strip())
    key = _title_key(item)
    best, best_score = None, 0
    for text in queries:
        query = urllib.parse.quote_plus(text)
        try:
            body = get(BING_URL.format(query=query), timeout)
            matches = parse_bing(body, 8)
        except (OSError, SearchError, ValueError):
            continue
        for match in matches:
            other = _title_key(match)
            # Only accept the same headline: a domain-only hit can be a different
            # story, and quoting the wrong article is worse than a disabled link.
            if not key or not other or not (other in key or key in other):
                continue
            host = _host(match.get("url", ""))
            domain_ok = bool(domain and (host == domain or host.endswith("." + domain)))
            if not domain_ok and _tier(match) <= 0:
                continue
            score = (4 if domain_ok else 0) + max(_tier(match), 0)
            if score > best_score:
                best, best_score = match, score
        if best_score >= 7:
            break
    if best is None:
        return item
    item["url"] = best["url"]
    item["analyzable"] = True
    item["outlet"] = best["outlet"] or item["outlet"]
    item["published_at"] = best["published_at"] or item.get("published_at")
    item["date"] = best["date"] or item.get("date")
    return item


def _resolve_google_links(items, get, timeout):
    pending = [item for item in items if not item.get("analyzable")]
    if not pending:
        return items
    # Spend the lookup budget on the most important outlets first.
    pending.sort(key=lambda entry: -_tier(entry))
    # Best effort with a small time budget: Bing starts rejecting bursts of
    # parallel queries, and search must stay responsive even when it does.
    deadline = time.monotonic() + 3.5
    lookup_timeout = min(timeout, 6.0)
    for item in pending:
        if time.monotonic() >= deadline:
            break
        _resolve_google_item(item, get, lookup_timeout)
    return items


def search_news(keyword, limit=10, timeout=15.0, fetch=None):
    """Search Bing and Google News together, then rank by outlet quality."""
    keyword = normalize_keyword(keyword)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 30:
        raise SearchError("每次检索 1 至 30 条新闻。")
    get = fetch or _fetch
    query = urllib.parse.quote_plus(keyword)
    # Parse a deeper pool per feed so ranking can surface real newsrooms instead of
    # whatever happens to sit at the top of an aggregator-heavy feed.
    pool = min(30, max(limit, limit * 2))
    errors, feeds = [], []
    for name, template, parser in (("bing", BING_URL, parse_bing), ("google", GOOGLE_URL, parse_google)):
        try:
            body = get(template.format(query=query), timeout)
            items = parser(body, pool)
        except (OSError, SearchError, ValueError) as error:
            errors.append(f"{name}: {error}")
            continue
        if items:
            feeds.append((name, items))
        else:
            errors.append(f"{name}: 没有找到相关新闻")
    if not feeds:
        raise SearchError("检索失败，请稍后重试或换个关键词。" + ("（" + "；".join(errors) + "）" if errors else ""))
    seen_urls, seen_titles, merged = set(), set(), []
    # Bing first so its publisher links win when both feeds carry the same story.
    for _, items in feeds:
        for item in items:
            url_key = item["url"].split("#")[0]
            title_key = _title_key(item)
            if url_key in seen_urls or (title_key and title_key in seen_titles):
                continue
            seen_urls.add(url_key)
            if title_key:
                seen_titles.add(title_key)
            merged.append(item)
    merged = _rank(merged)[:limit]
    merged = _resolve_google_links(merged, get, timeout)
    # A recovered publisher link can collide with a link another feed already had.
    deduped, seen = [], set()
    for item in merged:
        key = item["url"].split("#")[0]
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    merged = deduped
    source = "both" if len(feeds) == 2 else feeds[0][0]
    return {"items": merged, "source": source, "keyword": keyword}
