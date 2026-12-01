# patch-20261130-132522-f3aa: failed

**Proposal:** `evolution/decisions/total_seats_and_state_share.md`  
**Summary:** Add a 1080×1920 HyperFrames template that reveals “Total seats” and “State’s share” on separate narration cues, then holds both in fixed rows. The existing Compare fallback gets an opt-in text-only mode, so neither render path needs invented values. The patch includes offline tests for discovery, validation, and cue timing. Tests, HyperFrames lint, and the example render have not been run.  
**Root cause:** The available graphics expect counts, values, or dates. A label-only web template cannot simply declare Compare as its fallback: the web registry validates against the fallback too, and ordinary Compare requires positive numeric values and display strings.  
**Risk:** medium  
**Cost:** $0.1173

- attempt 4: rejected by boundaries: shorts/graphics/generated/web.py: outside allowed_paths ['shorts/graphics/web/templates/total_seats_and_state_share/']
