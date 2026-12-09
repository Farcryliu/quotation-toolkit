import unittest

from quotation_toolkit.fetch import FetchError, checked_url, display_times, parse_page

PAGE = """<!doctype html><html><head><title>Fallback title | Site</title>
<meta property="og:site_name" content="Example News">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"NewsArticle",
"headline":"Senator says yes","datePublished":"2026-12-08T16:51:37Z",
"author":{"@type":"Person","name":"Jane Doe"},"publisher":{"name":"Example News"}}</script>
</head><body>
<nav><p>Menu item that must not become article text at all, menu item.</p></nav>
<article><h1>Page heading</h1>
<p>First paragraph with enough characters to be kept in the body text of the report. It also has a second sentence so the extractor sees a realistic article paragraph.</p>
<p>Second paragraph also long enough to survive the minimum length filter here, with an additional sentence to pass the body size check.</p>
</article>
<footer><p>Footer junk that should never be included in the extracted article body.</p></footer>
</body></html>"""


class ParseTests(unittest.TestCase):
    def test_reads_jsonld_metadata_and_body(self):
        article = parse_page(PAGE, "https://news.example/politics/story")
        self.assertEqual(article["title"], "Senator says yes")
        self.assertEqual(article["outlet"], "Example News")
        self.assertEqual(article["published"], "2026-12-08")
        self.assertTrue(article["published_at"].startswith("2026-12-08T16:51"))
        self.assertEqual(article["author"], "Jane Doe")
        self.assertIn("First paragraph", article["text"])
        self.assertNotIn("Menu item", article["text"])
        self.assertNotIn("Footer junk", article["text"])

    def test_rejects_page_without_body(self):
        with self.assertRaises(FetchError):
            parse_page("<html><body><nav>only navigation</nav></body></html>", "https://news.example/x")


class UrlGuardTests(unittest.TestCase):
    def test_rejects_private_and_local_targets(self):
        for url in ("http://127.0.0.1/", "http://localhost:8080/", "http://10.0.0.2/",
                    "http://192.168.1.1/", "ftp://example.com/file", "https://example.com:8443/x",
                    "https://user:pass@example.com/"):
            with self.subTest(url=url), self.assertRaises(FetchError):
                checked_url(url)

    def test_accepts_public_news_url(self):
        self.assertEqual(checked_url("https://www.bbc.com/news/articles/c5vg2zxnz743o"),
                         "https://www.bbc.com/news/articles/c5vg2zxnz743o")


class TimeTests(unittest.TestCase):
    def test_dual_timezone(self):
        times = display_times("2026-12-08T16:51:37Z")
        self.assertEqual(times["beijing"], "2026-12-09 00:51")
        self.assertEqual(times["eastern"], "2026-12-08 11:51")


if __name__ == "__main__":
    unittest.main()
