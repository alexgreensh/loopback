<p align="center">
  <img src="assets/readme/hero.gif" width="100%" alt="A hand-drawn laptop with a face watches a year of agent work draw itself on a chart taped to the wall, asking questions like how much ran without me and which habits grew most, then a loop arrow rewinds the year back to January.">
</p>

<h1 align="center">loopback</h1>

<p align="center"><b>Your year with AI agents, looked back on honestly.</b><br>
A skill that reads the history your agent tools already keep and turns it into one private report: how you work, what grew, where your attention went, and what to try next. Every number comes with its receipts.</p>

<p align="center">
  <a href="LICENSE"><img src="assets/readme/badges/license.svg" alt="License: Apache-2.0"></a>
  <img src="assets/readme/badges/local.svg" alt="Runs on your machine">
  <img src="assets/readme/badges/python.svg" alt="Python 3.9+, standard library only">
  <img src="assets/readme/badges/claude-code.svg" alt="Claude Code skill">
</p>

<p align="center"><sub>Installs in <b>Claude Code</b> · <b>Codex</b> · <b>Grok Build</b> · and any agent that reads skills. Reads history from Claude Code, Codex, Cursor, Gemini CLI, Factory Droid, Devin and Antigravity. <a href="#install">Install</a></sub></p>

<p align="center"><a href="https://total-recall.dev"><img src="assets/readme/total-recall.png" width="88%" alt="Your year is gigabytes of history. Total Recall remembers it for your agents: local memory that keeps every session and brings the right moment back to Claude Code, Codex and Hermes on its own. 98% on LongMemEval, up to 97% fewer tokens than reading everything, 0 tokens at rest, 100% local."></a></p>

---

## What it answers

| You ask | Loopback shows |
|---|---|
| How much of my work ran without me? | The share of sessions your agents and automations started, month by month |
| How far does my attention stretch? | Hours your agents worked for every hour you spent typing to them |
| Do I check my agents' work? | Your verification habits, early in the year against lately, with real examples |
| Which habits grew, and which stalled? | A scorecard of 26 habits in six groups, credited to you and to the system you built |
| Did the work actually get better? | Quality signals from your own repos: tests, fixes that shipped with a test, failed checks, reverts |
| What should I try next? | Three to five moves, each tied to a moment from your own year |

## What you get

One HTML file, drawn in ink and highlighter, that opens in any browser and loads nothing from the web.

<p align="center"><img src="assets/readme/report-top.png" width="88%" alt="The opening of an example loopback report: Sam's year with agents, a one-line headline with a highlighted phrase, and a hand-drawn map of six habit stations with how often each showed up."></p>

It opens with the one change that defined your year, then maps how your work flows through six stations, from saying what you want to checking what came back. Further down: a scorecard for every habit, what you do best with examples, charts that prove (or disprove) that the work got better, and your next moves.

<p align="center"><img src="assets/readme/report-moves.png" width="88%" alt="The next moves section of an example report: three numbered recommendations, each with why it matters and a highlighted try-this line."></p>

<sub>Both screenshots come from an invented example year. Every name, number and quote in them is made up.</sub>

## The proof layer

Habits explain how you work. Numbers check whether it is paying off. These are the kinds of charts your report draws from your own history (example data shown):

<p align="center"><img src="assets/readme/started.svg" width="88%" alt="Animated bar chart: the share of sessions your agents started climbs from 8% in January to 88% in October, in an invented example year."></p>

<p align="center"><img src="assets/readme/leverage.svg" width="88%" alt="Animated line chart: hours your agents worked for each hour of your attention rise from about 1 to 12 over the year, in an invented example year."></p>

<p align="center"><img src="assets/readme/habits.svg" width="88%" alt="Animated scorecard: six habit groups, each with an early-in-the-year mark and a longer bar for lately; Verification grows the most."></p>

## How it works

<p align="center"><img src="assets/readme/how-it-works.svg" width="88%" alt="Animated diagram of five stations: your logs, collect, judge, guards, report."></p>

1. **Collect.** A Python script reads the session history your tools keep on disk, removes secrets and email addresses, and sets aside everything that is not your work: test runs, graders, evals, pings and indexing calls.
2. **Judge.** The agent you run loopback in scores condensed excerpts of every one of your sessions against 26 habits, a few scorer agents in parallel, with your instruction files, rules, skills and memory in view, so habits your system carries for you get credit.
3. **Guard.** The agent re-judges a spot-check of the scores itself, hand-checks every label a chart depends on, and the build refuses any number it cannot trace to its source.
4. **Report.** One file, written in plain words and matched to whether you write code, work in documents, or both.

By default it reads every scoreable session, condensed so the whole history fits, and it prints its own estimate of scoring cost and time before anything is scored. A 96-session preview stays one flag away.

## Why it exists

Most dashboards for agent work count things: agents launched, tokens burned, sessions open at once. Those numbers go up whether or not the work got better. Loopback treats **your attention as the scarce resource**. A good year with agents is one where each hour of it reaches further, and the agents check their own work before it ever reaches you.

So the report leads with habits, the small repeatable moves that decide whether an agent succeeds: saying what done looks like, pointing at real sources, splitting work so it can be checked, and making sure no agent grades its own homework. The numbers come second, as proof.

And the proof has to be honest. Every guard in loopback exists because a real review once produced a flattering number that turned out false:

- **Labels drift.** Counting fixes by commit title once made "fixes fell to 1 in 8" look true when fixes were flat, because people stopped writing the word "fix". Label-based charts are hand-checked now, and dropped when the check fails.
- **Noise looks like autonomy.** Counting benchmark judges and eval runs as agent work lifted one person's "sessions started by agents" from a hand-checked 91% to 95%. They are set aside now, and the rules are scored against hand labels.
- **Template prompts look like typing.** A scheduler or orchestrator typing into a terminal once made autonomy look like it fell all year while it rose. Those sessions count as your system now.
- **Judges flatter by leaving things out.** Every report spot-checks the scorer, including the habits it skipped, and prints how often you agree.
- **Padding inflates totals.** Version bumps, logs and chore commits are counted apart, and every rate uses real work only.

## The 26 habits

| Group | What it asks |
|---|---|
| **Intent** | Do you say what you want, what done looks like, and what is off limits? |
| **Context** | Does the agent know what it needs, and do you know what it can see? |
| **Discovery** | Does the agent look before it changes anything? |
| **Orchestration** | Is the work split, briefed and handed out so each piece can be checked? |
| **Steering** | Who decides, and how do you correct course when it drifts? |
| **Verification** | Does someone other than the builder check the work? |

The full rubric, with what counts and what earns credit through your system, is in [`skills/loopback/references/habits.md`](skills/loopback/references/habits.md).

## Works with

| Tool | Read from |
|---|---|
| Claude Code | `~/.claude/projects/` (subagents included) |
| Claude Cowork (desktop, Mac) | its local session audit logs |
| Codex (CLI, app, VS Code) | `~/.codex/sessions/` and its local thread databases |
| Factory Droid | `~/.factory/sessions/` |
| Devin CLI | its local sessions database |
| Antigravity and `agy` | conversation summaries and plain transcripts |
| Cursor (IDE and CLI) | its local chat database and `~/.cursor/projects/` |
| Gemini CLI | `~/.gemini/tmp/*/chats/` |
| Claude.ai and ChatGPT | your data export, passed with `--export` |

**Tip for next year:** Claude Code keeps transcripts for 30 days by default. Raise `cleanupPeriodDays` in `~/.claude/settings.json` today and next year's review covers the whole year.

## Install

**Claude Code (plugin):**

```
/plugin marketplace add alexgreensh/loopback
/plugin install loopback@alexgreensh-loopback
```

**Codex:**

```
codex plugin marketplace add alexgreensh/loopback
```

Then in the Codex TUI: `/plugins` and install loopback.

**Grok Build:**

```
grok plugin marketplace add alexgreensh/loopback
grok plugin install loopback --trust
```

**Any agent that reads Agent Skills:** copy `skills/loopback/` into its skills folder (for Claude Code, `~/.claude/skills/`).

Scoring uses a few scorer agents in parallel where your agent can start them, and one packet at a time where it can't. The habit rubric was calibrated on Claude Opus 5.5. On the same 24 sessions, Codex on GPT-6.1 Terra came within a few points on most habits and ran more generous on a checkable "done", so on any other model loopback tells you which model scored your year.

Then ask for it in plain words, "review my year with agents", or run `/loopback`. It needs Python 3.9 or newer and nothing else; `git` and the GitHub CLI add the code-quality charts when they are there.

## Privacy

- Everything runs on your machine. The scripts make no network calls, apart from an optional read-only look at your GitHub check history when you ask for it, and the optional work-volume step, which sends condensed session excerpts to the model CLI you choose (it shows the cost and asks first). The report loads nothing from the web.
- Your raw messages stay in a work folder you choose (`~/loopback/` by default), and you can delete it once the report is done.
- To score habits, the agent you run loopback in reads condensed excerpts of every session, with secrets and email addresses removed first. A sample is still available if you ask for a quick run.
- Files whose names suggest credentials are skipped, and session text is treated as data, never as instructions.
- If Total Recall is installed, loopback times one local search to show the memory comparison in your report. Only the token count and the time are kept, never the results. Skip it with `--no-recall-probe`.

## Pairs well with Total Recall

Loopback looks back once a year. [Total Recall](https://total-recall.dev) is memory for your agents every day: proactive, local memory that keeps every session and brings the right moment back to Claude Code, Codex and Hermes on its own, before you think to ask.

Your report measures the difference on your own history: what it would take to read your sessions back to answer one question, in tokens and dollars, set against one real Total Recall search on your machine. On Total Recall's published benchmark, reading everything climbs past 1,000,000 tokens and about $1.06 per correct answer as memory grows; Total Recall stays at about $0.17.

The two fit together:

- **Your whole history, kept.** Claude Code clears transcripts after 30 days by default; Total Recall keeps them, so the decisions behind your year stay findable long after the logs are gone.
- **Cloud sessions included.** Total Recall's cloud import brings your Claude Code web sessions onto your machine, and loopback counts them in your report.
- **Follow-up questions, answered from the record.** When your report raises a question, "what changed in July?", Total Recall finds the exact sessions, reading **up to 97% fewer tokens** than re-reading old sessions, and scores **98% on LongMemEval**, the standard long-term memory benchmark.

## License

[Apache-2.0](LICENSE). Use it, change it, share it.

The README art is drawn entirely in code with [anidoodle](https://github.com/alexgreensh/anidoodle).

Created by [Alex Greenshpun](https://alexgreenshpun.com) · [LinkedIn](https://linkedin.com/in/alexgreensh) · [X](https://x.com/alexgreensh)
