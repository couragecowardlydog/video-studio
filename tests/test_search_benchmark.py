import unittest

from tools.search_benchmark.benchmark import article_status, extraction_urls, normalize, parse_rss, summarize


class SearchBenchmarkTest(unittest.TestCase):
    def test_extraction_includes_news_and_an_aggregator_not_only_easy_reference_pages(self):
        rows = [{"method": method, "case": case + ":1", "results": [{"url": url}]}
                for method, case, url in [
                    ("ddgs-bing", "news", "https://publisher.example/story"),
                    ("google-rss", "news", "https://news.google.com/rss/articles/abc"),
                    ("ddgs-bing", "sports", "https://sports.example/story"),
                ]]
        urls = extraction_urls(rows)
        self.assertIn("https://publisher.example/story", urls)
        self.assertIn("https://sports.example/story", urls)
        self.assertIn("https://news.google.com/rss/articles/abc", urls)
        self.assertEqual(len(urls), len(set(urls)))

    def test_rss_keeps_dates_and_publisher_instead_of_claiming_article_access(self):
        body = b"""<rss><channel><item><title>A story</title><link>https://news.google.com/rss/articles/abc</link>
        <pubDate>Tue, 01 Dec 2026 10:00:00 GMT</pubDate><source>BBC</source></item></channel></rss>"""
        result = parse_rss(body)[0]
        self.assertEqual(result["publisher"], "BBC")
        self.assertTrue(result["published"])
        self.assertIn("news.google.com", result["url"])
        self.assertEqual(result["snippet"], "")

    def test_bing_rss_exposes_publisher_target_but_preserves_original_link(self):
        body = b"""<rss><channel><item><title>News</title><link>http://www.bing.com/news/apiclick.aspx?url=https%3A%2F%2Fpublisher.example%2Fstory</link>
        </item></channel></rss>"""
        result = parse_rss(body)[0]
        self.assertEqual(result["url"], "https://publisher.example/story")
        self.assertIn("bing.com", result["discovery_url"])

    def test_block_page_is_not_success_even_if_it_is_long(self):
        self.assertEqual(article_status("Verify you are human. " + "word " * 200), "blocked")
        self.assertEqual(article_status("Nothing found"), "short")
        self.assertEqual(article_status("Article word " * 100), "candidate")

    def test_summary_does_not_count_skips_or_errors_as_success(self):
        rows = [{"method": "a", "status": "ok", "seconds": 2, "results": [normalize({
                    "href": "https://example.org/a", "body": "Evidence", "date": "2026-12-01"})]},
                {"method": "a", "status": "error", "seconds": 8},
                {"method": "a", "status": "unavailable", "seconds": 0}]
        summary = summarize(rows)["a"]
        self.assertEqual(summary["attempts"], 2)
        self.assertEqual(summary["median_seconds"], 5)
        self.assertEqual(summary["statuses"], {"ok": 1, "error": 1, "unavailable": 1})
        self.assertEqual(summary["dated_results"], 1)
