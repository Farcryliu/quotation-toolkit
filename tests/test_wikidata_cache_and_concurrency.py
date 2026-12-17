"""Tests for persistent SQLite Wikidata caching and concurrent batch pre-warming."""

import tempfile
import threading
import time
import unittest
from pathlib import Path

from quotation_toolkit.affiliations import WikiError, Wikidata
from quotation_toolkit.pipeline import _prewarm_sources


def _make_fake_transport(call_log, *, fail_once=False):
    state = {"failed": False}
    lock = threading.Lock()

    def transport(params):
        with lock:
            call_log.append(dict(params))
            if fail_once and not state["failed"]:
                state["failed"] = True
                raise WikiError("temporary timeout", status="timeout")
        action = params.get("action")
        if action == "wbsearchentities":
            name = params.get("search", "")
            return {
                "search": [
                    {"id": "Q22686", "label": name or "Donald Trump", "description": "45th president of the United States"}
                ]
            }
        if action == "wbgetentities":
            ids = params.get("ids", "").split("|")
            entities = {}
            for qid in ids:
                if qid == "Q22686":
                    entities[qid] = {
                        "id": "Q22686",
                        "labels": {"en": {"value": "Donald Trump"}},
                        "aliases": {"en": []},
                        "claims": {
                            "P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q5"}}}}],
                            "P102": [{
                                "id": "Q22686$1",
                                "mainsnak": {"datavalue": {"value": {"id": "Q29468"}}},
                                "qualifiers": {
                                    "P580": [{"datavalue": {"value": {"time": "+2012-04-03T00:00:00Z", "precision": 11}}}]
                                },
                            }],
                        },
                    }
                elif qid == "Q29468":
                    entities[qid] = {"id": "Q29468", "labels": {"en": {"value": "Republican Party"}}}
            return {"entities": entities}
        return {}

    return transport


class TestWikidataDiskCacheAndConcurrency(unittest.TestCase):
    def test_persistent_sqlite_cache_hits_across_instances(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "wikidata_cache.sqlite3"
            calls = []
            transport = _make_fake_transport(calls)

            source = {"name": "Donald Trump", "anchor": "President Donald Trump", "descriptions": ["President"], "mentions": []}
            wiki1 = Wikidata(transport, cache_path=db_path)
            res1 = wiki1.resolve(source, "2024-11-01")
            self.assertEqual(res1["status"], "confirmed")
            self.assertEqual(res1["category"], "republican")
            first_call_count = len(calls)
            self.assertGreaterEqual(first_call_count, 2)

            # Second fresh Wikidata instance reuses the persisted SQLite cache with zero transport calls
            wiki2 = Wikidata(transport, cache_path=db_path)
            res2 = wiki2.resolve(source, "2026-12-01")
            self.assertEqual(res2["status"], "confirmed")
            self.assertEqual(res2["category"], "republican")
            self.assertEqual(len(calls), first_call_count)

    def test_transient_errors_are_not_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "wikidata_cache.sqlite3"
            calls = []
            transport = _make_fake_transport(calls, fail_once=True)
            source = {"name": "Donald Trump", "anchor": "Donald Trump", "descriptions": [], "mentions": []}

            wiki1 = Wikidata(transport, cache_path=db_path)
            res1 = wiki1.resolve(source, "2024-11-01")
            self.assertEqual(res1["status"], "timeout")

            wiki2 = Wikidata(transport, cache_path=db_path)
            res2 = wiki2.resolve(source, "2024-11-01")
            self.assertEqual(res2["status"], "confirmed")

    def test_prewarm_sources_runs_concurrently(self):
        class SlowWiki:
            def __init__(self):
                self.calls = 0
                self._lock = threading.Lock()

            def resolve(self, source, published):
                time.sleep(0.15)
                with self._lock:
                    self.calls += 1
                return {"status": "confirmed", "name": source["name"], "category": "democratic"}

        results = [
            {
                "id": f"A{i}",
                "status": "enriching",
                "date": "2024-11-01",
                "sources": {f"E{i}": {"name": f"Person {i}", "anchor": f"Person {i}", "descriptions": []}},
            }
            for i in range(4)
        ]
        wiki = SlowWiki()
        cache = {}
        start = time.monotonic()
        _prewarm_sources(results, wiki, cache)
        elapsed = time.monotonic() - start

        self.assertEqual(wiki.calls, 4)
        self.assertEqual(len(cache), 4)
        # 4 x 0.15s serially would take >= 0.60s; concurrent (4 workers) should finish well under 0.45s
        self.assertLess(elapsed, 0.45)


if __name__ == "__main__":
    unittest.main()
