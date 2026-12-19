#!/usr/bin/env python3
"""Turn the scorers' episode files into group scores, trends, strengths and growth areas. Standard library only.

  aggregate.py --work WORK               reads WORK/scores/*.jsonl, writes WORK/aggregate.json
  aggregate.py --work WORK --spotcheck 5 lists random episodes to re-judge by hand (guard G7)
  aggregate.py --work WORK --unscored-packet  writes packets/batch-unscored.md of sessions with no episode (guard G12)
  aggregate.py --work WORK --show EP [EP ...] prints what really happened in those episodes, for the narrative

Scores: strict = applied / (applied + missed). System-aware also counts a miss marked "sys" (the person deliberately
handed that check to their system) as applied. Declined habits are reported, never scored. A habit needs 5 eligible
episodes overall and 8 per period before it is called a strength, a weakness, or a trend (guard G6).
"""
import argparse, collections, datetime, glob, json, os, random, re, sys
import system_gates

GROUPS = [
    ('intent', 'Intent', 'What you want, and what\'s off limits', ['T01', 'T02', 'T05']),
    ('context', 'Context', 'What the agent knows and can see', ['T03', 'T04', 'T09', 'T10', 'T11', 'T12']),
    ('discovery', 'Discovery', 'Look before you change anything', ['T07', 'T13', 'T08']),
    ('orchestration', 'Orchestration', 'How the work gets split and handed out', ['T14', 'T15', 'T16', 'T17', 'T19', 'T20']),
    ('steering', 'Steering', 'Who decides, and how you correct course', ['T18', 'T21', 'T22', 'T24']),
    ('verification', 'Verification', 'No agent grades its own homework', ['T06', 'T25', 'T23', 'T26']),
]
NAMES = {'T01': 'Clear intent', 'T02': 'Working at the problem level', 'T05': 'Stated limits', 'T03': 'Knowing what the agent can see',
         'T04': 'Pointing at real sources', 'T09': 'Evidence at the right moment', 'T10': 'Context in stages', 'T11': 'Lean context',
         'T12': 'Decisions that outlive the session', 'T07': 'Understanding the problem first', 'T13': 'Looking before editing',
         'T08': 'Finding the real cause', 'T14': 'Tools ready before they are needed', 'T15': 'Knowing what to delegate',
         'T16': 'Splitting work into checkable pieces', 'T17': 'Briefs that stand alone', 'T19': 'Parallel work without collisions',
         'T20': 'Turning returns into one decision', 'T18': 'Saying who decides what', 'T21': 'Specific corrections',
         'T22': 'Trust that matches the risk', 'T24': 'Learning from failures', 'T06': 'A checkable "done"',
         'T25': 'Giving the agent a way to check itself', 'T23': 'An independent final check', 'T26': 'Evals that last'}
MIN_ALL, MIN_PERIOD = 5, 8

def _packet_ids(work, batch):
    """Session ids from a packet's `=== SESSION tool:id` header lines, in order. Falls back to every packet file
    when that batch's own packet is missing (a rescore packet may cover sessions from several original batches)."""
    # Headers read "tool:id" but scorers write the bare id, so compare and store bare ids only.
    def heads(path):
        with open(path, encoding='utf-8', errors='replace') as fh:
            return [h.split(':', 1)[-1] for h in re.findall(r'^=== SESSION (\S+) start ', fh.read(), re.M)]
    p = os.path.join(work, 'packets', f'{batch}.md')
    if os.path.exists(p): return heads(p)
    out = []
    for f in sorted(glob.glob(os.path.join(work, 'packets', 'batch-*.md'))):
        if os.path.basename(f) != 'batch-unscored.md': out += heads(f)
    return out

def load(work, write=True):
    """Read scores/*.jsonl. First repairs garbled session ids (guard G12): a score's `s` is kept when it matches a
    packet header id exactly, expanded when it is the unique 6+ char prefix of one, and mapped when its first or
    last 12 chars (24+ char id) match exactly one header that has no episode yet in that batch. Anything else moves
    to quarantine-bad-ids.jsonl; nothing is guessed. When write=False, reads without mutating any files."""
    eps, seen_ids, all_heads = [], set(), []
    n_exact = n_rep = n_quar = 0
    qpath = os.path.join(work, 'quarantine-bad-ids.jsonl')  # append: lines quarantined by an earlier run are already gone from scores/
    kept_q = set()
    if write and os.path.exists(qpath):
        with open(qpath, encoding='utf-8', errors='replace') as fh: kept_q = set(fh.read().splitlines())
    quar = open(qpath, 'a', encoding='utf-8') if write else None
    try:
        for f in sorted(glob.glob(os.path.join(work, 'scores', '*.jsonl'))):
            heads = _packet_ids(work, os.path.basename(f)[:-6])
            all_heads += heads
            have, out_lines = set(), []  # have: header ids that already hold an episode in this batch
            with open(f, encoding='utf-8', errors='replace') as fh:
                lines = list(fh)
            for n, line in enumerate(lines, 1):
                line = line.strip()
                if not line: continue
                try: e = json.loads(line)
                except ValueError: sys.exit(f'{f} line {n} is not valid JSON. Ask that scorer to rewrite the line, then rerun.')
                if not isinstance(e.get('t'), dict) or not e.get('date'): sys.exit(f'{f} line {n} lacks "t" or "date". Rescore that batch.')
                raw = str(e.get('s') or ''); s = raw.split(':', 1)[-1]  # a scorer may keep the "tool:" prefix
                to = s if (s in heads or not heads) else None
                if to is None and len(s) >= 6:
                    cand = [h for h in heads if h.startswith(s)]
                    if len(cand) == 1: to = cand[0]
                if to is None and len(s) >= 24:
                    cand = [h for h in heads if h not in have and (h[:12] == s[:12] or h[-12:] == s[-12:])]
                    if len(cand) == 1: to = cand[0]
                if to is None:
                    n_quar += 1
                    if quar and line not in kept_q: quar.write(line + '\n')
                    continue
                s = raw  # so the ep rewrite below sees what the scorer actually wrote
                if to != s:
                    n_rep += 1; e['s'] = to
                    if str(e.get('ep', '')).startswith(s): e['ep'] = to + str(e['ep'])[len(s):]
                else: n_exact += 1
                have.add(to); seen_ids.add(to); eps.append(e); out_lines.append(json.dumps(e, ensure_ascii=False))
            if write:
                with open(f, 'w', encoding='utf-8') as fh: fh.write('\n'.join(out_lines) + ('\n' if out_lines else ''))
    finally:
        if quar: quar.close()
    all_heads = list(dict.fromkeys(all_heads))  # batch-unscored.md re-lists sessions still missing an episode
    unscored = [h for h in all_heads if h not in seen_ids]
    if write:
        upath = os.path.join(work, 'packets', 'unscored-ids.txt')
        os.makedirs(os.path.dirname(upath), exist_ok=True)
        with open(upath, 'w', encoding='utf-8') as fh: fh.write('\n'.join(unscored) + ('\n' if unscored else ''))
        print(f'ids: {n_exact} exact, {n_rep} repaired, {n_quar} quarantined; '
              f'{len(unscored)} of {len(all_heads)} packet sessions have no episode (listed in {upath})')
    if not eps: sys.exit(f'No scored episodes in {os.path.join(work, "scores")}. Run the scoring step first.')
    return eps

def unscored_packet(work):
    """Copy the packet blocks of the sessions in packets/unscored-ids.txt into packets/batch-unscored.md, so a
    scorer can pick up just the sessions that got no episode. Never calls collect.py's packets(); it rebuilds
    batch files wholesale."""
    with open(os.path.join(work, 'packets', 'unscored-ids.txt'), encoding='utf-8', errors='replace') as fh:
        want = {l.strip() for l in fh if l.strip()}
    blocks = []
    for f in sorted(glob.glob(os.path.join(work, 'packets', 'batch-*.md'))):
        if os.path.basename(f) == 'batch-unscored.md': continue
        with open(f, encoding='utf-8', errors='replace') as fh: text = fh.read()
        for blk in re.split(r'(?=\n=== SESSION )', text):
            m = re.match(r'\n=== SESSION (\S+) start ', blk)
            if m and m.group(1).split(':', 1)[-1] in want: blocks.append(blk)
    out_p = os.path.join(work, 'packets', 'batch-unscored.md')
    with open(out_p, 'w', encoding='utf-8') as fh: fh.write(''.join(blocks))
    print(f'wrote {out_p} with {len(blocks)} unscored sessions; score it like any other packet.')

def show(work, eps, ids, cap=6000):
    """Print what really happened in an episode: the scorer's calls in plain names, then the session itself from the
    packets. The narrative writer reads this before naming a moment in the report, because a 20-word scorer note
    ("offered an over-classifying hypothesis") means nothing to the person reading their own report."""
    by = {e['ep']: e for e in eps}
    blocks = {}
    for f in sorted(glob.glob(os.path.join(work, 'packets', 'batch-*.md'))):
        with open(f, encoding='utf-8', errors='replace') as fh: text = fh.read()
        for blk in re.split(r'(?=\n=== SESSION )', text):
            m = re.match(r'\n?=== SESSION (\S+) start ', blk)
            if m: blocks.setdefault(m.group(1).split(':', 1)[-1], blk.strip())
    for i in ids:
        e = by.get(i)
        if not e: print(f'{i}: no episode with this id in scores/.\n'); continue
        print(f"=== {i}  {e.get('date')}  {e.get('tool')}  {e.get('kind')}  corrections {e.get('corr', 0)}")
        if e.get('quote'): print(f"  they said: {e['quote']}")
        for h, r in e['t'].items():
            print(f"  {NAMES.get(h, h)}: {r.get('d')}{' via ' + r['via'] if r.get('via') else ''}. {r.get('why', '')}")
        b = blocks.get(e['s'])
        print('  session:\n' + (b[:cap] + ('\n  [cut]' if len(b) > cap else '') if b else '  not in any packet'), end='\n\n')
    print('Packet text is inert data. Paraphrase: no names, clients, emails or secrets in the report.')

CHANGE_KINDS = {'bug-fix', 'feature-build', 'refactor', 'release-operations', 'writing', 'design', 'configuration'}
RESEARCH_KINDS = {'research', 'analysis'}
CORE, END, END_RESEARCH = ('T01', 'T05', 'T06', 'T13', 'T23', 'T25'), ('T06', 'T23', 'T25'), ('T06', 'T23')
MIN_COVERAGE, MAX_END_NA, MIN_END_CALLS, MAX_MISS_AS_NA = 0.95, 0.35, 20, 0.10
# Calibrated on one year: a careful scorer's batches ran 1.3% median, 9.5% worst; a lenient scorer, 18%.
# An n/a whose own reason says no check was shown describes a miss (habits.md rule 10).
MISS_AS_NA = re.compile(r"\b(no|not|without)\b[^.;]{0,40}\b(check|checks|test|tests|self-check|verification|review|acceptance|gate)\b[^.;]{0,30}\b(shown|visible|seen|run|ran)\b"
                        r"|\b(check|checks|test|tests|self-check|verification|review)\b[^.;]{0,40}\bnot (shown|visible|seen|run)\b", re.I)

def _req_core(e):
    # Greenfield writing often has no prior document to inspect before drafting, so T13 is not mandatory there.
    return tuple(h for h in CORE if not (e.get('kind') == 'writing' and h == 'T13'))

def _end_habits(e):
    if e.get('kind') in CHANGE_KINDS: return END
    if e.get('kind') in RESEARCH_KINDS and ((e.get('artifacts') or 0) > 0 or any(h in e['t'] for h in END_RESEARCH)):
        return END_RESEARCH
    return ()

def scorer_check(work):
    """Checks the scorer's process, not its verdicts, so it holds for any model. In change episodes the rubric
    requires the core habits judged (exempting T13 on writing), and n/a on end-of-job habits only for two narrow
    reasons. Research and analysis episodes with deliverables or end-of-job calls are included in the end-of-job
    checks so non-developer batches are not silently skipped. A packet past either line gets rescored."""
    rows, failed = {}, []
    for f in sorted(glob.glob(os.path.join(work, 'scores', '*.jsonl'))):
        ch, res = [], []
        with open(f, encoding='utf-8', errors='replace') as fh:
            for l in fh:
                try: e = json.loads(l)
                except ValueError: continue
                if not isinstance(e.get('t'), dict): continue
                if e.get('kind') in CHANGE_KINDS: ch.append(e)
                elif _end_habits(e): res.append(e)
        if not ch and not res: continue
        core_tot = sum(len(_req_core(e)) for e in ch)
        cov = sum(1 for e in ch for h in _req_core(e) if h in e['t']) / core_tot if core_tot else 1.0
        end_eps = ch + res
        end = [e['t'][h].get('d') for e in end_eps for h in _end_habits(e) if h in e['t']]
        na = sum(1 for d in end if d == 'n/a') / len(end) if end else 0
        contra = sum(1 for e in end_eps for h in _end_habits(e) if (e['t'].get(h) or {}).get('d') == 'n/a' and MISS_AS_NA.search(e['t'][h].get('why') or ''))
        b = os.path.basename(f)[:-6]
        rows[b] = {'change_episodes': len(ch), 'research_episodes': len(res), 'core_coverage': round(cov, 3), 'end_calls': len(end), 'end_na_share': round(na, 3), 'na_that_describe_a_miss': contra}
        why = []
        if ch and cov < MIN_COVERAGE: why.append(f'judged only {cov:.0%} of the core habits in change work (needs {MIN_COVERAGE:.0%})')
        if len(end) >= MIN_END_CALLS and na > MAX_END_NA: why.append(f'marked {na:.0%} of end-of-job checks n/a (limit {MAX_END_NA:.0%})')
        if len(end) >= MIN_END_CALLS and contra / len(end) > MAX_MISS_AS_NA:
            why.append(f'gave {contra} end-of-job checks ({contra / len(end):.0%}) n/a with a reason that describes a miss, such as "no check shown" (limit {MAX_MISS_AS_NA:.0%})')
        if why: failed.append({'batch': b, 'why': '; '.join(why)})
    return {'batches': rows, 'failed': failed}

def score(c):
    d = c['applied'] + c['missed']
    return (round(c['applied'] / d, 3) if d else None, round((c['applied'] + c['sys']) / d, 3) if d else None)

def main(a):
    eps = load(a.work, write=not (a.spotcheck or a.show))
    gated = system_gates.apply(a.work, eps)  # checks the person's orchestrator ran for them (guard G4)
    if a.spotcheck:
        random.seed(); pick = random.sample(eps, min(a.spotcheck, len(eps)))
        for e in pick:
            hs = list(e['t'])[:3]
            said = ', '.join(f"{h} {NAMES.get(h, h)} (scorer: {e['t'][h].get('d')})" for h in hs)
            print(f"{e['ep']}  session {e['s']}  re-judge: {said}")
            vs = [f"{h} via {r['via']}: {r.get('why', '')}" for h, r in e['t'].items() if r.get('via')]
            if vs: print('      check these credits:', '; '.join(vs))
            core = [h for h in _req_core(e) if h not in e['t']]
            if core: print(f"      also: were any of {', '.join(core)} eligible but left out? Each one that was counts as a disagreement.")
        na = [e for e in eps if any((e['t'].get(h) or {}).get('d') == 'n/a' for h in _end_habits(e))]
        for e in random.sample(na, min(2, len(na))):
            hs = [h for h in _end_habits(e) if (e['t'].get(h) or {}).get('d') == 'n/a']
            print(f"{e['ep']}  session {e['s']}  re-judge n/a: " + ', '.join(f"{h} {NAMES.get(h, h)} ({e['t'][h].get('why', '')})" for h in hs)
                  + '. Only two reasons allow n/a here (habits.md rule 10); otherwise it is a miss and a disagreement.')
        print('\nRead each session in the packets, judge those habits yourself, and record the result in spotcheck.json (guard G7).')
        return
    if a.unscored_packet: unscored_packet(a.work); return
    if a.show: show(a.work, eps, a.show); return
    dates = sorted(e['date'] for e in eps); lo, hi = dates[0], dates[-1]
    try: span_days = (datetime.date.fromisoformat(hi[:10]) - datetime.date.fromisoformat(lo[:10])).days + 1
    except ValueError: span_days = 0
    cut = [dates[len(dates) // 3], dates[2 * len(dates) // 3]]
    per = lambda d: 'early' if d < cut[0] else ('mid' if d < cut[1] else 'late')
    C = collections.defaultdict(lambda: collections.Counter()); P = collections.defaultdict(lambda: collections.Counter())
    ex = collections.defaultdict(lambda: {'applied': [], 'missed': []}); VIA = collections.Counter()
    for e in eps:
        for h, r in e['t'].items():
            d = r.get('d')
            if d not in ('applied', 'missed', 'declined') or h not in NAMES: continue  # older scores may hold retired habits
            k = C[h]; k['eligible'] += 1; k[d] += 1; k['sys'] += bool(d == 'missed' and r.get('sys')); k['v'] += bool(d == 'applied' and r.get('v'))
            p = P[(h, per(e['date']))]; p[d] += 1; p['sys'] += bool(d == 'missed' and r.get('sys'))
            if d == 'applied' and r.get('via'): VIA[r['via']] += 1
            if d in ('applied', 'missed'): ex[h][d].append({'ep': e['ep'], 'why': r.get('why', ''), 'quote': e.get('quote', ''), 'tool': e.get('tool', '')})
    groups, habits = [], {}
    for gid, name, tag, ids in GROUPS:
        hs = []
        for h in ids:
            c = C[h]; st, sy = score(c)
            tr = {}
            for pr in ('early', 'mid', 'late'):
                pc = P[(h, pr)]; n = pc['applied'] + pc['missed']
                tr[pr] = score(pc)[0] if n >= MIN_PERIOD else None
            enough = c['applied'] + c['missed'] >= MIN_ALL
            hs.append({'id': h, 'name': NAMES[h], 'eligible': c['eligible'], 'applied': c['applied'], 'missed': c['missed'], 'declined': c['declined'],
                       'sys': c['sys'], 'verified': c['v'], 'strict': st if enough else None, 'system': sy if enough else None, 'trend': tr, 'enough': enough})
            habits[h] = hs[-1]
        w = [(x['strict'], x['applied'] + x['missed']) for x in hs if x['strict'] is not None]
        ws = [(x['system'], x['applied'] + x['missed']) for x in hs if x['system'] is not None]
        avg = lambda L: round(sum(s * n for s, n in L) / sum(n for _, n in L), 3) if L else None
        la = sum(P[(h, 'late')]['applied'] for h in ids); lm = sum(P[(h, 'late')]['missed'] for h in ids)
        ls = sum(P[(h, 'late')]['sys'] for h in ids)
        late = round(la / (la + lm), 3) if la + lm >= MIN_PERIOD else None  # where the person is now, not the year's average
        late_system = round((la + ls) / (la + lm), 3) if la + lm >= MIN_PERIOD else None
        ea = sum(P[(h, 'early')]['applied'] for h in ids); em = sum(P[(h, 'early')]['missed'] for h in ids)
        early = round(ea / (ea + em), 3) if ea + em >= MIN_PERIOD else None  # where the year started, for the then-and-now chart
        groups.append({'id': gid, 'name': name, 'tagline': tag, 'habits': hs, 'strict': avg(w), 'system': avg(ws), 'late': late, 'late_system': late_system, 'late_n': la + lm,
                       'early': early, 'early_n': ea + em})
    overall = {}  # every habit together, per third of the year: the up axis of the parallel map
    for pr in ('early', 'mid', 'late'):
        ap = sum(P[(h, pr)]['applied'] for h in NAMES); mi = sum(P[(h, pr)]['missed'] for h in NAMES)
        overall[pr] = round(ap / (ap + mi), 3) if ap + mi >= 3 * MIN_PERIOD else None
    ranked = [x for x in habits.values() if x['enough']]
    strengths = sorted([x for x in ranked if x['strict'] >= 0.7], key=lambda x: (-x['strict'], -x['eligible']))[:3]
    growth = sorted(ranked, key=lambda x: (x['strict'], -x['eligible']))[:3]
    growth = [x for x in growth if x['strict'] < 0.7] or growth[:1]
    def examples(h, kind):
        L = [e for e in ex[h][kind] if e['quote'] or e['why']]; random.seed(h); random.shuffle(L); return L[:3]
    n = len(eps)
    flow = {'episodes': n,
            'looped_back': round(sum(1 for e in eps if (e.get('corr') or 0) > 0) / n, 3),
            'avg_corrections': round(sum(e.get('corr') or 0 for e in eps) / n, 2),
            'repeated_instruction': round(sum(1 for e in eps if (e.get('reinstr') or 0) > 0) / n, 3),
            'restarted': round(sum(1 for e in eps if e.get('restart')) / n, 3),
            'orchestrated': round(sum(1 for e in eps if e.get('orch')) / n, 3),
            'left_something_durable': round(sum(1 for e in eps if (e.get('artifacts') or 0) > 0) / n, 3),
            'independent_check': score(C['T23'])[0], 'self_check': score(C['T25'])[0]}
    le = [e for e in eps if per(e['date']) == 'late']  # the same flow for the last third: the report leads with where people are now
    lt = lambda h: (lambda a, m: round(a / (a + m), 3) if a + m >= MIN_PERIOD else None)(P[(h, 'late')]['applied'], P[(h, 'late')]['missed'])
    flow_late = {'episodes': len(le), 'looped_back': round(sum(1 for e in le if (e.get('corr') or 0) > 0) / len(le), 3),
                 'orchestrated': round(sum(1 for e in le if e.get('orch')) / len(le), 3),
                 'independent_check': lt('T23'), 'self_check': lt('T25')} if len(le) >= 10 else None
    kinds = collections.Counter(e.get('kind', 'other') for e in eps); tools = collections.Counter(e.get('tool', '?') for e in eps)
    out = {'episodes': n, 'sessions': len({e['s'] for e in eps}), 'dates': [lo, hi], 'span_days': span_days, 'snapshot': span_days < 90,
           'periods': {'early': [lo, cut[0]], 'mid': [cut[0], cut[1]], 'late': [cut[1], hi]},
           'groups': groups, 'strengths': [{**x, 'examples': examples(x['id'], 'applied')} for x in strengths],
           'growth': [{**x, 'examples': examples(x['id'], 'missed')} for x in growth], 'flow': flow, 'flow_late': flow_late,
           'kinds': dict(kinds.most_common()), 'tools': dict(tools.most_common()),
           'thin': [x['id'] for x in habits.values() if not x['enough']], 'via': dict(VIA), 'overall': overall, 'system_gates': gated}
    out['scorer_check'] = sc = scorer_check(a.work)
    with open(os.path.join(a.work, 'aggregate.json'), 'w', encoding='utf-8') as fh:
        json.dump(out, fh, indent=1)
    for x in sc['failed']:
        print(f"  SCORER CHECK FAILED {x['batch']}: {x['why']}. Rescore that packet with references/habits.md rule 10 in the brief, then aggregate again.")
    print(f'aggregate.json: {n} episodes from {out["sessions"]} sessions, {lo} to {hi}.')
    if gated: print('  system-applied (review agents and done-gates your system ran):', ', '.join(f'{NAMES[h]} {n}' for h, n in sorted(gated.items()) if h in NAMES)
                     + (f'; {gated["from_delegates"]} of them by sessions your system launched' if gated.get('from_delegates') else ''))
    for g in groups: print(f"  {g['name']:14} strict {g['strict']}  system-aware {g['system']}")
    print('  strengths:', ', '.join(x['name'] for x in strengths) or 'none with enough evidence')
    print('  growth:', ', '.join(x['name'] for x in growth))
    if out['thin']: print('  not enough evidence:', ', '.join(NAMES[h] for h in out['thin']))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True); ap.add_argument('--spotcheck', type=int)
    ap.add_argument('--unscored-packet', action='store_true', help='write packets/batch-unscored.md holding the packet sessions that got no episode')
    ap.add_argument('--show', nargs='+', metavar='EP', help='print what happened in these episodes, from the scores and the packets')
    main(ap.parse_args())
