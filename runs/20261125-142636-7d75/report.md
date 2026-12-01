# Studio run 20261125-142636-7d75

**Status:** rejected_script: script.critic_score=6.92
**Cost:** $0.0721 over 8 AI calls  
**Topic:** The Mosquito Bowl | **Archetype:** human_interest v1 (champion)  
**Angle:** A scoreless football game between Marines becomes a way to remember the people behind a wartime casualty count.  
**Video:** -  
**Story:** -

## Writing

| draft | weighted | lint | unsupported |
|---|---|---|---|
| 1 | 5.64 | 0 | 1 |
| 2 | 6.92 | 0 | 0 |
| 3 | 6.52 | 0 | 0 |

Final scores: hook 7, clarity 8, emotional_arc 7, value 6, novelty 6, factuality 8, pacing 6, cta 6

Critic: A clear, respectful draft with a strong emotional turn. The historical claims are traceable to the supplied headlines, but the three key numbers all come from one IMDb headline, not independent corroboration. Lead with the score, shorten the source-heavy setup, and give the remembrance line a moment before the closing question. The angle is stronger than the reporting: the script asks viewers to see the people behind the numbers but doesn't yet give them a verified detail about an individual player.

## Gates

| gate | result | value | threshold |
|---|---|---|---|
| script.lint | PASS | 0 | 0 |
| script.words | PASS | 95 | [28, 266] |
| script.critic_score | FAIL | 6.92 | 7.0 |
| script.factuality | PASS | 0 | 0 |
| script.moderation | PASS | [] | [] |

## Spans

| span | status | seconds | cost $ | calls |
|---|---|---|---|---|
| stage.scout | ok | 5.967 | 0.0000 | 0 |
| agent.showrunner | ok | 14.367 | 0.0087 | 1 |
| stage.showrunner | ok | 14.369 | 0.0087 | 1 |
| agent.writer | ok | 29.963 | 0.0100 | 1 |
| agent.critic | ok | 15.051 | 0.0105 | 1 |
| agent.writer | ok | 24.791 | 0.0109 | 1 |
| agent.critic | ok | 16.374 | 0.0108 | 1 |
| agent.writer | ok | 24.575 | 0.0108 | 1 |
| agent.critic | ok | 15.257 | 0.0103 | 1 |
| stage.writing | ok | 126.014 | 0.0634 | 6 |
| stage.script_qa | ok | 1.489 | 0.0000 | 1 |
| run | error | 147.845 | 0.0721 | 8 |

## Notes

- showrunner risk: The player count, score and death toll come from one headline; attribute them and avoid adding unsupported details.
- showrunner risk: Distinguish the historical game from the film’s portrayal.
- showrunner risk: Use archival or stock footage without implying it depicts the actual players or game.
- showrunner risk: Treat the deaths respectfully; avoid graphic imagery or turning the loss into a twist.
