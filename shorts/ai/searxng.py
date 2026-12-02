"""SearXNG + trafilatura adapter: keyless web search and page reading for the researcher agents, at zero cost.

SearXNG is a self-hosted metasearch engine; in CI it runs as a throwaway container next to the job
(`searxng` service in the workflow), so no API key, account or third-party bill is involved. Pages are
fetched directly and reduced to article text with trafilatura; walls (captcha, "verify you are human")
and stubs are reported as failed so the agent picks another source.
"""
import concurrent.futures
import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from .base import AIError, ExtractResult, Page, Provider, SearchResult, Source, Usage

BLOCK_MARKERS = ("verify you are human", "access denied", "just a moment", "enable javascript and cookies",
                 "unusual traffic", "captcha", "checking your browser", "robot or human")
MIN_WORDS = 150
MAX_BYTES = 3_000_000
TIME_RANGES = {"d": "day", "day": "day", "w": "week", "week": "week", "m": "month", "month": "month",
               "y": "year", "year": "year"}
# social/video pages have no readable article text: they only take result slots from real sources
SKIP_DOMAINS = ("facebook.com", "youtube.com", "instagram.com", "tiktok.com", "x.com", "twitter.com", "msn.com")
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
# Wikimedia rate-limits generic browser agents from scripts; its robot policy asks clients to identify themselves.
BOT_USER_AGENT = "video-studio-research/1.0 (+https://github.com/couragecowardlydog/video-studio)"
BOT_DOMAINS = ("wikipedia.org", "wikimedia.org", "wikidata.org", "wiktionary.org")


def _host(url):
    return (urllib.parse.urlsplit(url).hostname or "").lower().removeprefix("www.")


def _on(url, domains):
    host = _host(url)
    return any(host == d or host.endswith("." + d) for d in (x.lower().removeprefix("www.") for x in domains))


def _text(body, url):
    import trafilatura  # optional dependency: pip install trafilatura
    return trafilatura.extract(body, url=url, include_comments=False) or ""


class SearxngProvider(Provider):
    name = "searxng"

    def __init__(self, options):
        super().__init__(options)
        self.base_url = options.get("base_url", "http://localhost:8080").rstrip("/")
        self.timeout = options.get("timeout", 20)
        self.max_results = options.get("max_results", 6)
        self.language = options.get("language", "en")
        self.skip_domains = tuple(options.get("skip_domains", SKIP_DOMAINS))

    def _get(self, url):
        agent = BOT_USER_AGENT if _on(url, BOT_DOMAINS) else USER_AGENT
        req = urllib.request.Request(url, headers={"User-Agent": agent, "Accept-Language": "en"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            body = r.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("page larger than 3 MB")
        return body

    def search(self, model, query, *, allowed_domains=None, blocked_domains=None, country=None,
               context_size="low", topic="general", time_range=None, max_results=None, **_):
        q = query[:400]
        if allowed_domains:
            q += " (" + " OR ".join(f"site:{d}" for d in allowed_domains) + ")"
        params = {"q": q, "format": "json", "language": self.language,
                  "categories": "news" if topic == "news" else "general"}
        if TIME_RANGES.get(time_range or ""):
            params["time_range"] = TIME_RANGES[time_range]
        data = self._query(params)
        if not data.get("results") and params["categories"] == "news":
            # news engines are the first to rate-limit a shared runner IP; general results still carry dates
            data = self._query({**params, "categories": "general"})
        sources, seen = [], set()
        for r in data.get("results") or []:
            url = r.get("url")
            if (not url or url in seen or (allowed_domains and not _on(url, allowed_domains))
                    or _on(url, tuple(blocked_domains or ()) + self.skip_domains)):
                continue
            seen.add(url)
            sources.append(Source(url=url, title=r.get("title") or "", snippet=r.get("content") or "",
                                  published=r.get("publishedDate") or ""))
        sources = sources[:max_results or self.max_results]
        return SearchResult(answer="", sources=sources, queries=[query], usage=Usage(search_calls=1))

    def _query(self, params):
        try:
            return json.loads(self._get(f"{self.base_url}/search?{urllib.parse.urlencode(params)}"))
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            raise AIError(f"SearXNG search unreachable at {self.base_url}: {e}") from None

    def _read(self, url):
        try:
            text = _text(self._get(url), url)
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            logging.getLogger(__name__).warning("Page extraction failed for %s: %s", url, e)
            return None
        if len(text.split()) < MIN_WORDS or any(m in text.lower() for m in BLOCK_MARKERS):
            return None
        return Page(url=url, content=text)

    def extract(self, model, urls, *, query=None):
        urls = list(urls)
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(urls) or 1)) as pool:
            pages = list(pool.map(self._read, urls))
        return ExtractResult(pages=[p for p in pages if p], failed=[u for u, p in zip(urls, pages) if not p],
                             usage=Usage())
