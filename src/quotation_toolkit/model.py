"""Discover models and use the existing extraction rules through Chat Completions."""

from datetime import date, datetime
from ipaddress import IPv4Address, IPv4Network
from importlib.resources import files
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import _v4 as runner
from .selector_recovery import apply_repairs, missing_locations, normalize_locations


PROMPT = files("quotation_toolkit").joinpath("data", "quotation_extraction_v4_1_model_en.md").read_text(encoding="utf-8")
MAX_ARTICLES = 40
MAX_WEB_ARTICLES = 1000
MAX_ARTICLE_CHARS = 50_000
DEFAULT_SCHOOL_MODEL = "google/gemma-4-31B-it"
PROVIDER_URLS = {"openai": "https://api.openai.com/v1", "deepseek": "https://api.deepseek.com"}


def object_schema(properties, required=None):
    return {"type": "object", "properties": properties, "additionalProperties": False,
            "required": list(properties) if required is None else required}


def array_schema(items):
    return {"type": "array", "items": items}


STRING = {"type": "string"}
NULLABLE_STRING = {"type": ["string", "null"]}
SHORT_SELECTOR = {"type": "array", "items": {"type": ["string", "integer"]},
                  "minItems": 2, "maxItems": 3}
SELECTOR = {"anyOf": [SHORT_SELECTOR, object_schema({"from": SHORT_SELECTOR, "to": SHORT_SELECTOR})]}
NULLABLE_SELECTOR = {"anyOf": [*SELECTOR["anyOf"], {"type": "null"}]}
SCHEMA = object_schema({
    "article_id": STRING,
    "entities": array_schema(object_schema({
        "id": STRING, "name": STRING, "anchor": NULLABLE_SELECTOR, "descriptions": array_schema(SELECTOR),
    }, ["id", "name", "anchor"])),
    "quotes": array_schema(object_schema({
        "id": STRING, "type": {"type": "string", "enum": ["direct", "indirect", "mixed"]},
        "source": STRING, "mention": NULLABLE_SELECTOR, "signals": array_schema(SELECTOR),
        "content": array_schema(SELECTOR), "context": array_schema(STRING),
        "coref": array_schema(object_schema({"entity": STRING, "mention": SELECTOR})),
        "signal_basis": {"type": "string", "enum": ["inherited", "omitted"]},
    }, ["id", "type", "source", "mention", "signals", "content", "context"])),
    "review": array_schema(object_schema({"quote": NULLABLE_STRING, "evidence": SELECTOR, "question": STRING})),
})
REPAIR_SCHEMA = object_schema({"repairs": array_schema(object_schema({
    "quote_index": {"type": "integer"}, "signals": array_schema(SELECTOR), "content": array_schema(SELECTOR),
}, ["quote_index"]))})


class ModelError(RuntimeError):
    def __init__(self, message, *, status=0, detail="", retry_after=0):
        super().__init__(message)
        self.status = status
        self.detail = detail
        self.retry_after = retry_after


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


LOCAL_HTTP_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
PRIVATE_HTTP_NETWORKS = tuple(IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def local_http_host(hostname):
    if hostname in LOCAL_HTTP_HOSTS:
        return True
    try:
        address = IPv4Address(hostname)
    except ValueError:
        return False
    return any(address in network for network in PRIVATE_HTTP_NETWORKS)


def api_base(base):
    if not base:
        raise ModelError("请填写服务方给的 API 地址（Base URL）。")
    try:
        host = urlsplit(base)
        port = host.port
    except ValueError:
        raise ModelError("API 地址格式无效。") from None
    allowed_scheme = host.scheme == "https" or (host.scheme == "http" and local_http_host(host.hostname))
    if not host.hostname or not allowed_scheme or port == 0:
        raise ModelError("请填写有效的 HTTPS 地址，或使用内网 IP 的 HTTP 地址。")
    if host.username or host.password or host.query or host.fragment or any(char.isspace() for char in base):
        raise ModelError("API 地址只需包含协议、主机和路径。")
    return base.rstrip("/").removesuffix("/chat/completions").removesuffix("/models")


def provider_from_address(base_url):
    address = urlsplit(api_base(base_url))
    if address.scheme == "https" and address.port in (None, 443) and address.path in ("", "/v1"):
        for provider, official in PROVIDER_URLS.items():
            if address.hostname == urlsplit(official).hostname:
                return provider
    return "custom"


class ModelClient:
    def __init__(self, key, provider="school", base_url="", model=""):
        self.key = key
        infer_provider = not provider
        if infer_provider:
            provider = provider_from_address(base_url)
        self.provider = provider
        self.default_model = os.environ.get("GEMMA_MODEL", DEFAULT_SCHOOL_MODEL).strip() if provider == "school" else ""
        if provider == "school":
            base_url = os.environ.get("GEMMA_API_BASE_URL", "").strip()
            if not base_url:
                raise ModelError("预设接口地址未配置。请填写 API 地址。")
        elif provider != "custom":
            if provider not in PROVIDER_URLS:
                raise ModelError("API 服务配置无效。")
            if not infer_provider:
                base_url = PROVIDER_URLS[provider]
        self.base = api_base(base_url)
        provided_path = urlsplit(base_url).path.rstrip("/")
        explicit_route = provided_path.endswith(("/chat/completions", "/models"))
        if provider != "deepseek" and not urlsplit(self.base).path and not explicit_route:
            self.base += "/v1"
        if model and not valid_model(model):
            raise ModelError("模型 ID 格式无效。")
        self.model = model
        self.gemma = "gemma" in model.lower() or (provider == "school" and model == self.default_model)
        self.mode = os.environ.get("GEMMA_JSON_MODE", "auto").strip() if self.gemma else "auto"
        if self.mode not in {"auto", "schema", "json", "prompt"}:
            raise ModelError("GEMMA_JSON_MODE 必须是 auto、schema、json 或 prompt。")
        self.format = ("json" if provider == "deepseek" else "schema") if self.mode == "auto" else self.mode
        self.thinking_field = "chat_template_kwargs" if self.gemma else "reasoning_effort" if provider == "deepseek" else ""
        if self.gemma and os.environ.get("GEMMA_DISABLE_THINKING", "1") != "1":
            self.thinking_field = ""
        self.temperature = provider != "openai"
        self.token_field = "max_completion_tokens" if provider == "openai" else "max_tokens"
        self.max_tokens = int(os.environ.get("GEMMA_MAX_TOKENS", "2048"))
        self.retry_tokens = int(os.environ.get("GEMMA_RETRY_TOKENS", "8192"))
        if not 1 <= self.max_tokens <= self.retry_tokens:
            raise ModelError("模型的输出 token 上限设置无效。")
        self.timeout = int(os.environ.get("GEMMA_TIMEOUT", "120"))
        self.opener = build_opener(NoRedirect())

    def request(self, path, payload=None):
        request = Request(self.base + path, data=runner.canonical(payload).encode() if payload is not None else None, headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json", "Accept": "application/json",
        })
        try:
            with self.opener.open(request, timeout=self.timeout if payload is not None else min(self.timeout, 15)) as response:
                return json.loads(response.read())
        except HTTPError as error:
            with error:
                detail = error.read(8192).decode(errors="replace").lower()
            message = {401: "此地址拒绝了 API key。请核对地址和 key 是否来自同一个服务，或 key 是否已过期。",
                       403: "该 API key 没有访问该接口或模型的权限。",
                       404: "未找到 API 路径或模型 ID。请按服务方说明核对地址和模型全名。", 429: "模型接口请求过多，请稍后重试。"}
            raise ModelError(message.get(error.code, f"模型接口返回 HTTP {error.code}。"),
                             status=error.code, detail=detail,
                             retry_after=runner.retry_after(error.headers.get("Retry-After"))) from None
        except (OSError, URLError) as error:
            raise ModelError("无法连接所选模型接口，或等待响应超时。") from error
        except (ValueError, UnicodeError) as error:
            raise ModelError("模型接口返回了无法解析的响应。", detail="non_json") from error

    def post(self, payload):
        return self.request("/chat/completions", payload)

    def discover(self):
        if self.model:
            return {"models": [self.check()], "selected": self.model, "verified": True}
        try:
            response = self.request("/models")
        except ModelError as error:
            if error.status not in {403, 404, 405, 501} and error.detail != "non_json":
                raise
            response = {}
        rows = response.get("data", []) if isinstance(response, dict) else []
        models = []
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            name = row.get("id")
            output = row.get("output_modalities")
            if (valid_model(name) and name != self.key and not known_nonchat(name)
                    and (not isinstance(output, list) or not output or "text" in output)):
                models.append(name)
        models = sorted(set(models))
        if not models:
            return {"models": [], "manual": True, "suggestion": self.default_model}
        selected = self.default_model if self.default_model in models else models[0] if len(models) == 1 else ""
        return {"models": models, "selected": selected, "verified": bool(selected)}

    def check(self):
        payload = {"model": self.model, "messages": [{"role": "user", "content": "Reply OK."}], "stream": False}
        try:
            response = self.post({**payload, self.token_field: 64})
        except ModelError as error:
            if self.token_field != "max_tokens" or error.status not in {400, 422} or "max_completion_tokens" not in error.detail:
                raise
            self.token_field = "max_completion_tokens"
            response = self.post({**payload, self.token_field: 64})
        try:
            if not isinstance(response["choices"][0]["message"], dict):
                raise TypeError
        except (KeyError, TypeError, IndexError):
            raise ModelError("所选接口未返回有效的 Chat Completions 响应。") from None
        return self.model

    def completion_payload(self, messages, max_tokens, schema_name, schema):
        payload = {"model": self.model, "messages": messages, self.token_field: max_tokens, "stream": False}
        if self.temperature:
            payload["temperature"] = 0
        if self.thinking_field == "chat_template_kwargs":
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        elif self.thinking_field == "reasoning_effort":
            payload["reasoning_effort"] = "none"
        if self.format == "schema":
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": schema_name, "schema": schema}}
        elif self.format == "json":
            payload["response_format"] = {"type": "json_object"}
        return payload

    def extract(self, article):
        draft = normalize_locations(self.extract_draft(article), article, runner)
        requests = {index: missing for index, quote in enumerate(draft["quotes"], 1)
                    if (missing := missing_locations(quote, article, runner))}
        if not requests:
            return draft
        names = {entity["id"]: entity.get("name") for entity in draft["entities"] if isinstance(entity.get("id"), str)}
        hints = []
        for index, fields in requests.items():
            quote = draft["quotes"][index - 1]
            source = quote.get("source")
            hints.append({"quote_index": index, "repair": fields, "type": quote.get("type"),
                          "source_name": names.get(source) if isinstance(source, str) else None,
                          **{field: quote.get(field) for field in ("mention", "context", "signals", "content", "signal_basis")}})
        messages = runner.build_messages(PROMPT, article)
        messages[0]["content"] += (
            '\nFor this request, repair only the listed fields of the existing quotation records. '
            'Return only {"repairs":[{"quote_index":1,"signals":[["P1","said"]],"content":[["P1","exact words"]]}]}. '
            'Copy locator text verbatim from the numbered paragraphs. Use occurrence numbers when needed. '
            'Keep any already correct spans in a repaired list. Preserve each quotation and its source. '
            'Omit a field if you cannot locate it with confidence. Do not create or renumber records.'
        )
        messages[1]["content"] += "\n\nFields to repair (JSON):\n" + runner.canonical(hints)
        payload = self.completion_payload(messages, self.max_tokens, "quotation_locator_repair", REPAIR_SCHEMA)
        try:
            repair = runner.parse_completion(self.post(payload))
        except (ModelError, runner.APIError):
            return draft
        return apply_repairs(draft, requests, repair, article, runner)

    def extract_draft(self, article):
        messages = runner.build_messages(PROMPT, article)
        max_tokens = self.max_tokens
        retry = True
        while True:
            payload = self.completion_payload(messages, max_tokens, "quotation_extraction_v4", SCHEMA)
            try:
                response = self.post(payload)
            except ModelError as error:
                if error.status in {400, 422}:
                    if self.thinking_field and (self.thinking_field in error.detail or
                                                self.gemma and "enable_thinking" in error.detail):
                        self.thinking_field = ""
                        continue
                    if self.temperature and "temperature" in error.detail:
                        self.temperature = False
                        continue
                    if self.token_field == "max_tokens" and "max_completion_tokens" in error.detail:
                        self.token_field = "max_completion_tokens"
                        continue
                    if self.mode == "auto" and self.format != "prompt" and any(
                        field in error.detail for field in ("response_format", "json_schema", "json_object", "structured output", "grammar")
                    ):
                        self.format = "json" if self.format == "schema" else "prompt"
                        continue
                if retry and (not error.status or error.status in runner.RETRYABLE_HTTP) and error.retry_after <= 6:
                    retry = False
                    time.sleep(max(1, error.retry_after))
                    continue
                raise
            choices = response.get("choices") if isinstance(response, dict) else None
            choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
            if choice.get("finish_reason") == "length":
                if max_tokens < self.retry_tokens:
                    max_tokens = self.retry_tokens
                    continue
                raise ModelError("模型输出达到 token 上限。请缩短该篇正文，或调整模型输出上限。")
            try:
                draft = runner.parse_completion(response)
                validate_draft(draft, article)
                return draft
            except (ModelError, runner.APIError):
                if not retry:
                    raise ModelError("所选模型未返回有效的引述 JSON。") from None
                retry = False
                messages = [dict(message) for message in messages]
                messages[0]["content"] += "\nReturn the JSON object alone, with the requested article_id."


def valid_model(name):
    return isinstance(name, str) and 0 < len(name) <= 251 and name.isprintable() and not any(c.isspace() for c in name)


def known_nonchat(name):
    return bool(re.search(r"(?:^|/)(?:tts|whisper|dall-e|text-embedding|omni-moderation|text-moderation|babbage|davinci|gpt-image)(?:-|$)"
                          r"|(?:^|-)(?:audio|realtime|transcribe|codex)(?:-|$)", name.lower()))


def validate_draft(draft, article):
    if not isinstance(draft, dict) or draft.get("article_id") != article["article_id"]:
        raise ModelError("模型未返回该篇文章的引述记录。")
    if any(not isinstance(draft.get(field), list) or any(not isinstance(item, dict) for item in draft[field])
           for field in ("entities", "quotes", "review")):
        raise ModelError("模型返回的引述 JSON 结构无效。")


def prepare_articles(data, *, limit=MAX_ARTICLES):
    if not isinstance(data, list) or not 1 <= len(data) <= limit:
        raise ValueError(f"请输入 1 至 {limit} 篇文章。")
    articles = []
    for num, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f"第 {num} 篇文章的格式无效。")
        text, title, published, outlet = (item.get(field, "") for field in ("text", "title", "date", "outlet"))
        published_at = item.get("published_at", "")
        if not all(isinstance(value, str) for value in (text, title, published, outlet, published_at)):
            raise ValueError(f"第 {num} 篇文章的格式无效。")
        if not text.strip() or len(text) > MAX_ARTICLE_CHARS:
            raise ValueError(f"第 {num} 篇正文需要包含 1 至 50,000 个字符。")
        if published_at:
            try:
                published_at = datetime.fromisoformat(published_at.replace("Z", "+00:00")).isoformat()
            except ValueError:
                raise ValueError(f"第 {num} 篇的发布时间格式无效。") from None
        try:
            published = date.fromisoformat(published).isoformat() if published else ""
        except ValueError:
            raise ValueError(f"第 {num} 篇的日期格式无效。") from None
        articles.append({"article_id": f"A{num:03}", "title": title.strip()[:200] or f"文章 {num}",
                         "date": published, "published_at": published_at, "outlet": outlet.strip()[:160], "text": text, "text_sha256": runner.digest(text),
                         "paragraphs": runner.paragraphs(text)})
    return articles
