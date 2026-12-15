# Coaching playbook: one move per habit

Use this to write the recommendations in `narrative.json`. Pick 3 to 5 habits from `aggregate.json` growth areas (and one strength worth scaling, if any). For each, take the move that matches the person's level and role, then make it theirs: tie it to a task from their own episodes ("in the onboarding-email task you..."). A recommendation they could have read in any blog post failed.

Level: **new** = mostly single chats, few saved instructions, no delegation. **pro** = orchestrators, saved skills or rules, subagents, review loops. Rewrite in plain words for new users; skip basics for pros.

## Contents
Intent · Context · Discovery · Orchestration · Steering · Verification

## Intent
- **T01 Clear intent.** New: open with the result you want and how you'll know it worked ("a 120-word reply that gets a yes to a call"). Pro: put the observable target in the first line of every brief your orchestrator writes.
- **T02 Problem level.** New: say the problem before the fix you have in mind; let the agent propose. Pro: when evidence contradicts your fix, say "drop my idea, what does the data say?"
- **T05 Stated limits.** New: add one line of "don't touch" (tone, files, numbers). Pro: keep a standing list of forbidden actions in your rules file, plus one reversibility line per risky task.

## Context
- **T03 What the agent can see.** New: a new chat knows nothing; paste or point at what it needs. Pro: every subagent brief restates what it cannot inherit.
- **T04 Real sources.** Point at the actual file, doc, or link instead of describing it from memory.
- **T09 Evidence at the right moment.** Paste the error, screenshot, or number at the moment of the decision, not after three guesses.
- **T10 Context in stages.** Give what this step needs now; hold the rest for the step that uses it.
- **T11 Lean context.** Start fresh sessions for new topics; long threads get worse as they fill.
- **T12 Decisions that last.** New: end long tasks with "save what we decided and why" into a doc or project instructions. Pro: turn repeated corrections into a rule or memory file the same day.

## Discovery
- **T07 Understand first.** Ask "why is this happening?" and get it reproduced or explained before any fix. Non-dev: ask what the data says before rewriting.
- **T13 Look before editing.** New: ask the agent to read the current version and summarise it before changing it. Pro: make "inspect, then edit" a rule in your instructions file.
- **T08 Real cause.** When a fix "worked", ask what proves the cause; reject patches that only hide the symptom.

## Orchestration
- **T14 Tools ready.** Connect the tools and access a task needs before starting, scoped to that task.
- **T15 What to delegate.** Hand off work that is separable, long, or specialised; keep judgement calls yourself. New: try one parallel research task.
- **T16 Checkable pieces.** Split big work so each piece has its own "done".
- **T17 Briefs that stand alone.** A brief carries the goal, the context it can't inherit, limits, done-criteria, format, and when to stop. Keep a template.
- **T19 No collisions.** One owner per file or doc; separate worktrees or copies for parallel agents.
- **T20 One decision.** When several returns disagree, decide explicitly and record why.

## Steering
- **T18 Who decides.** Write down what the agent may do alone and what needs your yes (sending, deleting, spending).
- **T21 Specific corrections.** Say expected vs actual, with the evidence: "the total should be 1,240, it shows 1,420, from the March sheet". A bare "no" costs a round.
- **T22 Trust that fits the risk.** Let low-risk work run; check high-risk work closely. Pro: write the risk tiers into your rules.
- **T24 Learn from failures.** After a repeat mistake, change something lasting: a rule, a check, a template. Restart fresh when a thread degrades.

## Verification
- **T06 Checkable done.** New: before starting, write how you'll check the result (a checklist, an example of good). Pro: pre-register pass/fail criteria for releases.
- **T25 Self-check.** Give the agent a way to check its own work: tests it runs, a rubric, two good examples, "review your draft against the brief before showing me".
- **T23 Independent check.** The final check comes from someone who didn't build it: another model, a review agent, a teammate, a test suite.
- **T26 Evals that last.** Save the checks you run often and re-run them on every change, so a slip shows up. Pro: keep a small set of real past tasks with known-good answers and re-run them after every change to your setup.

## Writing the recommendation
Fields in `narrative.json` `recs`: `habit` (id), `title` (the move, as an action), `why` (open with the task where the gap showed, read through `aggregate.py --show`, then the pattern it belongs to; one or two sentences, numbers only from the data files), `try` (one concrete step for next week), `evidence` (1 to 3 episode ids from the scores), `level` (`new` or `pro`). Kind and direct; name the cost of the habit, never scold.
