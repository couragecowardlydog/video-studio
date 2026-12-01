# Free search experiment

This benchmark is separate from the studio: no model calls, API keys, paid search fallback,
state-branch writes, publishing, or production-provider changes. Its manual-only workflow
uses a standard GitHub-hosted Ubuntu runner and stops its temporary SearXNG container afterward.

## Run locally

Use a separate virtual environment:

```sh
python3 -m venv /tmp/search-benchmark-venv
/tmp/search-benchmark-venv/bin/pip install -r tools/search_benchmark/requirements.txt
/tmp/search-benchmark-venv/bin/python -m playwright install chromium
/tmp/search-benchmark-venv/bin/python tools/search_benchmark/benchmark.py \
  --browser --output /tmp/search-local.json
```

For SearXNG, run the official container bound to loopback with the supplied configuration
and pass `--searxng http://127.0.0.1:8888`. Without a server, it is explicitly marked unavailable.
The workflow records the downloaded image digest because the `latest` tag changes.

## Measures

- Two passes of six public queries: reference/context, news, sports, entertainment and region.
- DDGS automatic selection plus individual DuckDuckGo, Bing, Yahoo, Brave and Google backends.
  Unsupported news backends are reported as such, not counted as successful attempts.
- Google/Bing news RSS, including dates and aggregator links.
  Bing's explicit HTTPS publisher target is unwrapped while retaining its discovery link;
  Google opaque redirect links are kept unchanged.
- SearXNG JSON search, including upstream engine errors.
- Follow-up publisher RSS snapshots (NASA, BBC World/Cricket, The Hindu cinema/Tamil Nadu).
  These measure curated discovery and direct publisher links, not arbitrary-query search.
- Trafilatura HTTP extraction and Crawl4AI browser extraction on identical URLs:
  five fixed reference/index pages, one DDGS/Bing-RSS-discovered URL per case, and a Google aggregator URL;
  the follow-up also includes one direct article from each reachable publisher feed.
- Counts, errors, latency, publication metadata and small samples, not full article archives.
- JSONL checkpoints preserve measurements if a runner times out; JSON contains the final summary.

Results are a connectivity/candidate-content smoke test, **not proof of editorial quality**.
Nonempty search results may be irrelevant or stale. Index pages may extract successfully
without containing a usable article. RSS often returns aggregator URLs that cannot be read
as publisher articles. Publication dates must be checked, not assumed.

No public SearXNG instance, proxy subscription, CAPTCHA bypass or third-party free API allowance
is used. Respect upstream terms, rate limits and publisher access restrictions.

## Compute and money

The packages are open source; upstream search and news endpoints are not an unlimited service
guarantee. Paid API calls are zero by construction. GitHub-hosted runner time, downloads,
storage and bandwidth are still resources. Standard runners on public repositories are
currently free; private-repository minute quotas and GitHub's acceptable-use rules still apply.
This is a finite CI test, not a long-lived public search service.
