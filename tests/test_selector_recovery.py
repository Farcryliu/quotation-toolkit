import json
import unittest
from unittest.mock import Mock

from quotation_toolkit.affiliations import WikiError, Wikidata
from quotation_toolkit.analysis import annotate_sources, extracted_article
from quotation_toolkit.model import ModelClient, ModelError, prepare_articles
from quotation_toolkit.report import quotation_row


FIRST = ('During a hearing, Northvale\'s legal officer Mira Chen acknowledged that Northvale accepted what  Rep. Owen '
         'Price called a "temporary transit plan" for the downtown station.')
SECOND = ('In a later interview, Chen told the council to "keep the weekend shuttle running," until the timetable '
          'could be revised.')


def completion(value):
    return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value)}}]}


class PartySentenceContextTests(unittest.TestCase):
    TEXT = 'Senator Charles Schumer, a Democrat, said the office was "working around the clock" to help.'

    def test_party_named_in_the_quote_sentence_needs_no_wikidata(self):
        article = prepare_articles([{"text": self.TEXT}])[0]
        draft = {"article_id": article["article_id"], "review": [],
                 "entities": [{"id": "E1", "name": "Charles Schumer", "anchor": ["P1", "Charles Schumer"]}],
                 "quotes": [{"id": "Q1", "type": "direct", "source": "E1",
                             "mention": ["P1", "Charles Schumer"], "context": ["P1"],
                             "signals": ["P1", "said"],
                             "content": "working around the clock"}]}
        client = ModelClient("test-key", provider="deepseek", model="test-model")
        client.post = Mock(side_effect=[completion(draft)])
        result = extracted_article(article, client.extract(article))
        self.assertTrue(any("a Democrat" in sentence for sentence in result["sources"]["E1"]["context"]))
        list(annotate_sources(result, Wikidata(Mock(side_effect=AssertionError("no Wikidata")))))
        affiliation = result["sources"]["E1"]["affiliation"]
        self.assertEqual((affiliation["status"], affiliation["category"]), ("stated", "democratic"))

    def test_expanded_entity_anchor_falls_back_to_the_name(self):
        from quotation_toolkit import _v4 as runner
        from quotation_toolkit.selector_recovery import normalize_entity

        article = prepare_articles([{"text": "Earlier Friday, Gov. Kathy Hochul said the state would help."}])[0]
        entity = {"id": "E1", "name": "Kathy Hochul", "anchor": "New York Gov. Kathy Hochul", "description_spans": []}
        fixed = normalize_entity(entity, article, runner)
        span = runner.locate(fixed["anchor"], article)
        self.assertEqual(runner.span_text(article, span), "Kathy Hochul")


class LocationRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.article = prepare_articles([{"text": FIRST + "\n\n" + SECOND}])[0]
        self.draft = {"article_id": self.article["article_id"], "review": [],
                      "entities": [{"id": "E1", "name": "Mira Chen", "anchor": ["P1", "Mira Chen"]}],
                      "quotes": [{"id": "Q1", "type": "indirect", "source": "E1",
                                  "mention": ["P1", "Northvale's legal officer Mira Chen"], "context": ["P1"],
                                  "signals": ["P1", "acknowledged"],
                                  "content": 'that Northvale accepted what Rep. Owen Price called a “temporary '
                                             'transit plan” for the downtown station'},
                                 {"id": "Q2", "type": "direct", "source": "E1", "mention": ["P2", "Chen"],
                                  "context": ["P2"], "signals": [], "content": []}]}
        self.client = ModelClient("test-key", provider="deepseek", model="test-model")

    def test_recovers_fields_and_keeps_highlights_and_exports_when_wikidata_times_out(self):
        self.client.post = Mock(side_effect=[completion(self.draft), completion({"repairs": [
            {"quote_index": 1, "signals": [["P1", "called"]]},
            {"quote_index": 2, "signals": [["P2", "told"]],
             "content": [["P2", "keep the weekend shuttle running,"]]}
        ]})])
        result = extracted_article(self.article, self.client.extract(self.article))
        wikidata = Wikidata(Mock(side_effect=WikiError("simulated timeout", status="timeout")))
        list(annotate_sources(result, wikidata))

        self.assertEqual(self.client.post.call_count, 2)
        self.assertEqual(result["alignment_issues"], 0)
        for index, (quote, sentence, cue) in enumerate(zip(result["quotes"], [FIRST, SECOND], ["acknowledged", "told"]), 1):
            exported = quotation_row(result, index, quote)
            self.assertEqual(exported["party_status"], "timeout")
            self.assertEqual(exported["reporting_cues"], [cue])
            self.assertTrue(exported["quote_segments"])
            self.assertFalse(exported["alignment_needs_review"])
            self.assertEqual(quote["sentences"][0]["text"], sentence)
            roles = {part["role"]: part["text"] for part in quote["sentences"][0]["segments"] if part["role"] != "plain"}
            self.assertEqual(roles, {"source": quote["mention"], "cue": cue, "object": quote["content"][0]})
        self.assertIn('what  Rep. Owen Price', result["quotes"][0]["content"][0])

    def test_omitted_cue_does_not_trigger_repair(self):
        self.draft["quotes"] = [self.draft["quotes"][1]]
        self.draft["quotes"][0].update(id="Q1", signal_basis="omitted", content=[["P2", "keep the weekend shuttle running"]])
        self.client.post = Mock(return_value=completion(self.draft))
        result = extracted_article(self.article, self.client.extract(self.article))
        self.client.post.assert_called_once()
        self.assertFalse(result["quotes"][0]["needs_alignment"])

    def test_ambiguous_words_and_overlapping_repairs_stay_unmarked(self):
        self.draft["quotes"][0].update(signals="Northvale", content=[])
        self.client.post = Mock(side_effect=[completion(self.draft), completion({"repairs": [
            {"quote_index": 1, "signals": [["P1", "acknowledged"]],
             "content": [["P1", "acknowledged that Northvale accepted"]]},
        ]})])
        result = extracted_article(self.article, self.client.extract(self.article))
        self.assertEqual(result["quotes"][0]["signals"], [])
        self.assertEqual(result["quotes"][0]["content"], [])
        self.assertTrue(result["quotes"][0]["needs_alignment"])

    def test_repair_failure_keeps_valid_locations(self):
        self.client.post = Mock(side_effect=[completion(self.draft), ModelError("simulated model timeout")])
        result = extracted_article(self.article, self.client.extract(self.article))
        self.assertEqual(result["quotes"][0]["signals"], ["acknowledged"])
        self.assertTrue(result["quotes"][0]["content"])
        self.assertTrue(result["quotes"][1]["needs_alignment"])
