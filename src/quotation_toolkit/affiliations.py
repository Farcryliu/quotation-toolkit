"""Resolve public source identities and dated Wikidata party statements."""

from calendar import monthrange
from datetime import date
import json
import os
import re
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener, urlopen

from .model import runner


API_URL = "https://www.wikidata.org/w/api.php"
ITEM_URL = "https://www.wikidata.org/wiki/"
PARTIES = {"Q29552": "democratic", "Q29468": "republican", "Q327591": "independent"}
CATEGORY_LABELS = {"democratic": "民主党", "republican": "共和党", "independent": "独立人士", "other": "其他党派"}
STATUS_LABELS = {
    "confirmed": "API 资料匹配", "undated": "党籍时间待确认", "conflict": "党籍记录冲突",
    "no_record": "无公开党籍记录", "unmatched": "身份待确认", "ambiguous": "同名待确认",
    "not_applicable": "机构或其他非个人信源", "anonymous": "身份未披露",
    "unavailable": "Wikidata 暂不可用", "pending": "正在查询", "unverified_anchor": "原文信源定位待确认",
    "timeout": "Wikidata 连接超时",
}
DISCLAIMER = "党籍标签仅代表外部 API 返回的公开资料及其自动匹配结果，未经人工核验，请人工验证。"


class WikiError(RuntimeError):
    def __init__(self, message, *, status="unavailable"):
        super().__init__(message)
        self.status = status


def get_wikidata(params):
    query = urlencode({**params, "format": "json"})
    agent = os.environ.get("WIKIDATA_USER_AGENT", "QuotationSourceDemo/1.0 (local research demonstration)")
    request = Request(f"{API_URL}?{query}", headers={"User-Agent": agent, "Accept": "application/json"})
    proxy = os.environ.get("WIKIDATA_HTTPS_PROXY", "").strip()
    open_request = build_opener(ProxyHandler({"https": proxy})).open if proxy else urlopen
    for attempt in range(2):
        try:
            with open_request(request, timeout=8) as response:
                data = json.loads(response.read())
            if not isinstance(data, dict) or "error" in data:
                raise WikiError("Wikidata did not return a result")
            return data
        except HTTPError as error:
            with error:
                delay = runner.retry_after(error.headers.get("Retry-After"))
            if attempt or error.code not in {429, 502, 503, 504} or delay > 2:
                raise WikiError(f"Wikidata HTTP {error.code}") from None
            time.sleep(max(0.5, delay))
        except (OSError, ValueError) as error:
            if isinstance(getattr(error, "reason", error), TimeoutError):
                if not attempt:
                    time.sleep(0.7)
                    continue
                raise WikiError("Wikidata connection timed out", status="timeout") from error
            raise WikiError("Wikidata request failed") from error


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


class Wikidata:
    def __init__(self, transport=get_wikidata):
        self.transport = transport
        self.search_cache = {}
        self.entity_cache = {}
        self.unavailable_until = 0
        self.unavailable_status = "unavailable"

    def search(self, name):
        if name not in self.search_cache:
            result = self.transport({"action": "wbsearchentities", "search": name, "language": "en",
                                     "type": "item", "limit": 8})
            if not isinstance(result.get("search"), list):
                raise WikiError("Missing search results")
            self.search_cache[name] = [row for row in result["search"] if valid_id(row.get("id"))]
        return self.search_cache[name]

    def entities(self, ids):
        ids = list(dict.fromkeys(value for value in ids if valid_id(value)))
        needed = [item for item in ids if item not in self.entity_cache]
        for offset in range(0, len(needed), 40):
            batch = needed[offset:offset + 40]
            result = self.transport({"action": "wbgetentities", "ids": "|".join(batch), "languages": "en",
                                     "props": "labels|aliases|descriptions|claims|info"})
            if not isinstance(result.get("entities"), dict):
                raise WikiError("Missing entity records")
            self.entity_cache.update({qid: result["entities"].get(qid, {}) for qid in batch})
        return {qid: self.entity_cache[qid] for qid in ids}

    def resolve(self, source, published):
        name = source["name"].strip()
        if not name or name.upper() == "UNKNOWN":
            return outcome("anonymous")
        if not source["anchor"] and not source["descriptions"]:
            return outcome("unverified_anchor")
        if len(name) > 180:
            return outcome("unmatched")
        if time.monotonic() < self.unavailable_until:
            return outcome(self.unavailable_status)
        try:
            return self.resolve_name(source, published)
        except WikiError as error:
            self.unavailable_until = time.monotonic() + 15
            self.unavailable_status = error.status
            return outcome(error.status)

    def resolve_name(self, source, published):
        name = source["name"].strip()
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
                    if len(role.split()) >= 2 and f" {role} " in text:
                        score += 4
            scored.append((score, (qid, row, entity, types)))
        scored.sort(key=lambda result: result[0], reverse=True)
        best, candidate = scored[0]
        if best >= 2 and (len(scored) == 1 or best - scored[1][0] >= 2):
            return candidate
        return None

    def party(self, entity, published, details):
        day = date.fromisoformat(published) if published else None
        matches, possible = {}, {}
        for claim in statements(entity, "P102"):
            party_id = item_id(claim)
            if not valid_id(party_id):
                continue
            relation = effective_on(claim, day)
            if relation == "applies":
                matches.setdefault(party_id, []).append(claim)
            elif relation == "possible":
                possible.setdefault(party_id, []).append(claim)
        if not matches and not possible:
            return outcome("no_record", **details)
        evidence = {**details, "evidence_url": details["entity_url"] + "#P102"}
        if len(matches) > 1 or (matches and set(possible) - set(matches)):
            return outcome("conflict", **evidence)
        if not matches:
            if len(possible) == 1:
                party_id = next(iter(possible))
                return outcome("undated", **evidence, **self.party_details(party_id, possible[party_id]))
            return outcome("undated", **evidence)
        party_id = next(iter(matches))
        return outcome("confirmed", **evidence, **self.party_details(party_id, matches[party_id]))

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
