# Data sources, by role

`collect.py discover` finds what exists. This file says what each source can and cannot tell you, so you can set expectations before the person waits for a report.

## Agent tools read today
| Tool | Where it lives | Notes |
|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` (+ `subagents/`) | Deletes transcripts after 30 days by default (`cleanupPeriodDays`). Most people have one month. Say so up front; for next year, suggest raising `cleanupPeriodDays` in `~/.claude/settings.json`. |
| Claude Cowork (desktop) | `~/Library/Application Support/Claude/local-agent-mode-sessions/**/audit.jsonl` | Mac only. Same format as Claude Code. |
| Codex (CLI, app, VS Code) | `~/.codex/sessions/YYYY/MM/DD/*.jsonl` (and `*.jsonl.zst`, which Codex compresses older ones to; read on Python 3.14+ or with the `zstd` tool installed, otherwise skipped), `~/.codex/archived_sessions/`, and, read-only, `~/.codex/state_5.sqlite` + `thread_history_1.sqlite` | Newer Codex prunes transcript files after about a week and keeps older threads in the databases, so the files alone hide most of the year. `exec` and automation threads count as the person's system. Older threads carry no output-token count, so output per token leans on the other tools. |
| Factory Droid | `~/.factory/sessions/*/*.jsonl` (+ `.settings.json`) | `droid exec` sessions count as the system. |
| Devin CLI | `~/.local/share/devin/cli/sessions.db` (read-only) | Full transcripts for recent sessions, typed prompts only for older ones. |
| Antigravity and `agy` | `~/.gemini/antigravity*/conversation_summaries.db` (read-only) + `brain/*/.system_generated/logs/transcript.jsonl` | The conversation files are encrypted; summaries and plain transcripts are not. The IDE reports as `antigravity`, the CLI as `agy`. |
| Cursor IDE | `User/globalStorage/state.vscdb` under Cursor's app folder (read-only) | Agent and Composer chats. Messages often carry no time of their own, so they are spread between the chat's first and last update. Cursor publishes no schema; fields it drops are left out, never guessed. |
| Cursor CLI | `~/.cursor/projects/*/agent-transcripts/` (+ `subagents/`) | No times inside the file; the file's creation and last write bound the chat. |
| Gemini CLI | `~/.gemini/tmp/*/chats/session-*.json` | Short; many sessions are one-liners. Some "user" turns are prompts Gemini wrote for its own helper agents; scorers skip those. |
| Claude.ai export | Settings > Privacy > Export data, then `--export <folder>` | Best source for non-developers. Project chats are marked, so saved instructions count as their system. |
| ChatGPT export | Settings > Data controls > Export data, then `--export <folder>` | Custom GPT chats are marked like projects. |

Briefs an orchestrator writes to a delegate ("You are the reviewer...", "Read ../briefs/x.md and do the whole task") and bot relays of the person's phone messages are told apart from typing in every tool.

Found but not read in this version: Windsurf (its history is encrypted), GitHub Copilot CLI, Kiro. Tell the person their history there is not in the report rather than guessing at it.

## Never read
Files whose names suggest credentials (auth, token, oauth, cookie, key, secret, .env) are skipped by the script. Do not open them yourself either, even when a session mentions them.

## What each role adds
**Developers** (`proof.py --role dev`): git history of the repos their sessions ran in, changes that landed on the main branch (merges, squashes and direct pushes), test files over time, fixes that shipped with a test (hand-checked), reverts, and with `--ci` the failed share of GitHub Actions runs on the main branch (`gh run list`, read-only). Ask for the email addresses they and their agents commit with if `git config user.email` is not all of them.

**Non-developers** (`--role nondev`): session and export data only. Their proof numbers are corrections per 100 messages (hand-checked), reuse of saved skills, projects and commands, sessions started by their agents and automations, sessions a day that ran without them, hours their agents worked for each hour of their attention, and agent actions per message. Their habit scores matter more than their numbers; lead with those.

**Both**: everything above.

## Detecting the role
Look at `meta.json` and the sessions: many file edits, shell commands, and git repos mean developer; mostly chat exports, documents, and writing work mean non-developer. Say what you detected in one line and let them correct it.

## Window
Default: the last 12 months, or everything if there is less. If the earliest session is under 90 days old, say "this is a snapshot, not a year" and skip trend claims (the report does this automatically for thin periods).

## Cloud sessions
Sessions that run on a vendor's servers leave no file on the machine. Claude Code on the web is included once pulled down (`claude --teleport <id>`, or Total Recall's cloud import, which does this automatically); those sessions are judged by what they say, because the import marks every one as scripted. Ask the person: if only their agents start cloud sessions, pass `cloud` in `--delegate-tools` and every one counts as their system. Devin cloud, Codex Cloud, Cowork cloud tasks and Droid Computers have no local copy and no export a person can run without sending a request out, so they are left out and the report says so. For someone who works mostly in the cloud, that undercounts their agents' hours and overstates the share of their typing.
