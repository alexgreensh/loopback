# Privacy

loopback runs on your machine and keeps your history there.

- **What it reads:** the session history your agent tools keep on disk (Claude Code, Claude Cowork, Codex, Cursor, Factory Droid, Devin CLI, Antigravity, Gemini CLI) and any chat export you point it at. Files whose names suggest credentials (auth, token, oauth, cookie, key, secret, .env) are skipped.
- **Where it writes:** one work folder you choose (`~/loopback/` by default) and the report inside it. The folder holds your raw messages; delete it whenever you like.
- **What the model sees:** to score habits, the AI agent you run loopback in reads condensed excerpts of every session (or a sample, if you ask for a quick run), with secrets and email addresses removed first. That agent's own provider terms apply to what it reads.
- **Network:** the scripts make no network calls, apart from an optional, read-only look at your GitHub Actions run history (`--ci`, through the GitHub CLI you are already signed in to), and the optional work-volume step (`volume.py run`), which sends condensed, redacted session excerpts to the model CLI you pick, under that provider's terms. It prints the cost first. The report loads nothing from the web unless you build it with `--web-fonts`.
- **Collected by us:** nothing. loopback has no telemetry, no accounts and no server.
