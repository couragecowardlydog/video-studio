# Proposal: recurring `script.critic_score`

**Occurrences:** 3 runs  
**Hypothesis:** Scripts below the bar. Usually a playbook issue; the evolver should handle it.

## Evidence

- run `20261125-134613-ebf2` (alert_panic, rejected_script): script.critic_score=6.41
- run `20261125-135728-67ac` (human_interest, rejected_script): script.critic_score=6.64
- run `20261125-140031-5c02` (entertainment, rejected_script): script.lint=1; script.critic_score=6.56

## Next step

Reproduce with the listed runs (`python -m shorts.studio report <run_id>`), add a failing unit test, fix, then re-run `python -m unittest discover -s tests`.
