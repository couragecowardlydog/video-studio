# Executive producer decisions

1. `commission` - Pick a timely, sourceable story with a clear viewer payoff, checking the coverage archive before committing to any follow-up.  
   $0.0168 (run $0.0168), 14.4s
2. `research` - Establish the event's date and location, verify the reported count and any official forecast, and source practical safety advice for residents.  
   $0.5441 (run $0.5609), 69.6s
3. `fact_check` - Build the sourced dossier and identify any unanswered viewer questions before treatment.  
   $0.4319 (run $0.9928), 122.4s
4. `read_artifact` - Inspect the sourced facts for exact geography, dates, count and forecast language before structuring the story.  
   $0.0000 (run $0.9928), 0.0s
5. `research` - Resolve the count and forecast discrepancies with one targeted primary-source pass before locking the angle.  
   $0.0915 (run $1.0843), 43.7s
6. `fact_check` - Lock the latest verifiable tally and forecast status after the targeted search.  
   $0.1692 (run $1.2535), 106.3s
7. `read_artifact` - Check the final dossier's usable headline count, forecast and sources before commissioning the treatment.  
   $0.0000 (run $1.2535), 0.0s
8. `write_treatment` - Turn the verified Sunday snapshot into a timely service story rather than chasing an unsupported Monday total.  
   $0.0307 (run $1.2841), 25.2s
9. `write_script` - Draft a conversational service piece with a clear first line and one memorable, dated count.  
   $0.0551 (run $1.3393), 50.9s
10. `test_script` - Baseline the draft on immediate comprehension, sign-on order, the dated recorded count and the safety takeaway before revision.  
   $0.0004 (run $1.3396), 6.0s
11. `revise_script` - Apply the critic’s fixes and enforce the required sign-on before the news hook.  
   $0.0695 (run $1.4091), 61.2s
12. `revise_script` - Fix the actual first spoken line, consolidate the AP attribution and make illustration labels viewer-facing before the final test.  
   $0.0648 (run $1.4739), 54.0s
13. `write_treatment` - The treatment mandates hook before sign-on and revisions keep inheriting that order; fix the controlling structure.  
   $0.0339 (run $1.5078), 29.3s
14. `write_script` - Rebuild the opening to meet the broadcast sign-on rule and lock the attribution in narration.  
   $0.0598 (run $1.5676), 59.1s
15. `test_script` - Test script@4 before repair, explicitly checking the literal first spoken line and whether the viewer can name 2026, the magnitude-5.0 unit and the 100-plus recorded-by-Sunday snapshot status and unit.  
   $0.0004 (run $1.5680), 7.2s
16. `revise_script` - Make a surgical repair of script@4’s three spoken opening lines; the cold-viewer gate alone missed the pre-host teaser and missing year.  
   $0.0717 (run $1.6397), 61.9s
17. `read_artifact` - Identify whether a standing format rule is causing the writer to reinsert the teaser ahead of the host despite repeated edit notes.  
   $0.0000 (run $1.6397), 0.0s
18. `revise_script` - Preserve the hook as a silent opening graphic while repairing the spoken lead, and ask for the key-figure recall to be checked against the updated narration.  
   $0.0676 (run $1.7073), 56.7s
19. `write_treatment` - Remove the separate cold-open beat that has repeatedly pushed the host introduction out of the first spoken line.  
   $0.0345 (run $1.7418), 30.2s
20. `write_script` - Build a fresh script with the sign-on and dated, attributed news in a single opening beat so the literal first line meets broadcast format.  
   $0.0562 (run $1.7980), 50.6s
21. `test_script` - Test the current draft’s actual first line and check whether a stranger can give the year, magnitude unit and dated status of the recorded aftershock tally.  
   $0.0003 (run $1.7984), 7.2s
22. `revise_script` - The viewer remembered the count but could not name the quake year, and the first spoken line was not the host introduction.  
   $0.0559 (run $1.8542), 940.7s
23. `revise_script` - Fix the host-order miss with one continuous on-camera opening rather than asking the writer to move the existing sign-on between beats.  
   $0.0661 (run $1.9203), 55.9s
24. `read_artifact` - Verify the first beat’s narration field directly rather than relying on the writer’s summary or the generic pass flag.  
   $0.0000 (run $1.9203), 0.0s
25. `revise_script` - Correct the actual beat fields inspected in script@9 and close the delivery blocker before recording.  
   $0.0635 (run $1.9838), 53.3s
26. `revise_script` - Make the host ID the audio hook itself; retain the dated count as the first visual headline.  
   $0.0589 (run $2.0426), 48.8s
27. `test_script` - Make the final pre-recording decision by checking the literal first spoken sentence and asking the cold viewer to name the year, unit, and dated snapshot status of the key figures without prompting.  
   $0.0004 (run $2.0430), 6.6s

**Verdict: kill** - The cold viewer understood the story, but the final script still put the teaser before Maya Chen’s introduction, and the test did not confirm that the viewer could recall the year and distinguish the dated tally from a live count. Two revisions left the opening unchanged, so we stopped before recording. No video was rendered.
- what made it work: The fact desk replaced the unverified 140-plus figure with the AP-reported snapshot of more than 100 aftershocks recorded by Sunday, November 29, 2026. The viewer understood the key distinction: aftershocks can become less frequent without the next one being weaker. LA County’s drop, cover and hold on guidance gave viewers a concrete action.
- what to do differently: Lock the host introduction as the first spoken line in the treatment and use the aftershock count as the opening graphic. Before recording, verify the actual narration and require the cold viewer to recall the magnitude-5.0 quake and identify the 100-plus figure as a dated count of recorded aftershocks, not a live total.
