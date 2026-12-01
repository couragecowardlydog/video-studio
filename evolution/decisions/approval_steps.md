# Proposal: recurring `graphic:approval_steps`

**Decision:** adapt_block `ui-3d-reveal`  
**Decided:** 2026-11-30 13:15  
**Need:** graphic 'approval_steps': Reveal the remaining approvals in spoken order, all unchecked. (inputs: Both Houses: majority of total membership and at least two-thirds present and voting in each House; ratification by at least half of state legislatures; president’s assent. Source: Constitution of India, Article 368.)  
**Why not cheaper:** The existing timeline, map, and comparison templates do not show a checklist of pending approvals. The registry block already reveals UI elements in sequence; adapting it to three checklist rows is cheaper than building a new template.

## Brief

Use the ui-3d-reveal block’s markup and animation setup as the starting point. Replace the perspective effect with a short fade and slight upward motion, and stack three rows in a 1080×1920 safe area. Keep the title “Remaining approvals” and footer “Source: Constitution of India, Article 368” visible throughout. Accept three narration cue times: at 0s, reveal “Both Houses of Parliament” with “In each House: a majority of the total membership and at least two-thirds of members present and voting”; at about 3s, reveal “Ratification by at least half of state legislatures”; at about 5s, reveal “President’s assent.” Align the sample timings to the spoken cues. Each row enters with an empty checkbox, stays visible, and remains unchecked through the final hold. Use this three-step version only for amendments that require state ratification under Article 368.

## What the scout checked

- **reuse:** timeline; map; compare
- **installed:** future; hyperframes; gsap
- **registry:** ui-3d-reveal; panel-reveal; skeleton-reveal; svg-mask-reveal; pull-back-reveal; ascii-trail-reveal

## Registry block `ui-3d-reveal` (Apache-2.0) - adapt this

```html
<!-- ui-3d-reveal.html -->
<!-- hyperframes-registry-item: ui-3d-reveal -->
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <title>ui-3d-reveal</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link
      href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=block"
      rel="stylesheet"
    />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      * {
        margin: 0;
        padding: 0;
        box-sizing: border-box;
      }
      html,
      body {
        margin: 0;
        width: 1920px;
        height: 1080px;
        overflow: hidden;
        background-color: #0a0a0f;
      }
    </style>
  </head>
  <body>
    <div
      data-composition-id="ui-3d-reveal"
      data-width="1920"
      data-height="1080"
      data-start="0"
      data-duration="13"
    >
      <!-- Background: Figma outer canvas dark -->
      <div class="bg-base"></div>
      <div class="bg-glow" id="bgGlow"></div>

      <!-- ══════════════════════════════════════════
         INTRO: Figma logo stroke draw + fill
    ══════════════════════════════════════════ -->
      <div class="intro-layer" id="introLayer">
        <svg class="intro-svg" viewBox="0 0 1920 1080" xmlns="http://www.w3.org/2000/svg">
          <g class="intro-logo" transform="translate(865, 397.5)">
            <!-- Fill layer -->
            <path
              class="il-fill il-fill-1"
              d="M95 0H47.5C21.27 0 0 21.27 0 47.5S21.27 95 47.5 95H95V0Z"
              fill="#F24E1E"
              opacity="0"
            />
            <path
              class="il-fill il-fill-2"
              d="M95 0V95H142.5C168.73 95 190 73.73 190 47.5S168.73 0 142.5 0H95Z"
              fill="#FF7262"
              opacity="0"
            />
            <path
              class="il-fill il-fill-3"
              d="M95 95H47.5C21.27 95 0 116.27 0 142.5S21.27 190 47.5 190H95V95Z"
              fill="#A259FF"
              opacity="0"
            />
            <circle
              class="il-fill il-fill-4"
              cx="142.5"
              cy="142.5"
              r="47.5"
              fill="#1ABCFE"
              opacity="0"
            />
            <path
              class="il-fill il-fill-5"
              d="M47.5 190C21.27 190 0 211.27 0 237.5S21.27 285 47.5 285 95 263.73 95 237.5V190H47.5Z"
              fill="#0ACF83"
              opacity="0"
            />
            <!-- Stroke layer -->
            <path
              class="il-stroke il-stroke-1"
              d="M95 0H47.5C21.27 0 0 21.27 0 47.5S21.27 95 47.5 95H95V0Z"
              fill="none"
              stroke="#F24E1E"
              stroke-width="2"
            />
            <path
              class="il-stroke il-stroke-2"
              d="M95 0V95H142.5C168.73 95 190 73.73 190 47.5S168.73 0 142.5 0H95Z"
              fill="none"
              stroke="#FF7262"
              stroke-width="2"
            />
            <path
              class="il-stroke il-stroke-3"
              d="M95 95H47.5C21.27 95 0 116.27 0 142.5S21.27 190 47.5 190H95V95Z"
              fill="none"
              stroke="#A259FF"
              stroke-width="2"
            />
            <circle
              class="il-stroke il-stroke-4"
              cx="142.5"
              cy="142.5"
              r="47.5"
              fill="none"
              stroke="#1ABCFE"
              stroke-width="2"
            />
            <path
              class="il-stroke il-stroke-5"
              d="M47.5 190C21.27 190 0 211.27 0 237.5S21.27 285 47.5 285 95 263.73 95 237.5V190H47.5Z"
              fill="none"
              stroke="#0ACF83"
              stroke-width="2"
            />
          </g>
        </svg>
      </div>

      <!-- 3D scene -->
      <div class="scene" id="scene">
        <div class="card-glow" id="cardGlow"></div>

        <div class="card-wrapper" id="cardWrapper">
          <!-- ═══════════════════════════════════════
             FRONT FACE — Figma Interface
        ═══════════════════════════════════════ -->
          <div class="ui-card" id="uiCard">
            <!-- ── TOOLBAR ── -->
            <div class="fig-toolbar" id="figToolbar">
              <!-- Left: logo + tools -->
              <div class="tb-left">
                <div class="fig-logo">
                  <svg width="18" height="26" viewBox="0 0 18 26" fill="none">
                    <rect x="0" y="0" width="9" height="9" rx="4.5" fill="#F24E1E" />
                    <rect x="9" y="0" width="9" height="9" rx="4.5" fill="#FF7262" />
                    <rect x="0" y="8.5" width="9" height="9" rx="4.5" fill="#A259FF" />
                    <circle cx="13.5" cy="13" r="4.5" fill="#1ABCFE" />
                    <rect x="0" y="17" width="9" height="9" rx="4.5" fill="#0ACF83" />
                  </svg>
                </div>
                <div class="tool-divider"></div>
                <div class="tool-group">
                  <div class="tool-btn active" title="Move (V)">
                    <svg viewBox="0 0 16 16" fill="none" width="14" height="14">
                      <path d="M2 2l5 12 2-4 4-2L2 2z" fill="currentColor" />
                    </svg>
                  </div>
                  <div class="tool-btn" title="Scale (K)">
                    <svg viewBox="0 0 16 16" fill="none" width="14" height="14">
                      <path
                        d="M3 3l10 10M10 3h3v3M3 10H6"
                        stroke="currentColor"
                        stroke-width="1.5"
                        stroke-linecap="round"
                      />
                    </svg>
                  </div>
                  <div class="tool-divider"></div>
                  <div class="tool-btn" title="Frame (F)">
                    <svg viewBox="0 0 16 16" fill="none" width="14" height="14">
                      <rect
                        x="2"
                        y="5"
                        width="12"
                        height="9"
                        rx="1"
                        stroke="currentColor"
                        stroke-width="1.4"
                      />
                      <path
                        d="M5 5V3M11 5V3M5 14v2M11 14v2M2 8H0M14 8h2"
                        stroke="currentColor"
                        stroke-width="1.4"
                        stroke-linecap="round"
                      />
                    </svg>
                  </div>
                  <div class="tool-btn" title="Rectangle (R)">
                    <svg viewBox="0 0 16 16" fill="none" width="14" height="14">
                      <rect
                        x="2"
                        y="4"
                        width="12"
                        height="9"
                        rx="1.5"
                        stroke="currentColor"
                        stroke-width="1.4"
                      />
                    </svg>
                  </div>
                  <div class="tool-btn" title="Text (T)">
                    <svg viewBox="0 0 16 16" fill="none" width="14" height="14">
                      <path
                        d="M2 4h12M8 4v9M5 13h6"
                        stroke="currentColor"
                        stroke-width="1.5"
                        stroke-linecap="round"
                      />
                    </svg>
                  </div>
                  <div class="tool-btn" title="Pen (P)">
                    <svg viewBox="0 0 16 16" fill="none" width="14" height="14">
                      <path
                        d="M3 13L8 3l5 10M5.5 8.5h5"
                        stroke="currentColor"
                        stroke-width="1.4"
                        stroke-linecap="round"
                      />
                    </svg>
                  </div>
                </div>
              </div>

              <!-- Center: file breadcrumb -->
              <div class="tb-center">
                <span class="file-name">App Redesign</span>
                <span class="file-chevron">›</span>
                <span class="file-page">Design System</span>
                <svg class="file-arrow" viewBox="0 0 10 6" width="10" height="6" fill="none">
                  <path
                    d="M1 1l4 4 4-4"
                    stroke="currentColor"
                    stroke-width="1.4"
                    stroke-linecap="round"
                  />
                </svg>
              </div>

              <!-- Right: mode tabs + share + avatars -->
              <div class="tb-right">
                <div class="mode-tabs">
                  <span class="mode-tab">Design</span>
                  <span class="mode-tab active">Dev</span>
                </div>
                <div class="share-btn">
                  <svg viewBox="0 0 16 16" fill="none" width="12" height="12">
                    <path
                      d="M4 8H12M9 5l3 3-3 3"
                      stroke="white"
                      stroke-width="1.5"
                      stroke-linecap="round"
                    />
                  </svg>
                  Share
                </div>
                <div class="avatar-cluster">
                  <div class="fig-avatar" style="background: #a259ff; z-index: 3">S</div>
                  <div
                    class="fig-avatar"
                    style="background: #f24e1e; z-index: 2; margin-left: -8px"
                  >
                    J
                  </div>
                  <div
                    class="fig-avatar"
                    style="background: #1abcfe; z-index: 1; margin-left: -8px"
                  >
                    K
                  </div>
                </div>
                <div class="present-btn">▶</div>
              </div>
            </div>

            <!-- ── BODY ── -->
            <div class="fig-body">
              <!-- LAYERS PANEL -->
              <div class="fig-layers" id="figLayers">
                <div class="panel-tabs">
                  <span class="ptab active">Layers</span>
                  <span class="ptab">Assets</span>
                </div>

                <div class="layer-search">
                  <svg viewBox="0 0 14 14" fill="none" width="12" height="12">
                    <circle cx="6" cy="6" r="4.5" stroke="currentColor" stroke-width="1.3" />
                    <path
                      d="M9.5 9.5l2.5 2.5"
                      stroke="currentColor"
                      stroke-width="1.3"
                      stroke-linecap="round"
                    />
                  </svg>
                  <span class="search-placeholder">Search layers</span>
                </div>

                <div class="layer-list">
                  <div class="layer-item page-item">
                    <svg class="li-icon" viewBox="0 0 12 12" fill="none" width="12" height="12">
                      <rect
                        x="1"
                        y="1"
                        width="8"
                        height="10"
                        rx="1"
                        stroke="currentColor"
                        stroke-width="1.2"
                      />
                      <path
                        d="M3 4h5M3 7h3"
                        stroke="currentColor"
                        stroke-width="1.2"
                        stroke-linecap="round"
                      />
                    </svg>
                    <span>Page 1</span>
                  </div>

                  <div class="layer-item frame-item expanded">
                    <svg class="li-collapse" viewBox="0 0 8 8" width="8" height="8" fill="none">
                      <path
                        d="M2 3l2 2 2-2"
                        stroke="currentColor"
                        stroke-width="1.2"
                        stroke-linecap="round"
                      />
                    </svg>
                    <svg
                      class="li-icon frame-icon"
                      viewBox="0 0 12 12"
                      fill="none"
                      width="12"
                      height="12"
                    >
                      <rect
                        x="2"
                        y="3"
                        width="8"
                        height="6"
                        stroke="currentColor"
                        stroke-width="1.2"
                      />
                      <path
                        d="M4 3V1M8 3V1M4 9v2M8 9v2M2 6H0M10 6h2"
                        stroke="currentColor"
                        stroke-width="1.2"
                        stroke-linecap="round"
                      />
                    </svg>
                    <span>HeyGen — Home</span>
                  </div>

                  <div class="layer-item group-item indent-1">
                    <svg class="li-collapse" viewBox="0 0 8 8" width="8" height="8" fill="none">
                      <path
                        d="M2 3l2 2 2-2"
                        stroke="currentColor"
                        stroke-width="1.2"
                        stroke-linecap="round"
                      />
                    </svg>
                    <svg class="li-icon" viewBox="0 0 12 12" fill="none" width="12" height="12">
                      <rect
                        x="1"
                        y="1"
                        width="10"
                        height="10"
                        rx="1"
                        stroke="currentColor"
                        stroke-width="1.2"
                      />
                    </svg>
                    <span>Navigation</span>
                  </div>

                  <div class="layer-item comp-item indent-2">
     
```

## Requests

- run `20261130-124512-54cb` beat 10: Reveal the remaining approvals in spoken order, all unchecked. (inputs: Both Houses: majority of total membership and at least two-thirds present and voting in each House; ratification by at least half of state legislatures; president’s assent. Source: Constitut

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/approval_steps/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_approval_steps.py asserting that after `generated.reload()` "approval_steps" is in
  generated.TEMPLATES and `generated.TEMPLATES["approval_steps"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

