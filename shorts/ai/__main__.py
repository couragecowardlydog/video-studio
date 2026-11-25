"""Show AI role wiring and today's spend; --ping makes one tiny live call per role.

    python -m shorts.ai            # config only, no API calls
    python -m shorts.ai --ping     # verifies keys/models (about $0.01 with search)
"""
import argparse

from ..core import load_env
from . import AIError, embedder, speech, spent_today, text, web_search
from .registry import _config


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ping", action="store_true")
    p.add_argument("--skip-search", action="store_true", help="with --ping, skip the paid web-search call")
    args = p.parse_args()
    load_env()
    cfg = _config()
    for role, s in cfg["roles"].items():
        print(f"{role:7} {s['provider']}:{s['model']}")
    print(f"spent today ${spent_today():.4f} of ${cfg['daily_budget_usd']:.2f}")
    if not args.ping:
        return
    checks = {
        "fast": lambda: text("fast").generate("Reply with the single word: ok",
                                              schema={"type": "object", "properties": {"reply": {"type": "string"}},
                                                      "required": ["reply"], "additionalProperties": False}).data,
        "smart": lambda: text("smart").generate("Reply with the single word: ok", reasoning="minimal").text,
        "embed": lambda: f"{len(embedder().embed(['ping']).vectors[0])} dims",
        "speech": lambda: f"{speech().speak('Ping.', voice='cedar').usage.audio_seconds:.2f}s audio",
    }
    if not args.skip_search:
        checks["search"] = lambda: [s.url for s in web_search().search("SanDisk stock news this week").sources][:3]
    failed = False
    for role, fn in checks.items():
        try:
            print(f"  ok   {role:7} {fn()}")
        except AIError as e:
            failed = True
            print(f"  FAIL {role:7} {e}")
    print(f"spent today ${spent_today():.4f}")
    raise SystemExit(1 if failed else 0)


main()
