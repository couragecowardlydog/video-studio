# Executive producer decisions

1. `commission` - Pick a distinct, well-sourced November 30 headline with a clear viewer payoff, checking the coverage archive before choosing any follow-up.  
   $0.0174 (run $0.0174), 18.4s
2. `research` - Gather today's parliamentary reporting, primary legal sources, and verified scale and stakes for the Lok Sabha delimitation explainer.  
   $0.5325 (run $0.5499), 121.5s
3. `fact_check` - Build the sourced dossier and verify the introduction date, legal status, current seat baseline and next steps before scripting.  
   $0.2968 (run $0.8467), 267.4s
4. `research` - Close the specific floor-record uncertainty before locking the news peg.  
   $0.0911 (run $0.9378), 38.2s
5. `fact_check` - Resolve the targeted floor-record gaps against the new research and separate verified proceedings from any unsupported news peg.  
   $0.4110 (run $1.3488), 145.4s
6. `read_artifact` - Identify the verified news peg and exact seat figures before giving the story editor instructions.  
   $0.0000 (run $1.3488), 0.0s
7. `write_treatment` - Structure a short explainer around the difference between getting more seats and getting a bigger share of the House.  
   $0.0380 (run $1.3867), 32.6s
8. `write_script` - Turn the treatment into conversational narration with a clear bill-status hook and a visual explanation viewers can retell.  
   $0.0679 (run $1.4547), 62.8s
9. `test_script` - Check whether a cold viewer can retell the proposal's status, identify the real and illustrative seat figures, and follow the first line without prior context.  
   $0.0004 (run $1.4551), 6.1s
10. `revise_script` - Fix the critic’s pacing issues and make the status, date, and units unmistakable before the final cold test.  
   $0.0854 (run $1.5404), 80.4s
11. `revise_script` - Restore just enough scale and context to explain why this is a revised bill without delaying the voter payoff.  
   $0.0789 (run $1.6193), 66.2s
12. `test_script` - Test the actual opening and whether viewers can identify the 2026 introduction, the bill’s pending status, and the units and meanings of 543, 50%, 816, and the illustrative 20%.  
   $0.0004 (run $1.6197), 6.3s
13. `revise_script` - Make the chronology audible and distinguish the optional legal ceiling from the projected size in one compact line.  
   $0.0740 (run $1.6937), 53.9s
14. `test_script` - Require the cold viewer to name 2026, explain that the proposal is not law, distinguish 543 current elected seats from 816 projected seats and the 850 proposed ceiling, and identify 50% as allocation growth and 20% as the illustrative share.  
   $0.0004 (run $1.6941), 7.0s
15. `plan_sound` - Set an intelligible, conversational read that emphasizes the two different percentages and fits the short-form runtime without rushing the math.  
   $0.0079 (run $1.7020), 19.2s
16. `record_voice` - Record and align the tested final script with clear figure and date reads, then measure the actual runtime before cutting picture.  
   $0.0510 (run $1.7530), 31.4s
17. `revise_script` - Cut about 35 spoken words so the complete video stays within 120 seconds without speeding up the host.  
   $0.0784 (run $1.8314), 62.8s
18. `test_script` - Gate script@5 after its runtime trim: confirm the opening is the story, the November 30 introduction is clearly a pending Indian bill, and the viewer can distinguish the 20% illustrative share, the proposed 50% allocation increase, and the current, projected and maximum seats; label 2026 explicitly in picture.  
   $0.0004 (run $1.8318), 5.9s
19. `revise_script` - Restore the year lost in the runtime trim and lock the exact introduction that will be recorded.  
   $0.0753 (run $1.9070), 54.3s
20. `test_script` - Test script@6 as written: first line is the more-seats/same-share story, then have the cold viewer explicitly state the introduction date including 2026, pending status, 543 current elected seats, 816 seats projected by the minister, 850 proposed ceiling seats, 50% growth in each allocation and 20% share only in the fictional example.  
   $0.0004 (run $1.9074), 5.5s
21. `read_artifact` - Inspect the full gate record, beyond the summary, to verify the actual first spoken line and the cold-viewer checks for date, legal status and units before recording.  
   $0.0000 (run $1.9074), 0.0s
22. `plan_sound` - Direct a clear, energetic read of the tested script that preserves breathing room on the numbers while leaving room under 120 seconds for the vertical cut.  
   $0.0060 (run $1.9134), 13.9s
23. `record_voice` **(refused/failed)** - Record and align the final tested narration at the directed pace, preserving the explicit 2026 date and the distinction between current, projected and maximum seats.  
   $0.0485 (run $1.9619), 56.4s - the voice track could not be recorded/aligned; see notes
24. `record_voice` **(refused/failed)** - Retry recording and alignment for the tested script after the failed voice attempt; prioritize a clean aligned read at the normal house pace over forcing a timing target.  
   $0.0000 (run $1.9619), 0.0s - the voice track could not be recorded/aligned; see notes
25. `read_artifact` **(refused/failed)** - Find the actionable recording failure details before changing production settings or stopping.  
   $0.0000 (run $1.9619), 0.0s - no artifact 'notes'; the board has ['brief@1', 'headlines@1', 'playbook@1', 'research@4', 'dossier@2', 'treatment@1', 'script@6', 'sound@2', 'voice@1', 'script_check@2']
26. `read_artifact` - Inspect current sound directions for a recording or alignment incompatibility.  
   $0.0000 (run $1.9619), 0.0s
27. `read_artifact` - Look up approved fallback voice or recovery steps for an alignment failure.  
   $0.0000 (run $1.9619), 0.0s
28. `plan_sound` - Regenerate a fresh standard narration plan after two alignment failures, eliminating custom timing constraints and asking for the normal supported recording path.  
   $0.0074 (run $1.9694), 17.8s
29. `record_voice` **(refused/failed)** - Try the regenerated standard house sound plan to recover a current, aligned voice track for script@6.  
   $0.0549 (run $2.0243), 61.9s - the voice track could not be recorded/aligned; see notes
30. `revise_script` - Make one production recovery attempt with a substantially shorter, simpler read that is easier to align and fits the 120-second format.  
   $0.0846 (run $2.1089), 75.7s
31. `revise_script` - Remove the imprecise constitutional voting threshold and shorten the last beat before the final recovery test.  
   $0.0784 (run $2.1873), 57.9s
32. `test_script` - Verify the actual script@8 opening and have the cold viewer identify the 2026 introduction, proposal-not-law status, 543 current seats, 816 projected seats, 850 cap, 50% proposed allocation growth, and 20% share in the illustration before recording.  
   $0.0004 (run $2.1877), 6.4s
33. `read_artifact` - Confirm the cold viewer heard the correct year, bill status and scale in the revised script before the last recording recovery attempt.  
   $0.0000 (run $2.1877), 0.0s
34. `plan_sound` - Prepare a fresh standard sound plan for the verified recovery script without any custom recording requirements.  
   $0.0071 (run $2.1948), 16.1s
35. `record_voice` - Make the final standard recording and alignment attempt on the tested recovery script so picture editing can proceed only if there is a current voice track.  
   $0.0433 (run $2.2382), 28.7s
36. `direct_visuals` **(refused/failed)** - Cut a vertical explainer to the current aligned track, using the 100-to-150 illustration and unchanged-address map to make the two central ideas visible.  
   $0.0451 (run $2.2833), 330.2s - TypeError: sequence item 0: expected str instance, list found
37. `direct_visuals` - Retry the picture edit with the default brief to isolate whether the editor's type error came from the notes or the cut pipeline.  
   $0.0785 (run $2.3617), 345.7s
38. `direct_visuals` - Fix the rejected seat-grid data and use the validated illustration continuously if a second animation still fails.  
   $0.0296 (run $2.3913), 38.0s
39. `read_artifact` - Review the actual cut for legible substitutes after the expanding animation and long stat label were rejected.  
   $0.0000 (run $2.3913), 0.0s
40. `direct_visuals` - Replace the repeatedly rejected animation with a standard comparison that shows both sides of the central example.  
   $0.0289 (run $2.4202), 36.4s
41. `direct_visuals` **(refused/failed)** - Make the second half of the example pass validation by showing only the numbers spoken in its beat, with the first half already on the preceding card.  
   $0.0401 (run $2.4603), 171.6s - TypeError: sequence item 0: expected str instance, list found
42. `render_video` **(refused/failed)** - Render the current voiced cut and check whether the validated first diagram, second stat fallback, captions and hypothetical boundary map make the example clear in the finished media.  
   $0.0078 (run $2.4681), 453.2s - renderer failed; see render_log_tail
43. `read_artifact` - Read the render log attached to the story to identify the cause before ordering a corrective recut.  
   $0.0000 (run $2.4681), 0.0s
44. `direct_visuals` - Recover from the renderer failure with a conservative cut that avoids custom graphic code and maintains the core comparison in standard cards and captions.  
   $0.0274 (run $2.4954), 40.6s
45. `render_video` **(refused/failed)** - Render the simplified cut and verify media QA, including runtime, caption legibility and correct presentation of the illustrative figures.  
   $0.0189 (run $2.5144), 1467.9s - renderer failed; see render_log_tail
46. `read_artifact` **(refused/failed)** - Look for the renderer’s diagnostic output so any further attempt can address a specific failure rather than repeat the same render.  
   $0.0000 (run $2.5144), 0.0s - no artifact 'render_log_tail'; the board has ['brief@1', 'headlines@1', 'playbook@1', 'research@4', 'dossier@2', 'treatment@1', 'script@8', 'sound@4', 'voice@2', 'script_check@2', 'cut@4', 'story@2']

**Verdict: kill** - The renderer failed twice, including after a simplified recut. No finished video passed media QA, so nothing was published.
- what made it work: The cold viewer could explain the central distinction: 20 of 100 seats and 30 of 150 seats are both 20%. The script made the stakes personal: even if a state’s share stays steady, a voter could end up in a different constituency without moving.
- what to do differently: Run an early renderer smoke test and make the failure log accessible. Validate the two illustrative seat cards before building the full cut, then spend time on animation only after the basic version renders.
