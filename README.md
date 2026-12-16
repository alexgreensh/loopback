<p align="center">
  <img src="assets/readme/hero.gif" width="100%" alt="A hand-drawn laptop with a face watches a year of agent work draw itself on a chart taped to the wall, asking questions like how much ran without me and which habits grew most, then a loop arrow rewinds the year back to January.">
</p>

<h1 align="center">loopback</h1>

<p align="center"><b>You spent the last year working with AI agents. The receipts are already sitting on your laptop.</b><br>
Loopback reads the session history your tools quietly saved and turns it into one private, honest report on how you worked, what got better, and what to try next.</p>

<p align="center">
  <a href="LICENSE"><img src="assets/readme/badges/license.svg" alt="License: Apache-2.0"></a>
  <img src="assets/readme/badges/local.svg" alt="Runs on your machine">
  <img src="assets/readme/badges/python.svg" alt="Python 3.9+, standard library only">
  <img src="assets/readme/badges/claude-code.svg" alt="Claude Code skill">
</p>

<p align="center"><sub>Installs in <b>Claude Code</b> · <b>Codex</b> · <b>Grok Build</b> · and any agent that reads skills. Reads history from Claude Code, Codex, Cursor, Gemini CLI, Factory Droid, Devin and Antigravity. <a href="#install">Install</a></sub></p>

---

## One private report, drawn from your actual year

Whether you write code, run research, draft strategy memos, or bounce between all three, Loopback turns your local logs into one standalone HTML file in ink and highlighter. It opens in any browser and loads nothing from the web.

<p align="center"><img src="assets/readme/report-top.png" width="88%" alt="The opening of an example loopback report: Sam's year with agents, a one-line headline with a highlighted phrase, and a hand-drawn map of six habit stations with how often each showed up."></p>

The report opens with the one shift that defined your year, then maps how your work moves across six stations, from saying what you want to checking what came back. Further down you get a scorecard for all 26 habits (crediting both you and the rules or skills you built), real moments showing what you do best, and three to five next moves, each tied to a specific moment from your own year.

<p align="center"><img src="assets/readme/report-moves.png" width="88%" alt="The next moves section of an example report: three numbered recommendations, each with why it matters and a highlighted try-this line."></p>

<sub>Both screenshots come from an invented example year. Every name, number and quote in them is made up.</sub>

### The numbers behind the habits

Habits explain how you work, while the charts test whether it is paying off. From your own history, Loopback tracks the share of sessions your agents and automations started month by month, how many hours they worked for every hour you spent typing to them, and how your verification habits held up early in the year against lately. If you write code, it also pulls quality signals from your own repos: tests, fixes that shipped with a test, failed checks, and reverts.

Loopback can also estimate how much work got done in person-time, month by month: how long a skilled person working without AI would need for what your agents delivered. Research, writing, and analysis count on equal footing with code. A model you choose estimates those hours from condensed logs rather than running a stopwatch, and it shows the expected cost and asks for your go-ahead before spending anything.

These are the kinds of charts your report draws from your own history (example data shown):

<p align="center"><img src="assets/readme/started.svg" width="88%" alt="Animated bar chart: the share of sessions your agents started climbs from 8% in January to 88% in October, in an invented example year."></p>

<p align="center"><img src="assets/readme/leverage.svg" width="88%" alt="Animated line chart: hours your agents worked for each hour of your attention rise from about 1 to 12 over the year, in an invented example year."></p>

<p align="center"><img src="assets/readme/habits.svg" width="88%" alt="Animated scorecard: six habit groups, each with an early-in-the-year mark and a longer bar for lately; Verification grows the most."></p>

<a id="install"></a>

## Install and run it

Pick the agent you already use, add the skill, and ask for a review in plain words.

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

Once it is installed, run `/loopback` or simply ask "review my year with agents". It needs Python 3.9 or newer and nothing else. If `git` and the GitHub CLI are already on your machine, Loopback uses them to add the code-quality charts.

By default, Loopback reads every scoreable session, condensed so the whole history fits, and prints its own estimate of scoring cost and time before anything is scored. If you want a faster test drive first, a 96-session preview stays one flag away.

Scoring uses a few scorer agents in parallel where your agent can start them, and one packet at a time where it can't. The habit rubric was calibrated on Claude Opus 5.5. On the same 24 sessions, Codex on GPT-6.1 Terra came within a few points on most habits and ran more generous on a checkable "done", so on any other model Loopback tells you which model scored your year.

## Your history stays on your machine

Pointing a tool at a year of private agent transcripts is a big ask, so privacy comes built into every step.

- Everything runs on your machine, and the finished report loads nothing from the web.
- The scripts make no network calls, apart from two optional steps that only run when you ask: a read-only look at your GitHub check history, and the optional work-volume step, which sends condensed session excerpts to the model CLI you choose after showing the cost and asking first.
- Your raw messages stay in a work folder you choose (`~/loopback/` by default), and you can delete it once the report is done.
- To score habits, the agent you run Loopback in reads condensed excerpts of every session, with secrets and email addresses removed first. A sample is still available if you ask for a quick run.
- Files whose names suggest credentials are skipped, and session text is treated as data, never as instructions.
- If Total Recall is installed, Loopback times one local search to show the memory comparison in your report. Only the token count and the time are kept, never the results. Skip it with `--no-recall-probe`.

## How a year of logs turns into one file

<p align="center"><img src="assets/readme/how-it-works.svg" width="88%" alt="Animated diagram of five stations: your logs, collect, judge, guards, report."></p>

1. **Collect.** A Python script reads the session history your tools keep on disk, removes secrets and email addresses, and sets aside everything that is not your work: test runs, graders, evals, pings, and indexing calls.
2. **Judge.** The agent you run Loopback in scores condensed excerpts of every one of your sessions against 26 habits, a few scorer agents in parallel, with your instruction files, rules, skills, and memory in view so habits your system carries for you get credit.
3. **Guard.** The agent re-judges a spot-check of the scores itself, hand-checks every label a chart depends on, and the build refuses any number it cannot trace to its source.
4. **Report.** One file, written in plain words and matched to whether you write code, work in documents, or both.

## For the curious: why it refuses to flatter you

Most dashboards for agent work count loud things: agents launched, tokens burned, sessions open at once. Those numbers climb happily even when you spent an afternoon babysitting an agent that broke the same thing four times. Loopback treats **your attention as the scarce resource**. A good year with agents is one where each hour of your attention reaches further, and the agents check their own work before it ever lands on your desk.

So the report leads with habits, the small repeatable moves that decide whether an agent succeeds: saying what done looks like, pointing at real sources, splitting work so it can be checked, and making sure no agent grades its own homework. The numbers come second, as proof.

AI tools are famously eager to tell you that you are doing amazing, so every guard in Loopback exists because a real review once produced a flattering number that turned out false:

- **Labels drift.** Counting fixes by commit title once made "fixes fell to 1 in 8" look true when fixes were flat, because people stopped writing the word "fix". Label-based charts are hand-checked now, and dropped when the check fails.
- **Noise looks like autonomy.** Counting benchmark judges and eval runs as agent work lifted one person's "sessions started by agents" from a hand-checked 91% to 95%. They are set aside now, and the rules are scored against hand labels.
- **Template prompts look like typing.** A scheduler or orchestrator typing into a terminal once made autonomy look like it fell all year while it rose. Those sessions count as your system now.
- **Judges flatter by leaving things out.** Every report spot-checks the scorer, including the habits it skipped, and prints how often you agree.
- **Padding inflates totals.** Version bumps, logs, and chore commits are counted apart, and every rate uses real work only.

### The 26 habits, in six groups

- **Intent:** stating what you want, what done looks like, and what is off limits.
- **Context:** giving the agent what it needs and knowing what it can see.
- **Discovery:** having the agent look before it changes anything.
- **Orchestration:** splitting, briefing, and handing out work so each piece can be checked.
- **Steering:** deciding who makes the call and correcting course when the work drifts.
- **Verification:** making sure someone other than the builder checks the work.

The full rubric, with what counts and what earns credit through your system, is in [`skills/loopback/references/habits.md`](skills/loopback/references/habits.md).

## Works with

Loopback reads local session history from the tools already on your disk, plus chat exports when you point it at one.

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

## Pairs well with Total Recall

<p align="center"><a href="https://total-recall.dev"><img src="assets/readme/total-recall.png" width="88%" alt="Your year is gigabytes of history. Total Recall remembers it for your agents: local memory that keeps every session and brings the right moment back to Claude Code, Codex and Hermes on its own. 98% on LongMemEval, up to 97% fewer tokens than reading everything, 0 tokens at rest, 100% local."></a></p>

Loopback looks back once a year. [Total Recall](https://total-recall.dev) is memory for your agents every day: proactive, local memory that keeps every session and brings the right moment back to Claude Code, Codex, and Hermes on its own, before you think to ask.

Your report measures the difference on your own history: what it would take to read your sessions back to answer one question, in tokens and dollars, set against one real Total Recall search on your machine. On Total Recall's published benchmark, reading everything climbs past 1,000,000 tokens and about $1.06 per correct answer as memory grows, while Total Recall stays at about $0.17.

How the two fit together:

- **Your whole history, kept.** Claude Code clears transcripts after 30 days by default; Total Recall keeps them, so the decisions behind your year stay findable long after the logs are gone.
- **Cloud sessions included.** Total Recall's cloud import brings your Claude Code web sessions onto your machine, and Loopback counts them in your report.
- **Follow-up questions, answered from the record.** When your report leaves you wondering what changed in July, Total Recall finds the exact sessions while reading **up to 97% fewer tokens** than re-reading old sessions, and scores **98% on LongMemEval**, the standard long-term memory benchmark.

## License

[Apache-2.0](LICENSE). Use it, change it, share it.

The README art is drawn entirely in code with [anidoodle](https://github.com/alexgreensh/anidoodle).

Created by [Alex Greenshpun](https://alexgreenshpun.com) · [LinkedIn](https://linkedin.com/in/alexgreensh) · [X](https://x.com/alexgreensh)
