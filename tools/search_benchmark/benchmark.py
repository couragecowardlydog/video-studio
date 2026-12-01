"""Isolated, keyless network benchmark. Never imports the studio or publishes anything."""
import argparse
import asyncio
import datetime as dt
import importlib.metadata
import json
import platform
import statistics
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path


CASES = (
    ("official", "NASA Artemis mission", "web", None),
    ("context", "NOAA flash flood warning watch difference", "web", None),
    ("news", "California flooding", "news", "w"),
    ("sports", "India cricket", "news", "w"),
    ("entertainment", "Tamil cinema", "news", "w"),
    ("region", "Chennai weather", "news", "w"),
)
PAGES = (
    "https://www.weather.gov/safety/flood-watch-warning",
    "https://www.nasa.gov/humans-in-space/artemis/",
    "https://www.bbc.com/news",
    "https://apnews.com/hub/india",
    "https://www.reuters.com/world/india/",
)
SEARCH_METHODS = ("ddgs-auto", "ddgs-duckduckgo", "ddgs-bing", "ddgs-yahoo",
                  "ddgs-brave", "ddgs-google", "google-rss", "bing-rss", "searxng")
FEEDS = {
    "NASA Artemis mission": "https://www.nasa.gov/feed/",
    "California flooding": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "India cricket": "https://feeds.bbci.co.uk/sport/cricket/rss.xml",
    "Tamil cinema": "https://www.thehindu.com/entertainment/movies/feeder/default.rss",
    "Chennai weather": "https://www.thehindu.com/news/national/tamil-nadu/feeder/default.rss",
}
BLOCK_MARKERS = ("verify you are human", "access denied", "just a moment",
                 "enable javascript and cookies to continue", "unusual traffic",
                 "captcha", "checking your browser", "robot or human")
MAX_BYTES = 3_000_000


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "SearchBenchmark/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("response exceeds benchmark's 3 MB limit")
        return body, response.url, response.status


def normalize(result):
    return {"title": result.get("title") or "", "url": result.get("href") or result.get("url") or "",
            "snippet": (result.get("body") or result.get("content") or "")[:240],
            "published": result.get("date") or result.get("publishedDate") or ""}


def parse_rss(body):
    results = []
    for item in ET.fromstring(body).findall("./channel/item")[:5]:
        link = item.findtext("link", "")
        parsed = urllib.parse.urlsplit(link)
        target = urllib.parse.parse_qs(parsed.query).get("url", [""])[0]
        url = link
        if (parsed.hostname in ("www.bing.com", "bing.com") and parsed.path == "/news/apiclick.aspx"
                and urllib.parse.urlsplit(target).scheme == "https"):
            url = target
        results.append({"title": item.findtext("title", ""), "url": url, "discovery_url": link,
                        "snippet": "", "published": item.findtext("pubDate", ""),
                        "publisher": item.findtext("source", "")})
    return results


def search(method, query, kind, timelimit, searxng):
    if method.startswith("ddgs-"):
        from ddgs import DDGS

        engine = method.removeprefix("ddgs-")
        if kind == "news" and engine not in ("auto", "duckduckgo", "bing", "yahoo"):
            return {"status": "unsupported", "results": [], "error": "backend has no news method"}
        client = DDGS(timeout=12)
        call = client.news if kind == "news" else client.text
        results = [normalize(r) for r in call(query, region="in-en", backend=engine,
                                              timelimit=timelimit, max_results=5)]
    elif method == "publisher-rss":
        if query not in FEEDS:
            return {"status": "unsupported", "results": [], "error": "no reference feed for this query"}
        body, _, _ = fetch(FEEDS[query])
        results = parse_rss(body)
        return {"status": "ok" if results else "empty", "results": results, "feed": FEEDS[query],
                "note": "Category feed snapshot, NOT query-filtered web search"}
    elif method in ("google-rss", "bing-rss"):
        if kind != "news":
            return {"status": "unsupported", "results": [], "error": "news-only endpoint"}
        if method == "google-rss":
            params = urllib.parse.urlencode({"q": query + " when:7d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
            url = "https://news.google.com/rss/search?" + params
        else:
            params = urllib.parse.urlencode({"q": query, "format": "rss", "qft": 'interval="7"'})
            url = "https://www.bing.com/news/search?" + params
        body, _, _ = fetch(url)
        results = parse_rss(body)
    elif method == "searxng":
        if not searxng:
            return {"status": "unavailable", "results": [], "error": "no local SearXNG server"}
        params = {"q": query, "format": "json", "language": "en",
                  "categories": "news" if kind == "news" else "general"}
        if timelimit:
            params["time_range"] = "month"  # upstream SearXNG API documents day/month/year, not week
        body, _, _ = fetch(searxng + "/search?" + urllib.parse.urlencode(params))
        data = json.loads(body)
        results = [normalize(r) for r in data.get("results", [])[:5]]
        return {"status": "ok" if results else "empty", "results": results,
                "engine_errors": data.get("unresponsive_engines", []), "requested_time_range": params.get("time_range")}
    else:
        raise ValueError(f"unknown search method: {method}")
    return {"status": "ok" if results else "empty", "results": results}


def article_status(text):
    text = text or ""
    if any(marker in text.lower() for marker in BLOCK_MARKERS):
        return "blocked"
    return "candidate" if len(text.split()) >= 150 else "short"


def extract_http(url):
    import trafilatura

    body, final_url, status = fetch(url)
    text = trafilatura.extract(body, url=final_url, include_comments=False) or ""
    return {"status": article_status(text), "words": len(text.split()), "http_status": status,
            "final_url": final_url, "sample": text[:240]}


async def extract_browser(url):
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig

    async with AsyncWebCrawler(config=BrowserConfig(headless=True, verbose=False)) as crawler:
        result = await crawler.arun(url=url, config=CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS, page_timeout=25000, verbose=False))
        if not result.success:
            raise RuntimeError(result.error_message or "crawler reported failure")
        text = result.markdown.raw_markdown if result.markdown else ""
        status = article_status(text)
        if result.status_code and result.status_code >= 400:
            status = "http_error"
        return {"status": status, "words": len(text.split()), "http_status": result.status_code,
                "sample": text[:240]}


def summarize(rows):
    summaries = {}
    for method in sorted({r["method"] for r in rows}):
        batch = [r for r in rows if r["method"] == method]
        measured = [r for r in batch if r["status"] not in ("unsupported", "unavailable")]
        times = [r["seconds"] for r in measured]
        summaries[method] = {
            "attempts": len(measured),
            "statuses": {s: sum(r["status"] == s for r in batch) for s in sorted({r["status"] for r in batch})},
            "median_seconds": round(statistics.median(times), 3) if times else None,
            "dated_results": sum(bool(item.get("published")) for r in measured for item in r.get("results", [])),
            "results": sum(len(r.get("results", [])) for r in measured),
        }
    return summaries


def extraction_urls(rows):
    urls = list(PAGES)
    for case, _, _, _ in CASES:
        for method in ("ddgs-bing", "bing-rss", "publisher-rss"):
            for row in rows:
                if row["method"] != method or row["case"] != f"{case}:1":
                    continue
                for result in row.get("results", []):
                    url = result["url"]
                    if url.startswith("https://") and url not in urls:
                        urls.append(url)
                        break
                break
    for row in rows:
        if row["method"] == "google-rss" and row.get("results"):
            urls.append(row["results"][0]["url"])
            break
    return list(dict.fromkeys(urls))


def run(args):
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []

    def record(method, case, operation):
        start = time.monotonic()
        try:
            value = operation()
        except Exception as error:
            # This is a measurement boundary: preserve each failure, do not report an empty search as success.
            value = {"status": "error", "error": f"{type(error).__name__}: {error}"[:800]}
        row = {"method": method, "case": case, "seconds": round(time.monotonic() - start, 3), **value}
        rows.append(row)
        with output.with_suffix(".jsonl").open("a") as stream:
            stream.write(json.dumps(row, ensure_ascii=True) + "\n")
        print(f"{method:20s} {case:16s} {row['status']:12s} {row['seconds']}s", flush=True)

    for repeat in range(args.repeats):
        for case, query, kind, timelimit in CASES:
            for method in args.methods.split(","):
                record(method, f"{case}:{repeat + 1}",
                       lambda m=method: search(m, query, kind, timelimit, args.searxng))
                time.sleep(args.delay)

    source_rows = rows + json.loads(Path(args.source_results).read_text())["rows"] if args.source_results else rows
    for url in extraction_urls(source_rows):
        record("trafilatura", url, lambda u=url: extract_http(u))
        if args.browser:
            record("crawl4ai", url, lambda u=url: asyncio.run(extract_browser(u)))

    report = {"utc": dt.datetime.now(dt.timezone.utc).isoformat(), "environment": args.environment,
              "platform": platform.platform(), "python": platform.python_version(),
              "versions": {p: importlib.metadata.version(p) for p in ("ddgs", "trafilatura", "crawl4ai")},
              "paid_api_calls": 0, "repeats": args.repeats, "summary": summarize(rows), "rows": rows,
              "limitations": [
                  "Search success means nonempty, not relevant, fresh or factually correct.",
                  "Extraction candidate means >=150 words and no known challenge marker, not verified article content.",
                  "RSS links may be aggregator redirects, not readable publisher URLs.",
                  "Small smoke test, not a production-volume reliability or editorial-quality evaluation.",
                  "SearXNG uses month rather than week filtering; compare freshness manually.",
              ]}
    output.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--environment", default="local")
    parser.add_argument("--methods", default=",".join(SEARCH_METHODS))
    parser.add_argument("--searxng", default="")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--delay", type=float, default=1)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--source-results", help="Use a previous result JSON to retest its discovered article URLs")
    run(parser.parse_args())
