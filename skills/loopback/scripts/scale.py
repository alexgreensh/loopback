"""Where the person sits on Elad Gil's scale ("AI 10X acceleration in 2027", Dec 17 2026), and how to climb it.

Gil splits AI users into the 99% (chat apps, roughly linear), the 1% (AI-native, adopt tools aggressively, run agent
teams, "massively accelerated") and the 0.0001% (inside the frontier labs, models before release). This module
places the person on a ladder between those poles from measured signals only, shows a range when the signals
disagree, names every signal that is missing, and writes 3 to 5 moves aimed at the weakest signals.

Every cutoff is a judgment call. They live in SIGNALS below and are argued in references/scale.md; change both
together. Standard library only, Python 3.9.
"""
import html, json, math, os, re

E = html.escape
MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

# Rungs, bottom to top. Gil names only the 99%, the 1% and the 0.0001%; top 10%, 0.5% and 0.1% are our steps between.
RUNGS = [
    ('The 99%', 'Chat apps, one question at a time. Gil: roughly linear, living in the world of a year or two ago.'),
    ('Top 10%', 'Agents do real work past chat: some delegation and automation, but you still start almost everything.'),
    ('Top 1%', 'AI-native: agents start most of the work, several tools in play, output compounding month on month.'),
    ('Top 0.5%', 'Agents run the day: long unattended runs, many sessions at once, checks built into the system.'),
    ('Top 0.1%', 'Teams of ten or more agents on one job as routine, nearly everything system-started, most work checked by someone else.'),
]
LAB = ('Top 0.0001%', 'Inside the two to four frontier labs, working with models before release. Local logs cannot show this, so Loopback never places anyone here.')

# id, name, cutoffs for rungs 1..4 (None: this signal cannot lift past the rung below), why it counts (Gil link).
SIGNALS = [
    ('agent_started', 'Sessions your agents started', (10, 40, 70, 90),
     'Gil\'s 1% hand work to agents instead of chatting. The share of sessions your system opened, not you.'),
    ('attention', 'Agent hours per hour of your attention', (2, 5, 10, 25),
     'In Gil\'s chart, agent hours grew about 500x in a year while headcount grew under 3x. This is that ratio for one person.'),
    ('acceleration', 'Work volume growth, a year at this pace', (1.5, 3, 5, 10),
     'Gil: the 1% live on an exponent, the 99% roughly linear. Low end of the estimate, as a yearly pace.'),
    ('harnesses', 'Agent tools in real use', (2, 3, 4, None),
     'Gil\'s 1% adopt tools aggressively. Past four, more tools is breadth, not acceleration, so this stops at top 0.5%.'),
    ('swarm', 'Sessions running at once, typical day', (2, 4, 7, 10),
     'Gil\'s swarm chart counts agent hours in teams of 10 or more. Ten at once is the top step.'),
    ('team', 'Tasks that handed work to other agents', (5, 15, 30, 50),
     'Team-shaped work: a task split across agents instead of one agent start to finish.'),
    ('verification', 'Finished jobs checked by someone else', (20, 50, 70, 85),
     'Speed only counts when the work holds. Gil expects governing agents to become its own field; this is your version of it.'),
    ('model_lag', 'Days to adopt a new model', None,
     'Gil: the 99% live a year or two back, the 1% live today. How fast you switch models is part of that.'),
]
HABIT = {'verification': 'T23'}  # a next move on this habit already covers the signal


def _load(work, name):
    p = os.path.join(work, name)
    if not os.path.exists(p): return None
    try:
        with open(p, encoding='utf-8') as fh: return json.load(fh)
    except (OSError, ValueError): return None


def mname(mo): return f'{MON[int(mo[5:7]) - 1]} {mo[:4]}'
def mshort(mo): return MON[int(mo[5:7]) - 1]
def pc(v): return f'{round(v)}%'  # whole percents, like the rest of the report
def cap(t): return t[:1].upper() + t[1:]
def fmt(v): return f'{v:,.0f}' if abs(v) >= 100 else (f'{v:.1f}'.rstrip('0').rstrip('.') if v % 1 else f'{v:.0f}')


def _recent(metric, months, n=3):
    """Last n months with a value: [(month, value)]. Three months, so one quiet or spiky month never decides (G5)."""
    vals = (metric or {}).get('values') or {}
    return [(mo, vals[mo]) for mo in months if vals.get(mo) is not None][-n:]


def rung(value, cuts):
    r = 0
    for c in cuts:
        if c is None or value < c: break
        r += 1
    return r


def _months_between(a, b): return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def _signal(sid, value, show, detail, src, **extra):
    d = dict(next((dict(id=s[0], name=s[1], cuts=s[2], why=s[3]) for s in SIGNALS if s[0] == sid)), value=value, show=show, detail=detail, source=src)
    d['rung'] = rung(value, d['cuts']); d.update(extra)
    return d


def compute(work, proof=None, agg=None, meta=None):
    """Read the work folder's data files and return the placement. Never raises on a missing file: a signal whose
    data is absent is listed under 'missing' with the reason, and the placement uses what is there."""
    proof = proof if proof is not None else (_load(work, 'proof.json') or {})
    agg = agg if agg is not None else (_load(work, 'aggregate.json') or {})
    meta = meta if meta is not None else (_load(work, 'meta.json') or {})
    stats, vol = _load(work, 'stats.json') or {}, _load(work, os.path.join('volume', 'volume.json'))
    M, months = proof.get('metrics') or {}, proof.get('months') or []
    got, missing = [], []

    r = _recent(M.get('autonomy'), months)
    if r:
        avg = sum(v for _, v in r) / len(r); lm, lv = r[-1]
        got.append(_signal('agent_started', avg, pc(avg), f'{pc(lv)} in {mname(lm)}; {pc(avg)} across {mshort(r[0][0])} to {mshort(lm)}',
                           'proof.json autonomy', latest=lv, month=lm, first=r[0][0]))
    else: missing.append(('agent_started', 'No session-start data in proof.json.'))

    r = _recent(M.get('attention'), months)
    if r:
        avg = sum(v for _, v in r) / len(r); lm, lv = r[-1]
        ah, yh = (M['attention'].get('agent_hours') or {}).get(lm), (M['attention'].get('your_hours') or {}).get(lm)
        hrs = f' ({fmt(ah)} agent hours from {fmt(yh)} of yours)' if ah and yh else ''
        got.append(_signal('attention', avg, fmt(avg), f'{fmt(lv)} in {mname(lm)}{hrs}; {fmt(avg)} across {mshort(r[0][0])} to {mshort(lm)}',
                           'proof.json attention', latest=lv, month=lm, first=r[0][0]))
    else: missing.append(('attention', 'Agent working time could not be measured from these logs.'))

    if vol and vol.get('months') and vol.get('base') in vol['months']:
        base = vol['base']
        full = [m for m in sorted(vol['months']) if not vol['months'][m].get('incomplete') and (vol['months'][m].get('estimated') or 0) >= 10
                and (vol['months'][m].get('days_observed') or 0) >= 20]
        last = full[-1] if full else None
        mb = _months_between(base, last) if last else 0
        if last and mb >= 6:
            d = vol['months'][last]; lo, hi = (d.get('x_range_5_95') or [d['x_base_per_day']] * 2)
            k = 12 / mb; ylo, ypt, yhi = lo ** k, d['x_base_per_day'] ** k, hi ** k
            fte = f'; about {d["team_fte"]} full-time people\'s worth of work' if d.get('team_fte') else ''
            got.append(_signal('acceleration', ylo, f'{fmt(ylo)}x to {fmt(yhi)}x',
                               f'{fmt(d["x_base_per_day"])}x {mname(base)}\'s daily work by {mname(last)} (range {fmt(lo)}x to {fmt(hi)}x){fte}',
                               'volume/volume.json x_base_per_day, low end of the 5-95% range', month=last, base=base, x=d['x_base_per_day'],
                               x_lo=lo, x_hi=hi, year_lo=round(ylo, 1), year_hi=round(yhi, 1), year_point=round(ypt, 1), months_between=mb))
        else: missing.append(('acceleration', f'Volume covers {mb} full month{"s" if mb != 1 else ""} after the base month; a yearly pace needs at least 6.'))
    else: missing.append(('acceleration', 'The work-volume step (volume.py, optional) was not run, so growth in work done is unknown.'))

    sm = [m for m in sorted((stats.get('months') or {})) if (stats['months'][m].get('sessions') or 0) > 0][-3:]
    if sm:
        cnt = {}
        for m in sm:
            for k, v in stats['months'][m].items():
                if k.startswith('tool:'): cnt[k[5:]] = cnt.get(k[5:], 0) + v
        real = sorted((t for t, n in cnt.items() if n >= 10), key=lambda t: -cnt[t])
        deleg = set(meta.get('delegate_tools') or [])
        names = ', '.join(t + (' (through your agents)' if t in deleg else '') for t in real) or 'none'
        if 'delegate_tools' not in meta: names += '. Which of these you only drive through agents was not recorded in this run'
        got.append(_signal('harnesses', len(real), str(len(real)), f'10 or more sessions from {mshort(sm[0])} to {mshort(sm[-1])}: {names}',
                           'stats.json tool counts, subagents included', tools=real, counts={t: cnt[t] for t in real},
                           delegate_known='delegate_tools' in meta))
    else: missing.append(('harnesses', 'No per-tool session counts (stats.json) in this work folder.'))

    r = _recent(M.get('parallel'), months)
    if r:
        vs = sorted(v for _, v in r); med = vs[len(vs) // 2]; lm = r[-1][0]
        pk = ((M.get('hands_off') or {}).get('peak') or {}).get(lm)
        got.append(_signal('swarm', med, fmt(med), f'median of each day\'s peak, {mshort(r[0][0])} to {mshort(lm)}' + (f'; busiest moment in {mname(lm)}: {pk} at once' if pk else ''),
                           'proof.json parallel', month=lm, first=r[0][0], peak=pk))
    else: missing.append(('swarm', 'Concurrent sessions could not be measured from these logs.'))

    fl = agg.get('flow') if agg.get('snapshot') else (agg.get('flow_late') or agg.get('flow'))
    lp = ((agg.get('periods') or {}).get('late') or [''])[0] if fl is agg.get('flow_late') and fl else ''
    since = f'since {mname(lp[:7])}' if lp else 'across the scored tasks'
    if fl and fl.get('orchestrated') is not None:
        t15 = next((h for g in agg.get('groups', []) for h in g['habits'] if h['id'] == 'T15'), None)
        got.append(_signal('team', 100 * fl['orchestrated'], pc(100 * fl['orchestrated']), f'of scored tasks {since}',
                           'aggregate.json flow orchestrated', since=since, t15=(t15 or {}).get('strict') if (t15 or {}).get('enough') else None))
    else: missing.append(('team', 'No scored tasks to read orchestration from.'))
    if fl and fl.get('independent_check') is not None:
        got.append(_signal('verification', 100 * fl['independent_check'], pc(100 * fl['independent_check']),
                           f'of finished jobs that needed a check, {since}', 'aggregate.json flow independent_check (habit T23)', since=since))
    else: missing.append(('verification', 'Too few finished jobs judged for an independent check.'))

    missing.append(('model_lag', 'Loopback does not record which model each session ran on yet, so how fast you move to a new model is unknown.'))

    out = {'signals': got, 'missing': missing, 'placed': len(got) >= 3}
    if out['placed']:
        rs = sorted(s['rung'] for s in got); n = len(rs)
        out.update(point=rs[(n - 1) // 2],  # an even count takes the lower middle: when in doubt, place lower
                   low=rs[int(math.floor(0.25 * (n - 1)))], high=rs[int(math.ceil(0.75 * (n - 1)))])
    return out


def label(i): return RUNGS[i][0]


def range_label(res):
    if not res.get('placed'): return 'not placed'
    lo, hi = label(res['low']), label(res['high'])
    return lo if lo == hi else f'{lo} to {hi.lower()}'


# ---------- how to climb ---------------------------------------------------------------------------------------
def _move(s):
    """One move for a signal, in coaching.md's shape: where the gap showed, an imperative action, a done-test.
    Numbers come from the signal itself; the done-test names the next cutoff so the next Loopback run can check it."""
    nxt = s['cuts'][s['rung']] if s['cuts'] and s['rung'] < 4 else None
    nl = label(s['rung'] + 1).lower() if s['rung'] < 4 else None
    sid = s['id']
    if sid == 'agent_started':
        return ('Put your hand-started routines on a schedule',
                f'In {mname(s["month"])}, {pc(s["latest"])} of your sessions were opened by your agents or automations; the rest began with you typing the first message.',
                'Pick the session you open by hand most days (a morning check, a triage, a status pull), save its brief as a skill, and let a scheduler or your orchestrator start it.',
                f'The next run shows {pc(nxt)} or more of sessions started by your system ({nl}).')
    if sid == 'attention':
        return ('Write the stop rules first, then leave the run alone',
                f'In {mname(s["month"])} your agents worked {fmt(s["latest"])} hours for each hour of your attention. The ratio rises when runs go longer between your messages.',
                'On your next long job, put the done-test, the limits and when to stop in the brief, then do not message it until it reports. Start with one job a day.',
                f'Agent hours per hour of your attention reach {fmt(nxt)} or more across three months ({nl}).')
    if sid == 'acceleration':
        return ('Turn your biggest hand-steered job into a pipeline',
                f'By {mname(s["month"])} a day of agent work covered {fmt(s["x"])}x a day of {mname(s["base"])}\'s, which compounds to {fmt(s["year_lo"])}x to {fmt(s["year_hi"])}x a year at this pace. The fastest lever is a whole job you still steer step by step.',
                'Find the job that took the most of your own steering last month and turn it into a skill or scheduled pipeline your agents run end to end, with its check built in.',
                f'The low end of the yearly pace reaches {fmt(nxt)}x on the next volume run ({nl}), without your attention hours rising.')
    if sid == 'harnesses':
        return ('Route one kind of work to a second tool',
                f'From the last three months, {s["value"]} agent tool{"s" if s["value"] != 1 else ""} carried 10 or more sessions: {", ".join(s["tools"]) or "none"}.',
                'Pick one class of work (reviews, long refactors, research sweeps) and send it to another tool through a saved brief, so a different model checks or carries it.',
                f'{fmt(nxt)} or more tools each show 10 or more sessions in a three-month window ({nl}).')
    if sid == 'swarm':
        return ('Run your next big job as a team, not one agent',
                f'At the busiest point of a typical day from {mshort(s["first"])} to {mname(s["month"])}, {fmt(s["value"])} sessions were working at once. Gil\'s swarm chart counts teams of 10 or more on one job.',
                'Split the next large job into pieces that each have their own done-test and one owner per file, then launch them together from one orchestrator with a single merge step.',
                f'A typical day shows {fmt(nxt)} or more sessions at once ({nl}), with no two editing the same file.')
    if sid == 'team':
        held = ' When you do hand work off you choose well; the room is in how often.' if (s.get('t15') or 0) >= 0.9 else ''
        return ('Hand off the separable half of every big task',
                f'{cap(s["since"])}, {pc(s["value"])} of your tasks handed work to other agents; the rest ran in one agent from start to finish.{held}',
                'On the next task that mixes research and building, give the research to a subagent with a brief that stands alone, and keep the decision yourself.',
                f'{pc(nxt)} or more of scored tasks hand work to other agents ({nl}).')
    if sid == 'verification':
        return ('Make a second checker the last step of every change',
                f'{cap(s["since"])}, {pc(s["value"])} of finished jobs that needed a check got one from someone other than the agent that built it. Faster output with half of it unchecked is volume, not acceleration.',
                'Add one standing rule: work that changes, sends or deletes something gets read back by a second agent or a test before it is reported done.',
                f'An independent final check on {pc(nxt)} or more of finished jobs ({nl}).')
    return None


def moves(res, narr=None, n=4):
    """Up to n moves on the weakest signals, lowest rung first, then the one furthest from its next cutoff. A signal
    already covered by one of the person's next moves (same habit) gets a pointer to it instead of a second card."""
    if not res.get('placed'): return [], []
    recs = {r.get('habit'): i for i, r in enumerate((narr or {}).get('recs') or [], 1)}
    cand = [s for s in res['signals'] if s['cuts'] and s['rung'] < 4 and s['cuts'][s['rung']] is not None]
    cand.sort(key=lambda s: (s['rung'], s['value'] / s['cuts'][s['rung']]))
    out, covered = [], []
    for s in cand:
        if HABIT.get(s['id']) in recs:
            covered.append((s, recs[HABIT[s['id']]])); continue
        m = _move(s)
        if m: out.append((s, m))
        if len(out) >= n: break
    return out, covered


# ---------- guards ---------------------------------------------------------------------------------------------
TOP = re.compile(r'\btop\s+(0?\.\d+|\d+(?:\.\d+)?)\s*%', re.I)
SIG_IDS = {s[0] for s in SIGNALS}


def narrative_items(narr):
    """Writer-supplied climb moves (narrative.json scale_moves), as (where, title, why, try, evidence) for the build's
    number, praise, quote and one-task-per-card checks."""
    return [(f'Climb move "{m.get("title", "")[:40]}"', m.get('title', ''), m.get('why', ''), m.get('try', ''), m.get('evidence') or [])
            for m in (narr or {}).get('scale_moves') or []]


def check(res, narr):
    """Guard G15: a rank is a judgment, never a measurement. Refuse narrative text that claims a rung outside the
    computed range, or the lab-insider rung, which local logs cannot show; and climb moves with no known signal."""
    errs, ok = [], set()
    if res.get('placed'):
        ok = {float(RUNGS[i][0].split()[-1].rstrip('%')) for i in range(res['low'], res['high'] + 1)}
    fields = [narr.get('headline', ''), narr.get('story', ''), (narr.get('headline_example') or {}).get('text', '')]
    for x in narr.get('strengths', []) + narr.get('highlights', []): fields += [x.get('title', ''), x.get('text', '')]
    for x in narr.get('recs', []) + (narr.get('scale_moves') or []): fields += [x.get('title', ''), x.get('why', ''), x.get('try', ''), x.get('done', '')]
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
    return errs


def numbers(res):
    """Values the build may accept in narrative text (G10): everything this module computed from the data files."""
    return {'scale': [{k: v for k, v in s.items() if k not in ('cuts', 'why', 'name')} for s in res.get('signals', [])]}


# ---------- page section ---------------------------------------------------------------------------------------
CSS = ('<style>.sc-box{background:#fff;border:2.6px solid var(--ink);border-radius:22px;padding:24px 26px;margin:24px 0;box-shadow:7px 7px 0 var(--ink)}'
       '.sc-big{font-size:40px;line-height:1.1;font-weight:700;margin:4px 0 8px}.sc-sub{font:14px/1.5 "JetBrains Mono",ui-monospace,monospace;margin:0}'
       '.sc-lad{margin:26px 0;border-left:2px solid var(--ink);padding-left:0}'
       '.sc-r{display:grid;grid-template-columns:118px 1fr;gap:4px 16px;padding:12px 14px;border-bottom:1px dashed var(--line);position:relative}'
       '.sc-r b{font:700 16px "JetBrains Mono",ui-monospace,monospace}.sc-r p{margin:0;font-size:15px}'
       '.sc-r.in{border-left:7px solid var(--ink);margin-left:-4px}.sc-r.at b{background:var(--tape);padding:0 5px;border-radius:3px}'
       '.sc-r.lab{opacity:.6;border:1.6px dashed var(--ink);border-radius:12px;margin:0 0 8px 10px}'
       '.sc-chips{grid-column:2;display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}'
       '.sc-chips span{border:1.4px solid var(--ink);border-radius:999px;padding:1px 10px;font-size:13px;font-weight:600;background:#fff}'
       '.sc-t td:nth-child(2){font:600 15px "JetBrains Mono",ui-monospace,monospace;white-space:nowrap}.sc-t .thin{display:block}'
       '.sc-miss{font-size:15px;padding-left:18px}.sc-done{font-size:15px;margin-top:10px}'
       '@media(max-width:700px){.sc-r{grid-template-columns:1fr}.sc-chips{grid-column:1}.sc-big{font-size:32px}.sc-t td:nth-child(2){white-space:normal}}</style>')


def section(res, narr=None):
    sig_name = {s[0]: s[1] for s in SIGNALS}
    intro = ('<p>In "AI 10X acceleration in 2027" (December 17, 2026), Elad Gil splits people who use AI in three. Most, his 99%, '
             'use chat apps and improve roughly in a straight line. His 1% go AI-native, adopt tools aggressively, run teams of agents, '
             'and are "massively accelerated". His 0.0001% work inside the frontier labs with models before release. He also puts it as time: '
             'the 99% live a year or two back, the 1% live today, the labs live in the future. This places you from your own logs.</p>')
    miss = ''.join(f'<li><b>{E(sig_name[k])}:</b> {E(why)}</li>' for k, why in res.get('missing', []))
    miss_h = f'<p><b>Not measured, so not counted:</b></p><ul class="sc-miss">{miss}</ul>' if miss else ''
    if not res.get('placed'):
        return (f'<h2>Where you sit on Elad Gil\'s scale</h2>{intro}<p>Fewer than three signals could be measured from these logs, '
                f'so this report does not place you. A longer window or the work-volume step adds more.</p>{miss_h}')
    S = res['signals']; lo, hi, pt = res['low'], res['high'], res['point']
    by = {}
    for s in S: by.setdefault(s['rung'], []).append(s)
    top_s = [s for s in S if s['rung'] == max(x['rung'] for x in S)]; low_s = [s for s in S if s['rung'] == min(x['rung'] for x in S)]
    spread = ('All measured signals agree.' if lo == hi and len({s['rung'] for s in S}) == 1 else
              f'Highest: {", ".join(s["name"].lower() for s in top_s)}. Lowest: {", ".join(s["name"].lower() for s in low_s)}.')
    box = (f'<div class="sc-box"><p class="sc-sub">YOUR PLACEMENT, FROM {len(S)} MEASURED SIGNALS</p>'
           f'<div class="sc-big"><span class="tape">{E(range_label(res))}</span></div>'
           f'<p>Middle of your signals: {E(label(pt))}. {E(spread)}</p>'
           f'<p class="sc-sub">The cutoffs are judgment calls, not a survey of real users: Gil gives no numbers below his 1%. '
           f'A range shows where your signals disagree.</p></div>')
    rows = [f'<div class="sc-r lab"><b>{E(LAB[0])}</b><p>{E(LAB[1])}</p></div>']
    for i in range(len(RUNGS) - 1, -1, -1):
        chips = ''.join(f'<span>{E(s["name"])}</span>' for s in by.get(i, []))
        cls = ' in' if lo <= i <= hi else ''
        cls += ' at' if i == pt else ''
        rows.append(f'<div class="sc-r{cls}"><b>{E(RUNGS[i][0])}</b><p>{E(RUNGS[i][1])}</p>'
                    + (f'<div class="sc-chips">{chips}</div>' if chips else '') + '</div>')
    ladder = f'<div class="sc-lad" role="img" aria-label="Ladder from the 99% to the top 0.1%, placed at {E(range_label(res))}">{"".join(rows)}</div>'
    trs = ''.join(f'<tr><td>{E(s["name"])}<span class="thin">{E(s["why"])}</span></td><td>{E(s["show"])}</td>'
                  f'<td>{E(label(s["rung"]))}<span class="thin">{E(s["detail"])}</span></td></tr>' for s in sorted(S, key=lambda s: -s['rung']))
    table = f'<table class="sc-t"><tr><td><b>Signal</b></td><td><b>Yours</b></td><td><b>Reads as</b></td></tr>{trs}</table>'
    mv, covered = moves(res, narr)
    own = narrative_items(narr)
    cards = ''
    if own:  # the writer's version, tied to real tasks, wins over the data-only one
        for i, (_, t, w, tr, _) in enumerate(own, 1):
            dn = ((narr.get('scale_moves') or [])[i - 1] or {}).get('done', '')
            cards += (f'<div class="rec"><div class="num">{i}</div><div><h3>{E(t)}</h3><p>{E(w)}</p><div class="try"><b>Do this:</b> {E(tr)}</div>'
                      + (f'<p class="sc-done"><b>Done when:</b> {E(dn)}</p>' if dn else '') + '</div></div>')
    else:
        for i, (s, (t, w, tr, dn)) in enumerate(mv, 1):
            cards += (f'<div class="rec"><div class="num">{i}</div><div><h3>{E(t)}</h3><p>{E(w)}</p><div class="try"><b>Do this:</b> {E(tr)}</div>'
                      f'<p class="sc-done"><b>Done when:</b> {E(dn)}</p></div></div>')
    cov = ''.join(f'<p class="thin">{E(s["name"])} ({E(s["show"])}) also holds you back; your next move {k}, further down, covers it.</p>' for s, k in covered)
    climb = (f'<h3 style="margin-top:28px">How to climb</h3><p>Aimed at your lowest signals. Each done-test is something the next Loopback run can check.</p>{cards}{cov}'
             if cards or cov else '<p>Every measured signal is already on the top step. The 0.0001% is not a step you can reach from your own logs.</p>')
    how = ('<details><summary>How the placement is made</summary><p>Each signal is read from this report\'s own data files and set on a step by fixed cutoffs. '
           'Recent signals use your last three months, so one quiet or spiky month cannot decide. Work volume uses the low end of its estimate as a yearly pace. '
           'Your placement is the middle of the signals, and the range covers the middle half of them. The cutoffs and the reasoning behind each are in the skill\'s '
           'references/scale.md. They are a judgment calibrated against Gil\'s essay, not percentiles from a survey; Gil names only his 99%, 1% and 0.0001%, '
           'and the steps between are ours. Volume is never quality (guard G8), which is why an independent-check signal sits beside the speed signals.</p></details>')
    return f'<h2>Where you sit on Elad Gil\'s scale</h2>{CSS}{intro}{box}{ladder}{table}{miss_h}{climb}{how}'
