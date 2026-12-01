"""Pick a render's design theme from its story before shorts.design loads (tokens are fixed once imported).

Imports nothing from the package, so an entry point can call it first: story["theme"] -> SHORTS_THEME.
"""
import json
import os


def use(story_path):
    """Set SHORTS_THEME from the story file's "theme"; returns the theme, or None (the default design)."""
    try:
        with open(story_path, encoding="utf-8") as f:
            theme = json.load(f).get("theme")
    except (OSError, ValueError, AttributeError):
        return None
    if theme:
        os.environ["SHORTS_THEME"] = theme
    return theme


def from_argv(argv):
    """The first .json story (or a run folder holding story.json) on the command line sets the theme."""
    for arg in argv:
        path = os.path.join(arg, "story.json") if os.path.isdir(arg) else arg
        if path.endswith(".json") and os.path.isfile(path):
            return use(path)
    return None
