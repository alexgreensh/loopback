# Writing narrative.json

The scripts draw everything: the flow diagram, scorecard, proof charts, and how-we-counted table. You write only the words, in `WORK/narrative.json`, and `build_report.py` checks them.

```json
{
  "role": "dev | nondev | both",
  "name": "optional first name, only if the person gave it",
  "headline": "One sentence: the biggest true change of their year.",
  "headline_highlight": "a short phrase from the headline to mark with yellow tape",
  "story": "Two or three sentences: where they started, what changed, what the data says now.",
  "highlights": [{"title": "Something remarkable", "text": "One or two sentences, with its number."}],
  "recs": [{"habit": "T25", "title": "...", "why": "...", "try": "...", "evidence": ["<ep id>"], "level": "new | pro"}]
}
```

## The headline does most of the work
Find the one thing a reader would remember: the habit that moved most from the early third to the late third, or the strongest proof number. Lead with it, plainly: "You went from fixing your agents' work to giving them ways to check it themselves." If nothing moved, say what is strongest now. A headline that could fit anyone failed.

## Highlights: find the amazing thing
Look for one or two moments worth celebrating: a test suite that grew from nothing, a correction rate that halved, a first fully delegated build, a saved skill reused hundreds of times. Every highlight needs its number from `proof.json` or `aggregate.json` (the build checks this).

## Voice
Warm, direct, specific, like a sharp friend who read their work. Plain words; name a habit the way the report names it ("an independent final check", not "T23"). No em-dashes, no hype words, no scolding. Quotes in the data are already paraphrased for privacy; keep it that way, and never add names, clients, or secrets.

## Check before you build
- Every number traces to a data file (G10). The build refuses unknown numbers and names them.
- Weak or thin evidence stays out of the headline (G6).
- Fix counts never appear as proof of quality (G3); volume never appears as proof of quality (G8).
- 3 to 5 recommendations, each tied to the person's own episodes (`references/coaching.md`).

