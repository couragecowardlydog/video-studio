"""Researcher: augment the trend headline with source-backed context before the writer drafts."""
from ... import ai


class Researcher:
    """One bounded web-search turn for the selected story; no negotiation or autonomous loop."""

    def run(self, brief, headlines, region="US"):
        titles = "\n".join(f"- {h['title']} ({h.get('source') or 'unknown source'})" for h in headlines[:8])
        query = (
            f"Research a short-form news explainer for {region} viewers.\n"
            f"Topic: {brief['topic']}\nAngle: {brief['angle']}\n"
            f"Why it matters: {brief['audience_value']}\n"
            f"Recent coverage:\n{titles}\n"
            "Find the primary reporting or authoritative sources. Establish what happened, who is affected, "
            "the key facts and numbers, necessary context, what remains uncertain, and why this matters. "
            "Do not infer missing facts. Return a concise, sourced explanation."
        )
        result = ai.web_search().search(query, context_size="medium", country=region)
        if not result.answer.strip() or not result.sources:
            raise ai.AIError("Story research returned no answer or citations; stopping before script generation")
        return {
            "query": query,
            "answer": result.answer,
            "sources": [{"title": source.title, "url": source.url} for source in result.sources],
            "searches": result.queries,
        }
