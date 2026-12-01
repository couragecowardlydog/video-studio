# Executive producer decisions

1. `commission` - Set the breaking-news brief and identify what must be verified about the reported parade postponement before we put it on air.  
   $0.0073 (run $0.0073), 6.9s
2. `research` - Gather the source reporting on the parade decision, current Saturday status, and the scope of the remaining outages.  
   $0.5545 (run $0.5618), 68.5s
3. `fact_check` - Verify the parade timeline, storm cause and outage geography, and identify any unanswered viewer questions.  
   $0.1221 (run $0.6839), 86.9s
4. `read_artifact` - Identify the verified Saturday development and see whether the dossier supports a genuinely useful update instead of a recap.  
   $0.0000 (run $0.6839), 0.0s
5. `read_artifact` - Check the channel's recent coverage and editorial rules to decide whether this is worth another video.  
   $0.0000 (run $0.6839), 0.0s
6. `read_artifact` - Check the newsroom’s repeat-coverage standard before committing this follow-up to production.  
   $0.0000 (run $0.6839), 0.0s
7. `research` - Resolve the time-sensitive difference between a Friday clearance and what actually happened Saturday before deciding whether this is a fresh update.  
   $0.1834 (run $0.8673), 62.0s
8. `fact_check` **(refused/failed)** - Incorporate the targeted Saturday reporting and distinguish confirmed events from schedule and forecast.  
   $0.0000 (run $0.8673), 0.0s - no progress: fact_check was already run with these inputs and nothing on the board has changed since; choose a different step or different notes
9. `read_artifact` - See whether the last research round produced any verifiable change worth broadcasting.  
   $0.0000 (run $0.8673), 0.0s
10. `read_artifact` - Confirm whether the commission identified a distinct editorial reason to publish despite the repeated coverage.  
   $0.0000 (run $0.8673), 0.0s

**Verdict: kill** - The postponement and Saturday clearance were already widely reported. At 10:04 a.m. ET, after the scheduled 8:30 start, we still couldn’t verify that the parade had begun or establish a fresh Saturday outage count. A breaking-news video would have repeated yesterday’s information without a verified update.
- what made it work: The reporting clarified a useful distinction: a weather clearance for one Manhattan event is not an all-clear for storm-hit communities. It also established that the outage figures count customer accounts, not people or New York City residents.
- what to do differently: Check the commission’s skip flag before sending out the full research team. Reopen the story only for a verified Saturday development that changes what viewers know or what they should do.
