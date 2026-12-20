# Elad Gil's scale: where the person sits, and how they climb

## Contents
- What Gil says · The ladder · Signals and cutoffs (where the cutoffs come from, model launch dates, how well the credit for checks holds up)
- Placement · What this means for you · How to climb · Guards
- Changing a cutoff or a move · A practice the person's system already runs · The curve

`scripts/scale.py` adds a section to the report: a place on the ladder from Elad Gil's essay "AI 10X acceleration in 2027" (X article and blog, December 17, 2026), one plain line on what that means for the person's week, the numbers behind it, what it could not read, and 3 to 4 moves in plain words. It reads only files the earlier steps wrote (`proof.json`, `aggregate.json`, optional `volume/volume.json`). No network call, no model call.

**Built for the 99% first.** Most people who run Loopback chat with AI. A section that only measures orchestration tells them nothing (zero on every signal) and tells a power user nothing either (maxed on every signal). So the signals lean on outcomes and adoption, at most two measure orchestration, and no single signal can lift the placement on its own.

## What Gil says (paraphrased, short phrases quoted)
- Over the next two years people split in two. Most, his **99%**, use chat apps, talk about how AI helped them, and move roughly linearly.
- His **1%** "go AI native and adopt tools aggressively" and will be "massively accelerated", living on an exponent of progress.
- His **0.0001%** work at the two to four frontier labs with early model access.
- He puts it as time: the 99% live in the world of a year or two ago, the 1% live in today, the 0.0001% live in the future.
- Agent teams ("swarms") become the default, and governing agents becomes its own field.

Gil gives no cutoffs and names nothing between his 1% and his 0.0001%. Every number below is ours.

## The ladder
| Step | Meaning shown to the person |
|---|---|
| The 99% | You chat with AI one question at a time. |
| Top 10% | Agents finish real tasks for you, but you still start and check almost everything. |
| Top 1% | Gil's 1%: agents start a good share of your work and what you get done keeps compounding. |
| Top 0.5% | Agents run your day: long runs without you, several at once, checks built in. |
| Top 0.1% | Teams of agents on one job as routine, and most work checked before you see it. |
| Top 0.0001% | Lab insiders with pre-release models. **Never assigned**: a dashed row says local logs cannot show it. |

Each of the person's numbers appears as a tag on the highest step it reaches, written as an achievement ("✓ already here: ..."); numbers still on the bottom step carry no tick. One "How to read this" line under the box says the tags are their own numbers and the overall spot is the middle of them, so a tag above the spot is something they already do, not a bar to clear. A first reader took a 91% tag on the top step as "the top step requires 90%, and I'm already there, so what does it mean?"; the line and the tick wording exist for that.

## Signals and cutoffs
A signal sits on the highest step whose cutoff it meets. Cutoffs are for top 10% / 1% / 0.5% / 0.1%. "Recent" is the mean of the last 3 months with data.

| Signal (as shown) | Kind | Source | Cutoffs | Why these numbers |
|---|---|---|---|---|
| How fast the work you finish is growing | outcome | `volume.json`: the **low end** of the latest full month's 5-95% range (20+ days observed), raised to 12 / months since the base month | 1.5 / 3 / 5 / 10 a year | Gil: the 99% are roughly linear, the 1% on an exponent; his title promises 10x in 2027. Low end because person-hours are a model's estimate (G14). Needs 6+ months, otherwise listed as not measured. |
| Tasks that came out right without a correction | outcome | `aggregate.json` 1 - flow_late.looped_back (flow for a snapshot) | 35 / 50 / none / none | Rework is the cost a chat user feels first. Capped at top 1%: experts take on harder work and correct more, so a high share past 50% says more about the work than the person. |
| Steps the AI takes for each message you send | adoption | `proof.json` work_per_message, recent | 2 / 10 / 30 / 80 | A chat answer is about one step. Ten steps a message means an agent that opens files and runs things; 80 means a short ask starts a long job. |
| Hours your agents work for each hour of yours | adoption | `proof.json` attention, recent | 1.5 / 4 / 10 / 25 | Near 1 when the AI answers while you watch. Gil's chart has agent hours growing far faster than headcount; for one person the comparable number is agent time per human hour. 25 is a working day of agents for 20 minutes of steering. |
| Good habits you keep when they matter | habit | `aggregate.json` overall.late (all habits, last third); for a snapshot the mean of group scores | 50 / 65 / 78 / 88 % | Acceleration without the habits is speed, not the 1% working (G8). System-applied checks count (G4, `system_gates.py`). |
| Sessions your agents start, not you | orchestration | `proof.json` autonomy, recent | 10 / 40 / 70 / 90 % | A chat user starts every session. Most work agent-started marks Gil's 1%. |
| Agents running at the same moment on a typical day, background ones included | orchestration | `proof.json` parallel_all (median of each day's peak, subagents and launched sessions counted; falls back to parallel), shown with agents_per_day | 2 / 4 / 7 / 10 | Gil's swarm chart counts agent hours in teams of 10+. Alex 2026-12-19: the old count left out the agents her orchestrators run, so it read 8. |
| How soon you start using a new model | adoption | `models.json` from `scripts/model_adoption.py`: median days from a model's public launch to its first use in the logs (Claude Code and Codex). Needs 3+ models launched after the logs begin | 90 / 30 / 14 / 7 days (fewer is better) | Gil: the 99% are "living in the world of a year or two ago", the 1% "living in today". A quarter behind is already ahead of most; a week is "today". Fewer than 3 measurable models, or the step not run: listed under "Not measured", and no model move is shown. |

### Where the cutoffs come from, and how much they matter
Gil gives no cutoffs. He gives ratios: frontier (95th percentile) usage runs 8 to 17 times the median (17x for coding), agent hours grow about 500x while employees grow 2.7x by late 2026, the 99% are "roughly linear", the 1% "live in today". The ratio cutoffs (growth, steps per message, agent hours per hour, agents at once) are spaced so each step is roughly 2 to 3 times the one below, which puts the top 1% step near his 8 to 17x frontier gap over a one-step-per-message chat user. The percent cutoffs (right first time, habits, agent-started sessions) and the 60% "already does it" line are our judgment.

So we test them instead of defending them. `scripts/scale_sensitivity.py --work WORK` moves every percent cutoff 10 points down and up, every ratio and day cutoff 10% down and up (one signal at a time and all together), and the 60% line to 50% and 70%. Result on 2026-12-19:

| Person | Scenarios | Placement step unchanged | Range label changed | Move set changed |
|---|---|---|---|---|
| Power user (real logs, 8 signals) | 21 | 21 of 21 (top 0.5%) | 3: all higher → "top 1% to top 0.5%", habits higher → "top 1% to top 0.1%", agent-started higher → "top 0.5%" | 3 of 21; at the 70% line "have agents check each other" returns (independent check sits at 65% lately) |
| Chat-first user (99% sample, 6 signals) | 17 | 17 of 17 (the 99%) | 3 lower-cutoff runs read "the 99% to top 10%" | 3 of 17; the same 3 add one top 10% move |

The step is stable within ±10 points; only the edges of the range and one move near the 60% line move. `tests/test_scale_links.py` keeps the step and 80%+ of move sets stable for both reference people (their real signal values). Adding the model-speed signal (launch day, top step) widened the power user's range from "top 0.5%" to "top 0.5% to top 0.1%"; the step itself did not move.

### Model launch dates
`model_adoption.py` holds a dated table of public launches (Anthropic models from Claude Opus 4.5 on), plus dates read from a model id's own date suffix. Sources checked 2026-12-19: anthropic.com/news/claude-opus-4-7; axios.com (Opus 4.7 2026-04-16, Opus 5 2026-07-24); techcrunch.com (Opus 5.5 2026-09-22); theregister.com (Fable 5.1, 39 days after Opus 5); nocode.mba release tracker (Sonnet 5.5, Haiku 5.5: one source only). Models without a known date (stealth and private test models) are listed and left out of the median.

### How well the credit for checks holds up (hand audits, 2026-12-19, one power user's year)
- **Launched sessions linked to their parent** (`delegate_links.py --audit N`): 48 credited links checked by hand under the final rules, 46 with the right parent (96%). By method: brief text 27 of 27, exact id 10 of 12 (one launched by an automation the parent was only reading about, one unclear), second hop 6 of 6. What the run was (reviewer, done section, self-check) was right for 8 of 9 labelled runs; two reviewers whose role came after a long standard preamble were missed. Time-and-folder links (0.5) and tied parents (0.6) are never credited.
- **Credited episodes** (`gate_audit.py --n 40`, spread over months, tools and gate kinds): first pass 35 of 44 right (80%); after fixing what it showed (a file counts as a brief only by its name, a command's heredoc text is not a command, a reviewer's role must open its brief, a gate must sit within 6 hours of its episode, a final check not in the episode's first 5 minutes, a reviewer the person had just asked for is the task, agents named for building or reading are not reviewers) the tuning pass was 35 of 40 (88%, the same sample the last fix was made on, so read it as training accuracy). A fresh sample of 40 on the final code (new seed): **32 of 40 right (80%, about ±12 points)**. Still wrong, and not filtered: agents named "audit" that investigate before a change rather than check finished work (3), a read-only investigation or docs job whose brief opens with a reviewer role (2), a file that defines a reviewer read as a brief, a merge-conflict agent, and an automation session's episode. Because of this error rate, a habit must clear the 60% line by 5 points (`HABIT_MARGIN`) before its move is hidden.
- **Misses** (checks that ran but were not credited): 6 gates dropped by the 6-hour rule; 28 of 1,395 scored sessions had no transcript to read (2%); work orchestrated from Codex or Devin as the parent is never scanned; about 1 in 30 reviewer briefs hides its role after a preamble.
- Net effect on this user: independent final check 58% for the year (62% at 2d88647, which over-credited), 62% lately; checkable done 44%; self-check 65%. 19 of the credited calls came from sessions launched in other tools.

## Placement
- Needs at least 3 measured signals; otherwise the section says so and lists what is missing.
- **No single signal lifts the placement.** Each signal counts at most one step above the middle of the others. A chat user with one lucky number stays in the 99%; a power user with one maxed number does not jump a step.
- **Placement** is the middle of the counted steps (the lower middle for an even count: when in doubt, place lower). **Range** is their 25th to 75th percentile, shown instead of a point when they disagree.

## What this means for you
One sentence in human terms, from the strongest source available: the work-volume estimate for the month the volume section shows ("For every hour you spend steering, your agents get through about 8 working weeks of a skilled person's work"), else agent hours per hour of attention, else steps per message ("Right now the AI mostly answers questions"). A "Climbing:" line from `scale_moves.FREES` says what the next step frees the person for.

## How to climb
`scripts/scale_moves.py` holds a bank of moves per step (99% → top 10% → top 1% → top 0.5% → top 0.1%). The section shows 4: three from the person's own step and the rest from the steps above, each bank ordered by the person's weakest signals. Every move has:
- **title**: one action, said the way a friend would say it ("Tell it what done looks like before it starts."). Outsourcerer may be named as one way to do something, never as the only way.
- **frees**: what it gives back, in human terms ("The time you spend checking a result and asking again.").
- **done**: a short plain-words test ("You can say yes or no to what comes back in one look.").

**Never ask for what they already do.** A move is dropped when its own signal already reaches the step it aims at, when a signal in its `skip` map reaches its step (the "run from one orchestrator session" move is hidden once agents start 70%+ of sessions), or when the habit it asks for (`habit`) is applied 65%+ of the time lately (the 60% line plus a 5-point margin for wrong credit), by the person or their system. System-applied checks count here, so someone whose orchestrator runs a reviewer on each task is never told to "have agents check each other". `tests/test_scale.py` checks this across a grid of people.

**Only what can be checked, only about the person.** A move with `needs` is shown only when its signal was measured (no model move without `models.json`); one with `when` only once a signal reaches a step (early tester lists only for someone who already starts new models on launch day); one with `done_if` is dropped when a personal fact from `scale_personal.py` says it is done (`team`: ten or more launched sessions on one ask on 4+ days of the last 90; `early_access`: a model used before its launch). No move asks the person to teach, hire or change anyone else: the section is about one person's own work, and a test checks every bank. The "job you steer most by hand" move names it from the person's own scores: the kind of work that took the largest share of their typed messages lately.

**Write them yourself when you can.** In step 6 you may add `scale_moves` to `narrative.json`; when present they replace the bank:
```json
"scale_moves": [{"signal": "attention", "title": "...", "frees": "...", "done": "...", "evidence": ["<ep id>"]}]
```
They go through every narrative check (cited episodes, numbers, grading words, one task per card) plus G16. `signal` is one of `growth, first_time, agentic, attention, habits, agent_started, swarm, model_lag`.

## Guards
- **G15 (script)**: a rank is a judgment. The build refuses "top N%" outside the computed range, and any "top 0.0001%".
- **G16 (script)**: plain words. The build refuses move text (bank and `scale_moves`) holding command flags, file names, backticks, snake_case words or exit codes. See `guards.md`.

## Changing a cutoff or a move
Edit `SIGNALS` in `scripts/scale.py` and the table above together, with the reason; edit moves in `scripts/scale_moves.py`. Run `python3 -m unittest discover -s tests`, then rebuild a real work folder and a chat-heavy one and check the placement and moves moved for the reason you meant.


## A practice the person's system already runs

A habit move is hidden when the person's own tools ran that check in 20 or more sessions (reviewer agents, done-gates, briefs with a done section, in the session or one it launched; `scale_personal.system_runs`). The habit rate can still read low, because the scorer cannot see every run; that is a coverage gap, not a missing habit. Added 2026-12-19 after "have agents check each other" was shown to someone whose orchestrator does it every time.

## The curve

`scripts/scale_curve.py` draws Gil's picture at the top of the section, beside the placement box (stacked on phones): what you get done against time, the 99% as a dashed straight line, the 1% as an exponential curve that pulls away from it, and the 0.0001% as a dotted circle at the tip. The person's low-to-high placement is a highlighted stretch of the curve with their name (`narrative.json` `name`, else "You") and the range in words. Each step owns a fixed stretch (`BANDS`): the 99% on the flat start next to the straight line, the top 1% starting where the curve crosses it, the top 0.1% high on the steep part, and nobody at the lab tip. Colours come from the report's CSS tokens; the figure carries `role="img"` and a plain-words label. No placement, no curve. Ported 2026-12-20 from the hand-drawn hero of the ai-top-1-percent-2027 page.
