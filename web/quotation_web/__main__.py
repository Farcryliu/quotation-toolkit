"""Run the local web application and stream article-level progress."""

from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from quotation_toolkit.affiliations import DISCLAIMER, Wikidata
from quotation_toolkit.example import example_articles
from quotation_toolkit.model import ModelClient, ModelError, prepare_articles
from quotation_toolkit.pipeline import connect, run_batch


STATIC = Path(__file__).with_name("static")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
MAX_BODY = 8 * 1024 * 1024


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
            self.reply(200, {"disclaimer": DISCLAIMER})
        elif path == "/api/example":
            self.reply(200, {"articles": example_articles()})
        elif path == "/health":
            self.reply(200, {"ok": True})
        else:
            self.reply(404, {"error": "这个页面不存在。"})

    def read_input(self):
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise ValueError("请在本地演示页面提交请求。")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("请求需要使用 JSON。")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= MAX_BODY:
            raise ValueError("本批文本为空，或超过 8 MB。")
        payload = json.loads(self.rfile.read(size))
        if not isinstance(payload, dict):
            raise ValueError("请求格式无效。")
        return payload

    def get_client(self, payload):
        return connect(payload.get("key"), provider=payload.get("provider", ""),
                       base_url=payload.get("base_url", ""), model=payload.get("model", ""),
                       factory=self.client_factory)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in {"/api/check", "/api/analyze"}:
            self.reply(404, {"error": "这个接口不存在。"})
            return
        try:
            payload = self.read_input()
            demo = path == "/api/analyze" and payload.get("mode") == "demo"
            client = None if demo else self.get_client(payload)
            if path == "/api/check":
                self.reply(200, client.discover())
                return
            if not demo and not client.model:
                raise ValueError("请先连接 API 并选择模型。")
            articles = prepare_articles(example_articles() if demo else payload.get("articles"))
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
