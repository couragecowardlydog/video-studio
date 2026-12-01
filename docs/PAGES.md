# Pages: many channels, one pipeline

A **page** is one channel the studio runs: its own name, host, beat (sports, entertainment, a region...), region,
story types and Facebook Page. The pipeline is unchanged; a page only lays its settings over the config for the
runs made for it (`plugins.overlay`), so every stage, QA gate and cost guard behaves exactly as before.
Runs made without a page behave as they always did.

## What a page controls

| Field | Effect on a run |
|---|---|
| `name` | The channel name: the host's sign-on line, the on-screen brand, the post text |
| `region` | Trend/news region (default: the studio `region`) |
| `beat` | The showrunner picks only stories that fit it, and skips the day when none do |
| `queries` | News searches that feed the scout. Without them the scout reads the regional trending list |
| `include_trends` | Also scout the trending list when `queries` are set (default: off when queries are set) |
| `archetypes` | Storytelling playbooks the page may use (empty: all) |
| `host` | One presenter (`name`, `role`, `voice_persona`, `character`) for every video of the page; without it the studio's built-in hosts apply per story type |
| `hashtag` | The channel tag always added to posts |
| `publish` | `enabled`, `mode` (`PUBLISHED`/`DRAFT`), `places`, and the names of the credential variables |

Topic de-duplication is per page: two pages can cover the same story. Playbooks, lessons and agent evolution stay
shared, so every page's runs teach the same crew.

## Credentials

Never stored in a page. Each page names the environment variables (`.env`) holding its Facebook Page id and token,
by default `META_PAGE_ID_<ID>` / `META_PAGE_TOKEN_<ID>` (id upper-cased, dashes as underscores). A page never falls
back to another page's credentials, so a video cannot be posted to the wrong Page. Without a page the old
`META_PAGE_ID` / `META_PAGE_TOKEN` apply.

## Command line

```bash
python -m shorts.studio pages add sports --name "Pitch Report" --region GB --beat "Premier League football" \
    --query "Premier League" --archetype sport --host "Sam Ortiz" --voice energetic --mode DRAFT
python -m shorts.studio pages list | show sports | edit sports --region IN | rm sports
python -m shorts.studio run --page sports [--topic ...] [--mode lean] [--no-render]
python -m shorts.studio runs --page sports
python -m shorts.studio stats --page sports
```

`approve`, `reject`, `resume` and `publish` find the run's page themselves.

## Dashboard

```bash
python -m shorts.studio serve        # http://127.0.0.1:8765
```

One screen to run every Facebook Page, built over the same functions as the command line (no new dependency).
It binds to `127.0.0.1` only and refuses requests whose `Host` or `Origin` is not itself.

| View | What the operator does there |
|---|---|
| **Today** | **Needs you**: scripts waiting for approval, cost stops, finished videos not yet posted, failed posts and stopped runs (with the reason), pages not yet connected, drafts to publish on Facebook. Plus today's AI spend against the budget, what is running, the next scheduled run, an autopilot activity log, and *Run all active pages*. |
| **A page: Videos** | Every video of the page with status, post status and cost. A row opens the review drawer: play the video, read the script, **approve** or **send back with a note**, **retry** a stopped run, **continue** past a cost stop, save as a **Facebook draft**, **publish**, or preview the post text. |
| **A page: Schedule & queue** | Times of day the page makes a video, a **topic queue** (first in, first out), a **cost cap per video**, and **pause**. |
| **A page: Settings** | Name, region, beat, news searches, story types, host, hashtag, draft/publish, place ids, and **Connect Facebook**. |
| **Settings & spend** | How videos are made (lean with script approval, scripted, autonomous), the daily AI budget, and spend per page and per video. |

**Connect Facebook.** "Find my Facebook Pages" lists the Pages the user token (`META_USER_TOKEN` in `.env`, or one pasted)
manages; choosing one stores that Page's id and Page token in `.env` under the page's own variable names and checks the
token belongs to the Page. A Page id and Page token can also be pasted directly. Tokens never go to the browser.

**Autopilot.** With the sidebar switch on and the dashboard open, each page's scheduled slot starts one run, using the next
queued topic. A slot is handled once; one missed while the dashboard was closed is skipped (logged), not run late; a page
that is already working waits for its slot; a spent daily budget skips it. Bookkeeping is in `runs/.console.json`; running
jobs are remembered in `runs/.jobs/`, so a restarted dashboard still knows a page is busy. Use `lean` with script approval
to keep a human gate before voice and render money is spent.

Pages live in `pages/<slug>.json` (`pages_dir`); runs made before pages existed are listed as "Earlier runs".
