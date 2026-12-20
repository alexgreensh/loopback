"""Where the person sits on Elad Gil's scale ("AI 10X acceleration in 2027", Dec 17 2026), and how to climb it.

Gil splits AI users into the 99% (chat apps, roughly linear), the 1% (AI-native, adopt tools aggressively, run agent
teams, "massively accelerated") and the 0.0001% (inside the frontier labs, models before release). Most people who
run Loopback are in his 99%, so the section is built for them first: signals lean on outcomes and adoption (work
finished, work right the first time, how much the AI does per message, habits), with at most two orchestration
signals, and no single signal can pull the placement up on its own. Moves come from a per-rung bank
(scale_moves.py) in plain words.

Every cutoff is a judgment call. They live in SIGNALS below and are argued in references/scale.md; change both
together. Standard library only, Python 3.9.
"""
import html, json, math, os, re
import report_nav, scale_curve, scale_moves, scale_personal

E = html.escape
MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

# Rungs, bottom to top. Gil names only the 99%, the 1% and the 0.0001%; top 10%, 0.5% and 0.1% are our steps between.
RUNGS = [
    ('The 99%', 'You chat with AI one question at a time. Gil: roughly linear, living in the world of a year or two ago.'),
    ('Top 10%', 'Agents finish real tasks for you, but you still start and check almost everything.'),
    ('Top 1%', 'Gil\'s 1%: agents start a good share of your work and what you get done keeps compounding.'),
    ('Top 0.5%', 'Agents run your day: long runs without you, several at once, checks built in.'),
    ('Top 0.1%', 'Teams of agents on one job as routine, and most work checked before you see it.'),
]
LAB = ('Top 0.0001%', 'Inside the frontier labs, with models before release. Your own logs can\'t show this, so nobody is placed here.')

# id, plain name, cutoffs for rungs 1..4 (None: cannot lift past the rung below), kind. Two orchestration signals at most.
SIGNALS = [
    ('growth', 'How fast the work you finish is growing', (1.5, 3, 5, 10), 'outcome'),
    ('first_time', 'Tasks that came out right without a correction', (35, 50, None, None), 'outcome'),
    ('agentic', 'Steps the AI takes for each message you send', (2, 10, 30, 80), 'adoption'),
    ('attention', 'Hours your agents work for each hour of yours', (1.5, 4, 10, 25), 'adoption'),
    ('habits', 'Good habits you keep when they matter', (50, 65, 78, 88), 'habit'),
    ('agent_started', 'Sessions your agents start, not you', (10, 40, 70, 90), 'orchestration'),
    ('swarm', 'Agents running at the same moment on a typical day, background ones included', (2, 4, 7, 10), 'orchestration'),
    ('model_lag', 'How soon you start using a new model', (90, 30, 14, 7), 'adoption'),
]
LOWER = {'model_lag'}  # days after launch: fewer is better
NAME = {s[0]: s[1] for s in SIGNALS}


def _load(work, name):
    p = os.path.join(work, name)
    if not os.path.exists(p): return None
    try:
        with open(p, encoding='utf-8') as fh: return json.load(fh)
    except (OSError, ValueError): return None


def mname(mo): return f'{MON[int(mo[5:7]) - 1]} {mo[:4]}'
def pc(v): return f'{round(v)}%'
def about(v): return f'about {round(v):,}' if v >= 10 else f'about {fmt(v)}'  # plain, for people
def fmt(v): return f'{v:,.0f}' if abs(v) >= 100 else (f'{v:.1f}'.rstrip('0').rstrip('.') if v % 1 else f'{v:.0f}')
def label(i): return RUNGS[i][0]
def low(t): return t[:1].lower() + t[1:]


def rung(value, cuts, lower=False):
    r = 0
    for c in cuts or ():
        if c is None or (value > c if lower else value < c): break
        r += 1
    return r


def _recent(metric, months, n=3):
    """Last n months with a value. Three months, so one quiet or spiky month never decides (G5)."""
    vals = (metric or {}).get('values') or {}
    return [(mo, vals[mo]) for mo in months if vals.get(mo) is not None][-n:]


def _sig(sid, value, show, **extra):
    s = next(x for x in SIGNALS if x[0] == sid)
    d = dict(id=sid, name=s[1], cuts=s[2], kind=s[3], value=value, show=show, rung=rung(value, s[2], sid in LOWER))
    d.update(extra)
    return d


def compute(work, proof=None, agg=None, meta=None):
    """Placement from the work folder's data files. Never raises on a missing file: an absent signal is listed under
    'missing' with a plain reason, and the placement uses what is there (at least three signals)."""
    proof = proof if proof is not None else (_load(work, 'proof.json') or {})
    agg = agg if agg is not None else (_load(work, 'aggregate.json') or {})
    vol = _load(work, os.path.join('volume', 'volume.json'))
    M, months = proof.get('metrics') or {}, proof.get('months') or []
    got, missing = [], []

    full = []
    if vol and vol.get('months') and vol.get('base') in vol['months']:
        full = [m for m in sorted(vol['months']) if not vol['months'][m].get('incomplete') and (vol['months'][m].get('estimated') or 0) >= 10]
        done = [m for m in full if (vol['months'][m].get('days_observed') or 0) >= 20]
        last, base = (done[-1] if done else None), vol['base']
        mb = (int(last[:4]) - int(base[:4])) * 12 + int(last[5:7]) - int(base[5:7]) if last else 0
        if mb >= 6:
            d = vol['months'][last]; lo, hi = d.get('x_range_5_95') or [d['x_base_per_day']] * 2
            k = 12 / mb
            got.append(_sig('growth', lo ** k, f'about {round(lo ** k)}x to {round(hi ** k)}x a year' if lo ** k >= 3 else f'about {fmt(lo ** k)}x to {fmt(hi ** k)}x a year', year_lo=round(lo ** k, 1), year_hi=round(hi ** k, 1),
                            x=d['x_base_per_day'], month=last, base=base))
        else: missing.append(('growth', 'needs six months of the optional work-volume step'))
    else: missing.append(('growth', 'the optional work-volume step was not run'))

    snap = bool(agg.get('snapshot'))
    fl = agg.get('flow') if snap else (agg.get('flow_late') or agg.get('flow'))
    if fl and fl.get('looped_back') is not None:
        v = 100 * (1 - fl['looped_back'])
        got.append(_sig('first_time', v, pc(v)))
    else: missing.append(('first_time', 'too few scored tasks'))

    r = _recent(M.get('work_per_message'), months)
    if r:
        v = sum(x for _, x in r) / len(r)
        got.append(_sig('agentic', v, about(v)))
    else: missing.append(('agentic', 'no agent steps in these logs'))

    r = _recent(M.get('attention'), months)
    if r:
        v = sum(x for _, x in r) / len(r)
        got.append(_sig('attention', v, about(v), latest=r[-1][1], month=r[-1][0]))
    else: missing.append(('attention', 'agent working time could not be measured'))

    ov = agg.get('overall') or {}
    hv = ov.get('late') if not snap and ov.get('late') is not None else None
    if hv is None:
        gs = [g['strict'] for g in agg.get('groups', []) if g.get('strict') is not None]
        hv = sum(gs) / len(gs) if gs else None
    if hv is not None:
        got.append(_sig('habits', 100 * hv, pc(100 * hv)))
    else: missing.append(('habits', 'no habits scored'))

    r = _recent(M.get('autonomy'), months)
    if r:
        v = sum(x for _, x in r) / len(r)
        got.append(_sig('agent_started', v, pc(v)))
    else: missing.append(('agent_started', 'no session-start data'))

    r = _recent(M.get('parallel_all'), months) or _recent(M.get('parallel'), months)  # subagents count: they are agents working for you
    if r:
        vs = sorted(x for _, x in r); v = vs[len(vs) // 2]
        sd = _recent(M.get('agents_per_day'), months)  # Alex 2026-12-19: '8' alone read as 8 sessions a day
        sdv = sorted(x for _, x in sd)[len(sd) // 2] if sd else None
        got.append(_sig('swarm', v, fmt(v) + (f', out of {about(sdv)} a day' if sdv else '')))
    else: missing.append(('swarm', 'could not be measured'))

    mdl = scale_personal.models(work)
    if mdl:
        v = mdl['lag_days']
        got.append(_sig('model_lag', v, 'on launch day, for most new models' if v <= 1 else f'about {round(v)} days after launch',
                        models=mdl['measured']))
    else: missing.append(('model_lag', 'the model step was not run, or fewer than three new models showed up'))

    td = scale_personal.team_days(work)
    out = {'signals': got, 'missing': missing, 'placed': len(got) >= 3, 'meaning': _meaning(got, vol, full),
           'personal': {'steered': scale_personal.steered_job(work), 'team': td is not None and td >= TEAM_DAYS,
                        'team_days': td, 'system': scale_personal.system_runs(work)}}
    out['habits'] = {h['id']: (h.get('trend') or {}).get('late') if (h.get('trend') or {}).get('late') is not None else h.get('strict')
                     for g in agg.get('groups') or [] for h in g.get('habits') or [] if h.get('enough')}
    place(out)
    return out


def place(out):
    """Set counted, point, low and high on a compute() result from its signals' rungs (scale_sensitivity reuses it)."""
    got = out['signals']
    # One signal never pulls the placement up alone: each counts at most one step above the middle of the others.
    for s in got:
        others = sorted(x['rung'] for x in got if x is not s)
        mid = others[(len(others) - 1) // 2] if others else s['rung']
        s['counted'] = min(s['rung'], mid + 1)
    if out['placed']:
        rs = sorted(s['counted'] for s in got); n = len(rs)
        out.update(point=rs[(n - 1) // 2],  # an even count takes the lower middle: when in doubt, place lower
                   low=rs[int(math.floor(0.25 * (n - 1)))], high=rs[int(math.ceil(0.75 * (n - 1)))])
    return out


def _meaning(got, vol, full):
    """One plain sentence on what the numbers mean for the person's week. Prefers the work-volume estimate (the same
    month the volume section shows), then agent hours, then steps per message."""
    if vol and full:
        m = full[-1]; h = vol['months'][m].get('person_hours_per_your_hour')
        if h:
            w = h / 40
            amount = f'about {round(w)} working weeks' if w >= 1.5 else ('about a working week' if w >= 0.75 else f'about {round(h)} hours')
            return (f'For every hour you spend steering, your agents get through {amount} of a skilled person\'s work '
                    f'(a model\'s estimate, for {mname(m)}).')
    by = {s['id']: s for s in got}
    a = by.get('attention')
    if a:
        if a['value'] >= 1.5: return f'For every hour you give your agents, they work about {fmt(a["value"])} hours on their own.'
        return 'Right now the AI works about as long as you spend with it: it answers while you watch.'
    g = by.get('agentic')
    if g:
        if g['value'] < 2: return 'Right now the AI mostly answers questions: about one step of work for each message you send.'
        return f'The AI takes about {fmt(g["value"])} steps of work for each message you send.'
    return ''


def range_label(res):
    if not res.get('placed'): return 'not placed'
    lo, hi = label(res['low']), label(res['high'])
    return lo if lo == hi else f'{lo} to {hi.lower()}'


# ---------- how to climb ---------------------------------------------------------------------------------------
HABIT_MARGIN = 0.05  # system credit is about 80% right (hand audit, 32 of 40): a habit must clear the line by this much to hide its move
SYS_PRACTICE = 20  # the person's system ran this check in 20+ sessions: they have the practice, so never tell them to start it
DONE_HABIT = 0.6  # a habit applied, by the person or their system, in 60%+ of its chances lately counts as done


TEAM_DAYS = 4     # ten or more launched sessions on one ask, on four or more days in the last 90: teams are routine


def already(m, target, by, habits=None, personal=None):
    """True when the move must not be shown: the person's numbers show they already do what it asks (its own
    signal reaches the step it aims at, a skip signal reaches its step, the habit it asks for is applied most of the
    time by them or their system, or a personal fact in done_if is true), or it cannot be checked (needs: its signal
    was not measured; when: a signal has not reached its step yet)."""
    s = by.get(m.get('signal'))
    if m.get('needs') and not s: return True
    if any(not by.get(k) or by[k]['rung'] < v for k, v in (m.get('when') or {}).items()): return True
    if m.get('done_if') and (personal or {}).get(m['done_if']): return True
    if s and s['rung'] >= target: return True
    if m.get('habit') and (habits or {}).get(m['habit'], 0) >= DONE_HABIT + HABIT_MARGIN: return True
    if m.get('habit') and ((personal or {}).get('system') or {}).get(m['habit'], 0) >= SYS_PRACTICE: return True
    return any(by.get(k) and by[k]['rung'] >= v for k, v in (m.get('skip') or {}).items())


def moves(res, n=4):
    """3 to 4 moves: three from the person's rung, the rest from the rungs above, each bank ordered by the person's
    weakest signals (a move for a signal we could not measure comes after measured ones). Never a move for
    something the person already does (see already())."""
    if not res.get('placed'): return []
    by = {s['id']: s for s in res['signals']}
    def key(m):
        s = by.get(m['signal'])
        if not s: return (9, 9)
        nxt = s['cuts'][s['rung']] if s['rung'] < 4 and s['cuts'][s['rung']] else None
        if nxt and s['id'] in LOWER: return (s['rung'], nxt / max(s['value'], 0.5))
        return (s['rung'], s['value'] / nxt if nxt else 9)
    p = res['point']; out, seen = [], set()
    for r in range(p, 5):
        take = n - 1 if r == p else n
        for m in sorted(scale_moves.BANK[r], key=key):
            if len(out) >= n or take <= 0: break
            if m['title'] in seen or already(m, min(r + 1, 4), by, res.get('habits'), res.get('personal')): continue
            out.append(m); seen.add(m['title']); take -= 1
    return out


# ---------- guards ---------------------------------------------------------------------------------------------
TOP = re.compile(r'\btop\s+(0?\.\d+|\d+(?:\.\d+)?)\s*%', re.I)
SIG_IDS = {s[0] for s in SIGNALS}
# Text a person would not say to a friend: command flags, backticks, file names, snake_case, exit codes.
CODEISH = re.compile(r'(?<![\w-])--?[a-z][\w-]+|`|\b[\w-]+\.(?:json|jsonl|md|py|sh|js|ts|html|yml|yaml|toml|txt|csv)\b|\b[a-z]+_[a-z_]+\b|\bexit code\b', re.I)


def detail(m, res):
    """One personal line under a move, from the person's own data, or ''."""
    st = (res.get('personal') or {}).get('steered')
    if m.get('detail') == 'steered' and st:
        return (f'Lately that is {st["words"]}: about {fmt(st["msgs_per_task"])} of your messages for each task, '
                f'{st["share"]}% of all the messages you typed.')
    return ''


def narrative_items(narr):
    """Writer-supplied climb moves (narrative.json scale_moves), as (where, title, frees, done, evidence) for the
    build's number, praise, quote and one-task-per-card checks."""
    return [(f'Climb move "{m.get("title", "")[:40]}"', m.get('title', ''), m.get('frees', ''), m.get('done', ''), m.get('evidence') or [])
            for m in (narr or {}).get('scale_moves') or []]


def plain_errors(items):
    """Guard G16: move text must read like a friend talking. Returns errors for code-ish tokens."""
    errs = []
    for where, text in items:
        m = CODEISH.search(text or '')
        if m: errs.append(f'{where} contains "{m.group(0)}", which reads like code, not like a person talking. Say it in plain words (guard G16).')
    return errs


def check(res, narr):
    """Guards G15 (a rank is a judgment: no "top N%" outside the computed range, never the lab-insider rung) and
    G16 (plain words in every climb move, the built-in bank included)."""
    errs, ok = [], set()
    if res.get('placed'):
        ok = {float(RUNGS[i][0].split()[-1].rstrip('%')) for i in range(res['low'], res['high'] + 1)}
    fields = [narr.get('headline', ''), narr.get('story', ''), (narr.get('headline_example') or {}).get('text', '')]
    for x in narr.get('strengths', []) + narr.get('highlights', []): fields += [x.get('title', ''), x.get('text', '')]
    for x in narr.get('recs', []): fields += [x.get('title', ''), x.get('why', ''), x.get('try', '')]
    for x in narr.get('scale_moves') or []: fields += [x.get('title', ''), x.get('frees', ''), x.get('done', '')]
    for t in fields:
        for m in TOP.finditer(t or ''):
            v = float(m.group(1))
            if v < 0.001:
                errs.append(f'"{m.group(0)}" in "{t[:60]}": the 0.0001% are lab insiders with models before release, which local logs cannot show (guard G15).')
            elif v not in ok:
                errs.append(f'"{m.group(0)}" in "{t[:60]}" is outside the computed placement ({range_label(res)}). Use the range the scale section shows (guard G15).')
    for m in narr.get('scale_moves') or []:
        if m.get('signal') not in SIG_IDS:
            errs.append(f'Climb move "{m.get("title", "")[:40]}" names unknown signal {m.get("signal")}; use one of {", ".join(sorted(SIG_IDS))}.')
    items = [(w, t) for w, ti, fr, dn, _ in narrative_items(narr) for t in (ti, fr, dn)]
    items += [(f'Built-in move "{m["title"][:40]}"', m[k]) for bank in scale_moves.BANK for m in bank for k in ('title', 'frees', 'done')]
    items += [(f'Built-in move "{m["title"][:40]}"', detail(m, res)) for bank in scale_moves.BANK for m in bank if detail(m, res)]
    return errs + plain_errors(items)


def numbers(res):
    """Values the build may accept in narrative text (G10): everything this module computed from the data files."""
    return {'scale': [{k: v for k, v in s.items() if k not in ('cuts', 'name', 'kind')} for s in res.get('signals', [])]}


# ---------- page section ---------------------------------------------------------------------------------------
CSS = ('<style>.sc-box{background:#fff;border:2.6px solid var(--ink);border-radius:22px;padding:22px 24px;margin:24px 0;box-shadow:7px 7px 0 var(--ink)}'
       '.sc-big{font-size:40px;line-height:1.1;font-weight:700;margin:2px 0 12px}.sc-sub{font:13px/1.5 "JetBrains Mono",ui-monospace,monospace;margin:0;text-transform:uppercase}'
       '.sc-box p{margin:0 0 10px}.sc-lad{margin:24px 0;border-left:2px solid var(--ink)}'
       '.sc-r{display:grid;grid-template-columns:118px 1fr;gap:4px 16px;padding:10px 14px;border-bottom:1px dashed var(--line)}'
       '.sc-r b{font:700 16px "JetBrains Mono",ui-monospace,monospace}.sc-r p{margin:0;font-size:15px}'
       '.sc-r.in{border-left:7px solid var(--ink);margin-left:-4px}.sc-r.at b{background:var(--tape);padding:0 5px;border-radius:3px;justify-self:start}'
       '.sc-r.lab{opacity:.6;border:1.6px dashed var(--ink);border-radius:12px;margin:0 0 8px 10px}'
       '.sc-mv{font-size:15px;margin:8px 0 0}.sc-chips{grid-column:2;display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}'
       '.sc-chips span{border:1.4px solid var(--ink);border-radius:999px;padding:1px 10px;font-size:13px;font-weight:600;background:#fff}'
       '@media(max-width:700px){.sc-r{grid-template-columns:1fr}.sc-chips{grid-column:1}.sc-big{font-size:32px}}</style>')


def section(res, narr=None):
    intro = ('<p>Elad Gil\'s "AI 10X acceleration in 2027" (December 2026) splits people who use AI in three. Most, his 99%, chat with it '
             'and improve in a straight line. His 1% go AI-native and are "massively accelerated". His 0.0001% work inside the frontier labs. '
             'Here is where your own logs put you, and the next few things to try.</p>')
    miss = ', '.join(NAME[k].lower() + f' ({why})' for k, why in res.get('missing', []))
    miss_h = f'<p class="thin">Not measured: {E(miss)}.</p>' if miss else ''
    if not res.get('placed'):
        return (f'<h2>Where you sit on Elad Gil\'s scale</h2>{intro}<p>Fewer than three signals could be measured from these logs, '
                f'so this report does not place you yet. A longer window adds more.</p>{miss_h}')
    S, lo, hi, pt = res['signals'], res['low'], res['high'], res['point']
    nxt = scale_moves.FREES[pt]
    box = (f'<div class="sc-box"><p class="sc-sub">Your place on the scale</p><div class="sc-big"><span class="tape">{E(range_label(res))}</span></div>'
           + (f'<p><b>What this means for you:</b> {E(res["meaning"])}</p>' if res.get('meaning') else '')
           + f'<p><b>Climbing:</b> {E(nxt)}</p></div>')
    rows = [f'<div class="sc-r lab"><b>{E(LAB[0])}</b><p>{E(LAB[1])}</p></div>']
    for i in range(len(RUNGS) - 1, -1, -1):
        cls = (' in' if lo <= i <= hi else '') + (' at' if i == pt else '')
        tags = ''.join((f'<span>\u2713 already here: {E(low(s["name"]))}, {E(s["show"])}</span>' if i else f'<span>{E(s["name"])}: {E(s["show"])}</span>')
                       for s in S if s['rung'] == i)
        rows.append(f'<div class="sc-r{cls}"><b>{E(RUNGS[i][0])}</b><p>{E(RUNGS[i][1])}</p>'
                    + (f'<div class="sc-chips">{tags}</div>' if tags else '') + '</div>')
    read = report_nav.fold('How to read the ladder', '<p>Each \u2713 tag is one of your numbers, sitting on the highest step it already reaches (numbers still on the bottom step have no tick). '
            'Your overall spot is the middle of all of them, so a tag above your spot is something you already do at that level, not a bar you still have to clear.</p>')
    ladder = f'<div class="sc-lad" role="img" aria-label="Ladder from the 99% to the top 0.1%, placed at {E(range_label(res))}">{"".join(rows)}</div>'
    sig_h = miss_h
    own = (narr or {}).get('scale_moves') or []
    mv = own or moves(res)
    cards = ''.join(f'<div class="rec"><div class="num">{i}</div><div><h3>{E(m.get("title", ""))}</h3>'
                    + (f'<p class="sc-mv">{E(detail(m, res))}</p>' if detail(m, res) else '')
                    + f'<div class="try"><b>Frees you:</b> {E(m.get("frees", ""))}</div>'
                    + (f'<p class="sc-mv"><b>You\'ll know it worked when:</b> {E(m["done"])}</p>' if m.get('done') else '') + '</div></div>'
                    for i, m in enumerate(mv, 1))
    how = report_nav.fold('How this is worked out', '<p>Each signal comes from this report\'s own numbers and sits on a step by fixed cutoffs; '
           'recent ones use your last three months. Your place is the middle of the signals, and no single signal can lift it on its own. '
           'The cutoffs are our judgment, not a survey: Gil names only his 99%, 1% and 0.0001%, and the steps between are ours. '
           'The full reasoning is in the skill\'s scale reference.</p>')
    curve = scale_curve.figure(res, (narr or {}).get('name'))
    top = f'{scale_curve.CSS}<div class="sc-top">{curve}{box}</div>' if curve else box
    return (f'<h2>Where you sit on Elad Gil\'s scale</h2>{CSS}{intro}{top}{read}{ladder}{sig_h}'
            f'<h3 style="margin-top:28px">How to climb</h3>{cards}{how}')
