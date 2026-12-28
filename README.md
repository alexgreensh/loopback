<p align="center">
  <img src="assets/readme/hero.gif" width="100%" alt="A hand-drawn laptop with a face watches a year of agent work draw itself on a chart taped to the wall, asking questions like how much ran without me and which habits grew most, then a loop arrow rewinds the year back to January.">
</p>

<h1 align="center">loopback</h1>

<p align="center"><b>A year of working with AI agents is already saved on your laptop.</b><br>
Loopback reads it and hands you one private, honest report: how you work, what got better, and what to try next.</p>

<p align="center">
  <a href="LICENSE"><img src="assets/readme/badges/license.svg" alt="License: Apache-2.0"></a>
  <img src="assets/readme/badges/local.svg" alt="Runs on your machine">
  <img src="assets/readme/badges/python.svg" alt="Python 3.9+, standard library only">
  <img src="assets/readme/badges/claude-code.svg" alt="Claude Code skill">
</p>

<p align="center"><sub>Runs in <b>Claude Code</b> · <b>Codex</b> · <b>Grok Build</b> · any agent that reads skills. <a href="#install">Install</a></sub></p>

---

## What you get

One HTML file, drawn in ink and highlighter, that opens in any browser and loads nothing from the web. It works whether you write code, research, write, or all three.

<p align="center"><img src="assets/readme/report-top.png" width="88%" alt="The opening of an example loopback report: Sam's year with agents, a one-line headline with a highlighted phrase, and a hand-drawn map of six habit stations with how often each showed up."></p>

- **The one shift that defined your year**, in a sentence.
- **26 habits scored** across six groups, from saying what you want to checking what came back. Rules and skills you built get credit too.
- **Proof from your own history:** how much your agents started on their own, how many hours they worked per hour of your attention, and, if you code, tests, fixes and failed checks from your repos.
- **How much work got done**, month by month, in hours a skilled person without AI would need. Research and writing count like code. A model estimates it, and Loopback shows you the cost first.
- **How much bigger your asks got**, in plain words: where your finished work started, where it is now, what you stopped doing by hand, what still waits on you, and one thing to try next week. No percentage bar, and routine daily asks never count against you.
- **Where you sit on Elad Gil's scale**, from the chat-app 99% to the accelerated 1% and beyond, placed from your own measured signals. Your stretch is highlighted on his curve with your name, and the moves aim at your weakest signals. Checks your own setup already runs for you (reviewer agents, done-checks) count as yours, so it never tells you to start something you already do.
- **Three to five next moves**, each tied to a real moment from your year.
- **Easy to move around:** a section menu on the side (a Sections button on phones), with method notes folded away until you want them. Add your own website as a link with `--site`; there is none unless you set one.

<p align="center"><img src="assets/readme/started.svg" width="88%" alt="Animated bar chart: the share of sessions your agents started climbs from 8% in January to 88% in October, in an invented example year."></p>

<sub>Screenshots and charts use an invented example year. Every name and number in them is made up.</sub>

<a id="install"></a>

## Install

**Claude Code**

```
/plugin marketplace add alexgreensh/loopback
/plugin install loopback@alexgreensh-loopback
```

**Codex:** `codex plugin marketplace add alexgreensh/loopback`, then `/plugins` to install it.

**Grok Build:** `grok plugin marketplace add alexgreensh/loopback`, then `grok plugin install loopback --trust`.

**Any other agent:** copy `skills/loopback/` into its skills folder.

Then type `/loopback`, or just ask "review my year with agents". It needs Python 3.9 or newer, nothing else. Before scoring anything it tells you what it found and what scoring will cost; a quick 96-session preview is one flag away.

## Your history stays yours

- It runs on your machine. The scripts make no network calls unless you ask for one of two optional steps: a read-only look at your GitHub checks, or the work-volume estimate, which sends condensed excerpts to the model you pick.
- Secrets and email addresses are removed before your agent reads anything. Files that look like credentials are never opened.
- Your raw data sits in one folder (`~/loopback/` by default). Delete it when you're done.

## Why it won't flatter you

Most dashboards count loud things: agents launched, tokens burned. Those climb even on a day you spent babysitting an agent that broke the same thing four times. Loopback treats **your attention as the scarce resource**, so a good year is one where each hour of it reached further.

Every guard in it exists because an early report produced a flattering number that was false:

- **Labels drift.** Counting fixes by commit title once showed fixes falling when people had just stopped writing "fix". Label-based charts are now hand-checked, and dropped if the check fails.
- **Noise looks like autonomy.** Benchmark judges and eval runs once inflated "started by agents". They are set aside now.
- **Judges flatter by leaving things out.** Every report spot-checks the scorer and prints how often you agreed with it.

The six habit groups are **Intent, Context, Discovery, Orchestration, Steering and Verification**. The full rubric is in [`habits.md`](skills/loopback/references/habits.md).

## Reads history from

| Tool | Where |
|---|---|
| Claude Code | `~/.claude/projects/` |
| Codex | `~/.codex/` sessions, archive and thread databases |
| Cursor, Gemini CLI, Factory Droid, Devin CLI, Antigravity, Claude Cowork | their local history |
| Claude.ai and ChatGPT | your data export, with `--export` |

**Tip:** Claude Code deletes transcripts after 30 days. Raise `cleanupPeriodDays` in `~/.claude/settings.json` today, and next year's report covers the whole year.

## Pairs well with Total Recall

[Total Recall](https://total-recall.dev) is local memory for your agents. It keeps every session, so a report can cover months Claude Code already deleted, and it brings the right past moment back to Claude Code, Codex and Hermes when it's needed. Your report shows what one question costs from your own history, reading it all back versus one Total Recall search.

## License

[Apache-2.0](LICENSE). Art drawn in code with [anidoodle](https://github.com/alexgreensh/anidoodle).

Created by [Alex Greenshpun](https://alexgreenshpun.com) · [LinkedIn](https://linkedin.com/in/alexgreensh) · [X](https://x.com/alexgreensh)
