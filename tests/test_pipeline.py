from datetime import date
from http.client import HTTPConnection
import json
import os
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import URLError

from quotation_toolkit import demo_report, report_schema
from quotation_web.__main__ import make_server
from quotation_toolkit.affiliations import WikiError, Wikidata, effective_on, get_wikidata, party_cue
from quotation_toolkit.analysis import annotate_sources, extracted_article, summarize
from quotation_toolkit.evidence import article_sentences, quote_sentences
from quotation_toolkit.example import EXAMPLES, day, entity, example_articles, example_draft, example_wikidata, membership, value
from quotation_toolkit.model import MAX_WEB_ARTICLES, ModelClient, ModelError, prepare_articles
from quotation_toolkit.pipeline import run_batch


class PartyTests(unittest.TestCase):
    def test_party_change_and_denominators(self):
        wiki = Wikidata(example_wikidata)
        results = []
        for article in prepare_articles(example_articles()):
            result = extracted_article(article, example_draft(article))
            list(annotate_sources(result, wiki))
            self.assertEqual(result["alignment_issues"], 0)
            results.append(result)
        summary = summarize(results)
        self.assertEqual((summary["total_quotes"], summary["tagged_quotes"], summary["coverage"]), (5, 3, 60.0))
        self.assertEqual(summary["sources"][0]["updates"], {"民主党": 1, "独立人士": 1})
        self.assertEqual(summary["sources"][0]["articles"], 2)
        self.assertEqual(summary["sources"][0]["quote_refs"], [["A001", "Q1"], ["A002", "Q1"]])
        self.assertEqual(results[1]["outlet"], "演示媒体 B")
        self.assertEqual(results[1]["quotes"][0]["signals"], ["wrote"])
        self.assertEqual(results[1]["quotes"][0]["content"], ["I registered as an Arizona independent."])
        first, *_, last = summary["distribution"]
        self.assertEqual((first["tagged_share"], first["all_share"]), (33.3, 20.0))
        self.assertEqual((last["count"], last["tagged_share"], last["all_share"]), (2, None, 40.0))

    def test_party_stated_in_article_skips_wikidata(self):
        def never(_):
            raise AssertionError("Wikidata must not be queried when the article states the party")

        wiki = Wikidata(never)
        source = {"name": "Tim Kaine", "anchor": "Tim Kaine", "descriptions": [],
                  "mentions": ["Sen. Tim Kaine, D-Va."]}
        result = wiki.resolve(source, "2026-12-01")
        self.assertEqual((result["status"], result["category"], result["party"], result["cue"]),
                         ("stated", "democratic", "Democratic Party", "D-Va"))
        org = {"name": "Senate Democrats", "anchor": "Senate Democrats", "descriptions": [], "mentions": []}
        self.assertEqual((wiki.resolve(org, "2026-12-01")["status"],
                          wiki.resolve(org, "2026-12-01")["category"]), ("stated", "democratic"))

    def test_party_stated_in_quote_sentence_skips_wikidata(self):
        def never(_):
            raise AssertionError("Wikidata must not be queried when the quote sentence states the party")

        wiki = Wikidata(never)
        source = {"name": "Charles Schumer", "anchor": "", "descriptions": [], "mentions": [],
                  "context": ['Earlier Friday, New York Senator Charles Schumer, a Democrat, said his office was '
                              '"working around the clock" to secure visas.']}
        result = wiki.resolve(source, "2026-12-04")
        self.assertEqual((result["status"], result["category"], result["cue"]),
                         ("stated", "democratic", "Democrat"))

    def test_cue_ignores_non_party_words(self):
        self.assertIsNone(party_cue("D-Day commemorations"))
        self.assertIsNone(party_cue("independent investigation"))
        self.assertEqual(party_cue("Sen. Ted Cruz, R-Texas")[0], "republican")
        self.assertEqual(party_cue("Senate Republican leaders")[0], "republican")
        self.assertEqual(party_cue("Senator Bernie Sanders, I-Vt.")[0], "independent")

    def test_missing_dates_never_count_as_confirmed(self):
        claim = membership("Q29552", day(2004, 0, 0, 9), day(2022, 12, 9, 11))
        self.assertEqual(effective_on(claim, date(2004, 11, 1)), "possible")
        self.assertEqual(effective_on(claim, date(2022, 12, 8)), "applies")
        self.assertEqual(effective_on(claim, date(2022, 12, 9)), "outside")
        self.assertEqual(effective_on(claim, None), "possible")

    def test_required_context_distinguishes_same_name(self):
        politician = entity("Eric Schmitt", "Q5", [membership("Q29468", day(2018, 0, 0, 9))])
        politician["claims"]["P39"] = [{"mainsnak": value({"id": "Q601"})}]
        records = {**EXAMPLES, "Q5387455": politician, "Q5387230": entity("Eric Schmitt", "Q5"),
                   "Q601": entity("Missouri Attorney General")}

        def search(params):
            if params["action"] == "wbsearchentities":
                return {"search": [{"id": qid, "label": "Eric Schmitt"} for qid in ("Q5387455", "Q5387230")]}
            return {"entities": {qid: records[qid] for qid in params["ids"].split("|")}}

        wiki = Wikidata(search)
        plain = {"name": "Eric Schmitt", "anchor": "Eric Schmitt", "descriptions": []}
        self.assertEqual(wiki.resolve(plain, "2022-11-02")["status"], "ambiguous")
        qualified = {**plain, "descriptions": ["Missouri Attorney General"]}
        result = wiki.resolve(qualified, "2022-11-02")
        self.assertEqual((result["qid"], result["category"], result["status"]),
                         ("Q5387455", "republican", "confirmed"))

    def test_wikidata_failure_does_not_drop_quotes(self):
        def unavailable(_):
            raise WikiError("offline")
        article = prepare_articles(example_articles())[0]
        result = extracted_article(article, example_draft(article))
        list(annotate_sources(result, Wikidata(unavailable)))
        summary = summarize([result])
        self.assertEqual((summary["total_quotes"], summary["tagged_quotes"]), (2, 0))
        self.assertEqual([source["affiliation"]["status"] for source in result["sources"].values()],
                         ["unavailable", "anonymous"])

    @patch.dict(os.environ, {"WIKIDATA_HTTPS_PROXY": ""})
    @patch("quotation_toolkit.affiliations.time.sleep")
    @patch("quotation_toolkit.affiliations.urlopen", side_effect=URLError(TimeoutError("TLS handshake")))
    def test_timeout_retries_once_and_distinguishes_network_failure(self, request, sleep):
        with self.assertRaises(WikiError) as error:
            get_wikidata({"action": "wbgetentities", "ids": "Q1556541"})
        self.assertEqual(error.exception.status, "timeout")
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once()


class EvidenceTests(unittest.TestCase):
    def test_highlights_three_roles_from_original_sentence(self):
        article = prepare_articles(example_articles())[1]
        result = extracted_article(article, example_draft(article))
        evidence = result["quotes"][0]["sentences"]
        self.assertEqual(evidence[0]["text"], "Kyrsten Sinema wrote “I registered as an Arizona independent.”")
        self.assertEqual([(part["role"], part["text"]) for part in evidence[0]["segments"] if part["role"] != "plain"], [
            ("source", "Kyrsten Sinema"), ("cue", "wrote"), ("object", "I registered as an Arizona independent."),
        ])
        self.assertEqual("".join(part["text"] for part in evidence[0]["segments"]), evidence[0]["text"])

    def test_preserves_two_quoted_segments_and_the_unmarked_words_between_them(self):
        body = 'The meeting ended. “Will this work?” Dr. Elena Cruz asked. “We will see.” The room fell silent.'
        article = prepare_articles([{"text": body}])[0]

        def span(text):
            start = body.index(text)
            return [start, start + len(text)]

        quote = {"mention_span": span("Dr. Elena Cruz"), "signal_spans": [span("asked")],
                 "content_spans": [span("Will this work?"), span("We will see.")]}
        sentences = quote_sentences(body, article_sentences(article), quote)
        self.assertEqual([item["text"] for item in sentences], ['“Will this work?” Dr. Elena Cruz asked. “We will see.”'])
        self.assertEqual([part["text"] for part in sentences[0]["segments"] if part["role"] == "object"],
                         ["Will this work?", "We will see."])


class ModelTests(unittest.TestCase):
    @patch.dict(os.environ, {"GEMMA_API_BASE_URL": "https://example.edu/v1", "GEMMA_JSON_MODE": "auto",
                             "GEMMA_DISABLE_THINKING": "1", "GEMMA_MAX_TOKENS": "4096", "GEMMA_RETRY_TOKENS": "8192"})
    def test_fallback_and_truncation_retry(self):
        article = prepare_articles(example_articles())[0]
        client = ModelClient("test-token", model="google/gemma-4-31B-it")
        sent = []

        def post(payload):
            sent.append(payload)
            if len(sent) == 1:
                raise ModelError("unsupported", status=422, detail="chat_template_kwargs")
            if len(sent) == 2:
                raise ModelError("unsupported", status=400, detail="response_format json_schema")
            if len(sent) == 3:
                return {"choices": [{"finish_reason": "length", "message": {"content": ""}}]}
            return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(example_draft(article))}}]}

        client.post = post
        self.assertEqual(client.extract(article)["article_id"], article["article_id"])
        self.assertEqual(sent[0]["chat_template_kwargs"], {"enable_thinking": False})
        self.assertNotIn("chat_template_kwargs", sent[1])
        self.assertEqual(sent[2]["response_format"], {"type": "json_object"})
        self.assertEqual(sent[3]["max_tokens"], 8192)

    def test_model_discovery_uses_one_provider_and_filters_nonchat(self):
        client = ModelClient("test-token", provider="openai")
        self.assertEqual(client.base, "https://api.openai.com/v1")
        self.assertEqual(client.token_field, "max_completion_tokens")
        with patch.object(client, "request", return_value={"data": [
            {"id": "gpt-4.1"}, {"id": "gpt-4.1-mini"}, {"id": "text-embedding-3-small"},
            {"id": "gpt-4.1"}, {"id": "test-token"},
        ]}) as request:
            result = client.discover()
        request.assert_called_once_with("/models")
        self.assertEqual(result, {"models": ["gpt-4.1", "gpt-4.1-mini"], "selected": "", "verified": False})

    def test_compatible_gateway_without_model_list_offers_manual_check(self):
        client = ModelClient("test-token", provider="custom", base_url="https://school.example/v1/chat/completions")
        self.assertEqual(client.base, "https://school.example/v1")
        with patch.object(client, "request", side_effect=ModelError("not found", status=404)):
            self.assertTrue(client.discover()["manual"])
        chosen = ModelClient("test-token", provider="custom", base_url=client.base, model="campus-gemma")
        with patch.object(chosen, "post", return_value={"choices": [{"message": {"content": "OK"}}]}) as post:
            self.assertEqual(chosen.discover(), {"models": ["campus-gemma"], "selected": "campus-gemma", "verified": True})
        self.assertEqual(post.call_args.args[0]["model"], "campus-gemma")

    def test_full_root_endpoint_keeps_the_school_gateway_path(self):
        for tail, expected in (("/chat/completions/", "https://school.example"),
                               ("/v1/chat/completions", "https://school.example/v1"),
                               ("", "https://school.example/v1")):
            with self.subTest(tail=tail):
                client = ModelClient("test-token", provider="custom", base_url="https://school.example" + tail)
                self.assertEqual(client.base, expected)
        with patch.dict(os.environ, {"GEMMA_API_BASE_URL": "https://school.example/chat/completions"}):
            self.assertEqual(ModelClient("test-token", provider="school").base, "https://school.example")

    def test_missing_models_route_with_non_json_response_allows_manual_entry(self):
        client = ModelClient("test-token", provider="custom", base_url="https://school.example/v1")
        with patch.object(client, "request", side_effect=ModelError("missing json", detail="non_json")):
            self.assertTrue(client.discover()["manual"])

    def test_address_only_selects_protocol_parameters_without_rewriting_url(self):
        examples = [
            ("https://api.openai.com/v1/chat/completions", "openai", "https://api.openai.com/v1"),
            ("https://api.deepseek.com", "deepseek", "https://api.deepseek.com"),
            ("https://api.deepseek.com/v1/chat/completions", "deepseek", "https://api.deepseek.com/v1"),
            ("https://gateway.example.net/chat/completions", "custom", "https://gateway.example.net"),
            ("https://api.openai.com.example.net/v1", "custom", "https://api.openai.com.example.net/v1"),
            ("https://api.openai.com:8443/v1", "custom", "https://api.openai.com:8443/v1"),
        ]
        for url, provider, base in examples:
            with self.subTest(url=url):
                client = ModelClient("test-token", provider="", base_url=url)
                self.assertEqual((client.provider, client.base), (provider, base))

    def test_private_ip_can_use_http_with_the_expected_model_route(self):
        examples = [
            ("http://10.20.30.40:9000", "http://10.20.30.40:9000/v1"),
            ("http://172.16.0.1/v1", "http://172.16.0.1/v1"),
            ("http://172.31.255.254/chat/completions", "http://172.31.255.254"),
            ("http://192.168.1.10:8080/v1/chat/completions", "http://192.168.1.10:8080/v1"),
            ("http://localhost:8093", "http://localhost:8093/v1"),
        ]
        for url, expected in examples:
            with self.subTest(url=url):
                client = ModelClient("test-token", provider="", base_url=url)
                self.assertEqual(client.base, expected)

    def test_other_addresses_still_require_https(self):
        for address in ("http://example.com/v1", "http://10.1.1.1.example.com/v1", "http://172.15.0.1/v1",
                        "http://172.32.0.1/v1", "http://192.169.1.1/v1", "http://169.254.169.254/v1"):
            with self.subTest(address=address), self.assertRaises(ModelError):
                ModelClient("test-token", provider="", base_url=address)
        self.assertEqual(ModelClient("test-token", provider="", base_url="https://example.com/v1").base,
                         "https://example.com/v1")

class ReportTests(unittest.TestCase):
    def test_demo_report_uses_the_versioned_shape_and_valid_references(self):
        report = demo_report()
        schema = report_schema()
        self.assertEqual(set(report), set(schema["required"]))
        self.assertEqual(report["schema_version"], "1.0.0")
        self.assertEqual(report["summary"]["total_quotes"], 5)
        self.assertEqual(report["summary"]["coverage"], 60.0)
        self.assertEqual(report["summary"]["sources"][0]["quotation_indexes"], [1, 3])
        for quote in report["quotations"]:
            self.assertIn(quote["article_index"], [article["article_index"] for article in report["articles"]])
            for line in quote["sentences"]:
                self.assertEqual(line["text"], "".join(segment["text"] for segment in line["segments"]))
        self.assertNotIn("A001", json.dumps(report))

    def test_outlet_updates_use_local_denominators_and_source_references(self):
        data = example_articles()
        for article, outlet in zip(data, ["Example News", "", "example  NEWS"]):
            article["outlet"] = outlet
        events = []
        report = run_batch(prepare_articles(data), demo=True, emit=events.append)

        updates = [event for event in events if "outlet" in event]
        self.assertNotIn("summary", updates[0]["outlet"])
        outlets = {event["outlet"]["key"]: event["outlet"] for event in updates}
        self.assertEqual(set(outlets), {"example news", ""})
        self.assertEqual((outlets["example news"]["label"], outlets["example news"]["article_count"]), ("Example News", 2))
        self.assertEqual(outlets[""]["article_count"], 1)

        known = outlets["example news"]["summary"]
        missing = outlets[""]["summary"]
        self.assertEqual((known["total_quotes"], known["tagged_quotes"]), (3, 2))
        self.assertEqual((missing["total_quotes"], missing["tagged_quotes"]), (2, 1))
        democratic = next(item for item in known["distribution"] if item["key"] == "democratic")
        self.assertEqual((democratic["count"], democratic["tagged_share"], democratic["all_share"]), (1, 50.0, 33.3))
        for summary, article_ids in ((known, {"A001", "A003"}), (missing, {"A002"})):
            self.assertEqual({ref[0] for source in summary["sources"] for ref in source["quote_refs"]}, article_ids)
        self.assertEqual(report["summary"]["total_quotes"], 5)

    def test_large_batch_streams_progress_and_builds_final_outlet_results(self):
        text = "A spokesperson said the project would begin."

        class FixtureClient:
            model = "fixture"

            def extract(self, article):
                return {"article_id": article["article_id"], "review": [],
                        "entities": [{"id": "E1", "name": "UNKNOWN", "anchor": ["P1", "A spokesperson"]}],
                        "quotes": [{"id": "Q1", "type": "indirect", "source": "E1",
                                    "mention": ["P1", "A spokesperson"], "signals": [["P1", "said"]],
                                    "content": [["P1", "the project would begin."]], "context": ["P1"]}]}

        data = [{"text": text, "outlet": "Example News" if i % 2 else "Sample Daily"}
                for i in range(MAX_WEB_ARTICLES)]
        articles = prepare_articles(data, limit=MAX_WEB_ARTICLES)
        events = []
        report = run_batch(articles, FixtureClient(), wikidata=Wikidata(example_wikidata), emit=events.append)
        progress = [(event["stage"], event["current"]) for event in events if event["event"] == "progress"]
        self.assertIn(("extracting", 1000), progress)
        self.assertIn(("enriching", 1000), progress)
        self.assertEqual(sum("summary" in event for event in events), 2)
        self.assertEqual(report["summary"]["total_quotes"], 1000)
        self.assertEqual(report["quotations"][-1]["article_index"], 1000)
        self.assertEqual([outlet["summary"]["total_quotes"] for outlet in events[-1]["outlets"]], [500, 500])
        with self.assertRaises(ValueError):
            prepare_articles(data)

    def test_batch_with_a_rejected_key_reports_submitted_and_skipped_articles(self):
        class RejectingClient:
            model = "fixture"
            submitted = 0

            def extract(self, article):
                self.submitted += 1
                raise ModelError("key rejected", status=401)

        client = RejectingClient()
        report = run_batch(prepare_articles(example_articles()), client)
        self.assertEqual(client.submitted, 1)
        self.assertEqual(report["summary"]["articles_failed"], 3)
        self.assertEqual(report["summary"]["articles_completed"], 0)
        self.assertEqual(report["quotations"], [])
        self.assertIsNone(report["summary"]["coverage"])


class TestHTTP(unittest.TestCase):
    def test_live_routes_stream_results_with_fake_upstreams(self):
        class Client:
            model = "school-gemma"

            def __init__(self, key, *, provider, base_url, model):
                if (key, provider, base_url) != ("fixture-key", "", "https://school.example/v1"):
                    raise ValueError("test connection mismatch")
                if model and model != self.model:
                    raise ValueError("test model mismatch")

            def discover(self):
                return {"models": [self.model], "selected": self.model, "verified": True}

            def extract(self, article):
                return example_draft(article)

        with make_server("127.0.0.1", 0, client_factory=Client, wiki_factory=lambda: Wikidata(example_wikidata)) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                conn.request("GET", "/api/config")
                config = conn.getresponse()
                self.assertEqual(set(json.loads(config.read())),
                                 {"disclaimer", "max_tokens", "server_key", "max_url_chars"})
                connection = {"key": "fixture-key", "base_url": "https://school.example/v1"}
                conn.request("POST", "/api/check", json.dumps(connection), {"Content-Type": "application/json"})
                check = conn.getresponse()
                self.assertEqual(check.status, 200)
                self.assertEqual(json.loads(check.read()), {"models": ["school-gemma"], "selected": "school-gemma", "verified": True})
                conn.request("POST", "/api/analyze", json.dumps({**connection, "mode": "live", "model": "school-gemma",
                                                                "articles": example_articles()}),
                             {"Content-Type": "application/json"})
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers["Content-Type"], "application/x-ndjson; charset=utf-8")
                events = [json.loads(line) for line in response]
                self.assertEqual(events[0]["mode"], "live")
                self.assertEqual(events[2]["article"]["status"], "enriching")
                self.assertTrue(any(event["event"] == "source" and event["summary"]["tagged_quotes"] > 0 for event in events))
                self.assertEqual(events[-1]["event"], "done")
                self.assertEqual(events[-1]["summary"]["coverage"], 60.0)
                report = events[-1]["report"]
                self.assertEqual(report["mode"], "live")
                self.assertEqual(report["model"], "school-gemma")
                self.assertEqual(report["schema_version"], "1.0.0")
                self.assertEqual(report["quotations"], demo_report()["quotations"])
                self.assertNotIn("fixture-key", str(events))
            finally:
                conn.close()
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
