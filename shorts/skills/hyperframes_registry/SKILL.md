---
name: hyperframes_registry
kind: open_source_registry
lane: web (HyperFrames HTML/GSAP)
code: shorts/graphics/web/node_modules/.bin/hyperframes catalog <words> --json
use_when: a graphic is missing and a ready-made animated block may exist (charts, bar races, kinetic type, maps, captions)
inputs: search words describing the motion or data shape
---
# HyperFrames block registry (~450 blocks, Apache-2.0)

Searched by the capability scout before anything is built from scratch: `hyperframes catalog <words> --json`
(local word match, offline). A matching block is adapted into a web template under
shorts/graphics/web/templates/<name>/ (index.html with one paused GSAP timeline on
window.__timelines["main"], template.json, optional prepare.py), never rendered from the network.

## Pitfalls (learned)
- Registry blocks are mostly 1920x1080: re-lay them out for 1080x1920 (`__W__`/`__H__` placeholders).
- All data comes from the single `data` variable; no fetches at render time.
- Gate every new template with `hyperframes lint --json` (no errors) and a frame render.
