import json
import unittest

from quotation_toolkit.imports import InputError, import_articles
from quotation_toolkit.model import MAX_WEB_ARTICLES


class ImportTests(unittest.TestCase):
    def test_file_batch_supports_a_thousand_records(self):
        rows = [{"text": "The committee met on Tuesday.", "record": str(i)} for i in range(MAX_WEB_ARTICLES)]
        records = import_articles([{"name": "batch.json", "text": json.dumps(rows)}])
        self.assertEqual(len(records), 1000)
        self.assertEqual(records[-1]["original"]["record"], "999")
        with self.assertRaises(InputError) as error:
            import_articles([{"name": "batch.json", "text": json.dumps([*rows, rows[0]])}])
        self.assertEqual(error.exception.code, "upload.articleLimit")

    def test_csv_preserves_original_columns_and_quoted_paragraphs(self):
        csv = ('\ufeffstory_id,text,title,date,notes\r\n'
               '001,"The mayor said, ""Yes.""\r\n\r\nThe meeting ended.",A headline,2026-12-09,original\r\n')
        record, = import_articles([{"name": "stories.CSV", "text": csv}])
        self.assertEqual(record["original"]["story_id"], "001")
        self.assertEqual(record["original"]["notes"], "original")
        self.assertEqual(record["article"]["text"], 'The mayor said, "Yes."\r\n\r\nThe meeting ended.')
        self.assertEqual(record["article"]["date"], "2026-12-09")
        self.assertNotIn("notes", record["article"])

    def test_json_accepts_text_only_and_preserves_nested_metadata(self):
        row = {"text": "An official spoke.", "source_row": {"ids": ["01"], "reviewed": False}, "title": None}
        for document in ([row], {"articles": [row]}, row):
            with self.subTest(document=document):
                record, = import_articles([{"name": "stories.json", "text": json.dumps(document)}])
                self.assertEqual(record["original"], row)
                self.assertEqual(record["article"]["text"], row["text"])
                self.assertEqual(record["article"]["title"], "")

    def test_markdown_splits_on_explicit_boundary_and_keeps_body_formatting(self):
        content = ("# Station reopening\n\nThe mayor said it would reopen.\n\n---\n\n## Context\n\nMore details.\n"
                   "\n---ARTICLE---\n\nTitle: Hospital expansion\n\nThe hospital reported an expansion.")
        first, second = import_articles([{"name": "stories.md", "text": content}])
        self.assertEqual(first["article"]["title"], "Station reopening")
        self.assertIn("\n\n---\n\n## Context", first["article"]["text"])
        self.assertEqual(second["article"], {"title": "Hospital expansion", "text": "The hospital reported an expansion."})
        self.assertIsNone(first["original"])

    def test_plain_text_and_paste_keep_unmarked_first_sentence(self):
        body = "The mayor described the plan.\n\nThe discussion continued."
        a, b, c = import_articles([{"name": "district.txt", "text": body}, {"name": "", "text": body},
                                   {"name": "headed.txt", "text": "The Transit Plan\n \n" + body}])
        self.assertEqual([row["article"]["title"] for row in (a, b, c)], ["district", "", "The Transit Plan"])
        self.assertTrue(all(row["article"]["text"] == body for row in (a, b, c)))

    def test_validation_reports_the_input_record(self):
        cases = [
            ("missing.csv", "body,title\nSomething,A title", "import.csvHeader", None),
            ("width.csv", "text,title\nSomething,A title\nAnother", "import.csvRow", 2),
            ("date.json", '[{"text":"Something","date":"2026-02-30"}]', "import.date", 1),
            ("empty.md", "# A title", "import.textRequired", 1),
            ("long.txt", "x" * 50_001, "import.textTooLong", 1),
        ]
        for name, text, code, row in cases:
            with self.subTest(name=name), self.assertRaises(InputError) as failure:
                import_articles([{"name": name, "text": text}])
            self.assertEqual(failure.exception.code, code)
            self.assertEqual(failure.exception.details, {"name": name, **({"row": row} if row else {})})
