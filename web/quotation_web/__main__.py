"""Run the local web application and stream article-level progress."""

from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from quotation_toolkit.affiliations import DISCLAIMER, Wikidata, wikidata_health
from quotation_toolkit.batch import SearchError, search_news
from quotation_toolkit.example import example_articles
from quotation_toolkit.fetch import FetchError, fetch_article
from quotation_toolkit.imports import InputError, import_articles
from quotation_toolkit.model import MAX_WEB_ARTICLES, ModelClient, ModelError, prepare_articles
from quotation_toolkit.pipeline import connect, run_batch


STATIC = Path(__file__).with_name("static")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
MAX_BODY = 8 * 1024 * 1024
MAX_BATCH_BODY = 64 * 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, client_factory=ModelClient, wiki_factory=Wikidata, **kwargs):
        self.client_factory = client_factory
        self.wiki_factory = wiki_factory
        super().__init__(*args, **kwargs)

    def respond(self, status, mime, body):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def reply(self, status, data):
        self.respond(status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ASSETS:
            name, mime = ASSETS[path]
            self.respond(200, mime, (STATIC / name).read_bytes())
        elif path == "/api/config":
            self.reply(200, {"disclaimer": DISCLAIMER,
                             "max_tokens": int(os.environ.get("GEMMA_MAX_TOKENS", "2048")),
                             "server_key": bool(os.environ.get("QUOTATION_SERVER_KEY", "").strip()),
                             "max_url_chars": 2048})
        elif path == "/api/news-search":
            query = parse_qs(urlsplit(self.path).query)
            keyword = (query.get("keyword") or [""])[0]
            try:
                limit = int((query.get("limit") or ["10"])[0])
                result = search_news(keyword, limit)
            except (SearchError, ValueError) as error:
                self.reply(400, {"error": str(error)})
                return
            self.reply(200, result)
        elif path == "/api/example":
            self.reply(200, {"articles": example_articles()})
        elif path == "/api/wikidata-health":
            self.reply(200, wikidata_health())
        elif path == "/health":
            self.reply(200, {"ok": True})
        else:
            self.reply(404, {"error": "这个页面不存在。"})

    def read_input(self, *, limit=MAX_BODY):
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise ValueError("请在本地演示页面提交请求。")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("请求需要使用 JSON。")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= limit:
            raise ValueError(f"本批文本为空，或超过 {limit // (1024 * 1024)} MB。")
        payload = json.loads(self.rfile.read(size))
        if not isinstance(payload, dict):
            raise ValueError("请求格式无效。")
        return payload

    def get_client(self, payload):
        key = payload.get("key") or os.environ.get("QUOTATION_SERVER_KEY", "").strip()
        client = connect(key, provider=payload.get("provider", ""),
                         base_url=payload.get("base_url", ""), model=payload.get("model", ""),
                         factory=self.client_factory)
        limit = payload.get("max_tokens")
        if isinstance(limit, int) and not isinstance(limit, bool) and 256 <= limit <= 8192:
            client.max_tokens = limit
            client.retry_tokens = max(client.retry_tokens, limit)
        return client

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/api/import":
            try:
                records = import_articles(self.read_input(limit=MAX_BATCH_BODY).get("files"))
            except InputError as error:
                self.reply(400, {"error_key": error.code, "error_params": error.details})
                return
            except (ValueError, UnicodeError) as error:
                self.reply(400, {"error": str(error)})
                return
            self.reply(200, {"records": records})
            return
        if path == "/api/fetch":
            try:
                payload = self.read_input()
                url = payload.get("url")
                if not isinstance(url, str) or not url.strip():
                    raise FetchError("请先粘贴新闻链接。")
                data = fetch_article(url)
            except FetchError as error:
                self.reply(400, {"error": str(error)})
                return
            except (json.JSONDecodeError, UnicodeError, ValueError):
                self.reply(400, {"error": "请求内容无法解析。"})
                return
            self.reply(200, data)
            return
        if path not in {"/api/check", "/api/analyze"}:
            self.reply(404, {"error": "这个接口不存在。"})
            return
        try:
            payload = self.read_input(limit=MAX_BATCH_BODY if path == "/api/analyze" else MAX_BODY)
            demo = path == "/api/analyze" and payload.get("mode") == "demo"
            client = None if demo else self.get_client(payload)
            if path == "/api/check":
                self.reply(200, client.discover())
                return
            if not demo and not client.model:
                raise ValueError("请先连接 API 并选择模型。")
            articles = prepare_articles(example_articles() if demo else payload.get("articles"), limit=MAX_WEB_ARTICLES)
        except (json.JSONDecodeError, UnicodeError):
            self.reply(400, {"error": "请求内容无法解析。"})
            return
        except (ValueError, ModelError) as error:
            self.reply(400, {"error": str(error)})
            return
        self.stream(articles, client, demo)

    def stream(self, articles, client, demo):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

        def emit(event):
            self.wfile.write((json.dumps(event, ensure_ascii=False) + "\n").encode())
            self.wfile.flush()

        try:
            run_batch(articles, client, demo=demo, wikidata=None if demo else self.wiki_factory(),
                      demo_delay=0.22 if demo else 0, emit=emit)
        except (BrokenPipeError, ConnectionResetError):
            return

    def log_message(self, format, *args):
        pass


def make_server(host, port, **handler_options):
    return ThreadingHTTPServer((host, port), partial(Handler, **handler_options))


def main():
    host, port = os.environ.get("APP_HOST", "127.0.0.1"), int(os.environ.get("APP_PORT", "8080"))
    with make_server(host, port) as server:
        print(f"Quotation demo is running at http://{host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
