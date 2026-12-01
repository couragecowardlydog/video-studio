"""Tavily adapter: a search engine built for agents (ranked pages + the passage that matched).

Used by the researcher agent's `web_search` / `read_pages` tools. It returns evidence, not a written
answer: the agent reads the passages and pages and writes its own cited notes.
Billing is in API credits (Usage.credits, priced at prices["tavily:credits"]):
search 1 credit (basic) or 2 (advanced); extraction 1 credit per 5 pages read (2 at advanced depth).
"""
import json
import math
import os
import time
import urllib.error
import urllib.request

from .base import AIError, ExtractResult, Page, Provider, SearchResult, Source, Usage

RETRY_STATUS = {408, 429, 500, 502, 503, 504, 432}
DEPTHS = {"basic": 1, "advanced": 2}
# Tavily boosts results from a country by its English name, and only for topic "general".
COUNTRIES = {"US": "united states", "GB": "united kingdom", "UK": "united kingdom", "IN": "india",
             "CA": "canada", "AU": "australia", "IE": "ireland", "NZ": "new zealand", "DE": "germany",
             "FR": "france", "ES": "spain", "IT": "italy", "JP": "japan", "SG": "singapore", "ZA": "south africa",
             "AE": "united arab emirates", "BR": "brazil", "MX": "mexico", "NL": "netherlands"}


class TavilyProvider(Provider):
    name = "tavily"

    def __init__(self, options):
        super().__init__(options)
        self.base_url = options.get("base_url", "https://api.tavily.com").rstrip("/")
        self.key_env = options.get("api_key_env", "TAVILY_API_KEY")
        self.timeout = options.get("timeout", 60)
        self.retries = options.get("retries", 2)
        self.max_results = options.get("max_results", 6)
        self.extract_depth = options.get("extract_depth", "basic")

    def _post(self, path, body):
        key = os.environ.get(self.key_env)
        if not key:
            raise AIError(f"{self.key_env} missing (.env)")
        data = json.dumps(body).encode()
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers={
                "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:500]
                if e.code not in RETRY_STATUS or attempt == self.retries:
                    raise AIError(f"Tavily {path} failed ({e.code}): {detail}") from None
                wait = float(e.headers.get("Retry-After") or 2 ** attempt)
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == self.retries:
                    raise AIError(f"Tavily {path} unreachable: {e}") from None
                wait = 2 ** attempt
            time.sleep(min(wait, 30))

    def search(self, model, query, *, allowed_domains=None, blocked_domains=None, country=None,
               context_size="low", topic="general", time_range=None, max_results=None, **_):
        depth = model if model in DEPTHS else "basic"
        body = {"query": query[:400], "search_depth": depth, "topic": topic if topic in ("general", "news") else "general",
                "max_results": max_results or self.max_results, "include_answer": False}
        if time_range:
            body["time_range"] = time_range
        if allowed_domains:
            body["include_domains"] = list(allowed_domains)
        if blocked_domains:
            body["exclude_domains"] = list(blocked_domains)
        if body["topic"] == "general" and country:
            body["country"] = COUNTRIES.get(country.upper(), country.lower())
        if body["topic"] == "news":
            body["include_published_date"] = True
        d = self._post("/search", body)
        sources = [Source(url=r["url"], title=r.get("title") or "", snippet=r.get("content") or "",
                          published=r.get("published_date") or "")
                   for r in d.get("results") or [] if r.get("url")]
        return SearchResult(answer=d.get("answer") or "", sources=sources, queries=[query],
                            usage=Usage(search_calls=1, credits=DEPTHS[depth]))

    def extract(self, model, urls, *, query=None):
        urls = list(urls)
        body = {"urls": urls, "extract_depth": self.extract_depth}
        if query:
            body["query"] = query
        d = self._post("/extract", body)
        pages = [Page(url=r["url"], content=r.get("raw_content") or "", title=r.get("title") or "")
                 for r in d.get("results") or [] if r.get("url")]
        read = {p.url for p in pages}
        failed = [u for u in urls if u not in read]
        credits = math.ceil(len(pages) / 5) * DEPTHS.get(self.extract_depth, 1) if pages else 0
        return ExtractResult(pages=pages, failed=failed, usage=Usage(credits=credits))
