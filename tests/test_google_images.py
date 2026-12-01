"""Image pipeline contract tests; no Google requests or agent spending."""
import asyncio
from dataclasses import replace
import io
import importlib.util
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from shorts import ai
from shorts.providers import google_images as images
from shorts.studio import plugins
from shorts.studio.adapters.openai_agents_runtime import _function_tool
from shorts.studio.adapters.registry_runtime import RegistryRuntime
from shorts.studio.image_tools import google_images_tool
from shorts.studio.ports import AgentSpec
from shorts.studio.team.director import Director


CANDIDATE = images.ImageCandidate(
    "Solar panels", "https://images.example.org/solar.jpg",
    "https://example.org/solar", "https://www.google.com/search?q=solar&udm=2&tbs=sur%3Acl")


def png_bytes():
    data = io.BytesIO()
    Image.new("RGB", (40, 60), "blue").save(data, format="PNG")
    return data.getvalue()


class GoogleImagesTests(unittest.TestCase):
    def test_preview_keeps_original_and_source_not_google_thumbnail(self):
        candidate = images._candidate(
            "https://www.google.com/imgres?imgurl=https%3A%2F%2Fimages.example.org%2Fa.jpg"
            "&imgrefurl=https%3A%2F%2Fexample.org%2Fa", "Title", CANDIDATE.search_url)
        self.assertEqual(candidate.image_url, "https://images.example.org/a.jpg")
        self.assertEqual(candidate.source_url, "https://example.org/a")
        self.assertEqual(candidate.license_status, "unverified")
        with self.assertRaises(images.ImageSearchError):
            images._candidate("https://www.google.com/imgres?imgurl=x", "Title", "")

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "optional playwright dependency")
    def test_browser_uses_cc_filter_and_stops_on_captcha(self):
        page = Mock(url="https://www.google.com/sorry/index")
        page.locator.return_value.inner_text.return_value = "Unusual traffic"
        manager = MagicMock()
        browser = manager.__enter__.return_value.chromium.launch.return_value
        browser.new_page.return_value = page
        with patch("playwright.sync_api.sync_playwright", return_value=manager):
            with self.assertRaisesRegex(images.ImageSearchError, "CAPTCHA"):
                images.GoogleImagesSearch().search("solar", 2)
        url = page.goto.call_args.args[0]
        self.assertEqual(parse_qs(urlsplit(url).query)["tbs"], ["sur:cl"])
        browser.close.assert_called_once()

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "optional playwright dependency")
    def test_browser_preview_flow(self):
        page = Mock(url=CANDIDATE.search_url)
        page.locator.return_value.inner_text.return_value = "Images"
        frame = Mock()
        frame.count.return_value = 0
        cards, card, preview = Mock(), Mock(), Mock()
        cards.count.return_value = 1
        cards.nth.return_value = card
        card.get_attribute.return_value = CANDIDATE.source_url
        card.locator.return_value.first.get_attribute.return_value = CANDIDATE.title
        preview.evaluate_all.return_value = [
            "https://www.google.com/imgres?imgurl=https%3A%2F%2Fimages.example.org%2Fsolar.jpg"
            "&imgrefurl=https%3A%2F%2Fexample.org%2Fsolar"]

        def locate(selector):
            if selector == "[data-lpage]":
                return cards
            if "iframe" in selector:
                return frame
            if "imgres" in selector:
                return preview
            return Mock(inner_text=Mock(return_value="Images"))

        page.locator.side_effect = locate
        manager = MagicMock()
        manager.__enter__.return_value.chromium.launch.return_value.new_page.return_value = page
        with patch("playwright.sync_api.sync_playwright", return_value=manager):
            found = images.GoogleImagesSearch().search("solar", 1)
        self.assertEqual(found[0].image_url, CANDIDATE.image_url)
        self.assertEqual(found[0].source_url, CANDIDATE.source_url)
        page.wait_for_function.assert_called_once()

    def test_download_cache_and_provenance(self):
        source = {"reported_license_urls": ["https://creativecommons.org/licenses/by/4.0/"],
                  "author": "Example", "source_metadata_status": "retrieved"}
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(images, "_image_bytes", return_value=png_bytes()) as fetch, \
                patch.object(images, "_source_metadata", return_value=source):
            downloader = images.LocalImageDownloader(folder)
            first = downloader.download(CANDIDATE)
            cached = downloader.download(CANDIDATE)
            self.assertEqual(fetch.call_count, 1)
            self.assertFalse(first["cached"])
            self.assertTrue(cached["cached"])
            self.assertEqual((first["width"], first["height"]), (40, 60))
            metadata = json.loads(Path(first["path"]).with_suffix(".json").read_text())
            self.assertEqual(metadata["source_url"], CANDIDATE.source_url)
            self.assertEqual(metadata["reported_license_urls"], source["reported_license_urls"])
            self.assertEqual(metadata["license_status"], "unverified")
            with Image.open(first["path"]) as image:
                image.verify()

    def test_invalid_images_do_not_leave_files(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(images, "_image_bytes", return_value=b"<html>not an image</html>"):
            with self.assertRaisesRegex(images.ImageSearchError, "Invalid"):
                images.LocalImageDownloader(folder).download(CANDIDATE)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_private_hosts_and_redirects_are_rejected(self):
        private = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]
        with patch.object(socket, "getaddrinfo", return_value=private):
            for url in ("file:///etc/passwd", "http://example.org/a", "https://localhost/a",
                        "https://user:pass@example.org/a", "https://example.org:8080/a"):
                with self.subTest(url=url), self.assertRaises(images.ImageSearchError):
                    images._public_url(url)
        opener = MagicMock()
        opener.open.side_effect = HTTPError(CANDIDATE.image_url, 302, "redirect",
                                            {"Location": "http://127.0.0.1/a"}, None)
        public = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))]
        with patch.object(socket, "getaddrinfo", return_value=public), \
                patch.object(images, "build_opener", return_value=opener):
            with self.assertRaisesRegex(images.ImageSearchError, "HTTPS"):
                images._image_bytes(CANDIDATE.image_url)
        opener.open.assert_called_once()

    def test_oversized_download_and_wrong_content_type_fail(self):
        response = Mock()
        response.headers.get_content_type.return_value = "image/png"
        response.read.return_value = b"x" * 11
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        with patch.object(images, "_public_url"), patch.object(images, "build_opener", return_value=opener):
            with self.assertRaisesRegex(images.ImageSearchError, "10-byte"):
                images._fetch_bytes(CANDIDATE.image_url, ("image/png",), 10)
            response.headers.get_content_type.return_value = "text/html"
            with self.assertRaisesRegex(images.ImageSearchError, "content type"):
                images._fetch_bytes(CANDIDATE.image_url, ("image/png",), 10)

    def test_license_metadata_is_reported_not_verified(self):
        html = b'<a rel="license" href="https://creativecommons.org/licenses/by/4.0/">CC</a>' \
               b'<meta name="author" content="Photographer">'
        with patch.object(images, "_fetch_bytes", return_value=html):
            metadata = images._source_metadata(CANDIDATE.source_url)
        self.assertEqual(metadata["author"], "Photographer")
        self.assertEqual(metadata["reported_license_urls"], ["https://creativecommons.org/licenses/by/4.0/"])
        with patch.object(images, "_fetch_bytes", side_effect=images.ImageSearchError("HTTP 403")):
            self.assertEqual(images._source_metadata(CANDIDATE.source_url)["source_metadata_status"], "unavailable")

    def test_pipeline_partial_errors_and_input_validation(self):
        search, downloader = Mock(), Mock()
        search.search.return_value = [CANDIDATE, replace(CANDIDATE, source_url="https://example.org/other")]
        downloader.download.side_effect = [{"path": "one.png"}, images.ImageSearchError("HTTP 403")]
        pipeline = images.ImagePipeline(search, downloader)
        result = pipeline.run("solar", 2)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["errors"][0]["error"], "HTTP 403")
        for query, limit in (("", 1), ("x", 0), ("x", 11), ("x", True)):
            with self.assertRaises(ValueError):
                pipeline.run(query, limit)
        search.search.assert_called_once_with("solar", 2)

    @unittest.skipUnless(importlib.util.find_spec("agents"), "optional openai-agents dependency")
    def test_agent_tool_executes_pipeline_through_sdk_adapter(self):
        import agents
        pipeline = Mock()
        pipeline.run.return_value = {"status": "ok", "images": [{"path": "one.png"}]}
        tool = google_images_tool("unused", pipeline)
        sdk_tool = _function_tool(agents, tool)
        output = asyncio.run(sdk_tool.on_invoke_tool(Mock(), '{"query":"solar","limit":1}'))
        self.assertEqual(json.loads(output)["images"][0]["path"], "one.png")
        pipeline.run.assert_called_once_with(query="solar", limit=1)
        spec = AgentSpec("Director", "fast", "", {}, tools=[tool])
        with self.assertRaisesRegex(ai.Unsupported, "does not execute"):
            RegistryRuntime().run(spec, "")

    def test_director_tool_is_opt_in(self):
        old = plugins._state["config"]
        try:
            plugins.configure({})
            self.assertEqual(Director().tools(), [])
            plugins.configure({"google_images": {"enabled": True}})
            self.assertEqual(Director().tools()[0].name, "download_google_images")
        finally:
            plugins.configure(old)


if __name__ == "__main__":
    unittest.main()
