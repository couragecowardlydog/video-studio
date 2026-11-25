"""Free trend discovery: Google Trends RSS + Google News RSS (no API key, no AI cost)."""
from ... import auto
from ..ports import Trend, TrendSource


class GoogleTrends(TrendSource):
    name = "google_trends"

    def fetch(self, region="US", limit=10):
        out = []
        for t in auto.trends(region)[:limit]:
            try:
                headlines = auto.news(t["topic"])
            except Exception:
                headlines = [{"title": n, "source": "", "date": ""} for n in t["news"] if n]
            out.append(Trend(topic=t["topic"], traffic=t["traffic"] or "", headlines=headlines, region=region))
        return out

    def coverage(self, topic, region="US", limit=12):
        return auto.news(topic, limit)
