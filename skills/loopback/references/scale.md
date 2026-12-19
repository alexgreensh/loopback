# Elad Gil's scale: where the person sits, and how they climb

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
| Agents working at once on a typical day | orchestration | `proof.json` parallel (median of each day's peak), median of recent months | 2 / 4 / 7 / 10 | Gil's swarm chart counts agent hours in teams of 10+. |
| How fast you move to a new model | adoption | not recorded | none | Gil's "the 1% live in today" is partly this. `collect.py` does not record each session's model yet, so it is always listed under "Not measured". |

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

**Never ask for what they already do.** A move is dropped when its own signal already reaches the step it aims at, when a signal in its `skip` map reaches its step (the "run from one orchestrator session" move is hidden once agents start 70%+ of sessions), or when the habit it asks for (`habit`) is applied 60%+ of the time lately, by the person or their system. System-applied checks count here, so someone whose orchestrator runs a reviewer on each task is never told to "have agents check each other". `tests/test_scale.py` checks this across a grid of people.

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
