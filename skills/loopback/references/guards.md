# Guards: numbers that look good and lie

Every guard here comes from a real review where a flattering number turned out false. `build_report.py` enforces the ones marked **[script]**; you enforce the rest before writing recommendations.

## G1 Labels drift, so hand-check them [script]
Any count built from labels (commit titles starting with "fix", phrases like "that's wrong") measures how people wrote, and writing style changes over a year. In one real review, agents titled every tweak "fix:" in May and wrote plain English by October, so "fixes fell from half to 1 in 8" was false; a hand read of 100 commits a month showed fixes flat at about half.
`proof.py` writes `handcheck/<metric>.jsonl` (up to 50 random items per period). Read every item, set `"ok": true|false` on each line (is it really what the label claims?), then run `proof.py --apply-handcheck`. The report refuses a label-based metric whose hand-check is missing, and drops it when fewer than 80% of items are confirmed in any period. Say in "How we counted" what was dropped and why.

## G2 Separate work from padding [script]
Reports, logs, version bumps, docs-only and chore commits inflate totals. `proof.py` counts them apart (`padding`) and every rate uses work items only. If padding exceeds 15% of a period, the report says so beside the number.

## G3 Quality is bugs that escaped, not fixes made
More fixes can mean more work caught early (a review loop working), so fix counts say nothing about quality. Prefer: failed automated checks on the main branch, outside bug reports per use, reverts, fixes that shipped with a test, revision rounds per deliverable.

## G4 Credit the system, and look across sessions [script + judge]
A check done by the person's review agent, test suite, or saved rule is the person's work. Scoring only their typed messages under-scores exactly the people who built systems: a first test run scored a heavy torture-room user at 28% on independent checks because the judge saw one session at a time, never their instruction files, and never the review run in the next session. `collect.py` now writes `system.md` (instruction files, rules, skills, hooks, memory) and lists checks run on the same project in other sessions under each packet session. The scorer credits them with `via` and names the evidence (habits.md rules 1 and 8); you check every `via` credit in the spot-check, because this is also the easiest place to flatter.

## G5 One window, weakest month shown [script]
Every chart and claim in the report uses the same window. Each proof plate prints its weakest period, and a trend claim needs the change to hold from the first third of the window to the last third, not between two hand-picked months.

## G6 Small samples make no trends [script]
A period with fewer than 8 eligible episodes for a habit shows "too few to say". A habit eligible in fewer than 5 episodes overall is listed as "not enough evidence", never as a weakness.

## G7 The judge can flatter, so spot-check it
After scoring, open 5 random episodes (`aggregate.py --spotcheck 5` lists them), read the packet, and re-judge 3 habits each yourself. Also check the core habits the scorer left out: an eligible one that was omitted counts as a disagreement, because omission is how a judge flatters (a first test run scored Discovery at 100% this way). Record agreement in `work/spotcheck.json` as `{"checked": 15, "agreed": N, "notes": [...]}`. Under 12 of 15: rescore that batch with a note on what the scorer got wrong, then check again. The report prints the agreement.

## G8 Volume is not quality
Commits, messages, changes landed on main, PRs merged, tokens, and session counts are volume. They can appear as context ("you ran 1,400 sessions"), never as proof that work got better. PR merge rates mostly show how PRs are managed.

## G9 Agent misses are not the person's misses
An agent that ignored a stated rule is an agent failure. The person repeating the rule is the habit working (habits.md rule 3).

## G10 No claim without its query
Every number in the report traces to a field in `work/proof.json` or `work/aggregate.json`. If you write a number into recommendations or the headline, it must be one of those.

## G11 Not everything in the logs is the person [script]
Sessions a test suite or benchmark started (temp folders) are left out entirely; one test run had thousands of them, which made "automation" spike. Plain model calls are left out the same way, counted for no one: graders and benchmark judges, rubric evals, pings ("Reply with OK only"), CLI probes, memory-indexing calls, and one short question rerun headless 5+ times word for word (an eval set). Counted as agent work, they lifted one person's October from a hand-checked 91% to 95%; the rules were then scored against those hand labels and agree on 91% of sessions. Sessions opened by a template (a scheduler, an orchestrator typing into a terminal; any opening shared by 5+ sessions) look interactive in the logs but are the person's system: they count toward autonomy, never toward "messages you typed" or the correction rate, and they are not sampled for scoring. Counting them as typing once made autonomy look like it fell all year when it rose to 4 in 5 sessions. The same goes for an orchestrator's brief to a delegate ("You are the reviewer...", "Read briefs/x.md and do the whole task"), even when the opening is unique: one review counted thousands of these as typing in Droid, Codex and agy until they were caught. The exception is a bot relaying the person's own message ("New message from X via WhatsApp"): the person started that session, so it counts as theirs, messages included. Counting relays as automation hid 777 of one person's sessions. A tool the person only drives through other agents goes in `--delegate-tools`.

## G12 Scorers garble session ids [script]
In a real full run about 1 in 4 scorers typed session ids from memory: a short prefix, or a real id with one segment swapped. `aggregate.py` repairs only what maps to exactly one packet session (a unique 6+ char prefix, or a 24+ char id whose first or last 12 chars match one header with no episode yet) and quarantines the rest in `quarantine-bad-ids.jsonl`; it never guesses. Packet sessions left without an episode land in `packets/unscored-ids.txt` and get re-scored through `packets/batch-unscored.md` (`aggregate.py --unscored-packet`).

## G13 A lenient scorer hides misses as "not visible" [script]
The trap: a scorer marks end-of-job checks n/a ("no check shown") instead of missed, and the report comes back near 100%. Scored on the same 24 sessions, a careful scorer found 18 misses of an independent final check in 27 chances; a lenient one judged 6 and found none. `aggregate.py` checks the scorer's process, not its verdicts, so the line holds for any model: in change work the six core habits must be judged (95%), no more than 35% of end-of-job calls may be n/a, and no more than 10% may be n/a with a reason that describes a miss (a careful scorer's worst batch ran 9.5%, the lenient one 18%). A packet past any line is rescored before the build will run.

## G14 Person-time is an estimate, and a few sessions carry it
Work volume (`volume.py`) is a model's guess at how long a person without AI would need, so it can drift with the model and with how much of a session the log shows. It is also heavy-tailed: one 2-week session can outweigh a hundred small ones, so a light random sample swings a month by luck (a 4-per-month rehearsal put April below February). The script samples by session size, takes the median of five independent readings, and prints a 5-95% bootstrap range per month. Quote the range with any multiple, never the point alone, and spot-check the 10 largest estimates against their sessions before a number goes in a headline. Like every volume count (G8), it never proves the work got better.

## G15 A rank is a judgment, not a measurement [script]
Placing someone on Elad Gil's scale (`scale.py`, `references/scale.md`) turns a handful of measured signals into a rung like "top 0.5%". The rung sounds like a survey percentile and reads as a grade, so it is the easiest number in the report to over-claim. Gil gives no cutoffs below his 1%; ours are judgment calls. The section therefore shows a range whenever the signals disagree, lists every signal behind it and every signal it could not read, and never assigns his 0.0001%, which means lab insiders with pre-release models and cannot be seen in local logs. The build refuses narrative text that says "top N%" outside the computed range, or "top 0.0001%" at all.
