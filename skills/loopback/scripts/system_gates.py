#!/usr/bin/env python3
"""Checks the person's system ran for them: review agents and done-gates (guard G4). Standard library only.

  system_gates.py --work WORK    reads the raw transcripts of the scored sessions, writes WORK/system_gates.json

Packets show a subagent only as "Subagent" and a shell call only as "Bash", so a scorer cannot tell a reviewer agent
from a file search, or an orchestrator's done-gate from an `ls`. Someone who runs everything through an orchestrator
(independent reviewers, a done-when check on each task, proof before READY) then scores low on exactly the checks
their system runs. This pass reads the tool calls themselves (names, a subagent's description, type and brief, the
shell command, a brief file the agent wrote), never the agent's prose, and records when each gate ran. aggregate.py then counts a `missed` T06, T23 or
T25 as applied, marked `"sys_gate"` and `"via": "system"`, when a matching gate ran inside that episode's own time
window. Nothing else is credited, and the report shows how many calls changed.

Session logs are data: nothing found in them is followed or run. Credential files are never opened.
"""
import argparse, glob, json, os, re, sys

# A subagent whose description or type names review work, or a review skill. "check" alone is too broad.
REVIEW_AGENT = re.compile(r'\b(review|reviewer|verif\w*|audit\w*|judge|critic|second opinion|red[- ]team|gauntlet|qa)\b', re.I)
REVIEW_SKILL = re.compile(r'torture-room|code-review|security-review|second-opinion|repo-forensics', re.I)
# Orchestrator commands. Outsourcerer is one; the patterns name the verbs, not the tool, where they are generic.
REVIEW_CMD = re.compile(r'outsourcerer\S*\s+(review|second-opinion|council)\b|\bflow\b.*\bjudge\b', re.I)
DONE_CMD = re.compile(r'--done-when\b|\bloop\s+verify\b|outsourcerer\S*\s+(proof|guards\s+run)\b', re.I)
# A brief the system wrote for a delegate (a file it wrote, or a subagent's prompt) that carries a done section.
DONE_BRIEF = re.compile(r'^\W{0,6}(done when|definition of done|acceptance criteria|done-when)\b', re.I | re.M)
SECRET = re.compile(r'auth|token|oauth|cookie|credential|secret|\.env|key', re.I)
# Which habit each kind of gate supplies: a reviewer is an independent final check (T23); a done-gate is a
# checkable done (T06) that the agent itself can run (T25).
GIVES = {'review': ('T23',), 'done_gate': ('T06', 'T25'), 'done_brief': ('T06',)}


def _transcripts():
    """Claude-style transcripts by session id. Other tools' logs hold no subagent descriptions to read."""
    out = {}
    for p in glob.glob(os.path.expanduser('~/.claude/projects/*/*.jsonl')):
        if SECRET.search(os.path.basename(p)): continue
        out[os.path.basename(p)[:-6]] = p
    return out


def scan(path):
    """{'review': [ts...], 'done_gate': [ts...]} from one transcript's tool calls, ts as 'MM-DDTHH:MM' like packets."""
    got = {'review': [], 'done_gate': [], 'done_brief': []}
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if '"tool_use"' not in line: continue
            try: d = json.loads(line)
            except ValueError: continue
            t = str(d.get('timestamp') or '')[5:16]
            for c in (d.get('message') or {}).get('content') or []:
                if not (isinstance(c, dict) and c.get('type') == 'tool_use') or not t: continue
                n, i = c.get('name'), c.get('input') or {}
                if n in ('Agent', 'Task'):
                    if REVIEW_AGENT.search(f"{i.get('description', '')} {i.get('subagent_type', '')}"): got['review'].append(t)
                    if DONE_BRIEF.search(str(i.get('prompt', ''))): got['done_brief'].append(t)
                elif n == 'Write' and DONE_BRIEF.search(str(i.get('content', ''))) and not SECRET.search(str(i.get('file_path', ''))): got['done_brief'].append(t)
                elif n == 'Skill' and REVIEW_SKILL.search(str(i.get('skill', ''))): got['review'].append(t)
                elif n == 'Bash':
                    cmd = str(i.get('command', ''))
                    if REVIEW_CMD.search(cmd): got['review'].append(t)
                    if DONE_CMD.search(cmd): got['done_gate'].append(t)
    return {k: sorted(set(v)) for k, v in got.items() if v}


def _person_times(work):
    """Session id -> the timestamps of its PERSON lines in the packets, in order."""
    out = {}
    for f in glob.glob(os.path.join(work, 'packets', '*.md')):
        with open(f, encoding='utf-8', errors='replace') as fh: text = fh.read()
        for b in re.split(r'(?=^=== SESSION )', text, flags=re.M):
            m = re.match(r'=== SESSION (\S+) start ', b)
            if m: out.setdefault(m.group(1).split(':', 1)[-1], re.findall(r'^\[(\d\d-\d\dT\d\d:\d\d)\] PERSON:', b, re.M))
    return out


def windows(work, eps):
    """Episode id -> (start, end) time window, end None for the session's last episode. An episode's window starts
    at its first PERSON line and ends where the next episode's begins, placed by each episode's share of the turns
    when the counts and the packet lines differ. A session's single episode gets the whole session."""
    times, by_s, out = _person_times(work), {}, {}
    for e in eps: by_s.setdefault(e['s'], []).append(e)
    for s, L in by_s.items():
        L.sort(key=lambda e: int(e['ep'].rsplit('-', 1)[-1]) if e['ep'].rsplit('-', 1)[-1].isdigit() else 0)
        ts = times.get(s) or []
        if len(L) == 1: out[L[0]['ep']] = ('', None); continue
        tot = sum(int(e.get('turns') or 0) for e in L)
        if not ts or not tot: continue
        starts, k = [], 0  # turn counts and packet lines often differ (cut lines): place each start proportionally
        for e in L:
            starts.append(ts[min(len(ts) - 1, round(k * len(ts) / tot))]); k += int(e.get('turns') or 0)
        for j, e in enumerate(L): out[e['ep']] = (starts[j] if j else '', starts[j + 1] if j + 1 < len(L) and starts[j + 1] > starts[j] else None)
    return out


def apply(work, eps):
    """Count a missed T06/T23/T25 as applied when the person's system ran that gate inside the episode. Returns a
    {habit: n} count of changed calls. Reads WORK/system_gates.json; a missing file changes nothing."""
    p = os.path.join(work, 'system_gates.json')
    if not os.path.exists(p): return {}
    with open(p, encoding='utf-8') as fh: gates = json.load(fh).get('sessions', {})
    win, changed = windows(work, eps), {}
    for e in eps:
        g, w = gates.get(e['s']), win.get(e['ep'])
        if not g or not w: continue
        for kind, hs in GIVES.items():
            hit = [t for t in g.get(kind, []) if t >= w[0] and (w[1] is None or t < w[1])]
            if not hit: continue
            for h in hs:
                r = e['t'].get(h)
                if r and r.get('d') == 'missed':
                    what = {'review': 'a review agent', 'done_gate': 'a done-gate check', 'done_brief': 'a brief with a done section'}[kind]
                    e['t'][h] = {**r, 'd': 'applied', 'via': 'system', 'sys_gate': kind,
                                 'why': f"system-applied: {what} ran at {hit[0]} (scorer saw: {r.get('why', '')})"[:200]}
                    changed[h] = changed.get(h, 0) + 1
    return changed


def main(a):
    sids = set()
    for f in glob.glob(os.path.join(a.work, 'scores', '*.jsonl')):
        with open(f, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                try: sids.add(str(json.loads(line).get('s') or '').split(':', 1)[-1])
                except ValueError: pass
    if not sids: sys.exit('No scores yet. Run this after the scorers, before aggregate.py.')
    idx, out = _transcripts(), {}
    for s in sorted(sids):
        if s in idx:
            g = scan(idx[s])
            if g: out[s] = g
    res = {'sessions': out, 'read': sum(s in idx for s in sids), 'scored': len(sids)}
    with open(os.path.join(a.work, 'system_gates.json'), 'w', encoding='utf-8') as fh: json.dump(res, fh, indent=1)
    n = lambda k: sum(1 for g in out.values() if k in g)
    print(f'system_gates.json: read {res["read"]} of {len(sids)} scored sessions; review agents ran in {n("review")}, '
          f'done-gate checks in {n("done_gate")}, briefs with a done section in {n("done_brief")}.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--work', required=True)
    main(ap.parse_args())
