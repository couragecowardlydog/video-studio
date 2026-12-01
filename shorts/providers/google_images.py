"""Keyless Google Images POC: browser search, validated downloads and provenance.

Google's markup is not an API contract. CAPTCHA, consent and layout changes are explicit
failures, not reasons to retry with proxies or bypass a challenge.
"""
import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import io
import ipaddress
import json
import os
from pathlib import Path
import socket
import tempfile
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

UA = "StoryShorts-ImagePOC/1.0"
REUSE_FILTER = "sur:cl"
MAX_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 32_000_000


class ImageSearchError(RuntimeError):
    pass


@dataclass(frozen=True)
class ImageCandidate:
    title: str
    image_url: str
    source_url: str
    search_url: str
    license_status: str = "unverified"
    usage_filter: str = "Creative Commons"


class ImageSearch(Protocol):
    def search(self, query: str, limit: int) -> list[ImageCandidate]: ...


class ImageDownloader(Protocol):
    def download(self, candidate: ImageCandidate) -> dict: ...


def _candidate(link: str, title: str, search_url: str) -> ImageCandidate:
    params = parse_qs(urlsplit(link).query)
    image_url = params.get("imgurl", [""])[0]
    source_url = params.get("imgrefurl", [""])[0]
    if not image_url or not source_url:
        raise ImageSearchError("Google preview is missing the original image or source URL; layout may have changed")
    return ImageCandidate(title, image_url, source_url, search_url)


class GoogleImagesSearch:
    """Browser-only adapter; no API key, HTML script evaluation or CAPTCHA workarounds."""

    def __init__(self, headless: bool = True):
        self.headless = headless

    @staticmethod
    def _check_page(page):
        text = page.locator("body").inner_text().lower()
        if ("/sorry/" in page.url or "unusual traffic" in text
                or page.locator('iframe[src*="recaptcha"]').count()):
            raise ImageSearchError("Google blocked automated search (CAPTCHA); no bypass attempted")
        if "consent.google." in page.url or "before you continue to google" in text:
            raise ImageSearchError("Google requires consent; no consent was submitted automatically")

    def search(self, query: str, limit: int = 3) -> list[ImageCandidate]:
        _validate(query, limit)
        try:
            from playwright.sync_api import Error, TimeoutError, sync_playwright
        except ImportError as e:
            raise ImageSearchError("Install playwright and run: python -m playwright install chromium") from e
        url = "https://www.google.com/search?" + urlencode(
            {"q": query, "udm": "2", "tbs": REUSE_FILTER, "safe": "active", "hl": "en"})
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=self.headless)
                try:
                    page = browser.new_page(locale="en-US", accept_downloads=False)
                    page.set_default_timeout(15_000)
                    page.goto(url, wait_until="domcontentloaded", timeout=40_000)
                    self._check_page(page)
                    try:
                        page.locator("[data-lpage]").first.wait_for()
                    except TimeoutError:
                        self._check_page(page)
                        text = page.locator("body").inner_text().lower()
                        if "did not match any" in text or "no results found" in text:
                            return []
                        raise ImageSearchError("Google returned no recognizable image cards; layout may have changed")
                    cards = page.locator("[data-lpage]")
                    out, seen = [], set()
                    for i in range(min(cards.count(), limit * 3)):
                        card = cards.nth(i)
                        source = card.get_attribute("data-lpage")
                        if source in seen:
                            continue
                        title = card.locator("img[alt]").first.get_attribute("alt") or query
                        card.locator('[role="button"]').first.click()
                        preview = page.locator('a[href*="/imgres?"][href*="imgurl="]').first
                        preview.wait_for(state="attached")
                        # The panel may still contain the preceding card until its async update completes.
                        page.wait_for_function(
                            """source => [...document.querySelectorAll('a[href*="/imgres?"]')]
                            .some(a => new URL(a.href).searchParams.get('imgrefurl') === source)""",
                            arg=source)
                        links = page.locator('a[href*="/imgres?"][href*="imgurl="]').evaluate_all(
                            "(es) => es.map(e => e.href)")
                        matching = [link for link in links
                                    if parse_qs(urlsplit(link).query).get("imgrefurl") == [source]]
                        if not matching:
                            raise ImageSearchError("Google preview did not match the selected source")
                        candidate = _candidate(matching[0], title, url)
                        out.append(candidate)
                        seen.add(source)
                        page.keyboard.press("Escape")
                        if len(out) == limit:
                            break
                    return out
                finally:
                    browser.close()
        except (Error, TimeoutError) as e:
            raise ImageSearchError(f"Google browser search failed ({type(e).__name__}); check browser setup or layout") from e


def _validate(query: str, limit: int):
    if not query.strip() or len(query) > 500:
        raise ValueError("query must contain 1-500 characters")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10:
        raise ValueError("limit must be an integer from 1 to 10")


def _public_url(url: str):
    parts = urlsplit(url)
    try:
        port = parts.port
    except ValueError as e:
        raise ImageSearchError("Invalid image URL port") from e
    if (parts.scheme != "https" or not parts.hostname or parts.username or parts.password
            or port not in (None, 443)):
        raise ImageSearchError("Images must use public HTTPS URLs on port 443 without credentials")
    try:
        addresses = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise ImageSearchError("Image host could not be resolved") from e
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ImageSearchError("Private, local and reserved image hosts are not allowed")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch_bytes(url: str, content_types: tuple[str, ...], max_bytes: int) -> bytes:
    opener = build_opener(_NoRedirect())
    for _ in range(4):
        _public_url(url)
        try:
            with opener.open(Request(url, headers={"User-Agent": UA}), timeout=30) as response:
                if response.headers.get_content_type() not in content_types:
                    raise ImageSearchError("Source returned an unsupported content type")
                data = response.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise ImageSearchError(f"Source exceeds the {max_bytes}-byte download limit")
                return data
        except HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = urljoin(url, e.headers["Location"])
                continue
            raise ImageSearchError(f"Image host returned HTTP {e.code}") from None
        except (URLError, TimeoutError, OSError) as e:
            raise ImageSearchError(f"Image download failed ({type(e).__name__})") from None
    raise ImageSearchError("Image exceeded the redirect limit")


def _image_bytes(url: str) -> bytes:
    return _fetch_bytes(url, ("image/jpeg", "image/png", "image/webp"), MAX_BYTES)


class _LicenseParser(HTMLParser):
    def __init__(self, source_url: str):
        super().__init__()
        self.source_url, self.license_urls, self.author = source_url, [], ""

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        href = urljoin(self.source_url, values.get("href") or "")
        host = urlsplit(href).hostname
        if tag in ("a", "link") and ("license" in (values.get("rel") or "").split()
                                     or host in ("creativecommons.org", "www.creativecommons.org")):
            if urlsplit(href).scheme == "https" and href not in self.license_urls:
                self.license_urls.append(href)
        if tag == "meta" and (values.get("name") or "").lower() in ("author", "dc.creator"):
            self.author = (values.get("content") or "")[:500]


def _source_metadata(source_url: str) -> dict:
    try:
        html = _fetch_bytes(source_url, ("text/html", "application/xhtml+xml"), 2 * 1024 * 1024)
    except ImageSearchError as e:
        return {"source_metadata_status": "unavailable", "source_metadata_error": str(e),
                "reported_license_urls": [], "author": ""}
    parser = _LicenseParser(source_url)
    parser.feed(html.decode("utf-8", errors="replace"))
    return {"source_metadata_status": "retrieved", "reported_license_urls": parser.license_urls,
            "author": parser.author}


def _write_json(path: Path, data: dict):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


class LocalImageDownloader:
    """Raster downloads with a fixed destination, size limits and a provenance sidecar."""

    def __init__(self, output_dir: str | Path):
        self.output_dir = Path(output_dir).resolve()

    def download(self, candidate: ImageCandidate) -> dict:
        digest = hashlib.sha256(
            (candidate.image_url + "\n" + candidate.source_url).encode()).hexdigest()[:24]
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / f"{digest}.png"
        cached = path.exists()
        tmp = None
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                source = path if cached else io.BytesIO(_image_bytes(candidate.image_url))
                with Image.open(source) as image:
                    if image.format not in ("JPEG", "PNG", "WEBP") or image.width * image.height > MAX_PIXELS:
                        raise ImageSearchError("Unsupported raster format or image exceeds 32 megapixels")
                    image.load()
                    corrected = ImageOps.exif_transpose(image)
                    width, height = corrected.size
                    if not cached:
                        with tempfile.NamedTemporaryFile(dir=self.output_dir, delete=False) as f:
                            tmp = Path(f.name)
                            corrected.save(f, format="PNG")
                        os.replace(tmp, path)
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
                Image.DecompressionBombWarning) as e:
            raise ImageSearchError(f"Invalid or unsafe image ({type(e).__name__})") from e
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
        metadata = {**asdict(candidate), **_source_metadata(candidate.source_url),
                    "path": str(path), "width": width, "height": height,
                    "cached": cached, "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "license_note": "Unverified: license links found on the source page may cover page text, not the image. "
                                    "Check the image's terms and attribution before publication."}
        _write_json(path.with_suffix(".json"), metadata)
        return metadata


class ImagePipeline:
    """Orchestrates interchangeable search and storage implementations."""

    def __init__(self, search: ImageSearch, downloader: ImageDownloader):
        self.search, self.downloader = search, downloader

    def run(self, query: str, limit: int = 3) -> dict:
        _validate(query, limit)
        candidates = self.search.search(query, limit)
        images, errors = [], []
        for candidate in candidates:
            try:
                images.append(self.downloader.download(candidate))
            except ImageSearchError as e:
                errors.append({"source_url": candidate.source_url, "error": str(e)})
        return {"query": query, "status": "partial" if images and errors else
                ("ok" if images else "failed" if errors else "no_results"),
                "images": images, "errors": errors, "license_status": "unverified"}


def download_google_images(query: str, output_dir: str | Path, limit: int = 3,
                           headless: bool = True) -> dict:
    """Search with Google's CC filter, download originals and retain source/provenance metadata."""
    return ImagePipeline(GoogleImagesSearch(headless), LocalImageDownloader(output_dir)).run(query, limit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--output", default="media/google_images")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--headed", action="store_true", help="Show the browser (no automatic consent/CAPTCHA handling)")
    args = parser.parse_args()
    try:
        result = download_google_images(args.query, args.output, args.limit, not args.headed)
    except (ImageSearchError, ValueError) as e:
        parser.exit(1, f"Google Images: {e}\n")
    print(json.dumps(result, indent=2))
    if result["status"] in ("failed", "partial", "no_results"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
