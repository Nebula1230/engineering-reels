---
name: science-documentary-scenario
description: Write the scenario for a short science or space documentary video (Instagram Reels, TikTok, YouTube Shorts, or a 1–3 minute documentary), from the idea to a production-ready scene table with visuals, transitions, timed voiceover, on-screen text, real facts and sources, and the real-vs-stylised labels. Covers finding the one surprising idea, hook-first structures (mystery, journey, countdown, what-if, POV, myth-buster, scale ladder), retention design, narration written for the ear, fact-checking, and Pixar-style story principles adapted to factual content. Use it whenever the user wants a script, scenario, storyboard, story or "intelligent" concept for a science, space, engineering or nature video, wants to make a video "less boring" or "more interesting", or asks for ideas for the next Reel, even if they only give a topic.
---

# Science documentary scenario

A science short succeeds when **one surprising truth** is felt, not just told. The visuals are the evidence, the narration is the guide, and every second earns the next. This skill turns a topic into a scenario table that production can render directly (see `space-reel-pipeline`, `space-transitions` and `space-art-direction`).

## 1. Find the one idea (before writing anything)
- Write the **one-sentence truth** the viewer should leave with, and make it surprising: "The sky is a time machine." "The galaxy should be full of aliens." "A 49-year-old probe is one light-day away."
- Test it: would someone **say it to a friend**? Does it contain a **tension** (should vs is, near vs far, fast vs slow)? If not, keep digging. Most first ideas are facts, not ideas.
- **Design the final image and line first** (Pixar rule 7). The ending decides the middle: "You're not looking out. You're looking back." "Behind us… or ahead?"

## 2. Choose a structure (see `references/documentary-structures.md`)
- **Mystery → investigation → reveal → implication** (the Fermi Paradox)
- **Journey or scale ladder**: each step bigger or older, with a counter (the sky time machine)
- **Countdown or race**: a clock or number that matters (Voyager's 24-hour signal)
- **What if / POV**: "You fall into a black hole…"
- **Myth-buster**: "You've been told X. Here's what actually happens."
- **Action trailer**: escalating beats with speed ramps (the Voyager action cut)
For under 90 s, use the Story Spine (`references/story-principles.md`, Pixar rule 4) as the skeleton.

## 3. Retention architecture (short-form)
- **0–2 s: the hook**, in both image and words. Use a pattern interrupt or a question ("Something is wrong with our galaxy."). Never open on a title card or a slow logo.
- **Every 8–12 s: a new reveal** (a number, an image, a twist), or viewers swipe. Escalate: each reveal bigger than the last.
- **One counter or recurring motif** (time elapsed, light-travel time, distance) gives continuity and a reason to stay.
- **The payoff** in the final 15%, then a short **open question or CTA** ("Behind us… or ahead?" / "Comment your answer").
- **Length:** 30–45 s for one idea; 60–120 s only for a journey with built-in momentum (smooth transitions are mandatory there, see `space-transitions`).

## 4. Write narration for the ear
- **2.3–2.5 words per second** at a calm documentary pace: 60 s ≈ 140 words. Time every line against its scene.
- One idea per sentence. End sentences **on the reveal word** ("…is the Moon of 1.3 seconds ago").
- Round numbers for speech, exact on screen: say "about six centuries", show "~550–720 years".
- Active, concrete and sensory ("boiling", "whips", "crawls home"). Avoid textbook voice.
- **Silence is a beat:** leave about 1 s before the twist, and stay silent during in-camera transitions.

## 5. Visual-first beats
- Each beat = **one striking image + one fact**. If a beat has no image, cut it or merge it.
- Write a **transition-out** for every scene (see `space-transitions`), so the film flows instead of cutting.
- Mark the **hero frame** of each scene, the still you'll check before rendering.

## 6. Truth and fact-checking (non-negotiable)
- Every number gets a **source** and a **check date** (`references/fact-checking.md`). Prefer primary sources: NASA, ESA, JPL Horizons, peer-reviewed papers.
- Label each element **real / derived / stylised**. Stylised is fine; hidden stylisation isn't. Put a fact sheet in the project's SCRIPT.md, and use on-screen "simulated" labels where needed.
- Phrase uncertainty honestly: "about", "may already have", "estimates range…".

## 7. Output: the scenario table (always this format)
```markdown
# <Title>: "<one-sentence truth>" (<length>, <format>)
**Idea:** … **Structure:** … **Final image and line:** … **Tone and voice:** …

| # | Time | Scene (what you see) | Transition out | Voiceover | On screen | Fact (source) | Truth |
|---|---|---|---|---|---|---|---|

## Retention check
hook at 0–2 s · reveals at … · counter or motif · payoff · CTA

## Fact sheet
- claim: value (source, checked YYYY-MM-DD)

## Production notes
new assets to build · estimated frames and render time · stills to approve first
```

## 8. Self-review before handing over
- Read the voiceover aloud against the times: does every line fit its slot?
- Hook test: would *you* stop scrolling in the first 2 s?
- Escalation test: is each reveal bigger than the previous one?
- Transition test: does every row have a transition out, with no two identical in a row?
- Truth test: does every number have a source, and is every stylisation labelled?
- Cut test: what can be removed without losing the idea? Remove it.

## Reference files
- `references/documentary-structures.md`: structures with beat templates and examples from our productions.
- `references/fact-checking.md`: sources, verified numbers and phrasing for uncertainty.
- `references/story-principles.md`: Pixar's 22 rules, the Story Spine and structure frameworks (vendored from mblode/video-studio, MIT; see `LICENSE-story-principles.txt`).
