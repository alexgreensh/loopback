# Changelog

Release notes for each version also go on the GitHub release. Older versions: see the GitHub releases page.

## 0.6.0 (unreleased)

Includes 0.5.3, which was committed but never published.

**New: how much bigger your asks got (Ambition v2).**
- A new plain-English card compares your finished work early in the year against lately, what you stopped doing by hand, what still waits on you, and one concrete thing to try next week.
- Never a percentage bar, never punishes normal daily asks, and guarded against code-ish tokens and analyst jargon (guards G16 and G17).

**New: where you sit on Elad Gil's scale.**
- A new report section places you on Gil's ladder ("AI 10X acceleration in 2027"): the 99%, top 10%, top 1%, top 0.5%, top 0.1%. The 0.0001% (lab insiders) is never assigned, since your own logs cannot show it.
- Built for the 99% first: signals lean on outcomes and adoption (work finished, right the first time, steps per message, agent hours per hour of yours, habits, how soon you pick up a new model), with at most two orchestration signals, and no single signal can lift the placement on its own.
- Your place is drawn on Gil's curve, with your stretch highlighted and your name (or "You").
- One plain line on what it means for your week, plus 3 to 4 moves in plain words. Moves never ask for something you, or your own setup, already do.

**New: your system gets credit.** Checks your own setup runs for you (reviewer agents, done-checks, sessions it launches in Codex, Devin, Gemini, Droid or headless Claude) count as applied, marked as done by your system. Hand audits: 46 of 48 launched-session links right, 32 of 40 credited checks right.

**New: easier to read.** A section menu on the side (a Sections drawer on phones), method notes and sources folded away, and an optional link to your own website (`--site`, or `site` in narrative.json). No site link unless you set one.

**Fixed**
- The plugin copy now ships `recall_fill.py` (0.5.2 left it out, so the volume step crashed on import). The sync script refuses untracked skill files and checks every script parses on Python 3.9.
- A proof metric missing its fields now stops the build with the fix named, instead of a KeyError.
- Phone flow-chart notes wrap instead of running off the edge.
