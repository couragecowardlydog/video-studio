"""Component probes for the zero-cost stack (ai.free.json), each runnable on its own, locally or on a runner.

    python tools/free_stack/probe.py search   # SearXNG search + trafilatura page reading
    python tools/free_stack/probe.py llm      # Ollama: schema output, a tool-using agent, CPU throughput
    python tools/free_stack/probe.py tts      # Kokoro speech + the narration aligner (faster-whisper)

Each prints one JSON line of measurements and exits non-zero if the component cannot do its job.
No paid provider is called: the probes configure only the free roles.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from shorts import ai  # noqa: E402

CONFIG = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "ai.free.json")))
SCRIPT = ("A storm is moving into Southern California tonight. Forecasters say up to three inches of rain could fall "
          "in just a few hours, and that is why the mayor is asking people to stay off the roads. Here is what it "
          "means if you live near a burn scar, and how to check whether your street is under an evacuation order.")


def configure(roles):
    ai.configure({"ledger": "/tmp/free_stack_ledger.jsonl", "search_cache": "/tmp/free_stack_search_cache",
                  "providers": CONFIG["providers"],
                  "roles": {r: {**s, "provider": "disabled", "model": "none"} for r, s in ai.registry.DEFAULTS["roles"].items()}
                           | {r: {**CONFIG["roles"][r], "cache_hours": 0} for r in roles}})


def search():
    configure(["search"])
    out, ok = {"queries": []}, 0
    for query, topic in (("Southern California flash flooding evacuations", "news"),
                         ("Azerbaijan Section 907 aid restriction", "general"),
                         ("NBA trade deadline rumors", "news")):
        t = time.time()
        result = ai.web_search().search(query, topic=topic, time_range="week")
        pages = ai.web_search().extract([s.url for s in result.sources[:5]]) if result.sources else None
        row = {"query": query, "results": len(result.sources), "seconds": round(time.time() - t, 1),
               "pages_read": len(pages.pages) if pages else 0, "pages_failed": len(pages.failed) if pages else 0,
               "hosts": sorted({s.url.split("/")[2] for s in result.sources})}
        ok += bool(row["results"] and row["pages_read"])
        out["queries"].append(row)
    out["ok"] = ok == len(out["queries"])
    return out


def llm():
    from shorts.studio.adapters.openai_agents_runtime import OpenAIAgentsRuntime
    from shorts.studio.ports import AgentSpec, AgentTool
    from shorts.studio.team.researcher import Notebook, ResearchAgent
    configure(["judge", "research"])
    model = CONFIG["roles"]["judge"]["model"]
    schema = {"type": "object", "additionalProperties": False, "required": ["score", "reason"],
              "properties": {"score": {"type": "integer"}, "reason": {"type": "string"}}}
    out = {"model": model}
    t = time.time()
    r = ai.text("judge").generate(f"Rate this narration 1-10 for a 60-second news reel:\n\n{SCRIPT}",
                                  system="You are a strict script critic. Be brief.", schema=schema)
    out["schema_call"] = {"ok": isinstance(r.data, dict) and "score" in r.data, "seconds": round(time.time() - t, 1),
                          "in": r.usage.input_tokens, "out": r.usage.output_tokens}
    # throughput on a research-sized prompt (a page of evidence), the dominant workload of a reel
    page = " ".join([SCRIPT] * 60)
    t = time.time()
    r = ai.text("judge").generate(f"Evidence:\n{page}\n\nList the three key facts.", schema=schema)
    seconds = time.time() - t
    out["long_prompt"] = {"in": r.usage.input_tokens, "out": r.usage.output_tokens, "seconds": round(seconds, 1)}
    calls = []
    tool = AgentTool("lookup_fact", "Look up a fact by query",
                     {"type": "object", "additionalProperties": False, "required": ["query"],
                      "properties": {"query": {"type": "string"}}},
                     lambda a: calls.append(a) or {
                         "result": "Synthetic fixture: population is 545,567.",
                         "url": "https://census.gov/test-fixture"})
    note = ResearchAgent(Notebook()).schema()
    t = time.time()
    a = OpenAIAgentsRuntime().run(AgentSpec(name="Researcher", role="research", schema_name="note", tools=[tool],
                                            instructions="Use the lookup_fact tool, then return cited findings, "
                                                         "unknown information, and a summary.", schema=note,
                                            max_turns=4), "What is the population of Fresno?")
    findings = a.data.get("findings") or []
    grounded = bool(findings) and all(f.get("source_url") == "https://census.gov/test-fixture" for f in findings)
    out["tool_agent"] = {"ok": bool(calls) and grounded and "545,567" in json.dumps(findings), "tool_calls": len(calls),
                         "seconds": round(time.time() - t, 1), "answer": a.data}
    out["ok"] = out["schema_call"]["ok"] and out["tool_agent"]["ok"]
    return out


def tts():
    from shorts import narration
    from shorts.ai.openai import script_match
    configure(["speech"])
    t = time.time()
    r = ai.speech().speak(SCRIPT, voice="cedar")
    synth = time.time() - t
    path = "/tmp/free_stack_tts.wav"
    open(path, "wb").write(r.audio)
    t = time.time()
    words = narration._transcribe(narration.decode(path))
    heard = " ".join(w["w"] for w in words)
    match = script_match(SCRIPT, heard)
    return {"audio_seconds": round(r.usage.audio_seconds, 1), "synth_seconds": round(synth, 1),
            "align_seconds": round(time.time() - t, 1), "script_match": round(match, 3),
            "ok": r.usage.audio_seconds > 10 and match >= 0.9}


def embed():
    import math
    configure(["embed"])
    t = time.time()
    result = ai.embedder().embed(["search_document: Heavy rain causes flooding in California.",
                                 "search_document: California streets flood after heavy rainfall.",
                                 "search_document: Chocolate cake recipe with vanilla frosting."])
    vectors = result.vectors

    def cosine(a, b):
        return sum(x * y for x, y in zip(a, b)) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))

    related = cosine(vectors[0], vectors[1])
    unrelated = cosine(vectors[0], vectors[2])
    return {"ok": len(vectors) == 3 and related > unrelated, "dimensions": len(vectors[0]),
            "related": round(related, 3), "unrelated": round(unrelated, 3), "seconds": round(time.time() - t, 1)}


def vision():
    import io
    from PIL import Image, ImageDraw
    configure(["vision"])
    image = Image.new("RGB", (384, 384), "white")
    ImageDraw.Draw(image).rectangle((90, 90, 294, 294), fill="red")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    schema = {"type": "object", "additionalProperties": False, "required": ["color", "shape"],
              "properties": {"color": {"type": "string"}, "shape": {"type": "string"}}}
    t = time.time()
    result = ai.text("vision").generate("What color and shape is in the center of this image?",
                                        images=[buf.getvalue()], schema=schema, max_output_tokens=150)
    return {"ok": result.data["color"].lower() == "red" and result.data["shape"].lower() == "square",
            "answer": result.data, "seconds": round(time.time() - t, 1)}


if __name__ == "__main__":
    probe = {"search": search, "llm": llm, "tts": tts, "embed": embed, "vision": vision}[sys.argv[1]]
    result = probe()
    print(json.dumps({"probe": sys.argv[1], **result}))
    sys.exit(0 if result["ok"] else 1)
