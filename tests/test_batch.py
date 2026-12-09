import urllib.parse
import unittest

from quotation_toolkit import batch

APICLICK = "https://www.bing.com/news/apiclick.aspx?url={target}"


def bing_item(title, outlet, target, date="Mon, 08 Dec 2026 10:00:00 GMT"):
    link = APICLICK.format(target=urllib.parse.quote(target, safe=""))
    return (f"<item><title>{title}</title><link>{link}</link>"
            f"<pubDate>{date}</pubDate><description></description>"
            f"<Source>{outlet}</Source></item>")


def bing_feed(*items):
    body = "".join(items)
    return f'<?xml version="1.0"?><rss><channel>{body}</channel></rss>'.encode()


def google_item(title, outlet, guid):
    return (f"<item><title>{title} - {outlet}</title>"
            f"<link>https://news.google.com/rss/articles/{guid}</link>"
            f"<pubDate>Mon, 08 Dec 2026 10:00:00 GMT</pubDate>"
            f"<source>{outlet}</source><description></description></item>")


def google_feed(*items):
    body = "".join(items)
    return f'<?xml version="1.0"?><rss><channel>{body}</channel></rss>'.encode()


KEYWORD_FEED = bing_feed(
    bing_item("Yahoo copy of a story", "Yahoo", "https://news.yahoo.com/a"),
    bing_item("Reuters exclusive on the vote", "Reuters",
              "https://www.reuters.com/world/story-1"),
    bing_item("Shared headline", "Reuters", "https://www.reuters.com/world/shared"),
)
GOOGLE_KEYWORD_FEED = google_feed(
    google_item("Shared headline", "Reuters", "g1"),
    google_item("NYPD deploying 100 more officers on subways", "New York Post", "g2"),
)
RESOLVED_FEED = bing_feed(
    bing_item("NYPD deploying 100 more officers on subways", "New York Post",
              "https://nypost.com/2026/12/08/us-news/nypd-officers"),
)


def fake_fetch(url, timeout):
    lowered = url.casefold()
    if "news.google.com/rss/search" in lowered:
        return GOOGLE_KEYWORD_FEED
    if "news/search" in lowered and "nypd" in lowered:
        return RESOLVED_FEED
    return KEYWORD_FEED


class SearchTests(unittest.TestCase):
    def test_merges_both_feeds_ranks_major_outlets_and_prefers_fetchable_links(self):
        result = batch.search_news("Jacky Liang subway", limit=5, fetch=fake_fetch)
        self.assertEqual("both", result["source"])
        titles = [item["title"] for item in result["items"]]
        self.assertEqual("Reuters exclusive on the vote", titles[0])
        # Google's copy of the same story is dropped in favour of Bing's link.
        self.assertEqual(1, titles.count("Shared headline"))
        shared = next(item for item in result["items"] if item["title"] == "Shared headline")
        self.assertTrue(shared["analyzable"])
        yahoo = next(item for item in result["items"] if item["outlet"] == "Yahoo")
        self.assertEqual(titles[-1], yahoo["title"])  # aggregator sorts last

    def test_one_failed_feed_still_returns_the_other(self):
        def bing_only(url, timeout):
            if "news.google.com" in url:
                raise OSError("timed out")
            return fake_fetch(url, timeout)

        result = batch.search_news("Jacky Liang", limit=5, fetch=bing_only)
        self.assertEqual("bing", result["source"])
        self.assertTrue(result["items"])

    def test_bing_and_google_both_failing_raises_search_error(self):
        def failing(url, timeout):
            raise OSError("offline")

        with self.assertRaises(batch.SearchError):
            batch.search_news("Jacky Liang", limit=5, fetch=failing)

    def test_google_redirect_is_resolved_to_the_publisher_page(self):
        result = batch.search_news("Jacky Liang", limit=5, fetch=fake_fetch)
        item = next(item for item in result["items"] if item["outlet"] == "New York Post")
        self.assertTrue(item["analyzable"])
        self.assertTrue(item["url"].startswith("https://nypost.com/"))

    def test_limit_is_validated(self):
        with self.assertRaises(batch.SearchError):
            batch.search_news("Jacky Liang", limit=0)


if __name__ == "__main__":
    unittest.main()
