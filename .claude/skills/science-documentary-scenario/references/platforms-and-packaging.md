# Platforms (TikTok, Instagram Reels) and packaging

Platform rules change often. Facts below were checked 2026-11-29 from secondary sources (creator guides summarising official statements). Re-check anything that decides money or length in TikTok Studio / Instagram's Professional Dashboard before relying on it.

## TikTok
- **Creator Rewards Program pays only on original videos of about one minute or more.** Third-party guides disagree on whether the US terms say "at least 1 minute" or "longer than 1 minute", so **cut TikTok masters to ≥ 61 s** (target 65–100 s). Source: e.g. postlinkapp.com/blog/tiktok-creator-rewards-program, tokconnect.com/guides/tiktok-creator-rewards-program.
- **Qualified views:** roughly a For You view watched ≥ 5 s (Search views have a longer threshold). The first 5 s are the earning gate as well as the scroll gate.
- **Search matters:** TikTok is used as a search engine. Say the key term aloud early (it's transcribed), put it in the on-screen text and the caption ("Fermi paradox", "black hole", "Voyager 1").
- **Pace:** TikTok audiences tolerate faster narration (2.7–3.0 words/s) than a calm documentary.
- **UI overlap:** the right column (like/comment/share/avatar) covers roughly x > 900 from mid-frame down; the caption and sound bar cover the bottom ~25%.

## Instagram Reels
- **Ranking signals named by Adam Mosseri (Jan 2025):** watch time, likes per reach, **sends per reach**. Sends (DM shares) are especially important for reaching non-followers. Design for completion and for "I'll send this to…".
- Reels can be long (minutes), but completion matters more than length: a finished 70 s beats an abandoned 120 s. For IG, the 60–90 s range is safer than 2 min unless the momentum is strong.
- **Trial reels** show a Reel to non-followers first; use them to test hook B or C.
- **UI overlap:** keep critical text in y ≈ 200–1600 (house rule in CLAUDE.md), clear of the right-side buttons and bottom caption.

## Cross-platform safe box (1080×1920)
- Critical text: **x ≈ 80–920, y ≈ 220–1440** (fits both platforms' UI).
- Hero subject centre: y ≈ 500–1300.
- Burned-in captions/subtitles: mid-lower area (y ≈ 1100–1400), never under the platform caption.

## One master, two cuts
Write one master scenario, and mark which rows are **trim candidates** (✂) for a shorter IG cut. Typical: TikTok 75–100 s; IG 60–80 s. Both cuts keep the hook, the re-hooks and the payoff; trimming removes whole beats, never the silence beat or a transition mid-way.

## Sound
- Many viewers start with sound off: the story must be understandable from image + text alone. Burn in captions (word-by-word or phrase-by-phrase) for the voiceover.
- Music under the voice: low (voice first), with **one drop or cut to silence** on the twist and a hit on the reveal word.
- Platform library audio can boost reach (trending sounds) but can't be embedded in our render; plan the mix so a library track can sit underneath, or render our own music (`music.py`).
- Loudness: −14 LUFS integrated (see `space-reel-pipeline`).

## Packaging (always part of the scenario)
- **Cover frame:** the most striking still + ≤ 4 words of cover text, inside the safe box. On Instagram the grid crops the cover to about 3:4 (1080×1440 centred), so keep the cover text in the centre.
- **Caption:** first line = the hook restated or sharpened (it shows before "more"); then 2–4 short lines that add one fact not in the video; end with the comment question. Include the search keywords naturally.
- **Hashtags:** 3–6, specific over generic (#fermiparadox beats #viral). Mix one broad (#space), two topic, one format (#3danimation).
- **Pinned comment:** seeds the discussion (a numbered list of answers, a poll-style choice, or the source list for sceptics).
- **Send line:** the sentence a viewer would type when sharing it. If you can't write one, the idea isn't shareable enough yet.
- **On-screen "real vs simulated" labels** and a source line (e.g. "Data: NASA/JPL") protect credibility in the comments.
