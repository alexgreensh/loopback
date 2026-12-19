"""Personal facts the Elad Gil scale section needs beyond the placement signals. Standard library only, Python 3.9.

Each reader returns None when its data is absent, so the section never invents a fact:
  models(work)        how fast the person moves to a new model (WORK/models.json, from model_adoption.py)
  steered_job(work)   the kind of work that took the most of the person's own messages lately (scores)
  team_days(work)     days lately when ten or more launched sessions worked on one ask at once (delegate_links.json)
"""
import collections, datetime as dt, glob, json, os

KIND_WORDS = {'bug-fix': 'fixing bugs', 'feature-build': 'building new features', 'writing': 'writing',
              'release-operations': 'shipping releases', 'configuration': 'setting up tools', 'investigation': 'investigating problems',
              'research': 'research', 'design': 'design work', 'analysis': 'analysis', 'refactor': 'cleaning up code'}


def _load(work, name):
    p = os.path.join(work, name)
    if not os.path.exists(p): return None
    try:
        with open(p, encoding='utf-8') as fh: return json.load(fh)
    except (OSError, ValueError): return None


def models(work):
    m = _load(work, 'models.json')
    if not m or (m.get('measured') or 0) < 3 or m.get('lag_days') is None: return None
    return m


def steered_job(work, since=None, min_eps=20):
    """{'kind', 'words', 'msgs_per_task', 'share', 'episodes'} for the kind of work that took the largest share of
    the person's messages in the late period (aggregate.json periods), or None."""
    agg = _load(work, 'aggregate.json') or {}
    since = since or ((agg.get('periods') or {}).get('late') or [''])[0]
    turns, n = collections.Counter(), collections.Counter()
    for f in glob.glob(os.path.join(work, 'scores', '*.jsonl')):
        with open(f, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                try: e = json.loads(line)
                except ValueError: continue
                k = e.get('kind')
                if not k or k == 'other' or str(e.get('date') or '') < since: continue
                turns[k] += int(e.get('turns') or 0); n[k] += 1
    tot = sum(turns.values())
    cand = [k for k in turns if n[k] >= min_eps]
    if not cand or not tot: return None
    k = max(cand, key=lambda x: turns[x])
    return {'kind': k, 'words': KIND_WORDS.get(k, k.replace('-', ' ')), 'msgs_per_task': round(turns[k] / n[k], 1),
            'share': round(100 * turns[k] / tot), 'episodes': n[k]}


def team_days(work, size=10, days=90):
    """Distinct days in the last `days` of the window when one ask had `size`+ launched sessions running at once."""
    d = _load(work, 'delegate_links.json')
    if not d: return None
    L = [l for l in d.get('links', {}).values() if l.get('conf', 0) >= 0.8]
    if not L: return 0
    last = max(l['start'] for l in L)[:10]
    lo = (dt.date.fromisoformat(last) - dt.timedelta(days=days)).isoformat()
    by = collections.defaultdict(list)
    for l in L:
        if l['start'][:10] >= lo: by[l['parent']].append(l['start'])
    hit = set()
    for starts in by.values():  # launched within one hour of each other counts as one team
        starts.sort()
        j = 0
        for i, s in enumerate(starts):
            while _hours(starts[j], s) > 1: j += 1
            if i - j + 1 >= size: hit.add(s[:10])
    return len(hit)


def _hours(a, b):
    return (dt.datetime.fromisoformat(b[:19]) - dt.datetime.fromisoformat(a[:19])).total_seconds() / 3600
