"""Recurring studio hosts, mapped to the configured provider's stable voice personas."""

from . import plugins


HOSTS = {
    "news": {
        "name": "Maya Chen",
        "role": "News & explainers",
        "voice_persona": "warm",
        "character": "a curious, clear-eyed correspondent who makes complicated news understandable",
    },
    "sport": {
        "name": "Leo Brooks",
        "role": "Sport",
        "voice_persona": "energetic",
        "character": "an enthusiastic sports correspondent who respects the players and knows the stakes",
    },
    "entertainment": {
        "name": "Nina Reyes",
        "role": "Culture & entertainment",
        "voice_persona": "playful",
        "character": "a witty culture correspondent with sharp taste and genuine warmth",
    },
    "human": {
        "name": "Amara Okafor",
        "role": "People & wonder",
        "voice_persona": "storyteller",
        "character": "an empathetic storyteller who listens before drawing a conclusion",
    },
}

PLAYBOOK_HOSTS = {
    "sport": "sport",
    "entertainment": "entertainment",
    "human_interest": "human",
    "awe_wonder": "human",
    "breaking_news": "news",
    "alert_panic": "news",
    "explainer": "news",
}


def for_playbook(archetype):
    """Return this archetype's host with its actual configured voice id."""
    from .. import ai

    host = dict((plugins.config().get("page") or {}).get("host") or HOSTS[PLAYBOOK_HOSTS.get(archetype, "news")])
    voice = plugins.config()["voices"].get(ai.role_settings("speech")["provider"], {})
    persona = host["voice_persona"]
    if persona not in voice:
        raise ValueError(f"Host {host['name']} requires voice persona '{persona}' in studio voices config")
    host.update(voice_persona=persona, voice_id=voice[persona], channel=plugins.config()["channel"])
    placement = plugins.config().get("host_sign_on", "after_hook")
    if placement not in SIGN_ON_PLACEMENTS:
        raise ValueError(f"host_sign_on must be one of {SIGN_ON_PLACEMENTS}, not {placement!r}")
    host["sign_on"] = {"placement": placement, "line": sign_on_line(host)}
    return host


SIGN_ON_PLACEMENTS = ("after_hook", "end", "off")


def spoken(text):
    """How a name is said aloud ("Signal & Story" -> "Signal and Story")."""
    return " ".join(text.replace("&", " and ").split())


def sign_on_line(host):
    return f"I'm {host['name']}, for {spoken(host['channel'])}."
