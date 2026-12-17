"""Resolve public source identities and dated Wikidata party statements."""

from calendar import monthrange
from datetime import date
import json
import os
from pathlib import Path
import re
import sqlite3
import threading
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener, urlopen

from .model import runner


API_URL = "https://www.wikidata.org/w/api.php"
ITEM_URL = "https://www.wikidata.org/wiki/"
DEFAULT_USER_AGENT = ("QuotationToolkit/0.1.5 (https://github.com/Farcryliu/quotation-toolkit; "
                      "local research demo) python-urllib")
MAJOR_SITES = ("enwiki", "dewiki", "frwiki", "eswiki", "ruwiki", "zhwiki", "jawiki", "itwiki", "ptwiki", "plwiki")
RETRYABLE_HTTP = {429, 502, 503, 504}
PARTIES = {"Q29552": "democratic", "Q29468": "republican", "Q327591": "independent"}
CATEGORY_LABELS = {"democratic": "民主党", "republican": "共和党", "independent": "独立人士", "other": "其他党派"}
CUE_PARTY_NAMES = {"democratic": "Democratic Party", "republican": "Republican Party", "independent": "Independent"}
# The article itself often states the party: "Sen. Tim Kaine, D-Va." or "Senate Democrats".
# Those markers are checked before Wikidata so a plain cue costs no network call at all.
CUE_MARKER = re.compile(r"(?:\b([DRI])[-–]([A-Z][A-Za-z.]{0,12})\b|\(([DRI])\))")
CUE_WORDS = re.compile(r"\b(?:Democrats?|Democratic(?!\s+Republic)|Republicans?|GOP|Independents?)\b")
STATE_TOKENS = frozenset("""
    ala alaska ariz ark calif colo conn del fla ga hawaii idaho ill ind iowa kan ky la maine md mass mich
    minn miss mo mont neb nev nh nj nm ny nc nd ohio okla ore pa ri sc sd tenn texas utah vt va wash wva wis wyo
""".split())
STATUS_LABELS = {
    "stated": "原文标注", "confirmed": "API 资料匹配", "undated": "党籍时间待确认", "conflict": "党籍记录冲突",
    "no_record": "无公开党籍记录", "unmatched": "身份待确认", "ambiguous": "同名待确认",
    "not_applicable": "机构或其他非个人信源", "anonymous": "身份未披露",
    "unavailable": "Wikidata 暂不可用", "pending": "正在查询", "unverified_anchor": "原文信源定位待确认",
    "timeout": "Wikidata 连接超时", "ratelimited": "Wikidata 请求被限流",
}
HINTS = {
    "timeout": "网络超时。中国大陆网络通常需要代理：设置 WIKIDATA_HTTPS_PROXY（Docker 内用 host.docker.internal），"
               "并确认容器可以访问该代理；也可调大 WIKIDATA_TIMEOUT。",
    "ratelimited": "Wikidata 返回 429，请求过于频繁或出口 IP 被限流。稍后重试，或降低批量、增大 WIKIDATA_TIMEOUT。",
    "unavailable": "无法访问 Wikidata。检查 DNS、防火墙与代理；Docker 需要把宿主机代理传入容器。",
}
DISCLAIMER = "党籍标签仅代表外部 API 返回的公开资料及其自动匹配结果，未经人工核验，请人工验证。"


class WikiError(RuntimeError):
    def __init__(self, message, *, status="unavailable"):
        super().__init__(message)
        self.status = status


def environment_number(name, default, low, high):
    try:
        value = int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


def running_in_container():
    try:
        if Path("/.dockerenv").exists():
            return True
        return "docker" in Path("/proc/1/cgroup").read_text(errors="ignore")
    except OSError:
        return False


def request_proxy():
    """A proxy bound to the host loopback is unreachable from inside the Docker network."""
    proxy = os.environ.get("WIKIDATA_HTTPS_PROXY", "").strip()
    if not proxy or not running_in_container():
        return proxy
    parts = urlsplit(proxy)
    if parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
        return proxy
    port = f":{parts.port}" if parts.port else ""
    return parts._replace(netloc=f"host.docker.internal{port}").geturl()


def wikidata_url():
    return os.environ.get("WIKIDATA_API_URL", "").strip() or API_URL


def get_wikidata(params):
    query = urlencode({**params, "format": "json"})
    agent = os.environ.get("WIKIDATA_USER_AGENT", "").strip() or DEFAULT_USER_AGENT
    request = Request(f"{wikidata_url()}?{query}", headers={"User-Agent": agent, "Accept": "application/json"})
    proxy = request_proxy()
    open_request = build_opener(ProxyHandler({"https": proxy})).open if proxy else urlopen
    timeout = environment_number("WIKIDATA_TIMEOUT", 8, 2, 60)
    connection_attempts = 0
    throttles = 0
    while True:
        try:
            with open_request(request, timeout=timeout) as response:
                data = json.loads(response.read())
            if not isinstance(data, dict) or "error" in data:
                raise WikiError("Wikidata did not return a result")
            return data
        except HTTPError as error:
            delay = runner.retry_after(error.headers.get("Retry-After"))
            error.close()
            if error.code in RETRYABLE_HTTP and throttles < 5:
                throttles += 1
                wait = delay or min(20.0, 1.0 * (2 ** (throttles - 1)))
                time.sleep(max(0.8, min(20.0, wait)))
                continue
            status = "ratelimited" if error.code == 429 else "unavailable"
            raise WikiError(f"Wikidata HTTP {error.code}", status=status) from None
        except (OSError, ValueError) as error:
            reason = getattr(error, "reason", error)
            timed_out = isinstance(reason, TimeoutError) or isinstance(error, TimeoutError)
            if timed_out and not connection_attempts:
                connection_attempts += 1
                time.sleep(0.7)
                continue
            raise WikiError("Wikidata connection timed out" if timed_out else "Wikidata request failed",
                            status="timeout" if timed_out else "unavailable") from error


def wikidata_health():
    """A single cheap round trip the browser can display when affiliations stay grey."""
    started = time.monotonic()
    try:
        data = get_wikidata({"action": "wbsearchentities", "search": "Kyrsten Sinema", "language": "en",
                             "type": "item", "limit": 1})
        rows = data.get("search") or []
        return {"ok": bool(rows), "status": "ok" if rows else "unavailable", "latency_ms": round(1000 * (time.monotonic() - started)),
                "api_url": wikidata_url(), "proxied": bool(request_proxy()),
                "sample": rows[0].get("id", "") if rows else "", "hint": "" if rows else HINTS["unavailable"]}
    except WikiError as error:
        return {"ok": False, "status": error.status, "latency_ms": round(1000 * (time.monotonic() - started)),
                "api_url": wikidata_url(), "proxied": bool(request_proxy()), "detail": str(error),
                "hint": HINTS.get(error.status, HINTS["unavailable"])}


def normalized(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def item_id(statement):
    value = statement.get("mainsnak", statement).get("datavalue", {}).get("value")
    return value.get("id", "") if isinstance(value, dict) else ""


def statements(entity, prop):
    return [entry for entry in entity.get("claims", {}).get(prop, []) if entry.get("rank") != "deprecated"]


def english_label(entity):
    return entity.get("labels", {}).get("en", {}).get("value", "")


def outcome(status, **details):
    return {"status": status, "status_label": STATUS_LABELS[status], **details}


def party_cue(text):
    """Party the article itself states, e.g. "D-Va." or "Senate Democrats".

    Returns (category, matched phrase) or None. Checked before any Wikidata call so
    plain-text party labels never depend on the network.
    """
    if not text:
        return None
    marker = CUE_MARKER.search(text)
    if marker:
        letter = (marker.group(1) or marker.group(3) or "").upper()
        token = re.sub(r"[.\s]", "", marker.group(2) or "").casefold()
        if letter in {"D", "R", "I"} and (not token or token in STATE_TOKENS):
            return {"D": "democratic", "R": "republican", "I": "independent"}[letter], marker.group(0)
    word = CUE_WORDS.search(text)
    if word:
        lowered = word.group(0).casefold()
        if lowered.startswith("democrat"):
            return "democratic", word.group(0)
        if lowered.startswith("republican") or lowered == "gop":
            return "republican", word.group(0)
        if lowered.startswith("independent"):
            return "independent", word.group(0)
    return None


# Only concrete people are worth a Wikidata lookup; a quote from "White House" or
# "the Treasury Department" has no personal party record, so the network call is skipped.
ORG_WORDS = frozenset("""
    administration agency army assembly association authority bank board bureau campaign caucus center centre
    coalition college commission committee company congress corporation council court department directorate
    federation fire foundation government group hospital house inc institute llc ltd ministry navy network
    office organization organisation panel parliament party police project senate service services taskforce
    union university
""".split())
TITLE = re.compile(r"^(?:the\s+)?(?:vice\s+president|president|senator|sen\.?|representative|rep\.?|"
                   r"congressman|congresswoman|governor|gov\.?|mayor|secretary|attorney\s+general|"
                   r"district\s+attorney|state\s+attorney|u\.?s\.?\s+attorney|public\s+defender|speaker|"
                   r"majority\s+leader|minority\s+leader|chairman|chairwoman|chair|mr\.?|ms\.?|mrs\.?|dr\.?|"
                   r"general|admiral|judge|justice|sheriff|treasurer|comptroller|commissioner|director|"
                   r"minister|premier|chancellor|ambassador|delegate|councilman|councilwoman|councilmember|"
                   r"assemblymember|assemblyman|assemblywoman|supervisor|alderman|councilor|councillor)\s+",
                   re.IGNORECASE)


OFFICES = ("district attorney", "attorney general", "state attorney", "u.s. attorney", "public defender",
           "vice president", "majority leader", "minority leader")
SINGLE_TITLES = frozenset("""
    president mayor governor senator representative congressman congresswoman attorney secretary judge justice
    sheriff commissioner director minister ambassador chair speaker treasurer comptroller premier chancellor
""".split())


def strip_titles(name):
    """Turn "Mayor Eric Adams" or "Brooklyn District Attorney Eric Gonzalez" into the bare name."""
    previous = None
    while previous != name:
        previous = name
        name = TITLE.sub("", name, count=1).strip()
    lowered = name.casefold()
    for office in OFFICES:
        index = lowered.find(office)
        if index > 0:
            rest = name[index + len(office):].strip(" ,.")
            if len(rest.split()) >= 2:
                return rest
    words = name.split()
    for index, word in enumerate(words):
        if word.casefold().strip(".,") in SINGLE_TITLES and index >= 1 and len(words) - index - 1 >= 2:
            return " ".join(words[index + 1:])
    return name


def looks_like_organization(name):
    words = {word.casefold().strip(".,()") for word in name.split()}
    return bool(words & ORG_WORDS)


def calendar_bounds(snak):
    value = snak.get("datavalue", {}).get("value", {})
    match = re.match(r"^\+(\d{4})-(\d\d)-(\d\d)T", value.get("time", ""))
    if not match or value.get("calendarmodel", "").rsplit("/", 1)[-1] != "Q1985727":
        return None
    year, month, day = map(int, match.groups())
    precision = value.get("precision", 0)
    try:
        if precision == 9:
            return date(year, 1, 1), date(year, 12, 31)
        if precision == 10:
            return date(year, month, 1), date(year, month, monthrange(year, month)[1])
        if precision >= 11:
            exact_day = date(year, month, day)
            return exact_day, exact_day
    except ValueError:
        pass
    return None


def effective_on(statement, day):
    if not day:
        return "possible"
    qualifiers = statement.get("qualifiers", {})
    starts, ends, points = ([calendar_bounds(item) for item in qualifiers.get(prop, [])]
                            for prop in ("P580", "P582", "P585"))
    if any(len(bounds) > 1 or None in bounds for bounds in (starts, ends, points)):
        return "possible"
    start, end, point = (values[0] if values else None for values in (starts, ends, points))
    if (start and day < start[0]) or (end and day >= end[1]):
        return "outside"
    if point and not start and not end:
        if point[0] == day == point[1]:
            return "applies"
        return "possible" if point[0] <= day <= point[1] else "outside"
    if start and day >= start[1] and (not end or day < end[0]):
        return "applies"
    return "possible"


def reference_urls(statement):
    urls = []
    for ref in statement.get("references", []):
        for snak in ref.get("snaks", {}).get("P854", []):
            value = snak.get("datavalue", {}).get("value")
            if isinstance(value, str) and value.startswith(("https://", "http://")):
                try:
                    if urlsplit(value).hostname and value not in urls:
                        urls.append(value)
                except ValueError:
                    continue
    return urls


class _WikidataDiskCache:
    """Thread-safe persistent SQLite cache for raw Wikidata API responses."""

    def __init__(self, path, ttl_seconds=7 * 86400):
        self.path = Path(path)
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._ready = False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(str(self.path), timeout=5) as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS wikidata_cache "
                    "(ns TEXT NOT NULL, k TEXT NOT NULL, v TEXT NOT NULL, ts REAL NOT NULL, "
                    "PRIMARY KEY (ns, k))"
                )
            self._ready = True
        except (OSError, sqlite3.Error):
            self._ready = False

    @classmethod
    def from_env(cls):
        raw = os.environ.get("WIKIDATA_CACHE_PATH", "").strip()
        if raw.lower() in {"none", "off", "0", "false"}:
            return None
        path = Path(raw) if raw else Path.home() / ".cache" / "quotation_toolkit" / "wikidata_cache.sqlite3"
        ttl = environment_number("WIKIDATA_CACHE_TTL", 7 * 86400, 0, 365 * 86400)
        cache = cls(path, ttl_seconds=ttl)
        return cache if cache._ready else None

    def get(self, ns, key):
        if not self._ready:
            return None
        now = time.time()
        with self._lock:
            try:
                with sqlite3.connect(str(self.path), timeout=5) as conn:
                    row = conn.execute(
                        "SELECT v, ts FROM wikidata_cache WHERE ns = ? AND k = ?", (ns, key)
                    ).fetchone()
                if not row:
                    return None
                val_json, ts = row
                if self.ttl_seconds and (now - ts) > self.ttl_seconds:
                    return None
                return json.loads(val_json)
            except (OSError, sqlite3.Error, ValueError):
                return None

    def set(self, ns, key, value):
        if not self._ready:
            return
        now = time.time()
        try:
            payload = json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            return
        with self._lock:
            try:
                with sqlite3.connect(str(self.path), timeout=5) as conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO wikidata_cache (ns, k, v, ts) VALUES (?, ?, ?, ?)",
                        (ns, key, payload, now),
                    )
            except (OSError, sqlite3.Error):
                pass

    def get_many(self, ns, keys):
        if not self._ready or not keys:
            return {}
        now = time.time()
        found = {}
        with self._lock:
            try:
                with sqlite3.connect(str(self.path), timeout=5) as conn:
                    placeholders = ",".join("?" for _ in keys)
                    rows = conn.execute(
                        f"SELECT k, v, ts FROM wikidata_cache WHERE ns = ? AND k IN ({placeholders})",
                        (ns, *keys),
                    ).fetchall()
                for k, val_json, ts in rows:
                    if self.ttl_seconds and (now - ts) > self.ttl_seconds:
                        continue
                    try:
                        found[k] = json.loads(val_json)
                    except ValueError:
                        continue
            except (OSError, sqlite3.Error):
                return {}
        return found

    def set_many(self, ns, mapping):
        if not self._ready or not mapping:
            return
        now = time.time()
        rows = []
        for k, v in mapping.items():
            try:
                rows.append((ns, k, json.dumps(v, ensure_ascii=False), now))
            except (TypeError, ValueError):
                continue
        if not rows:
            return
        with self._lock:
            try:
                with sqlite3.connect(str(self.path), timeout=5) as conn:
                    conn.executemany(
                        "INSERT OR REPLACE INTO wikidata_cache (ns, k, v, ts) VALUES (?, ?, ?, ?)",
                        rows,
                    )
            except (OSError, sqlite3.Error):
                pass


class Wikidata:
    def __init__(self, transport=get_wikidata, *, cache_path=None):
        self.transport = transport
        self._lock = threading.Lock()
        self.search_cache = {}
        self.entity_cache = {}
        self.sitelink_cache = {}
        self.unavailable_until = 0
        self.unavailable_status = "unavailable"
        if cache_path is not None:
            raw = str(cache_path).strip()
            if raw and raw.lower() not in {"none", "off", "0", "false"}:
                cache = _WikidataDiskCache(raw)
                self._disk_cache = cache if cache._ready else None
            else:
                self._disk_cache = None
        elif transport is get_wikidata:
            self._disk_cache = _WikidataDiskCache.from_env()
        else:
            self._disk_cache = None

    def search(self, name):
        with self._lock:
            if name in self.search_cache:
                return self.search_cache[name]
        if self._disk_cache is not None:
            cached = self._disk_cache.get("search", name)
            if isinstance(cached, list):
                with self._lock:
                    self.search_cache[name] = cached
                return cached
        result = self.transport({"action": "wbsearchentities", "search": name, "language": "en",
                                 "type": "item", "limit": 8})
        if not isinstance(result.get("search"), list):
            raise WikiError("Missing search results")
        rows = [row for row in result["search"] if valid_id(row.get("id"))]
        with self._lock:
            self.search_cache[name] = rows
        if self._disk_cache is not None:
            self._disk_cache.set("search", name, rows)
        return rows

    def entities(self, ids):
        ids = list(dict.fromkeys(value for value in ids if valid_id(value)))
        with self._lock:
            needed = [item for item in ids if item not in self.entity_cache]
        if needed and self._disk_cache is not None:
            disk_hits = self._disk_cache.get_many("entity", needed)
            if disk_hits:
                with self._lock:
                    self.entity_cache.update(disk_hits)
                needed = [item for item in needed if item not in disk_hits]
        for offset in range(0, len(needed), 40):
            batch = needed[offset:offset + 40]
            result = self.transport({"action": "wbgetentities", "ids": "|".join(batch), "languages": "en",
                                     "props": "labels|aliases|descriptions|claims|info"})
            if not isinstance(result.get("entities"), dict):
                raise WikiError("Missing entity records")
            fetched = {qid: result["entities"].get(qid, {}) for qid in batch}
            with self._lock:
                self.entity_cache.update(fetched)
            if self._disk_cache is not None:
                self._disk_cache.set_many("entity", fetched)
        with self._lock:
            return {qid: self.entity_cache[qid] for qid in ids}

    def resolve(self, source, published):
        name = source["name"].strip()
        if not name or name.upper() == "UNKNOWN":
            return outcome("anonymous")
        if len(name) > 180:
            return outcome("unmatched")
        cue = party_cue(" ".join([name, " ".join(source.get("mentions", [])), source.get("anchor", ""),
                                  *source.get("descriptions", []), *source.get("context", [])]))
        if cue:
            category, phrase = cue
            return outcome("stated", name=name, qid="", entity_url="", evidence_url="", category=category,
                           party=CUE_PARTY_NAMES[category], cue=phrase, references=[], statement_ids=[],
                           identity_hint="原文已写明党派，无需查询 Wikidata", as_of=published)
        if not source["anchor"] and not source["descriptions"]:
            return outcome("unverified_anchor")
        if looks_like_organization(name):
            return outcome("not_applicable", name=name,
                           identity_hint="机构名称，不按个人党籍处理")
        if time.monotonic() < self.unavailable_until:
            return outcome(self.unavailable_status)
        try:
            return self.resolve_name(source, published)
        except WikiError as error:
            self.unavailable_until = time.monotonic() + 5
            self.unavailable_status = error.status
            return outcome(error.status)

    def resolve_name(self, source, published):
        name = strip_titles(source["name"].strip())
        wanted = normalized(name)
        rows = self.search(name)
        records = self.entities(row["id"] for row in rows)
        candidates = []
        for row in rows:
            qid = row["id"]
            entity = records[qid]
            aliases = [alias["value"] for alias in entity.get("aliases", {}).get("en", [])]
            names = [english_label(entity), row.get("label", ""), *aliases, row.get("match", {}).get("text", "")]
            types = {item_id(claim) for claim in statements(entity, "P31")}
            if wanted and any(normalized(value) == wanted for value in names) and "Q4167410" not in types:
                candidates.append((qid, row, entity, types))
        if not candidates:
            return outcome("unmatched")
        if len(candidates) > 1 or len(wanted.split()) < 2:
            candidate = self.disambiguate(candidates, source)
            if not candidate:
                return outcome("ambiguous" if len(candidates) > 1 else "unmatched")
        else:
            candidate = candidates[0]
        qid, row, entity, types = candidate
        details = {"qid": qid, "name": english_label(entity) or row.get("label") or name,
                   "entity_url": ITEM_URL + qid, "identity_hint": row.get("description", ""), "as_of": published}
        if "Q5" not in types:
            return outcome("not_applicable" if types else "unmatched", **details)
        return self.party(entity, published, details)

    def site_counts(self, ids):
        """How many major Wikipedias describe each item; a cheap notability signal."""
        with self._lock:
            needed = [qid for qid in ids if qid not in self.sitelink_cache]
        if needed and self._disk_cache is not None:
            disk_hits = self._disk_cache.get_many("sitelink", needed)
            if disk_hits:
                with self._lock:
                    self.sitelink_cache.update(disk_hits)
                needed = [qid for qid in needed if qid not in disk_hits]
        for offset in range(0, len(needed), 40):
            batch = needed[offset:offset + 40]
            try:
                result = self.transport({"action": "wbgetentities", "ids": "|".join(batch),
                                         "props": "sitelinks", "sitefilter": "|".join(MAJOR_SITES)})
            except WikiError:
                return {}
            entities = result.get("entities") if isinstance(result, dict) else None
            if not isinstance(entities, dict):
                return {}
            fetched = {}
            for qid in batch:
                links = entities.get(qid, {}).get("sitelinks", {})
                fetched[qid] = sum(1 for site in MAJOR_SITES if site in links)
            with self._lock:
                self.sitelink_cache.update(fetched)
            if self._disk_cache is not None:
                self._disk_cache.set_many("sitelink", fetched)
        with self._lock:
            return {qid: self.sitelink_cache.get(qid, 0) for qid in ids}

    def disambiguate(self, candidates, source):
        positions = {item_id(claim) for _, _, entity, _ in candidates for prop in ("P39", "P106")
                     for claim in statements(entity, prop)}
        labels = self.entities(sorted(positions))
        text = " " + normalized(" ".join([source["anchor"], *source["descriptions"]])) + " "
        words = set(text.split()) - set(normalized(source["name"]).split())
        scored = []
        for qid, row, entity, types in candidates:
            description = normalized(row.get("description", ""))
            common = {"american", "united", "states", "politician", "born", "former", "current", "person"}
            score = len(words.intersection(description.split()) - common)
            for prop in ("P39", "P106"):
                for claim in statements(entity, prop):
                    role = normalized(english_label(labels.get(item_id(claim), {})))
                    role_words = set(role.split()) - common
                    overlap = len(role_words & words)
                    if f" {role} " in text or overlap >= 2:
                        score += 4
                    elif overlap == 1:
                        score += 2
            scored.append((score, (qid, row, entity, types)))
        scored.sort(key=lambda result: result[0], reverse=True)
        best, candidate = scored[0]
        if best >= 2 and (len(scored) == 1 or best - scored[1][0] >= 2):
            return candidate
        if best >= 1 and (len(scored) == 1 or best - scored[1][0] >= 1):
            return candidate
        if best == 0:
            # The article never names this person's office, e.g. a bare "Donald Trump" quote.
            # Fall back to notability: an item described by many Wikipedias is almost always
            # the public figure a news article means, while obscure same-name items are not.
            counts = self.site_counts([entry[1][0] for entry in scored])
            if counts:
                top = max(counts.values())
                leaders = [entry[1] for entry in scored if counts.get(entry[1][0], 0) == top]
                if top >= 6 and len(leaders) == 1:
                    return leaders[0]
        return None

    def party(self, entity, published, details):
        day = date.fromisoformat(published) if published else None
        memberships, matches, possible = {}, {}, {}
        for claim in statements(entity, "P102"):
            party_id = item_id(claim)
            if not valid_id(party_id):
                continue
            memberships.setdefault(party_id, []).append(claim)
            relation = effective_on(claim, day)
            if relation == "applies":
                matches.setdefault(party_id, []).append(claim)
            elif relation == "possible":
                possible.setdefault(party_id, []).append(claim)
        if not memberships:
            return outcome("no_record", **details)
        evidence = {**details, "evidence_url": details["entity_url"] + "#P102"}
        if len(matches) > 1:
            preferred = self.preferred_party(matches)
            if preferred:
                return outcome("confirmed", **evidence, **self.party_details(preferred, matches[preferred]))
            return outcome("conflict", **evidence)
        if matches:
            party_id = next(iter(matches))
            return outcome("confirmed", **evidence, **self.party_details(party_id, matches[party_id]))
        # No dated statement covers the article date. Party dates are not what the page needs,
        # so report the most relevant recorded party instead of an "undated" grey tag.
        if len(possible) == 1:
            party_id = next(iter(possible))
            return outcome("confirmed", **evidence, **self.party_details(party_id, possible[party_id]))
        if len(possible) > 1:
            preferred = self.preferred_party(possible)
            if preferred:
                return outcome("confirmed", **evidence, **self.party_details(preferred, possible[preferred]))
            return outcome("conflict", **evidence)
        party_id = self.latest_party(memberships)
        return outcome("confirmed", **evidence, **self.party_details(party_id, memberships[party_id]))

    def preferred_party(self, party_ids):
        """Several recorded parties (e.g. a Democrat also in the DSA): show the major one."""
        for category in ("democratic", "republican", "independent"):
            for party_id in party_ids:
                if PARTIES.get(party_id) == category:
                    return party_id
        return None

    def latest_party(self, memberships):
        def end_date(claims):
            ends = [calendar_bounds(snak)[1] for claim in claims
                    for snak in claim.get("qualifiers", {}).get("P582", []) if calendar_bounds(snak)]
            return max(ends) if ends else date.min
        return max(memberships, key=lambda party_id: end_date(memberships[party_id]))

    def party_details(self, party_id, claims):
        category = PARTIES.get(party_id, "other")
        try:
            label = english_label(self.entities([party_id])[party_id])
        except WikiError:
            label = ""
        return {"party_id": party_id, "party": label or (CATEGORY_LABELS[category] if category != "other" else party_id),
                "category": category, "references": list(dict.fromkeys(url for claim in claims for url in reference_urls(claim))),
                "statement_ids": [claim["id"] for claim in claims if claim.get("id")]}


def valid_id(item):
    return isinstance(item, str) and re.fullmatch(r"Q[1-9]\d*", item) is not None
