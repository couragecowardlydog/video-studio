# Proposal: recurring `graphic:scheduled_vote_card`

**Decision:** build_python `scheduled_vote_card`  
**Decided:** 2026-11-30 13:26  
**Need:** graphic 'scheduled_vote_card': Show the vote date and time as a scheduled event, not a result. (inputs: Lok Sabha vote scheduled for 4 p.m., December 1, 2026. Source: The Times of India.)  
**Why not cheaper:** This is a single scheduled event, not a timeline or an approval sequence. The registry cards would require replacing their social or interactive layouts, and a static Pillow card needs no new package.

## Brief

Build a 1080×1920 Pillow card with inputs for event title, scheduled date, scheduled time, and source. From 0:00 to 0:04, hold the full card on screen: a prominent “Scheduled” label above “Lok Sabha vote,” followed by “December 1, 2026” and “4 p.m.” in large type. Place “Source: The Times of India” below in smaller, readable type. Follow the existing timeline template’s date typography and safe-area spacing, but omit its sequence markers. Do not add a tally, checkmark, or wording that implies the vote has taken place.

## What the scout checked

- **reuse:** illustrative_seat_share_grid; approval_steps; timeline; hypothetical_constituency_boundary
- **installed:** future; hyperframes; gsap
- **registry:** spotlight-card; yt-comment-card; x-post; x-follow-card; reddit-post; spotify-card

## Requests

- run `20261130-124512-54cb` beat 9: Show the vote date and time as a scheduled event, not a result. (inputs: Lok Sabha vote scheduled for 4 p.m., December 1, 2026. Source: The Times of India.)

Read shorts/graphics/generated/base.py and shorts/graphics/generated/compare.py first.
Add shorts/graphics/generated/scheduled_vote_card.py and tests/test_evolved_scheduled_vote_card.py.
