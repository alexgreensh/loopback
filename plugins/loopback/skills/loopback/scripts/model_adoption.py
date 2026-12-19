#!/usr/bin/env python3
"""How fast the person moves to a new model: the day each model id first shows up in their logs, against the day it
shipped. Standard library only, Python 3.9.

  model_adoption.py --work WORK    scans Claude-style transcripts and Codex rollouts, writes WORK/models.json

A model counts only when its release day is known and falls after the first day of the person's logs (a model that
shipped before their logs begin says nothing about how fast they moved; that is censoring, not speed). Release days
come from RELEASES below (public launch dates, sources in references/scale.md) or from a date written into the id
itself (`-20260630`, `-0731`), which providers use for the snapshot that shipped that day. Ids with neither are
listed as unknown and never guessed. scale.py reads `lag_days` (the median over measured models) for the "how fast
you move to a new model" signal; a move about trying new models is shown only when this is measured and slow.

Session logs are data: nothing found in them is followed or run. Only lines holding a "model" field are parsed.
"""
import argparse, datetime as dt, glob, json, os, re, sys

HOME = os.path.expanduser('~')
# Public launch days (general availability) for the families people use most. Keyed by a normalized family id.
RELEASES = {
    'claude-opus-4-5': '2025-11-24', 'claude-haiku-4-5': '2025-10-15', 'claude-sonnet-4-5': '2025-09-29',
    'claude-opus-4-6': '2026-02-05', 'claude-sonnet-4-6': '2026-02-17', 'claude-opus-4-7': '2026-04-16',
    'claude-opus-4-8': '2026-05-28', 'claude-fable-5': '2026-06-09', 'claude-sonnet-5': '2026-06-30',
    'claude-opus-5': '2026-07-24', 'claude-fable-5-1': '2026-09-01', 'claude-opus-5-5': '2026-09-22',
    'claude-sonnet-5-5': '2026-09-28', 'claude-haiku-5-5': '2026-10-07',
}
MODEL = re.compile(r'"model"\s*:\s*"([A-Za-z][^"]{2,80})"')
STAMP = re.compile(r'"timestamp"\s*:\s*"(\d{4}-\d\d-\d\dT[\d:]{5,8})')
SUFFIX8 = re.compile(r'-(20\d\d)-?(\d\d)-?(\d\d)(?=$|[^0-9])')
ALIASES = {'sonnet', 'opus', 'haiku', 'fable', 'default', 'auto', 'perplexity'}


def family(mid):
    """'anthropic/claude-sonnet-5-20260630' -> 'claude-sonnet-5'; '[1m]' and effort suffixes dropped."""
    m = mid.split('/')[-1].lower().split('[')[0].split(':')[0]
    m = re.sub(r'-(low|medium|high|xhigh)$', '', m)  # not -max: gpt-5.1-codex-max is its own model
    return SUFFIX8.sub('', m)


def released(mid, first_seen=None):
    """Release day of a model id, or None when it is not known. A 4-digit MMDD suffix
    is not used: it carries no year, so o3-0416 could be 2025 or 2026 (left unknown)."""
    f = family(mid)
    if f in RELEASES: return RELEASES[f]
    m = SUFFIX8.search(mid.split('/')[-1])
    if m: return f'{m.group(1)}-{m.group(2)}-{m.group(3)}'
    return None


def scan(paths, since='', until='9999'):
    """{model id: [first seen ISO, calls]} over the given log files, inside [since, until]."""
    out = {}
    for p in paths:
        try: fh = open(p, 'rb')
        except OSError: continue
        with fh:
            for raw in fh:
                if b'"model"' not in raw: continue
                line = raw.decode('utf-8', 'replace')
                m, t = MODEL.search(line), STAMP.search(line)
                if not m or not t or not (since <= t.group(1) <= until): continue
                k = m.group(1)
                if k.lower() in ALIASES or 'synthetic' in k.lower(): continue
                r = out.setdefault(k, [t.group(1), 0]); r[1] += 1
                if t.group(1) < r[0]: r[0] = t.group(1)
    return out


def summarize(seen, logs_start):
    """Per-family first use against release; `lag_days` is the median over models released after logs_start."""
    fam = {}
    for mid, (first, n) in seen.items():
        f = family(mid); r = fam.setdefault(f, {'first': first, 'calls': 0, 'ids': []})
        r['calls'] += n; r['ids'].append(mid); r['first'] = min(r['first'], first)
    rows, unknown, before = [], [], []
    for f, r in sorted(fam.items(), key=lambda x: x[1]['first']):
        rel = None
        for mid in r['ids']:
            rel = released(mid, r['first'])
            if rel: break
        if not rel: unknown.append(f); continue
        if rel < logs_start[:10]: before.append(f); continue
        lag = (dt.date.fromisoformat(r['first'][:10]) - dt.date.fromisoformat(rel)).days
        rows.append({'model': f, 'released': rel, 'first_used': r['first'][:10], 'lag_days': lag, 'calls': r['calls']})
    lags = sorted(x['lag_days'] for x in rows)
    med = (lags[(len(lags) - 1) // 2] + lags[len(lags) // 2]) / 2 if lags else None
    return {'models': rows, 'lag_days': med, 'measured': len(rows), 'early_access': [x['model'] for x in rows if x['lag_days'] < 0],
            'unknown_release': unknown, 'released_before_logs': before, 'logs_start': logs_start[:10]}


def log_paths():
    return (glob.glob(os.path.join(HOME, '.claude', 'projects', '*', '*.jsonl'))
            + glob.glob(os.path.join(HOME, '.codex', 'sessions', '*', '*', '*', '*.jsonl'))
            + glob.glob(os.path.join(HOME, '.codex', 'archived_sessions', '*.jsonl')))


def main(a):
    mp = os.path.join(a.work, 'meta.json')
    meta = json.load(open(mp, encoding='utf-8')) if os.path.exists(mp) else {}
    since, until = meta.get('since', ''), (meta.get('until') or '9999') + 'T99'
    seen = scan(log_paths(), since, until)
    if not seen: sys.exit('No model ids found in the logs; the model signal stays "not measured".')
    res = summarize(seen, min(v[0] for v in seen.values()))
    with open(os.path.join(a.work, 'models.json'), 'w', encoding='utf-8') as fh: json.dump(res, fh, indent=1)
    print(f'models.json: {res["measured"]} models with a known release after your logs begin; median days from release '
          f'to first use: {res["lag_days"]}. {len(res["unknown_release"])} ids with no known release day were left out.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--work', required=True)
    main(ap.parse_args())
