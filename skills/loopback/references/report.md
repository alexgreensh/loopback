# Writing narrative.json

The scripts draw the charts. You write the words in `WORK/narrative.json`, and `build_report.py` checks them.

The reader is the person whose year this is. They know their own work better than you do, so a general claim ("your briefs are strong") tells them nothing, and a page of high scores reads as flattery. What they can't see on their own is the pattern across a year, and the one task where that pattern showed. **Every conclusion on the page comes with one real moment from their sessions that proves it.** A first tester asked for exactly this: the specific case that follows from the big picture, not the big picture alone.

```json
{
  "role": "dev | nondev | both",
  "name": "optional first name, only if the person gave it",
  "site": "optional: the person's own website, shown as a sticky link in the section menu; leave out for none",
  "headline": "One sentence: the biggest true change of their year.",
  "headline_highlight": "a short phrase from the headline to mark with yellow tape",
  "headline_example": {"text": "One or two sentences: a real task that shows the headline.", "evidence": ["<ep id>"]},
  "story": "Two or three sentences: where they started, what changed, what the data says now.",
  "strengths": [{"habit": "T07", "title": "...", "text": "...", "evidence": ["<ep id>"]}],
  "highlights": [{"title": "...", "text": "One or two sentences, with its number.", "habit": "optional T-id"}],
  "recs": [{"habit": "T25", "title": "...", "why": "...", "try": "...", "evidence": ["<ep id>"], "level": "new | pro"}],
  "scale_moves": [{"signal": "attention", "title": "...", "frees": "...", "done": "...", "evidence": ["<ep id>"]}],
  "ambition": {"headline": "...", "highlight": "...", "started": "...", "now": "...", "systemized": "...", "waits": "...", "try": "...", "evidence": ["<ep id>"]}
}
```

## Find the moments first
Before writing a word, pick the episodes you will cite and read them: `python3 scripts/aggregate.py --work WORK --show EP [EP ...]` prints the scorer's calls in plain names and the session itself. `aggregate.json` lists candidate episodes under each strength and growth area. The scorer's `why` notes are shorthand for you, never copy for the page: "Offered an over-classifying hypothesis to test" meant nothing to the person it described.

A good moment has three parts: **the task** in plain words (the dashboard's new button, a client's blog-writing system, the morning brief), **what the person did**, ideally in their own words, and **what it changed**, taken from the session. A reader recognises their own sentence faster than any summary of it.

Rules for every moment (a first draft broke each of these):
- **Every clause is in the session.** After writing, rerun `--show` on each cited episode and check the text clause by clause. Never join two events into cause and effect unless the session shows the link. One draft said a check "reran the tests and caught a client's name"; the name was caught earlier, by a different step.
- **Quotation marks mean their exact words.** Copy from their messages in the session, trim with "...", never reword inside quotes. The build checks this. The scorer's `quote` field is a paraphrase, so don't quote it.
- **The action is theirs**, or their rule's. "Your orchestrator read the diff" describes the agent; "you told it to test the skill on real blogs before shipping" describes them.
- **The payoff is in the session, too.** End on what happened (three problems caught, the plan changed), not on commentary ("that one question decides more than any edit could").
- **A change over time needs a before and an after.** One good moment shows a habit exists; growth needs an early task where it was missing and a late one where it held.
- **One task per card.** `evidence[0]` is the task the text describes, and no two cards open on the same one (the build checks).
- **Plain words for what it was.** "The dashboard's new Enrich button", not "the enrichment endpoint". Paraphrase anything private: "a client's blog-writing system", never the client's name, and leave names out of quotes.

## The headline and its example
Find the one thing a reader would remember: the habit that moved most from their first months to their latest, or the strongest proof number. Say it plainly and say what it means, not only the percentage. "Only 1 in 12 finished jobs got a check from anyone but the agent that built it" lands; "the independent final check fell to 8% of the work that needed one" makes them reread.

Then `headline_example`: the task where that headline showed. When the headline is a change, show both ends: "In March, the export button shipped on the agent's word and you found it broken yourself. By September you told it "run the export on last month's data before you say done", and it caught a wrong date column." A headline that could fit anyone failed; an example makes that impossible.

## Strengths: one moment each, no scores
1 to 3 cards from the habits `aggregate.json` lists as strengths. The title says what they do, in their terms ("You make the agent prove the cause before it fixes anything"), never the habit's catalogue name. The text is one moment plus why it mattered. No percentage: the scorecard already shows numbers, and "100%" on a card reads as a gold star.

## Highlights: what changed, with its number
0 to 2 cards on a change over the year: a test suite that grew from 12 files to 2,400, a correction rate that halved, a first fully delegated build. Every number comes from `proof.json` or `aggregate.json`. Never a second card on a point a strength already made; the build refuses duplicates.

## Next moves
3 to 5, from `references/coaching.md`, each opening `why` with the task where the gap showed ("In the release-notes rewrite you accepted the draft on the agent's word...") and ending `try` with one step they can take on their next task like it.

## Climb moves on Elad Gil's scale (optional)
The scale section picks its moves from a built-in bank for the person's step. `scale_moves` replaces them with moves tied to real tasks. Each one: `title`, one action said the way a friend would say it ("Hand the weekly client report to an agent that finishes it on its own"); `frees`, what it gives back in human terms ("Friday mornings"); `done`, a short plain-words test. No flags, file names, thresholds, backticks or jargon: the build refuses them (G16). Never a move for something the person or their system already does, and never a "top N%" outside the range the section shows (G15). See `references/scale.md`.

## How much bigger your asks got (optional)
The report builds a plain-English card from `proof.json`, `aggregate.json` and `volume.json` showing early vs. recent finished work, shortcuts built, what still waits on the person, and one Monday stretch. Add `ambition` to `narrative.json` to make those lines specific to their own real tasks (`headline`, `highlight`, `started`, `now`, `systemized`, `waits`, `try`, optional `evidence`). Write like a friend talking, never like an analyst report: the build refuses flags, file names, jargon words like "baseline" or "deliverables", praise words, and em-dashes (guards G16 and G17).

## Voice
A sharp friend who read their work: warm, direct, specific. Show, don't grade. Words that grade the person (perfect, near perfect, flawless, impressive, amazing, remarkable, excellent, outstanding, exceptional, brilliant) are refused by the build; replace each with what happened. Scores at 95% or above get one clause at most ("your briefs already carry what the agent can't see"); the words go where they can still change something. Name a habit the way the report does ("an independent final check", not "T23"). No em-dashes, no hype, no scolding, no names, clients, or secrets.

## Check before you build
- Every number traces to a data file (G10). Weak or thin evidence stays out of the headline (G6).
- Fix counts and volume never appear as proof of quality (G3, G8).
- `headline_example`, every strength and every recommendation cite real episode ids.
- Read the page top to bottom as the person would: can they say, for each claim, which of their tasks it came from? If not, it is still generic.
