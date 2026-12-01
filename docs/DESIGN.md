# Reel design system

One source of truth: [`shorts/design.py`](../shorts/design.py) (tokens), applied by `shorts/graphics/*`.
Check any run against it, with no AI or network calls:

```
python -m shorts.redesign runs/<run_id>     # redraws graphics over the run's footage + audio, prints the audit
```

The audit (`shorts/graphics/audit.py`) draws every beat and flags content outside the safe area and on-screen text
that is up for less than `0.3 s/word + 0.4 s`. `tests/test_design.py` enforces contrast, safe area and stat fitting.

## What research says, and what we do

| Rule | Evidence | Token |
|---|---|---|
| Keep everything readable inside the safe area: 269 px clear at the top, 672 at the bottom, 65 at the sides on 1080×1920 (Meta's 14 % / 35 % / 6 %); TikTok's button rail needs ~140 px on the right | [Shotstack](https://shotstack.io/learn/vertical-video-safe-zones/), [OneCraft](https://onecraft.app/blog/video-safe-zones-for-reels-tiktok-and-shorts/) | `SAFE_BOX`, `TEXT_W`, `CAPTION_Y` |
| Captions: heavy sans, 72-96 px, solid fill plus outline or shadow, one keyword emphasised, about 25 characters per line, at most 2-3 lines | [Media Strategy Lab](https://mediastrategylab.com/guides/caption-styling), [AutoCap](https://theautocap.cc/guides/caption-best-practices) | `TYPE["caption"]`, 3 words/chunk |
| Three text classes only: hook (biggest), context labels (about half), captions (smallest, fixed position) | [Versely](https://www.versely.studio/blog/text-overlays-typography-on-video) | `TYPE` roles |
| Two typefaces, one accent and one emphasis colour; sentence case beyond four words | Versely | `ACCENT`, `HIGHLIGHT`, `TYPE` |
| Hook text is 3-7 words and on screen in the first second | Versely, [ReelMind](https://reelmind.ai/blogs/what-is-reel-titles-how-text-overlays-drive-video-views) | `layout_hook` |
| Contrast of at least 4.5:1 against whatever moves behind the text; at least 0.3 s on screen per word; one idea per card | [OneCraft](https://onecraft.app/blog/on-screen-text-best-practices-video/) | `contrast()`, `read_time()`, scrims |
| Animate entrances, not existence: no continuously pulsing text | Versely | `ENTER`, `EXIT`, `STAGGER` |

## Components

- **Kicker**: a solid accent chip with dark ink (7:1), so it reads on any footage. It replaced cyan text with a bar.
- **Source line**: `Source: X` under the kicker (text beats), under the hook text, or under the stat label. It sits inside
  the safe area, not in the bottom-right where the app UI covers it. Each graphic names its own source, so there are
  no layer lower-thirds repeating it.
- **Presenter strip**: the only lower-third; name plus role and channel, first beat, at the top of the safe area.
- **Captions**: 72 px, outline, 3-word chunks; the spoken word sits on an accent chip with dark ink (white on the
  accent is 2.6:1 and fails); emphasis words are yellow. Word timings come from the narration, so captions are
  never a duplicate of the card text.
- **Stat**: hedge words ("More than", "Over", "At least") are split into a small line above the figure, and the figure
  shrinks to fit one line (floor 120 px) in the accent colour.
- **News headline card**: paper surface, serif headline, kicker chip above it.
- **Scrims**: named stops in `SCRIMS`; the bottom of the frame is always darkened under the caption band.

## News design system (daily editions)

The Morning and Evening Briefings (`shorts/studio/editions.py`) are rundowns, and they look like a news bulletin
rather than a documentary reel. A story's `theme` picks a token set from `THEMES` in `design.py`: the render entry
points (`python -m shorts`, `shorts.redesign`) read it through `shorts/theme.py` and set `SHORTS_THEME` **before** any
graphics module imports the tokens, so every component picks the theme up without changes.

| | `news_morning` (Morning Brief, 07:00 ET) | `news_night` (Tonight, 20:00 ET) |
|---|---|---|
| Mood | brisk, warm, "your day ahead" | calmer, explanatory, "what changed today" |
| Accent (bug, kickers, caption chip) | sunrise amber | cool blue |
| Surface (`BG`) / paper card | deep navy / cream | near-black navy / cool white |
| Strap edge | amber | red |

Both reserve the top of the safe area for the **news chrome** (`shorts/graphics/news.py`, `NEWS_*` tokens), and
`HEADER_Y` moves below it so card headers never collide with it:

```
row 1  [MORNING BRIEF][TUE, DEC 2]                 [2 OF 4]   edition bug + date stamp (ET), story counter
row 2  [| Egg recall widens to 12 states ]                    the current story's headline strap (chyron)
```

- **Edition bug + date stamp**: up for the whole video (a consistent daily slot is what earns follows); it slides in
  on the first beat. No "LIVE" label: these are packaged briefings.
- **Story strap**: one line, up to six words, on the paper surface, largest size that fits (floor 30 px). It wipes
  in behind an accent bar when a story starts (the bumper between stories) and wipes out when the story ends.
- **Story counter**: "N OF M", only when the bulletin has two or more stories; the progress cue that keeps a digest
  watched to the end.
- The open (first beat) and the close ("what to watch today/tomorrow") carry the bug only, no strap.
- Captions, cards, sources and scrims are the regular components in the theme's colours; the presenter strip is
  left out (the bug says whose bulletin it is).

Each beat's `story` (0 = open/close, 1 = lead, 2.. = quick hits, then the evening's kicker) and `story.edition` (`label`, `dateline`,
`stories` = the straps) come from `shorts/studio/rundown.py`. Preview any finished run in a news theme without AI
spend: add `"theme": "news_morning"`, an `edition` block and beat `story` numbers to a copy of its story.json and run
`python -m shorts.redesign <copy>`. The weather briefing will get its own theme (maps, regional callouts, alert
chips) before it is unpaused.

## Adding a graphic

Use `role(name)` for fonts (nothing below 30 px), the colour tokens, `kicker_el` / `meta_el` / `source_el`, and keep
content inside `SAFE_BOX` (`HEADER_Y` for the first line). Run the audit; do not hard-code positions.

## Reel structure: current state and gaps

Research model: a reel is a sequence of **sections** (opening/hook → context → evidence → turn → payoff → ending),
each drawn through simultaneous **layers** (picture, editorial graphics, captions, provenance, brand, motion, audio).
Reference run: `runs/20261130-191008-cf35` (89 s explainer, 12 beats).

### How sections flow today

The story editor writes a treatment with a purpose for each beat (`hook, setup, stakes, evidence, escalation, rehook,
turn, payoff, takeaway, question`). Render beats now carry a canonical `section` (`hook, context, evidence, rehook,
turn, payoff, ending`); legacy stories receive a deterministic fallback from their beat kind and `turn` flag.
`shorts/layers/narrative.py` uses those sections rather than guessing by beat position, and timing is estimated from
beat durations/VO length instead of a fixed 21 s template. The director's edit keeps this metadata through assembly.

| Section | Implemented | Gap |
|---|---|---|
| Opening / hook | `layout_hook`, safe-area/read-time audit, visibility checked by 0.3 s | Treatment's planned split-screen is still not drawn; 3–7-word hook is editorial guidance, not a hard gate |
| Context / setup | `headline` paper card, presenter strip on beat 0; section metadata survives the render edit | No dedicated "what, who, where" composition |
| Evidence | `stat`, `chart`, existing `compare`/`timeline`/`map`, plus `steps`, `two_paths`, `quote`, `recap` templates | Reference footage still uses text beats where no graphic spec exists; before/after is not yet a dedicated template |
| Escalation / rehook | Text beats in the `rehook` section get a distinct card and section-boundary pattern interrupt | Requires a rehook beat; ordinary evidence beats stay hard cuts |
| Turn | Text turn gets a distinct card and emphasis cut; generated stories get a hit cue and retain the music drop | Existing saved audio is not remixed by the graphics-only redesign command |
| Payoff / takeaway | Text payoff gets a takeaway card; `recap` can show 2–4 points | A text card does not invent a recap list; a recap graphic still needs explicit data |
| Ending / question | End card has CTA styling, host channel identity, fade/loop behavior; redesign reports first/last-frame difference | Frame similarity is diagnostic, not a claim that different footage will loop seamlessly |

### Layers today

| Layer | Implemented | Status | Gap |
|---|---|---|---|
| Picture | Pexels footage, zoompan, grade, blur under headlines (`footage.py`); section-aware visual layer | Partial | Run `python -m shorts.footage_audit runs/<run_id>` to flag text-like edge patterns for manual review; this is a heuristic, not OCR or semantic relevance detection |
| Editorial graphics | `cards.py`, `generated/*`, web templates, design tokens | Partial | New explanation templates are available, but beats still need explicit graphic specs |
| Captions | Token captions, 72 px, outline, accent chip (`captions.py`); audit checks collisions and section caption position | Partial | Collision is flagged, not automatically repositioned |
| Provenance | `source_el`, `meta_el` in the safe area | Done | No consistent "illustration" / "reconstruction" label |
| Brand / identity | Presenter strip on beat 0; channel label on the end card, using the existing accent token | Partial | No per-series identity configuration or separate logo asset |
| Motion / transitions | Element fades, hard cuts within sections, short dip at rehook/turn boundaries (`black_alpha`) | Partial | No whip/match-cut family; layer motion remains advisory for some footage paths |
| Audio | Section SFX at rehook/turn, graphic hits, music drop, and timeline-aligned rests (`sound.py`) | Partial | Existing stories with no layer cues continue to use legacy sound roles; stems are metadata over a single bed |
| Pacing | Section-aware pacing metadata uses renderer beat durations; recorded VO timeline remains authoritative | Partial | Actual measured VO timing is not fed back into the saved section metadata |

### Implemented section rules and template recipes

`shorts/design.py` owns `SECTIONS`, purpose aliases, and `SECTION_STYLES` (default component, transition, SFX intent,
caption policy and caption position). The audit validates each section, checks hook visibility, checks safe-area/read
time, and reports graphic/caption pixel overlap. It never silently moves or suppresses text.

The generated-template registry now includes:

- `steps`: 2–5 ordered process/case labels; cues can synchronize each reveal to spoken words.
- `two_paths`: exactly two named routes and outcomes; does not require numeric data.
- `quote`: one short quoted line with speaker and a required source in `note`.
- `recap`: 2–4 explicit takeaways; no facts are generated by the renderer.

All four use the common template contract and the usual safe-area audit. The footage QA command is local and
non-AI: it samples frames and flags short, sparse horizontal edge patterns as **manual-review candidates**. It does
not OCR, reject clips, or claim to know whether footage is relevant. The graphics-only redesign path also reports
mean RGB difference between the loop boundary frames; that metric is informational, not an automatic pass/fail.
