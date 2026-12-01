# Proposal: recurring `graphic:signed_change_stat_card`

**Decision:** adapt_block `mk-progress-stat`  
**Decided:** 2026-11-28 15:28  
**Need:** graphic 'signed_change_stat_card': Show spending rising alongside opposite-direction changes without misleading comparison bars. (inputs: Salesforce Black Friday 2025 versus prior year: spending rose; orders fell 1%; average prices rose 7%. Source: Salesforce / Reuters via Yahoo Finance.)  
**Why not cheaper:** The compare template would put changes in different measures on a shared visual scale, and no spending percentage was supplied. The Count-Up Stat Card already has the typography and caption layout; removing its progress track and count-up is cheaper than building a new template.

## Brief

Copy the layout, typography, and caption styling from the HyperFrames registry block mk-progress-stat. Remove the progress track and count-up. Accept an event label, comparison period, qualitative spending direction, two labeled signed percentages, and a source credit. In a 1080×1920 card, show “Black Friday 2025 · vs. prior year” and “Spending rose” at 0s, reveal “Orders −1%” at 1s, and reveal “Average prices +7%” at 2s. Hold all three statements through 5s with “Source: Salesforce / Reuters via Yahoo Finance” visible throughout. Use equal-height rows and explicit signs, with no bars, shared axis, or implied spending percentage.

## What the scout checked

- **reuse:** compare
- **installed:** future; griffelib; attrs; hyperframes; gsap
- **registry:** mk-progress-stat; spotlight-card; x-post; x-follow-card; reddit-post; sdf-iris

## Registry block `mk-progress-stat` (Apache-2.0) - adapt this

```html
<!-- mk-progress-stat.html -->
<!-- hyperframes-registry-item: mk-progress-stat -->
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      *,
      *::before,
      *::after {
        margin: 0;
        padding: 0;
        box-sizing: border-box;
      }
      body {
        background: transparent;
        overflow: hidden;
      }
      #mk-ps-root {
        /* ---- mk tokens: override in the host to re-skin the family ---- */
        --mk-font: "Inter", -apple-system, sans-serif;
        --mk-ink: #1d1d1f;
        --mk-ink-dim: #6e6e73;
        --mk-ink-dark: #f5f5f7;
        --mk-ink-dim-dark: #a1a1a6;
        --mk-accent: #0071e3;
        --mk-accent-dark: #7d5cff;

        position: relative;
        width: 1920px;
        height: 1080px;
        overflow: hidden;
        background: transparent; /* overlays footage or mk-background */
      }
      #mk-ps-group {
        position: absolute;
        font-family: var(--mk-font);
      }
      #mk-ps-num {
        font-weight: 600;
        font-size: 190px;
        line-height: 1;
        letter-spacing: -0.03em;
        color: var(--mk-ink);
        font-variant-numeric: tabular-nums;
      }
      #mk-ps-label {
        margin-top: 10px;
        font-weight: 500;
        font-size: 42px;
        letter-spacing: -0.01em;
        color: var(--mk-ink);
      }
      #mk-ps-track {
        position: relative;
        margin-top: 28px;
        height: 6px;
        border-radius: 3px;
        background: rgba(29, 29, 31, 0.1);
        overflow: hidden;
      }
      #mk-ps-fill {
        position: absolute;
        inset: 0;
        border-radius: 3px;
        background: var(--mk-accent);
        transform-origin: left center;
      }
      #mk-ps-caption {
        margin-top: 22px;
        font-weight: 400;
        font-size: 30px;
        color: var(--mk-ink-dim);
      }
      .mk-dark #mk-ps-num,
      .mk-dark #mk-ps-label {
        color: var(--mk-ink-dark);
      }
      .mk-dark #mk-ps-caption {
        color: var(--mk-ink-dim-dark);
      }
      .mk-dark #mk-ps-track {
        background: rgba(245, 245, 247, 0.18);
      }
      .mk-dark #mk-ps-fill {
        background: var(--mk-accent-dark);
      }
    </style>
  </head>
  <body>
    <div
      id="mk-ps-root"
      data-composition-id="mk-progress-stat"
      data-start="0"
      data-duration="7"
      data-width="1920"
      data-height="1080"
    >
      <div id="mk-ps-group">
        <div id="mk-ps-num">0</div>
        <div id="mk-ps-label"></div>
        <div id="mk-ps-track"><div id="mk-ps-fill"></div></div>
        <div id="mk-ps-caption"></div>
      </div>
      <div
        id="mk-ps-drv"
        class="clip"
        data-start="0"
        data-duration="7"
        data-track-index="0"
        style="position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none"
      ></div>
    </div>
    <script>
      (function () {
        window.__timelines = window.__timelines || {};

        /* ---- published parameters (inspector-style CONFIG) ----
           A "22 · Goals reached" progress card: big count-up
           numeral, label, thin accent track filling to value/max, caption. */
        var CONFIG = {
          scheme: "light", // "light" | "dark"
          value: 22,
          suffix: "", // e.g. "%", "K"
          label: "Goals reached",
          caption: "Great job, we are getting closer!",
          max: 30, // track fills to value/max
          trackWidth: 480, // px
          x: 1300, // group left edge; null = centered
          y: 250, // group top edge; null = centered
          animationIn: true,
          animationOut: true,
        };

        var DUR = 7;
        var root = document.getElementById("mk-ps-root");
        var group = document.getElementById("mk-ps-group");
        var num = document.getElementById("mk-ps-num");
        var fill = document.getElementById("mk-ps-fill");

        if (CONFIG.scheme === "dark") root.classList.add("mk-dark");
        document.getElementById("mk-ps-label").textContent = CONFIG.label;
        document.getElementById("mk-ps-caption").textContent = CONFIG.caption;
        document.getElementById("mk-ps-track").style.width = CONFIG.trackWidth + "px";

        /* position (measure after filling text) */
        var rect = group.getBoundingClientRect();
        group.style.left =
          (CONFIG.x === null ? Math.round((1920 - rect.width) / 2) : CONFIG.x) + "px";
        group.style.top =
          (CONFIG.y === null ? Math.round((1080 - rect.height) / 2) : CONFIG.y) + "px";

        var tl = gsap.timeline({ paused: true });

        if (CONFIG.animationIn) {
          gsap.set(group, { opacity: 0, y: 28 });
          tl.to(group, { opacity: 1, y: 0, duration: 0.7, ease: "power3.out" }, 0.3);
        }

        /* count-up + track fill on the same ease (the data-viz recipe) */
        var st = { v: 0 };
        tl.to(
          st,
          {
            v: CONFIG.value,
            duration: 1.6,
            ease: "power2.out",
            onUpdate: function () {
              num.textContent = Math.round(st.v) + CONFIG.suffix;
            },
          },
          0.5,
        );
        gsap.set(fill, { scaleX: 0 });
        tl.to(fill, { scaleX: CONFIG.value / CONFIG.max, duration: 1.6, ease: "power2.out" }, 0.5);

        if (CONFIG.animationOut) {
          tl.to(group, { opacity: 0, y: -20, duration: 0.4, ease: "power2.in" }, DUR - 0.5);
        }
        tl.set(root, { visibility: "hidden" }, DUR - 0.02);

        window.__timelines["mk-progress-stat"] = tl;
      })();
    </script>
  </body>
</html>

```

## Requests

- run `20261128-152306-ee10` beat 6: Show spending rising alongside opposite-direction changes without misleading comparison bars. (inputs: Salesforce Black Friday 2025 versus prior year: spending rose; orders fell 1%; average prices rose 7%. Source: Salesforce / Reuters via Yahoo Finance.)

## How a web template is built (HyperFrames HTML/GSAP)

Create a NEW folder shorts/graphics/web/templates/signed_change_stat_card/ with:
- index.html: a 1080x1920 composition (use __W__/__H__/__DURATION__ placeholders), GSAP from
  assets/gsap.min.js, ONE paused timeline registered as window.__timelines["main"], everything it shows
  read from the single `data` variable (JSON string: title, note, highlight, duration, items[] with `at`
  seconds). Transparent background; no network fetches. Copy the pattern of
  shorts/graphics/web/templates/route_map/index.html.
- template.json: purpose, use_when, item_fields, min_items, max_items, numeric, fallback (an existing
  Python template, e.g. "compare"), example {title, items} - see shorts/graphics/web/templates/route_map/template.json.
- optional prepare.py with prepare(tpl) -> {"data", "assets"} for Python-side groundwork.
- the test: tests/test_evolved_signed_change_stat_card.py asserting that after `generated.reload()` "signed_change_stat_card" is in
  generated.TEMPLATES and `generated.TEMPLATES["signed_change_stat_card"].problems(example)` is empty (no rendering, no network).
After apply the template is linted with `hyperframes lint` and its example is rendered for real; it is
reverted if either fails.

