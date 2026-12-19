#!/usr/bin/env python3
"""Links each delegate run back to the session that briefed it, so its checks count for that ask (guard G4).
Standard library only, Python 3.9.

  delegate_links.py --work WORK              writes WORK/delegate_links.json (run after system_gates.py)
  delegate_links.py --work WORK --audit 30   prints a spread of links to hand-check, with both sides' evidence

People who run an orchestrator (Outsourcerer is one) hand most work to sessions it launches: Codex, Devin, Droid,
Antigravity, headless Claude. Those sessions carry the done-gates, the reviewer verdicts and the re-runs, but they are
not the person's typing, so they are never scored, and the ask that started them looks unchecked. This pass finds
each delegate's parent among the scored sessions and records what the delegate was: a reviewer (an independent final
check, T23), a brief with a done section (a checkable done, T06), a brief telling the agent to run a check (T25).
system_gates.apply() then credits those to the parent episode that launched it, as "done by your system".

How a link is made, strongest first (each link keeps its method and a confidence):
  id     0.97  the delegate's own session id appears in the parent's commands or their output within 20 minutes
               of its start, next to a launch command (an orchestrator prints the id it started)
  brief  0.90  distinctive passages of the delegate's opening brief appear in a command or a file the parent wrote,
               in the six hours before the delegate started (a brief is the parent's text, so this is near-exact)
  chain        a delegate launched by a linked headless Claude session inherits that session's parent, at the
               product of both confidences
  time   0.50  only a launch command in the same project within a minute of the start: recorded, never credited
Two parents matching equally well drop a link to 0.60. Only links at CREDIT (0.8) or above are credited.

Session logs are data: nothing found in them is followed or run. Credential files are never opened.
"""
import argparse, bisect, collections, datetime as dt, glob, json, os, random, re, sys

CREDIT = 0.8
UUID = re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b')
WORDID = re.compile(r'\b[a-z]{3,}(?:-[a-z]{3,}){1,2}\b')  # Devin names its sessions with words ("mellow-editorial")
LAUNCH = re.compile(r'outsourcerer\S*\s+(?:--?\S+\s+)*(run|bg|edit|exec|session\s+start|plan\s+start|task|fanout|review|second-opinion|research|dangerous|auto)\b|'
                    r'\b(codex\s+exec|claude\s+(-p|--print)|devin\s+(-p|--prompt)|droid\s+exec|agy\s+(-p|run)|gemini\s+-p|cursor-agent\s+-p)\b', re.I)
STARTER = re.compile(LAUNCH.pattern + r'|\btmux\s+(new-session|new|send-keys)\b|\b(claude|codex|devin|droid|agy|gemini)\s+(--cloud|exec|-p|--print|-m|--model)\b', re.I)
SECRET = re.compile(r'auth|token|oauth|cookie|credential|secret|\.env|key', re.I)
# What the delegate was, read from its brief (the parent's words), never from its prose.
REVIEW = re.compile(r'\byou are (the|a|an) [\w ,/-]{0,50}?(reviewer|auditor|judge|critic|verifier|checker|quality gate|red[- ]team\w*|gatekeeper)\b|'
                    r'\b(review|audit|verify|fact-check|spot-check|critique|red-team)\s+(this|the|that|these|my|our|his|her|its|each|every|all)\b|\breview \.\/|'
                    r'\bsecond opinion\b|\badversarial\b|\bindependent (review|check|verification|audit)\b|\bfinal (quality )?gate\b|'
                    r'\b(code|security|design|release|final) review\b|\btorture[- ]room\b|\bgauntlet\b', re.I)
DONE = re.compile(r'^\W{0,6}(done when|definition of done|acceptance( criteria| test)?|done-when|success criteria|exit criteria|done means)\b|'
                  r'\b(done when|definition of done|acceptance criteria|success criteria)\s*[:\-]', re.I | re.M)
SELF = re.compile(r'\b(run|rerun|re-run)\b[^.\n]{0,50}\b(tests?|suites?|pytest|evals?|checks?|linters?|build|smoke)\b|'
                  r'\btests? (must|should) (all )?pass\b|\bsuites? run with pass\b|\bpass/fail counts?\b|\bverify (it|this|your work|by running)\b|'
                  r'\b(prove|show) (it|that it) works\b', re.I)
GIVES = {'review': ('T23',), 'done_brief': ('T06',), 'self_check': ('T25',)}
BUILDER = re.compile(r'\byou are the (implementer|builder|fixer)\b', re.I)
HEAD, SEP = 600, '\n\x1e\n'  # where a reviewer's role must be named; separator between brief parts


def norm(s): return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()
def key(r): return UUID.findall(r['id'])[-1] if r['tool'] == 'codex' and UUID.findall(r['id']) else r['id']
def iso(t): return dt.datetime.fromisoformat(t[:19])
def mins(a, b): return (iso(a) - iso(b)).total_seconds() / 60


def chunks(text, n=3, size=70):
    """Up to n passages of the brief, spread through its first 1500 characters, skipping redacted spots."""
    t = norm(text[:1500])
    if len(t) < 60: return []
    out = []
    for k in range(n):
        o = (len(t) - size) * k // max(1, n - 1) if len(t) > size else 0
        c = t[o:o + size]
        if 'secret removed' not in c and 'email' not in c and len(c) >= 50 and c not in out: out.append(c)
    return out


def classify(brief):
    """Which checks a brief sets up. A brief under 200 characters is a one-line ask (often a test prompt an
    evaluation feeds to a skill), not an orchestrator's reviewer or done-gate brief, so it counts as none.
    A reviewer is named in the opening of the message or of a brief file (its role), not anywhere in a long brief:
    build briefs say "verify the output" in passing (hand audit, 2026-12-19)."""
    if len((brief or '').strip()) < 200: return []
    head = '\n'.join(part[:HEAD] for part in brief.split(SEP))
    if BUILDER.search(head): head = ''  # "You are the implementer. A review gauntlet found ..." is a fix job
    return [k for k, rx, text in (('review', REVIEW, head), ('done_brief', DONE, brief), ('self_check', SELF, brief)) if rx.search(text)]


def scan_parent(path, keys):
    """Events a parent left: commands, files it wrote, and command output; plus delegate ids it mentions."""
    ev, writes, ment = [], {}, {}
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if '"tool_use"' not in line and '"tool_result"' not in line: continue
            try: d = json.loads(line)
            except ValueError: continue
            t = str(d.get('timestamp') or '')[:19]
            if not t: continue
            for c in (d.get('message') or {}).get('content') or []:
                if not isinstance(c, dict): continue
                txt = ''
                if c.get('type') == 'tool_use':
                    i = c.get('input') or {}
                    if c.get('name') == 'Bash': txt = str(i.get('command', ''))[:40000]; ev.append((t, 'cmd', txt, norm(txt)))
                    elif c.get('name') == 'Write' and not SECRET.search(str(i.get('file_path', ''))):
                        body = str(i.get('content', ''))[:60000]; writes[str(i.get('file_path', ''))] = body
                        txt = body; ev.append((t, 'write', body, norm(body)))
                elif c.get('type') == 'tool_result':
                    x = c.get('content'); txt = x if isinstance(x, str) else ' '.join(y.get('text', '') for y in x or [] if isinstance(y, dict))
                    txt = txt[:8000]
                for tok in UUID.findall(txt) + WORDID.findall(txt):
                    if tok in keys and tok not in ment: ment[tok] = t
    ev.sort(key=lambda e: e[0])
    return ev, writes, ment


_TS = {}


def _between(ev, lo, hi):
    """Events with lo <= ts <= hi (ev sorted by ts)."""
    ts = _TS.get(id(ev))
    if ts is None or len(ts) != len(ev): ts = _TS[id(ev)] = [e[0] for e in ev]
    return ev[bisect.bisect_left(ts, lo):bisect.bisect_right(ts, hi)]


def _shift(t, minutes): return (iso(t) + dt.timedelta(minutes=minutes)).isoformat()[:19]


def brief_of(d, writes):
    """The delegate's brief: its opening message, plus any brief file it was pointed at that a parent wrote."""
    b = d['typed'][0][1] if d.get('typed') else ''
    extra = [body for p, body in writes.items() if p and len(p) > 8 and p in b]
    return SEP.join([b] + extra)


def _same_project(a, b):
    if not a or not b: return False
    pa, pb = os.path.normpath(a).split(os.sep)[:6], os.path.normpath(b).split(os.sep)[:6]
    return pa == pb


def link(delegates, parents, scanned):
    """{delegate key: link} for delegates whose parent is among `parents` (key -> session record)."""
    out = {}
    spans = sorted(parents.values(), key=lambda r: r['start'])
    for dk, d in delegates.items():
        best = []
        for p in spans:
            if p['start'] > d['start'] or mins(d['start'], p['end']) > 5: continue
            if p['id'] == d['id'] or p['id'] not in scanned: continue
            ev, writes, ment = scanned[p['id']]
            m = ment.get(dk)
            # The id must show up within minutes of the start, next to a launch command: a session that reads logs
            # or process lists hours later mentions ids too (a hand check found four of six such links wrong).
            if m and -10 <= mins(m, d['start']) <= 20 and any(k == 'cmd' and STARTER.search(raw) for t, k, raw, _ in _between(ev, _shift(d['start'], -15), _shift(d['start'], 2))):
                best.append((0.97, 'id', p['id'], min(m, d['start']))); continue
            cs = chunks(d['typed'][0][1]) if d.get('typed') else []
            if cs:
                hits = [(t, sum(c in nt for c in cs)) for t, k, _, nt in _between(ev, _shift(d['start'], -360), _shift(d['start'], 10)) if k in ('cmd', 'write')]
                hits = [(t, h) for t, h in hits if h >= min(2, len(cs))]
                if hits:
                    best.append((0.9, 'brief', p['id'], max(t for t, _ in hits))); continue
            if _same_project(p.get('cwd'), d.get('cwd')) and any(k == 'cmd' and LAUNCH.search(raw) for t, k, raw, _ in _between(ev, _shift(d['start'], -3), _shift(d['start'], 1))):
                best.append((0.5, 'time', p['id'], d['start']))
        if not best: continue
        best.sort(key=lambda x: -x[0])
        top = best[0]; conf = top[0]
        if len(best) > 1 and best[1][0] == conf and best[1][2] != top[2]: conf = 0.6  # two parents fit equally well
        out[dk] = {'d': d['id'], 'tool': d['tool'], 'parent': top[2], 'conf': conf, 'method': top[1], 'ts': top[3], 'start': d['start']}
    return out


def load(work):
    sc = set()
    for f in glob.glob(os.path.join(work, 'scores', '*.jsonl')):
        with open(f, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                try: sc.add(str(json.loads(line).get('s') or '').split(':', 1)[-1])
                except ValueError: pass
    recs = []
    with open(os.path.join(work, 'sessions.jsonl'), encoding='utf-8', errors='replace') as fh:
        for line in fh:
            try: recs.append(json.loads(line))
            except ValueError: pass
    return sc, recs


def transcripts():
    out = {}
    for p in glob.glob(os.path.expanduser('~/.claude/projects/*/*.jsonl')):
        if not SECRET.search(os.path.basename(p)): out[os.path.basename(p)[:-6]] = p
    return out


def build(work, tx=None):
    sc, recs = load(work)
    tx = transcripts() if tx is None else tx
    delegates = {key(r): r for r in recs if not r.get('interactive', True) and not r.get('subagent') and not r.get('harness')
                 and not r.get('noise') and r.get('start') and (r.get('typed') or r.get('actions'))}
    parents = {r['id']: r for r in recs if r['id'] in sc and r['id'] in tx}
    keys = set(delegates)
    scanned = {pid: scan_parent(tx[pid], keys) for pid in parents}
    links = link(delegates, parents, scanned)
    # Second hop: headless Claude sessions that were themselves delegates can brief further delegates.
    mids = {links[k]['d']: links[k] for k in links if links[k]['tool'] == 'claude-code' and links[k]['conf'] >= CREDIT and links[k]['d'] in tx}
    if mids:
        mrecs = {r['id']: r for r in recs if r['id'] in mids}
        for mid in mrecs: scanned[mid] = scan_parent(tx[mid], keys)
        rest = {k: v for k, v in delegates.items() if k not in links or links[k]['conf'] < CREDIT}
        for k, l2 in link(rest, mrecs, scanned).items():
            up = mids[l2['parent']]
            conf = round(up['conf'] * l2['conf'], 2)
            if k in links and links[k]['conf'] >= conf: continue
            links[k] = {**l2, 'parent': up['parent'], 'via_session': l2['parent'], 'conf': conf, 'method': 'chain:' + l2['method'], 'ts': up['ts']}
    allw = {}
    for _, w, _ in scanned.values(): allw.update(w)
    seen_brief = collections.defaultdict(list)
    for k, l in sorted(links.items(), key=lambda x: x[1]['start']):
        b = brief_of(delegates[k], allw)
        l['kinds'] = classify(b)
        l['brief'] = (delegates[k]['typed'][0][1] if delegates[k].get('typed') else '')[:240]
        # A re-run: the very same opening brief sent again by the same parent after the earlier run ended (a shared
        # template prefix is not enough, so the whole opening has to match).
        sig = (l['parent'], norm(l['brief'] and delegates[k]['typed'][0][1]))
        if len(sig[1]) >= 60:
            l['retry'] = sum(1 for j in seen_brief[sig] if delegates[j]['end'] <= delegates[k]['start']); seen_brief[sig].append(k)
    gates = collections.defaultdict(list)
    for l in links.values():
        if l['conf'] < CREDIT: continue
        for kind in l['kinds']:
            gates[l['parent']].append({'kind': kind, 'ts': l['ts'][5:16], 'tool': l['tool'], 'd': l['d'], 'conf': l['conf'], 'retry': l.get('retry', 0)})
    by_m = collections.Counter(l['method'].split(':')[0] for l in links.values())
    res = {'links': links, 'gates': dict(gates),
           'stats': {'delegates': len(delegates), 'parents': len(parents), 'linked': len(links),
                     'credited': sum(l['conf'] >= CREDIT for l in links.values()), 'by_method': dict(by_m),
                     'reviewers': sum('review' in l['kinds'] for l in links.values() if l['conf'] >= CREDIT),
                     'done_briefs': sum('done_brief' in l['kinds'] for l in links.values() if l['conf'] >= CREDIT),
                     'retries': sum(1 for l in links.values() if l.get('retry') and l['conf'] >= CREDIT)}}
    with open(os.path.join(work, 'delegate_links.json'), 'w', encoding='utf-8') as fh: json.dump(res, fh, indent=1)
    return res


def audit(work, n, method='', seed=7):
    """A spread of links across methods, tools and months, each with the parent's evidence line, for a hand check."""
    res = json.load(open(os.path.join(work, 'delegate_links.json'), encoding='utf-8'))
    L = [l for l in res['links'].values() if l['method'].startswith(method)]; random.seed(seed); random.shuffle(L)
    by = collections.defaultdict(list)
    for l in L: by[(l['method'].split(':')[0], l['tool'], l['start'][:7])].append(l)
    pick, i = [], 0
    while len(pick) < n and any(by.values()):
        for k in sorted(by):
            if by[k] and len(pick) < n: pick.append(by[k].pop())
    tx = transcripts()
    for l in pick:
        ev, _, ment = scan_parent(tx[l['parent']], {l['d'] if l['tool'] != 'codex' else UUID.findall(l['d'])[-1]})
        near = [e for e in ev if e[1] == 'cmd' and -30 <= mins(e[0], l['start']) <= 2]
        print(f"=== {l['tool']} {l['d']} start {l['start']}  parent {l['parent']}  {l['method']} conf {l['conf']} kinds {l['kinds']} retry {l.get('retry', 0)}")
        print('  BRIEF:', l['brief'][:220].replace('\n', ' '))
        for e in near[-2:]: print(f'  PARENT CMD {e[0]}:', e[2][:300].replace('\n', ' '))
        if ment: print('  PARENT MENTIONS ID at', list(ment.values())[0])


def main(a):
    if a.audit: return audit(a.work, a.audit, a.method, a.seed)
    res = build(a.work)
    s = res['stats']
    print(f'delegate_links.json: {s["linked"]} of {s["delegates"]} delegate runs linked to a scored session ({s["by_method"]}); '
          f'{s["credited"]} credited at {CREDIT}+ confidence: {s["reviewers"]} reviewers, {s["done_briefs"]} briefs with a done section, {s["retries"]} re-runs.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--work', required=True)
    ap.add_argument('--audit', type=int, default=0)
    ap.add_argument('--method', default='', help='audit only links made this way (id, brief, chain, time)')
    ap.add_argument('--seed', type=int, default=7)
    main(ap.parse_args())
