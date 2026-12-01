# Newsroom process: how professional teams make a story, and how the studio copies it

The studio's crew (`shorts/studio/crew.py`) is modelled on how broadcast newsrooms, documentary teams
and explainer channels make content. This page describes that process, compares it with the old
pipeline, and maps each professional role to an agent.

## 1. How the professionals do it

| Stage | Documentary / broadcast practice | Source |
|---|---|---|
| Commission | An editor picks the story and the angle, and decides whether it is worth making. | — |
| Research | Researchers gather background, numbers, the people involved and the counter-view before any writing starts. | [BRIC: making a documentary](https://www.briconline.org/how-to-make-a-documentary-film/) |
| Verification | A dedicated desk (BBC Verify, launched 2023) checks every claim, sources it, and says explicitly when something cannot be verified. | [UK JournoHub on BBC Verify](https://www.ukjournohub.com/blog/fact-checking-at-scale-uk) |
| Treatment / paper edit | A short document states the central question, the arc (beginning, middle, end) and the visual approach. A paper edit orders the material before anything is cut. | [BRIC](https://www.briconline.org/how-to-make-a-documentary-film/), [Hanna Eng: editing a documentary](https://www.hanna-eng.com/guides/monter-un-documentaire/) |
| Script | One idea per scene; the narration asks the question early, and the pictures and on-screen labels carry the detail. About 150 spoken words per minute. | [vox.style: Vox-style script](https://vox.style/blog/vox-style-script) |
| Edit review | An editor screens each cut (assembly → rough → fine) and approves it before the next. | [Hanna Eng](https://www.hanna-eng.com/guides/monter-un-documentaire/) |
| Track, then picture | In narrated explainers the voice is the spine: each line becomes a scene, and the picture shows what the narration names at the moment it names it. Field news packages invert this ("pictures first") because the reporter writes to footage already shot. | [vox.style](https://vox.style/blog/vox-style-videos), [Media Helping Media](https://mediahelpingmedia.org/workshops/workshop-tv-news-packaging/) |
| Mix and QC | Picture is locked, then sound design, music and the mix are finished against the stable edit, followed by technical QC. | [Hanna Eng](https://www.hanna-eng.com/guides/monter-un-documentaire/) |

Short-form structure on top of that: hook in the first 1–3 s → setup in one or two sentences → beats
→ payoff of the hook's promise → an ending that loops or asks. Anything over 30 s needs a re-hook
near the middle ([short.now](https://short.now/academy/short-video-structure/)). A news package uses
the same shape: hook, context, unfolding, wrap
([Media Helping Media](https://mediahelpingmedia.org/workshops/workshop-tv-news-packaging/)).

### How social-first news creators do it

Younger audiences increasingly get news from people rather than outlets, so the reel has to sound
like a person explaining, not a wire feed:

- Under-35s get more news from creators (48%) than from mainstream media (41%) on the platforms
  studied ([Reuters Institute, mapping news creators, 2025](https://reutersinstitute.politics.ox.ac.uk/news-creators-influencers-and-podcasters-mapping-new-online-news-ecosystem)).
  HugoDécrypte reaches 22% of French under-35s weekly ([Digital News Report 2025](https://reutersinstitute.politics.ox.ac.uk/digital-news-report/2025)).
- 21% of US adults, and 37% of under-30s, regularly get news from news influencers; 65% of them say it
  helped them understand current events ([Pew Research Center, Nov 2024](https://www.pewresearch.org/journalism/2024/11/18/americas-news-influencers/)).
- The Washington Post's Dave Jorgenson says roughly 95% of his material comes from other reporting.
  The value he adds is a recognisable presenter who explains it.
- Hook first; the greeting is not the hook ("Hey guys…" loses the swipe). Context lands within about
  7 s, there's a small re-hook every 10–15 s, and the payoff answers the hook. These figures come
  from creator-industry guides and are directional, not peer-reviewed.

What the studio does with this:

1. **Presenter sign-on after the hook.** The hook opens the reel. The next sentence is the host's
   line, *"I'm Maya Chen, for Signal and Story."*, and it is never the opening (`host_sign_on`:
   `after_hook` | `end` | `off`; lint enforces it).
2. **Viewer questions per genre.** Each playbook lists the questions its audience asks. Breaking news
   asks what, where, why, who, what it means for you and what next. Sport asks about stakes and scale;
   alert stories ask about the real risk and the myth. These questions steer the research desks. The
   fact desk answers each one from cited facts or marks it unknown. The story editor assigns every
   answerable question to a beat. A cold viewer who hasn't seen the dossier must be able to say each
   answer back, otherwise the script is repaired once and then rejected. For "how many" questions,
   every figure the answer rests on must be spoken: "11,000 participants" alone doesn't answer who
   is affected when the research also found 3.5 million spectators and 34.3 million viewers.
3. **Connect the dots.** A *context* research desk finds what the thing is, its precedent, why it's
   happening now and the bigger trend. The fact desk records the cause → effect links between facts,
   and the writer has to say those links aloud.

## 2. Old pipeline vs professional vs new

| Professional step | Old studio | New studio |
|---|---|---|
| Research: background, numbers, people, counter-view | One web search; a paragraph of notes | **Research desks**: five searches (story, context, numbers, people, counter) aimed at the genre's viewer questions, with deduplicated sources |
| Verification | None; the writer read raw notes | **Fact desk**: a numbered dossier (F1…Fn) of claim, figure, comparison, source, date and confidence; URLs that aren't in the research sources are blanked |
| Treatment / paper edit | None; the writer went straight from the brief to lines | **Story editor**: logline, central question, surprise, viewer stakes, "why follow" promise, and beats with purpose, point, fact ids, seconds and visual |
| Runtime decided by the material | The showrunner guessed a number, which was clamped to the playbook window, and the word count was enforced at ±15% | The runtime is the **sum of the treatment's beats**, used as-is with no floor or ceiling (platform upload windows are only reported) |
| Script cites sources | Optional | Every stat beat must cite a dossier fact id (lint) |
| Editor review | Writer ⇄ critic | Same, and the critic judges against the treatment and the reel craft (but/so causality, re-hook, payoff) |
| Audience test | The cold viewer could retell the story | The cold viewer must also say what it **learned**, a number it remembers, the answer to each **viewer question**, who presented, and whether it would **follow the channel** |
| Track before picture | The director planned shots by word count; TTS happened inside the render | The **voice track is recorded first**. The picture editor sees each beat's measured seconds and word timings and cuts to them; the render reuses the cached take |
| Mix / QC | Render, then gates | Unchanged |

## 3. Roles

| Newsroom role | Agent (`shorts/studio/team/`) | Model role |
|---|---|---|
| Commissioning editor | `showrunner.py`: archetype, angle, host | editorial |
| Research desk | `researcher.py`: five desks | research |
| Verification desk | `fact_desk.py`: numbered dossier | judge |
| Story editor (treatment) | `story_editor.py`: beats, runtime | editorial |
| Writer | `writer.py` | creative |
| Script editor | `critic.py` (`producer.py` breaks deadlocks) | judge |
| Audience test | `cold_viewer.py` | fast |
| Voice director | `sound.py` | craft |
| Voice record | Narrator port (`adapters/shorts_narration.py`) | TTS |
| Picture editor | `director.py`: cuts to the measured track | craft |
| Online / mix / QC | Assembler → renderer → `qa.py` gates | — |

## 4. Order of a run

```
scout ─► showrunner ─► research desks ─► fact desk ─► story editor ─► writers' room ─► script QA
                                                     (treatment,     (writer ⇄ critic,  (lint, cold viewer:
                                                      runtime)        cites F-ids)       learned? follow?)
   ─► voice director ─► VOICE TRACK ─► picture editor ─► assemble ─► render (reuses the take) ─► QA
                       (TTS + timings)  (cuts to seconds)
```

Each stage stops the run early rather than spend on a weak story: no facts → `no_facts`, a weak
script → `rejected_script`, a failed TTS → `failed_voice`. All
of these happen before any footage or render spend.

## 5. Length

There is no length limit. The story editor sizes each beat by what it has to carry, and the sum is the
runtime: 53, 67, 72, 81 s or longer are all used as-is. Nothing clamps, trims or rejects a story for
its length.

Platform upload windows (for example, Facebook's Reels API takes up to 90 s) are only reported. After
the voice is recorded and on the final file, a warn-only note in `report.md` lists which target
platforms accept that length as-is. A longer story is still delivered and can be uploaded manually.
