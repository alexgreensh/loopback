#!/usr/bin/env python3
"""How much the Elad Gil placement and moves depend on our cutoffs. Standard library only, Python 3.9.

  scale_sensitivity.py --work WORK     prints the placement and moves under every shifted cutoff

The cutoffs in scale.py are judgment calls (Gil gives none). This moves them and reports what changes: every percent
cutoff (right first time, habits, agent-started sessions) by 10 points down and up, every ratio cutoff (growth, steps
per message, agent hours, agents at once, days to a new model) by 10% down and up, one signal at a time and all at
once, and the 60% "already does it" line for habits to 50% and 70%. A placement that holds under all of these says
something about the person, not about where we drew the lines. references/scale.md records the result for the two
reference people (a power user and a chat-first user); tests/test_scale.py keeps it true.
"""
import argparse, copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scale  # noqa: E402

PCT = {'first_time', 'habits', 'agent_started'}


def _shift(cuts, sid, d):
    if not cuts: return cuts
    if sid in PCT: return tuple(None if c is None else c + 10 * d for c in cuts)
    return tuple(None if c is None else c * (1 + 0.1 * d) for c in cuts)


def replace(res, cuts):
    """res with each signal re-stepped under `cuts` ({id: cuts}), then placed the way compute() places it."""
    r = copy.deepcopy(res)
    for s in r['signals']:
        s['cuts'] = cuts.get(s['id'], s['cuts'])
        s['rung'] = scale.rung(s['value'], s['cuts'], s['id'] in scale.LOWER)
    scale.place(r)
    return r


def scenarios(res):
    """[(name, res, done_habit)] for every shift, the unshifted placement first."""
    base = {s['id']: s['cuts'] for s in res['signals']}
    out = [('as set', res, scale.DONE_HABIT)]
    for d, word in ((-1, 'lower'), (1, 'higher')):
        out.append((f'all cutoffs {word}', replace(res, {k: _shift(v, k, d) for k, v in base.items()}), scale.DONE_HABIT))
        for k, v in base.items():
            out.append((f'{k} {word}', replace(res, {k: _shift(v, k, d)}), scale.DONE_HABIT))
        out.append((f'"already does it" line at {round(100 * (scale.DONE_HABIT + 0.1 * d))}%', res, scale.DONE_HABIT + 0.1 * d))
    return out


def run(res):
    """[(name, placement label, point, move titles)] across all scenarios."""
    rows, keep = [], scale.DONE_HABIT
    try:
        for name, r, dh in scenarios(res):
            scale.DONE_HABIT = dh
            rows.append((name, scale.range_label(r), r['point'], [m['title'] for m in scale.moves(r)]))
    finally:
        scale.DONE_HABIT = keep
    return rows


def main(a):
    res = scale.compute(a.work)
    if not res.get('placed'): sys.exit('Not placed: fewer than three signals.')
    rows = run(res)
    base = rows[0]
    print(f'As set: {base[1]}; moves: ' + ' | '.join(t[:60] for t in base[3]))
    same_p = sum(r[2] == base[2] for r in rows); same_m = sum(set(r[3]) == set(base[3]) for r in rows)
    same_l = sum(r[1] == base[1] for r in rows)
    for name, lab, p, mv in rows[1:]:
        diff = [t[:50] for t in mv if t not in base[3]]
        print(f'  {name:<34} {lab:<22} ' + ('same moves' if not diff else 'new: ' + ' | '.join(diff)))
    print(f'Placement step unchanged in {same_p} of {len(rows)} scenarios; range shown unchanged in {same_l}; move set unchanged in {same_m}.')
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as fh: json.dump(rows, fh, indent=1)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--work', required=True)
    ap.add_argument('--json')
    main(ap.parse_args())
