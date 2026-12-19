#!/usr/bin/env python3
"""Hand audit of system-gate credit: prints a spread of episodes whose missed check was counted as done by the
person's system, with what the reader needs to judge it. Standard library only, Python 3.9.

  gate_audit.py --work WORK --n 40    after system_gates.py and delegate_links.py

For each credited call it shows the episode's quote and window, the person's messages inside that window, and the
gate (what ran, when, the message the person typed just before it). The reader marks it right when the gate checked
that episode's own work, wrong when it belongs to another episode or to no ask at all. The sample is spread across
months, tools and gate kinds (in-session review agents, done-gates, briefs, and checks run in launched sessions).
"""
import argparse, collections, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggregate, system_gates  # noqa: E402


def main(a):
    eps = aggregate.load(a.work, write=False)
    system_gates.apply(a.work, eps)
    win = system_gates.windows(a.work, eps)
    sg = json.load(open(os.path.join(a.work, 'system_gates.json'), encoding='utf-8')).get('sessions', {})
    dl_p = os.path.join(a.work, 'delegate_links.json')
    dl = json.load(open(dl_p, encoding='utf-8')) if os.path.exists(dl_p) else {'links': {}}
    briefs = collections.defaultdict(dict)
    for l in dl['links'].values(): briefs[l['parent']][l['ts'][5:16]] = f"{l['tool']}: {l.get('brief', '')[:160]}"
    flips = [(e, h, r) for e in eps for h, r in e['t'].items() if r.get('sys_gate')]
    random.seed(a.seed); random.shuffle(flips)
    strata = collections.defaultdict(list)
    for f in flips: strata[(f[0]['date'][:7], f[2]['sys_gate'].split(':')[0], f[0].get('tool'))].append(f)
    pick = []
    while len(pick) < a.n and any(strata.values()):
        for k in sorted(strata):
            if strata[k] and len(pick) < a.n: pick.append(strata[k].pop())
    msgs = system_gates._typed_times(a.work, {e['s'] for e, _, _ in pick})
    for e, h, r in pick:
        w = win.get(e['ep']) or ('', None)
        t = r['why'].split(' ran at ')[1].split(' ')[0] if ' ran at ' in r['why'] else ''
        m = msgs.get(e['s']) or []
        inside = [x for x in m if x[0] >= w[0] and (w[1] is None or x[0] < w[1])]
        before = [x for x in m if x[0] <= t][-1:] if t else []
        what = (sg.get(e['s'], {}).get('desc') or {}).get(t) or briefs[e['s']].get(t, '')
        print(f"=== {e['ep']} {e['date']} {e.get('tool')} {h} via {r['sys_gate']}  window {w[0] or 'start'} .. {w[1] or 'end'}  ({len(inside)} msgs, {len(m)} in session)")
        print('  QUOTE:', (e.get('quote') or '')[:160])
        for x in inside[:2]: print(f'  IN  {x[0]}:', x[1][:150].replace('\n', ' '))
        print(f'  GATE {t}:', r['why'].split(' (scorer saw')[0][:120], '|', what[:170].replace('\n', ' '))
        for x in before: print(f'  LAST MSG BEFORE GATE {x[0]}:', x[1][:150].replace('\n', ' '))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--work', required=True)
    ap.add_argument('--n', type=int, default=40)
    ap.add_argument('--seed', type=int, default=5)
    main(ap.parse_args())
