# Elad Gil's scale: where the person sits, and how they climb

`scripts/scale.py` adds a section to the report: a placement on the ladder from Elad Gil's essay "AI 10X acceleration in 2027" (X article and blog, December 17, 2026), the signals behind it, the signals it could not read, and 3 to 5 moves aimed at the weakest signals. It reads only files the earlier steps already wrote (`proof.json`, `aggregate.json`, `stats.json`, `meta.json`, optional `volume/volume.json`). It makes no network call and no model call.

## What Gil says (paraphrased, short phrases quoted)
- Over the next two years people split in two. Most, his **99%**, use chat apps, talk about how AI helped them, and move roughly linearly.
- His **1%** "go AI native and adopt tools aggressively" and will be "massively accelerated", living on an exponent of progress.
- His **0.0001%** work at the two to four frontier labs with early model access, and see results before anyone else.
- He puts it as time: the 99% live in the world of a year or two ago, the 1% live in today, the 0.0001% live in the future.
- Agent teams ("swarms") become the default: from one agent to departments of agents you spin up and down.
- Supporting charts he shows: frontier workers (95th percentile) send 17x the median's coding messages and 11x the writing messages (OpenAI enterprise data); agent hours grew about 500x against 2.7x for employees, with agent hours in teams of 10+ up 330x.
- Governing agents becomes its own field.

Gil gives no cutoffs. He names three groups, and nothing between his 1% and his 0.0001%. Every number below is ours.

## The ladder
| Step | Meaning |
|---|---|
| The 99% | Chat apps, one question at a time. |
| Top 10% | Agents do real work past chat, but the person still starts almost everything. Roughly Gil's 95th-percentile "frontier worker" band. |
| Top 1% | Gil's 1%: agents start most work, several tools in use, output compounding. |
| Top 0.5% | Agents run the day: long unattended runs, many sessions at once, checks in the system. |
| Top 0.1% | Teams of 10+ agents on one job as routine, nearly everything system-started, most work checked by someone else. |
| Top 0.0001% | Lab insiders with pre-release models. **Never assigned.** Local logs cannot show early model access, so the section says so in a dashed row. |

## Signals and cutoffs
A signal sits on the highest step whose cutoff it meets. Cutoffs are for top 10% / 1% / 0.5% / 0.1%.

| Signal | Source | Cutoffs | Why these numbers |
|---|---|---|---|
| Sessions your agents started (%) | `proof.json` autonomy, mean of the last 3 months with data | 10 / 40 / 70 / 90 | A chat user starts every session (0%). Gil's 1% hand work to agents, so "most work agent-started" (over 40%, approaching half) marks it. 90% means the person mostly reviews what their system began. |
| Agent hours per hour of attention | `proof.json` attention, last-3-month mean | 2 / 5 / 10 / 25 | A chat answer takes about as long as reading it (ratio near 1). Gil's chart has agent hours growing roughly 185 times faster than headcount (500x against 2.7x); for one person the comparable number is agent time per human hour. 25 is a working day of agents for every 20 minutes of steering. |
| Work volume growth, as a yearly pace | `volume.json` x_base_per_day of the latest full month (20+ days observed), **low end** of its 5-95% range, raised to 12 / months since the base month | 1.5 / 3 / 5 / 10 | Gil: the 99% are roughly linear, the 1% on an exponent; his title promises 10x in 2027, so 10x a year is the top step. The low end is used because person-hours are a model's estimate (G14). Needs 6+ months after the base month, otherwise missing. |
| Agent tools in real use | `stats.json` tool counts, tools with 10+ sessions in the last 3 months | 2 / 3 / 4 / none | "Adopt tools aggressively." More tools stops meaning acceleration past four, so this signal cannot lift anyone above top 0.5%. Tools listed in `meta.json` `delegate_tools` are marked as driven through agents. |
| Sessions running at once, typical day | `proof.json` parallel (median of each day's peak), median of the last 3 months | 2 / 4 / 7 / 10 | Gil's swarm chart counts agent hours in teams of 10 or more, so 10 at once is the top step. |
| Tasks that handed work to other agents (%) | `aggregate.json` flow_late.orchestrated (flow when a snapshot) | 5 / 15 / 30 / 50 | Team-shaped work. Half of all tasks split across agents is department-of-agents work. |
| Finished jobs checked by someone else (%) | `aggregate.json` flow_late.independent_check (habit T23) | 20 / 50 / 70 / 85 | Not in Gil's list, on purpose. Volume is not quality (G8): acceleration with half the output unchecked is speed, not the 1% working. Gil's point that governing agents becomes its own field is the hook. |
| Days to adopt a new model | not recorded | none | Gil's "the 1% live in today" is partly this. `collect.py` does not yet record which model each session ran, so the section always lists it as missing. Adding a per-session `model` field to `sessions.jsonl` is the next step. |

## Placement
- Needs at least 3 measured signals; otherwise the section says it cannot place the person and lists what is missing.
- **Placement** is the middle of the signals' steps (the lower middle for an even count: when in doubt, place lower).
- **Range** covers the middle half of the signals (25th to 75th percentile of their steps). When they disagree, the headline shows the range, never a point.
- The section names the highest and lowest signals, shows every signal with its number, step and plain source line, and lists missing signals with the reason.

## Climb moves
Up to 4 moves, from the signals furthest from their next cutoff (lowest step first, then the smallest share of the next cutoff reached). A signal at the top step, or capped (tools), gets no move. If the person's next moves in `narrative.json` already include habit T23, the independent-check signal gets a pointer to that move instead of a second card.

Each move follows `coaching.md`: it opens with where the gap showed in their data (the month and the number), gives one imperative action, and ends with a done-test the next Loopback run can check (the next step's cutoff).

**Better: write them yourself.** The data-only moves can name a month but not a task. In step 6, you may add `scale_moves` to `narrative.json`; when present they replace the generated cards:
```json
"scale_moves": [{"signal": "team", "title": "...", "why": "Open with the task where the gap showed...", "try": "...", "done": "...", "evidence": ["<ep id>"]}]
```
They go through every narrative check: cited episodes, quotes, numbers (the scale's own values count as data), grading words, one task per card. `signal` is one of `agent_started, attention, acceleration, harnesses, swarm, team, verification`.

## Guard G15 (script)
A rank is a judgment, not a measurement. The build refuses narrative text that says "top N%" outside the computed range, and any "top 0.0001%", which local logs cannot show. See `guards.md`.

## Changing a cutoff
Edit `SIGNALS` in `scripts/scale.py` and this table together, with the reason. Re-run the build on a real work folder and check that the placement moved for the reason you meant.
