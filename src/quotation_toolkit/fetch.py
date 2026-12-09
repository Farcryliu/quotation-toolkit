"""Fetch a public news page and recover the title, outlet, date and body text.

Only the Python standard library is used: the project ships with an empty
dependency list, and the container is meant to stay small.  The fetch is
deliberately conservative: public http(s) on ports 80/443 only, bounded size,
bounded time, and every redirect hop is re-checked so a public link cannot be
used to reach this machine's own network.
"""

from datetime import datetime, timezone
from html.parser import HTMLParser
import ipaddress
import json
import re
import socket
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

MAX_BYTES = 3_000_000
TIMEOUT = 15
USER_AGENT = ("QuotationToolkit/0.1.5 (https://github.com/Farcryliu/quotation-toolkit; "
              "local research demo)")
SKIP_TAGS = {"style", "noscript", "template", "svg", "form", "nav", "footer", "aside", "iframe"}


class FetchError(ValueError):
    pass


def public_host(hostname):
    """Reject loopback, private and otherwise non-public targets (also inside DNS answers)."""
    if not hostname:
        raise FetchError("链接缺少主机名。")
    try:
        answers = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except OSError as error:
        raise FetchError(f"无法解析域名：{hostname}") from error
    for answer in answers:
        address = ipaddress.ip_address(answer[4][0])
        if address.version == 6 and address.ipv4_mapped:
            address = address.ipv4_mapped
        if not address.is_global:
            raise FetchError("出于安全考虑，只允许抓取公网新闻链接。")
    return hostname


def checked_url(url):
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        raise FetchError("链接必须以 http:// 或 https:// 开头。")
    if parts.username or parts.password:
        raise FetchError("链接不能包含用户名或密码。")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    if port not in {80, 443}:
        raise FetchError("只支持 80 或 443 端口。")
    if len(url) > 2048:
        raise FetchError("链接过长。")
    public_host(parts.hostname)
    return url


class SafeRedirect(HTTPRedirectHandler):
    max_redirections = 4

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        checked_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.jsonld = []
        self.title = ""
        self.h1 = []
        self.paragraphs = []
        self.article_paragraphs = []
        self._skip = 0
        self._region = 0
        self._buffer = None
        self._buffer_target = None
        self._script = None
        self._script_type = ""

    def handle_starttag(self, tag, attrs):
        attributes = {name.lower(): (value or "") for name, value in attrs}
        if tag == "meta":
            key = (attributes.get("property") or attributes.get("name") or "").strip().lower()
            if key and "content" in attributes and key not in self.meta:
                self.meta[key] = attributes["content"].strip()
            return
        if tag == "script":
            self._script = []
            self._script_type = attributes.get("type", "").lower()
            return
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag in {"article", "main"}:
            self._region += 1
        if tag == "script":
            self._script = []
            self._script_type = attributes.get("type", "").lower()
            return
        if tag == "title" and not self.title:
            self._buffer, self._buffer_target = [], "title"
        elif tag == "h1":
            self._buffer, self._buffer_target = [], "h1"
        elif tag == "p":
            self._buffer, self._buffer_target = [], "p"

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            if self._skip:
                self._skip -= 1
            return
        if tag in {"article", "main"} and self._region:
            self._region -= 1
        if tag == "script" and self._script is not None:
            text = "".join(self._script).strip()
            if "ld+json" in self._script_type and text:
                self.jsonld.append(text)
            self._script = None
            self._script_type = ""
            return
        if self._buffer is None or self._buffer_target is None:
            return
        expected = {"title": "title", "h1": "h1", "p": "p"}[self._buffer_target]
        if tag != expected:
            return
        text = re.sub(r"\s+", " ", "".join(self._buffer)).strip()
        target = self._buffer_target
        self._buffer = self._buffer_target = None
        if not text:
            return
        if target == "title":
            self.title = text
        elif target == "h1":
            self.h1.append(text)
        elif self._region:
            self.article_paragraphs.append(text)
        else:
            self.paragraphs.append(text)

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)
            return
        if self._buffer is not None and not self._skip:
            self._buffer.append(data)


def _walk_jsonld(value):
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from _walk_jsonld(nested)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_jsonld(item)


def _jsonld_article(blocks):
    for block in blocks:
        try:
            data = json.loads(block)
        except (ValueError, TypeError):
            continue
        for node in _walk_jsonld(data):
            kind = node.get("@type", "")
            kinds = kind if isinstance(kind, list) else [kind]
            if any("Article" in str(item) or str(item) in {"ReportageNewsArticle", "BlogPosting"} for item in kinds):
                yield node


def _person_name(value):
    if isinstance(value, dict):
        return str(value.get("name", "")).strip()
    if isinstance(value, list) and value:
        first = value[0]
        return str(first.get("name", "")).strip() if isinstance(first, dict) else str(first).strip()
    return ""


def _clean_date(value):
    if not value:
        return "", ""
    text = str(value).strip()
    match = re.match(r"^(\d{4}-\d\d-\d\d)[T ]?(\d\d:\d\d)?", text)
    if not match:
        return "", ""
    day = match.group(1)
    if match.group(2):
        return day, text
    return day, f"{day}T00:00:00"


def fetch_article(url):
    target = checked_url(url.strip())
    host = urlsplit(target).hostname or ""
    if host == "news.google.com" or host.endswith(".news.google.com"):
        raise FetchError("这是 Google 新闻的跳转页，无法直接抓取正文；请点“打开原文”用浏览器阅读。")
    request = Request(target, headers={"User-Agent": USER_AGENT,
                                       "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                                       "Accept-Language": "en-US,en;q=0.9"})
    opener = build_opener(SafeRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            content_type = response.headers.get_content_type()
            if content_type not in {"text/html", "application/xhtml+xml"}:
                raise FetchError(f"这个链接返回的是 {content_type}，不是新闻网页。")
            final_url = response.geturl()
            checked_url(final_url)
            raw = response.read(MAX_BYTES + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except HTTPError as error:
        error.close()
        if error.code in {401, 403}:
            raise FetchError("该网站拒绝自动抓取（HTTP %d），请手动粘贴正文。" % error.code) from None
        if error.code == 429:
            raise FetchError("该网站暂时限流（HTTP 429），请稍后再试或手动粘贴正文。") from None
        raise FetchError(f"网页返回 HTTP {error.code}。") from None
    except (TimeoutError, URLError) as error:
        if isinstance(getattr(error, "reason", error), TimeoutError):
            raise FetchError("抓取网页超时，请检查链接或稍后再试。") from None
        raise FetchError("无法访问这个链接，请检查网络或地址。") from None
    if len(raw) > MAX_BYTES:
        raw = raw[:MAX_BYTES]
    try:
        html = raw.decode(charset, errors="replace")
    except LookupError:
        html = raw.decode("utf-8", errors="replace")
    return parse_page(html, final_url)


def parse_page(html, final_url):
    """Turn already-downloaded HTML into the article fields the app needs."""
    parser = PageParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # malformed markup should still yield whatever was collected
        pass

    meta, jsonld = parser.meta, list(_jsonld_article(parser.jsonld))
    article = jsonld[0] if jsonld else {}
    title = (str(article.get("headline", "")).strip() or meta.get("og:title", "")
             or (parser.h1[0] if parser.h1 else "") or parser.title)
    title = re.split(r"\s+[|–—]\s+", title)[0].strip() if title else ""
    outlet = (meta.get("og:site_name", "") or
              (str(article.get("publisher", {}).get("name", "")).strip()
               if isinstance(article.get("publisher"), dict) else ""))
    published, published_at = _clean_date(article.get("datePublished") or
                                          meta.get("article:published_time") or
                                          meta.get("date") or meta.get("pubdate") or "")
    author = _person_name(article.get("author")) or meta.get("article:author", "") or meta.get("author", "")

    blocks = parser.article_paragraphs or parser.paragraphs
    deduped = []
    for block in blocks:
        if len(block) < 20:
            continue
        if deduped and block == deduped[-1]:
            continue
        deduped.append(block)
    body = "\n\n".join(deduped)
    if len(body) < 200:
        raise FetchError("这个页面没有抓到足够的正文，可能不是新闻正文页。请手动粘贴正文。")

    return {
        "url": final_url, "title": title[:300], "outlet": outlet[:120] or urlsplit(final_url).hostname,
        "author": author[:200], "published": published, "published_at": published_at,
        "text": body, "chars": len(body), "site": urlsplit(final_url).hostname,
    }


def display_times(published_at):
    """Return the same instant in Beijing and US Eastern time for the report header."""
    if not published_at:
        return {}
    try:
        moment = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
    except ValueError:
        return {}
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    beijing = moment.astimezone(ZoneInfo("Asia/Shanghai"))
    eastern = moment.astimezone(ZoneInfo("America/New_York"))
    return {"beijing": beijing.strftime("%Y-%m-%d %H:%M"), "eastern": eastern.strftime("%Y-%m-%d %H:%M"),
            "utc": moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")}
