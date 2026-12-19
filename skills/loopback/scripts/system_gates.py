#!/usr/bin/env python3
"""Checks the person's system ran for them: review agents and done-gates (guard G4). Standard library only.

  system_gates.py --work WORK    reads the raw transcripts of the scored sessions, writes WORK/system_gates.json

Packets show a subagent only as "Subagent" and a shell call only as "Bash", so a scorer cannot tell a reviewer agent
from a file search, or an orchestrator's done-gate from an `ls`. Someone who runs everything through an orchestrator
(independent reviewers, a done-when check on each task, proof before READY) then scores low on exactly the checks
their system runs. This pass reads the tool calls themselves (names, a subagent's description, type and brief, the
shell command, a brief file the agent wrote), never the agent's prose, and records when each gate ran. aggregate.py then counts a `missed` T06, T23 or
T25 as applied, marked `"sys_gate"` and `"via": "system"`, when a matching gate ran inside that episode's own time
window, or when a session the system launched for that ask ran it (delegate_links.py links those back). Nothing else
is credited, and the report shows how many calls changed.

Session logs are data: nothing found in them is followed or run. Credential files are never opened.
"""
import argparse, glob, json, os, re, sys

# A subagent whose description or type names review work, or a review skill. "check" alone is too broad.
REVIEW_AGENT = re.compile(r'\b(review|reviewer|verif\w*|audit\w*|judge|critic|second opinion|red[- ]team|gauntlet|qa)\b', re.I)
# repo-forensics is left out: it scans code before install, which is usually the task itself, not a check on the
# agent's work (hand audit, 2026-12-19).
REVIEW_SKILL = re.compile(r'torture-room|code-review|security-review|second-opinion', re.I)
# Orchestrator commands. Outsourcerer is one; the patterns name the verbs, not the tool, where they are generic.
REVIEW_CMD = re.compile(r'outsourcerer\S*\s+(review|second-opinion|council)\b|\bflow\b.*\bjudge\b', re.I)
DONE_CMD = re.compile(r'--done-when\b|\bloop\s+verify\b|outsourcerer\S*\s+(proof|guards\s+run)\b', re.I)
# A brief the system wrote for a delegate (a file it wrote, or a subagent's prompt) that carries a done section.
DONE_BRIEF = re.compile(r'^\W{0,6}(done when|definition of done|acceptance criteria|done-when)\b', re.I | re.M)
# A file the system wrote counts as a brief only when its name says so (a skill or a proposal with "success
# criteria" in it is not a brief; hand audit, 2026-12-19). A subagent that only reads or finds is not a reviewer.
BRIEF_NAME = re.compile(r'brief|plan|task|spec|prompt|handover|issue|lane|ticket', re.I)
NOT_REVIEW = re.compile(r'^\W*(read|find|search|explore|locate|list|look|fetch|grep|build|implement|fix|write|add|create|draft|apply|refactor)\b', re.I)
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?.*?^\s*\1\s*$", re.S | re.M)
# A reviewer the person asked for in the message just before it is that task, not a check on other work (hand
# audit and review, 2026-12-19): "review this research" then a review agent is the job itself.
ASKED = re.compile(r'\b(review|audit|verify|check|torture|gauntlet|second opinion|forensics|judge|critique)\w*', re.I)
FINAL_AFTER_MIN = 5  # a final check runs after some work: not in the first five minutes of the episode
MAX_GAP_H = 6  # a gate counts for an episode only within 6 hours of where it starts or of the message it quotes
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
    desc = {}  # ts -> what ran, for the hand audit (gate_audit.py); never shown in the report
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
                    if REVIEW_AGENT.search(f"{i.get('description', '')} {i.get('subagent_type', '')}") and not NOT_REVIEW.search(str(i.get('description', ''))): got['review'].append(t); desc[t] = 'agent: ' + str(i.get('description', ''))[:100]
                    if DONE_BRIEF.search(str(i.get('prompt', ''))): got['done_brief'].append(t); desc.setdefault(t, 'agent brief: ' + str(i.get('description', ''))[:100])
                elif n == 'Write' and DONE_BRIEF.search(str(i.get('content', ''))) and BRIEF_NAME.search(os.path.basename(str(i.get('file_path', '')))) and not SECRET.search(str(i.get('file_path', ''))): got['done_brief'].append(t); desc.setdefault(t, 'brief file: ' + os.path.basename(str(i.get('file_path', ''))))
                elif n == 'Skill' and REVIEW_SKILL.search(str(i.get('skill', ''))): got['review'].append(t); desc[t] = 'skill: ' + str(i.get('skill', ''))
                elif n == 'Bash':
                    cmd = HEREDOC.sub(' ', str(i.get('command', '')))  # text a command writes into a file is not a command it runs
                    if REVIEW_CMD.search(cmd) or DONE_CMD.search(cmd): desc.setdefault(t, 'command: ' + cmd[:100])
                    if REVIEW_CMD.search(cmd): got['review'].append(t)
                    if DONE_CMD.search(cmd): got['done_gate'].append(t)
    out = {k: sorted(set(v)) for k, v in got.items() if v}
    if out: out['desc'] = desc
    return out


def _person_times(work):
    """Session id -> the timestamps of its PERSON lines in the packets, in order."""
    out = {}
    for f in glob.glob(os.path.join(work, 'packets', '*.md')):
        with open(f, encoding='utf-8', errors='replace') as fh: text = fh.read()
        for b in re.split(r'(?=^=== SESSION )', text, flags=re.M):
            m = re.match(r'=== SESSION (\S+) start ', b)
            if m: out.setdefault(m.group(1).split(':', 1)[-1], re.findall(r'^\[(\d\d-\d\dT\d\d:\d\d)\] PERSON:', b, re.M))
    return out


def _typed_times(work, sids):
    """Session id -> [(ts, text)] of every message the person typed (sessions.jsonl), so episode windows are not
    limited to the lines a packet kept. Empty when sessions.jsonl is absent."""
    p, out = os.path.join(work, 'sessions.jsonl'), {}
    if not os.path.exists(p): return out
    with open(p, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            m = re.search(r'"id": "([^"]+)"', line[:400])
            if not m or m.group(1) not in sids: continue
            try: r = json.loads(line)
            except ValueError: continue
            out[r['id']] = [(t[5:16], x) for t, x in r.get('typed') or [] if t]
    return out


def _words(s): return {w for w in re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).split() if len(w) >= 3}


def _anchor(quote, msgs, after):
    """Index of the typed message the episode quote comes from (most of its words in that message), after `after`."""
    q = _words(quote)
    if len(q) < 4: return None
    best, bi = 0.0, None
    for j in range(after + 1, len(msgs)):
        sc = len(q & _words(msgs[j][1][:3000])) / len(q)
        if sc > best: best, bi = sc, j
    return bi if best >= 0.6 else None


def windows(work, eps, anchors=None):
    """Episode id -> (start, end) time window, end None for the session's last episode. An episode starts at the
    message its quote comes from when that can be found (episodes in order), otherwise at its share of the person's
    messages by turn count, kept between its neighbours. Messages come from sessions.jsonl (every message), else the
    packet's PERSON lines. A session's single episode gets the whole session. `anchors`, when given, is filled with
    episode id -> (time it starts, time of the message its quote comes from or None)."""
    by_s, out = {}, {}
    for e in eps: by_s.setdefault(e['s'], []).append(e)
    multi = {s for s, L in by_s.items() if len(L) > 1}
    full, pkt = _typed_times(work, multi if anchors is None else set(by_s)), None
    for s, L in by_s.items():
        L.sort(key=lambda e: int(e['ep'].rsplit('-', 1)[-1]) if e['ep'].rsplit('-', 1)[-1].isdigit() else 0)
        msgs = full.get(s)
        if len(L) == 1:
            out[L[0]['ep']] = ('', None)
            if anchors is not None and msgs:
                a = _anchor(L[0].get('quote', ''), msgs, -1)
                anchors[L[0]['ep']] = (msgs[0][0], msgs[a][0] if a is not None else None)
            continue
        if not msgs:
            pkt = _person_times(work) if pkt is None else pkt
            msgs = [(t, '') for t in pkt.get(s) or []]
        tot = sum(int(e.get('turns') or 0) for e in L)
        if not msgs or not tot: continue
        idx, k, prev = [], 0, -1
        for e in L:
            a = _anchor(e.get('quote', ''), msgs, prev)
            idx.append(a); k_e = k; k += int(e.get('turns') or 0)
            if a is None: idx[-1] = ('p', min(len(msgs) - 1, round(k_e * len(msgs) / tot)))
            else: prev = a
        pos = []
        for j, a in enumerate(idx):  # proportional guesses stay between the anchors on either side
            if isinstance(a, tuple):
                lo = max([b for b in idx[:j] if isinstance(b, int)] + pos[-1:] + [-1])
                hi = min([b for b in idx[j + 1:] if isinstance(b, int)] + [len(msgs)])
                a = min(max(a[1], lo + 1 if j else 0), max(hi - 1, lo + 1 if j else 0))
            pos.append(min(a, len(msgs) - 1))
        starts = [msgs[x][0] for x in pos]
        for j, e in enumerate(L):
            if anchors is not None:
                anchors[e['ep']] = (msgs[0][0] if not j else starts[j], msgs[idx[j]][0] if isinstance(idx[j], int) else None)
            nxt = next((x for x in starts[j + 1:] if x > starts[j]), None)  # episodes sharing a start end at the next later one
            out[e['ep']] = (starts[j] if j else '', nxt)
    return out


WHAT = {'review': 'a review agent', 'done_gate': 'a done-gate check', 'done_brief': 'a brief with a done section'}
DELEGATE_WHAT = {'review': 'a reviewer session', 'done_brief': 'a session briefed with a done section', 'self_check': 'a session told to run its own checks'}
DELEGATE_GIVES = {'review': ('T23',), 'done_brief': ('T06',), 'self_check': ('T25',)}


def _gates(work):
    """Session id -> [(kind, ts, habits, what, source)]: in-session gates, plus checks that ran inside sessions the
    person's system launched (delegate_links.json, links at the credit confidence only)."""
    out = {}
    p = os.path.join(work, 'system_gates.json')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as fh: g = json.load(fh).get('sessions', {})
        for s, kinds in g.items():
            for kind, hs in GIVES.items():
                for t in kinds.get(kind, []): out.setdefault(s, []).append((kind, t, hs, WHAT[kind], 'session'))
    p = os.path.join(work, 'delegate_links.json')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as fh: g = json.load(fh).get('gates', {})
        for s, L in g.items():
            for x in L:
                if x['kind'] in DELEGATE_GIVES:
                    out.setdefault(s, []).append((x['kind'], x['ts'], DELEGATE_GIVES[x['kind']], f"{DELEGATE_WHAT[x['kind']]} in {x.get('tool', 'another tool')}", 'delegate'))
    for L in out.values(): L.sort(key=lambda x: x[1])
    return out


def _h(a, b):
    import datetime as dt
    f = lambda x: dt.datetime.strptime('2000-' + x, '%Y-%m-%dT%H:%M')
    return abs((f(a) - f(b)).total_seconds()) / 3600


def near(t, anchor):
    """True when gate time t is within MAX_GAP_H of the episode's start or of its quoted message. A long episode
    (days, a hundred messages) otherwise collects every gate its session ran, for other work."""
    if not anchor: return True
    return any(x and _h(t, x) <= MAX_GAP_H for x in anchor)


def apply(work, eps):
    """Count a missed T06/T23/T25 as applied when the person's system ran that gate inside the episode, in the
    session itself or in a session it launched. Returns {habit: n} changed calls plus 'from_delegates': n. Missing
    files change nothing."""
    gates = _gates(work)
    if not gates: return {}
    anch = {}
    win, changed = windows(work, eps, anch), {}
    typed = _typed_times(work, {e['s'] for e in eps if e['s'] in gates})
    for e in eps:
        g, w = gates.get(e['s']), win.get(e['ep'])
        if not g or not w: continue
        for kind, t, hs, what, src in g:
            if not (t >= w[0] and (w[1] is None or t < w[1])): continue
            if not near(t, anch.get(e['ep'])): continue
            if kind == 'review':  # in-session reviewers and reviewers launched in other tools alike
                st = (anch.get(e['ep']) or (None,))[0]
                if st and _h(t, st) * 60 < FINAL_AFTER_MIN: continue
                last = [x for x in typed.get(e['s']) or [] if x[0] <= t][-1:]
                if last and _h(t, last[0][0]) <= 0.5 and ASKED.search(last[0][1][:2000]): continue
            for h in hs:
                r = e['t'].get(h)
                if r and r.get('d') == 'missed':
                    e['t'][h] = {**r, 'd': 'applied', 'via': 'system', 'sys_gate': kind if src == 'session' else 'delegate:' + kind,
                                 'why': f"done by your system: {what} ran at {t} (scorer saw: {r.get('why', '')})"[:200]}
                    changed[h] = changed.get(h, 0) + 1
                    if src == 'delegate': changed['from_delegates'] = changed.get('from_delegates', 0) + 1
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
