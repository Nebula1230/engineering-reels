# Originality, story and line craft

The retention mechanics (hooks, loops, re-hooks) keep a viewer watching a good story. They cannot rescue a story that
everyone has already seen, told as a list of facts. On 2026-12-05 the user called our scenarios "so bad" and asked us
to stand out from other channels with niche ideas. This file is the answer. Apply it **before** the retention work.

## 1. What makes ours different (the channel's identity)
Every reel must pass all three:
1. **Only-us test:** a stock-footage or AI-slop channel could not make this video. We have something they don't:
   - an exact simulation or a geometry the viewer *watches* happen ("the math you can watch");
   - measured drawings rebuilt to scale;
   - a counter that is computed, not typed.
   Name that moment in the scenario. It is usually the re-hook at 50% or the payoff.
2. **Not-in-the-feed test:** search the topic on TikTok, YouTube Shorts and Instagram (WebSearch "<topic> shorts",
   "<topic> tiktok"; the top 10 results).
   - If our hook fact appears in their hooks, change the angle, not the wording.
   - Known topics are allowed only through an unseen lens: a person nobody names, a failure, a number nobody computed, the view from inside the machine.
3. **One person, one problem:** a named human (or a crew with a name) who **wants** something, hits an **obstacle**, makes a
   **choice** (a clever fix, a gamble, a mistake) and pays a **price** or gets a **reward**. Facts serve that arc.
   A topic is not a story. "How the pyramids were built" is a topic. "A boat inspector's logbook is the only eyewitness" is the start of a story.

## 2. Where niche ideas come from (sources that other channels don't read)
- **Primary engineering records:**
  - Historic American Engineering Record (HAER) and HABS measured drawings at the Library of Congress: public domain, exact dimensions, ideal to rebuild from code.
  - Accident reports: NTSB, the UK AAIB and RAIB, the Chemical Safety Board.
  - Patents (Google Patents, and the old patent drawings).
- **Period trade press on archive.org:** Engineering News, Scientific American (1845–1920s), Popular Mechanics, The Engineer.
  Stories as told the week they happened, with numbers.
- **Papers with a press-release gap:** a 2015–2025 paper with a striking result that stayed in the journal (search Google Scholar for the
  phenomenon; check that no short covers it).
- **"Still there" objects:** something a viewer can visit today whose hidden story is unknown, e.g. a tunnel, a lock, a machine in a museum basement.
- **Everyday invisible engineering:** what happens inside an object the viewer touched today (a lift brake, a traffic light loop, a
  zipper, a tin can's dome).
- **Failures and near-misses:** disasters averted at the last hour are richer than successes. A disaster *caused* by one small
  detail (a unit, a nut, a weld) is the strongest "one number" story.

Keep the running bank in `IDEAS.md`. Every idea there has a protagonist, a one-sentence truth, a hook, the only-us moment and a
saturation note.

## 3. The story spine for 60–90 s (replaces "fact, fact, fact")
| Beat | Question the viewer has | Content |
|---|---|---|
| Hook (0–3 s) | "Wait, what?" | The strangest *true* consequence, shown, not the topic |
| Want (3–12 s) | "Who, and why should I care?" | The protagonist and what they need, with a deadline or a cost |
| Obstacle (12–30 s) | "How could that possibly work?" | Why it is hard, made physical (a number the body feels) |
| Attempt / failure (30–45 s) | "So what now?" | The obvious approach and why it fails; or what went wrong |
| Turn (45–60 s) | "Oh!" | The clever idea or the fatal detail, **the only-us moment** (simulation / exact geometry) |
| Price or payoff (60–80 s) | "Did it work?" | The result, with the cost: who paid, what changed |
| Echo (last 3 s) | "...wait." | One line that reframes the hook and loops to frame 1 |

"Because of that" between every beat, never "and then". If a beat can be swapped with the next without breaking anything,
it is a list, not a story.

## 4. Line craft (the narration)
- **Never describe the picture.** The image shows *what*. The voice adds what the image cannot: why it matters, what it cost, what someone felt or feared, what comes next.
  - "A crew cuts the block free" over a shot of a crew cutting a block wastes the line.
- **Numbers the body feels:** "2.5 tonnes" is weak; "two cars, on a sledge, uphill" is felt. Give one comparison per big number, and choose it from the viewer's day.
- **Verbs over adjectives:** "the steel *sang*", "the river *gave up* its branch". Cut "incredible", "massive", "huge", "amazing", "mind-blowing".
- **Specific over general:** names, dates, places, objects ("Merer", "year 27 of Khufu", "Tura", "a copper chisel") instead of "workers", "ancient times", "tools".
- **Rhythm:** short, short, long. Put the reveal word at the end of the sentence. One sentence fragment per beat at most.
- **One dry joke or human detail per reel:** the narrator is a witness with a point of view, not a textbook.
  - Good: "His log is mostly about boats. It is the most boring document in Egyptology, and the most important."
- **Callbacks:** plant a word or object early and pay it off at the end (the crew's name, painted inside the pyramid; the logbook's last entry).
- **Questions only when the viewer doesn't know the answer yet.** One real question per reel; never rhetorical filler.

### Banned phrases (stock lines that mark a generic channel)
"Did you know", "Here's the thing", "The trick?", "But there's a catch", "Then came the hard part", "Now multiply that",
"Let that sink in", "What if I told you", "Little did they know", "nothing like you think / the X you know",
"game changer", "mind-blowing", "incredible", "massive", "the answer will surprise you", "and the rest is history",
"Fast forward", "Turns out".
The voice step can check for them (`grep -iE` on the voice lines before rendering).

## 5. Process gates (cheap checks before expensive renders)
1. **Funnel:** 10 candidate ideas → score (see `scorecard.md` criteria 1, 16, 17) → the top 3 go to the user as a one-liner + hook A each → the user picks one.
2. **Beat outline:** 7 sentences, one per spine beat, with "because of that" between them. Fix the story here, not in the scene table.
3. **Table read:** synthesise the narration alone with the reel's voice (Chatterbox, a few minutes on the CPU). Listen against a stopwatch.
   - Cut any line that sounds like a stock phrase or that only describes the image.
4. Only then write the full scene table and render.

## 6. Worked example: doctor of the pyramid reel (2026-12-04)
| Was | Problem | Better |
|---|---|---|
| "World's oldest diary? Blocks like this one." | Two ideas, no subject, meaning arrives at word 7 | "The only eyewitness to the Great Pyramid was a boat inspector." (Contradiction; meaning by word 4) |
| Merer appears in shot 3 and is never seen again | No protagonist, no want | Merer carries the whole reel: his crew, his quota, his deadline, his logbook entries as chapter cards ("Day 25: loaded at Tura") |
| "Then came the hard part." | Filler; the viewer is told it is hard instead of feeling it | "Two cars' weight, on a sledge, up a ramp. Twenty men per block." |
| "The trick? Wet the sand..." | Stock phrase; the most viral pyramid fact of the decade | Keep the physics, but show it as **our** simulation (friction vs water content, the pull force counter halving), not as a talking point |
| "Now... two point three million times." | Stock "multiply" beat | Bring the scale back to the protagonist: "Merer's boat carried about 30 blocks a trip. The pyramid needed 2.3 million." (Verify the cargo figure first) |
| "Finished, it looked nothing like the pyramid you know." | Banned phrase | "Merer never saw it the colour it is today." |
| Ending "Still there. Friends of Khufu." | Good callback, but the crew's name was planted only once | Plant the painted name in the first 10 s (the crew paints it on the block), pay it off inside the relieving chamber at the end |

The facts were true. The reel failed on story (no want, no obstacle, no turn) and on originality (its two reveals are the most
shared pyramid facts online).
