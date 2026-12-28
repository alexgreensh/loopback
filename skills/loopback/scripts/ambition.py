"""How much bigger your asks got (Ambition v2): plain-English year-level ceiling card.

Ambition is never a percentage bar of daily tasks (most normal workdays should be routine asks) and never raw session
or commit volume (guard G8). It tracks how far the person's ceiling moved on finished work:
  1. Heaviest finished work early in the window vs. lately (scope from volume/work_per_message, never raw loops).
  2. New kinds of finished work outside where they started (never abandoned chats).
  3. Repeat work turned into saved skills, rules or automations vs. what still waits on manual nudges.

Everything renders in plain friend-level words (guard G16, zero analyst jargon) and supports an optional `ambition`
object in narrative.json tied to real episodes. Standard library only, Python 3.9.
"""
import html, json, os, re
import report_nav, scale

E = html.escape
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
KIND_WORDS = {
    'feature-build': 'building new features',
    'bug-fix': 'fixing bugs',
    'refactor': 'reshaping existing code',
    'investigation': 'tracking down hard problems',
    'release-operations': 'shipping releases',
    'writing': 'writing and editing',
    'analysis': 'data and strategy analysis',
    'design': 'design work',
    'research': 'deep research',
    'configuration': 'setting up tools and systems',
}
JARGON = re.compile(r'\b(baseline|deliverables?|systemi[sz]ed|standing outcomes?|kpi|throughput|velocity|leverage)\b', re.I)


def _load_volume(work):
    p = os.path.join(work, 'volume', 'volume.json')
    if not os.path.exists(p): return None
    try:
        with open(p, encoding='utf-8') as fh: return json.load(fh)
    except (OSError, ValueError): return None


def _mshort(mo):
    if not mo or len(mo) < 7: return ''
    try: return MON[int(mo[5:7]) - 1]
    except (ValueError, IndexError): return mo


def _span_words(months):
    if not months: return ''
    a, b = _mshort(months[0]), _mshort(months[-1])
    return a if a == b else f'{a} to {b}'


def _first_last_means(vals, months, n=3):
    """Mean of the first n and last n months that actually have a value, so missing early months never hide a shift."""
    pts = [vals[m] for m in months if vals.get(m) is not None]
    if not pts: return None, None
    k = min(n, max(1, len(pts) // 2))
    return sum(pts[:k]) / k, sum(pts[-k:]) / k


def _kind_list(kinds, limit=4):
    names = [KIND_WORDS[k] for k in kinds if k in KIND_WORDS]
    names = names[:limit]
    if not names: return ''
    if len(names) == 1: return names[0]
    return ', '.join(names[:-1]) + ' and ' + names[-1]


def compute(work, proof, agg, meta=None, role='both'):
    """Compute plain-English ambition signals from proof.json, aggregate.json and optional volume.json."""
    months = list((proof or {}).get('months') or [])
    if len(months) < 3 or (agg or {}).get('episodes', 0) < 10:
        return dict(ready=False, reason='Not enough history yet to tell how much bigger your asks got. Three or more months of sessions unlocks this section.')
    n = max(1, min(3, len(months) // 3))
    early_m, late_m = months[:n], months[-n:]
    metrics = (proof or {}).get('metrics') or {}
    wpm_v = (metrics.get('work_per_message') or {}).get('values') or {}
    auto_v = (metrics.get('autonomy') or {}).get('values') or {}
    reuse_v = (metrics.get('reuse') or {}).get('values') or {}
    att_v = (metrics.get('attention') or {}).get('values') or {}
    ho_v = (metrics.get('hands_off') or {}).get('values') or {}

    wpm_e, wpm_l = _first_last_means(wpm_v, months, n)
    auto_e, auto_l = _first_last_means(auto_v, months, n)
    reuse_e, reuse_l = _first_last_means(reuse_v, months, n)
    att_e, att_l = _first_last_means(att_v, months, n)
    ho_e, ho_l = _first_last_means(ho_v, months, n)

    vol = _load_volume(work)
    wk_e = wk_l = None
    if vol and vol.get('months'):
        vm = vol['months']
        ve = [vm[m].get('share_week_plus') for m in early_m if m in vm and vm[m].get('share_week_plus') is not None]
        vl = [vm[m].get('share_week_plus') for m in late_m if m in vm and vm[m].get('share_week_plus') is not None]
        if ve: wk_e = round(sum(ve) / len(ve) * 100)
        if vl: wk_l = round(sum(vl) / len(vl) * 100)

    kinds = sorted(((agg or {}).get('kinds') or {}).items(), key=lambda kv: -kv[1])
    active_kinds = [k for k, c in kinds if c >= 2 and k in KIND_WORDS]
    moved_ceiling = bool(
        (wk_l is not None and wk_e is not None and wk_l >= wk_e + 3)
        or (wpm_l is not None and wpm_e is not None and wpm_l >= max(10, wpm_e * 2))
        or (att_l is not None and att_e is not None and att_l >= max(5, att_e * 1.6))
        or (auto_l is not None and auto_e is not None and auto_l >= auto_e + 25 and auto_l >= 40)
        or (ho_l is not None and ho_e is not None and ho_l >= max(5, ho_e * 3))
    )
    high_auto = auto_l is not None and auto_l >= 60
    grew_reuse = reuse_l is not None and reuse_l >= 10 and (reuse_e is None or reuse_l >= reuse_e * 1.5 or reuse_l >= 20)

    return dict(
        ready=True,
        role=role or 'both',
        early_span=_span_words(early_m),
        late_span=_span_words(late_m),
        wpm_e=round(wpm_e, 1) if wpm_e is not None else None,
        wpm_l=round(wpm_l, 1) if wpm_l is not None else None,
        auto_e=round(auto_e) if auto_e is not None else None,
        auto_l=round(auto_l) if auto_l is not None else None,
        reuse_e=round(reuse_e, 1) if reuse_e is not None else None,
        reuse_l=round(reuse_l, 1) if reuse_l is not None else None,
        att_e=round(att_e, 1) if att_e is not None else None,
        att_l=round(att_l, 1) if att_l is not None else None,
        ho_e=round(ho_e, 1) if ho_e is not None else None,
        ho_l=round(ho_l, 1) if ho_l is not None else None,
        wk_e=wk_e,
        wk_l=wk_l,
        active_kinds=active_kinds,
        moved_ceiling=moved_ceiling,
        high_auto=high_auto,
        grew_reuse=grew_reuse,
        system_credits=int(((agg or {}).get('via') or {}).get('system') or 0),
        looped_late=round((((agg or {}).get('flow_late') or {}).get('looped_back') or 0) * 100),
    )


def default_card(res):
    """Build a plain-English card directly from computed signals when narrative.json has no custom ambition block."""
    role = res['role']
    kwords = _kind_list(res['active_kinds'], 4)
    if res['moved_ceiling'] and res['high_auto']:
        hl = 'You stopped steering every session by hand and started finishing much bigger jobs on their own.'
        hi = 'finishing much bigger jobs on their own'
    elif res['moved_ceiling']:
        hl = 'Your biggest finished jobs grew well beyond where you started the year.'
        hi = 'grew well beyond where you started'
    elif res['high_auto']:
        hl = 'Your agents already carry most sessions on their own across several kinds of work.'
        hi = 'carry most sessions on their own'
    else:
        hl = 'Your asks stayed about the same size all year, mostly quick tasks you start and steer yourself.'
        hi = 'stayed about the same size all year'

    if res['auto_e'] is not None and res['auto_l'] is not None and res['auto_l'] >= res['auto_e'] + 25:
        started = f'In {res["early_span"]}, you started most sessions yourself (only about {res["auto_e"]}% started by agents).'
    elif res['wpm_e'] is not None and res['wpm_e'] < 5:
        started = f'In {res["early_span"]}, most sessions were short back-and-forth chats, around {round(res["wpm_e"])} agent steps per message.'
    elif res['wpm_e'] is not None:
        started = f'In {res["early_span"]}, your agents took about {round(res["wpm_e"])} steps per message on finished tasks.'
    else:
        started = f'In {res["early_span"]}, your asks were mostly single-session tasks you walked through step by step.'

    now_parts = []
    if res['wk_l'] is not None and res['wk_l'] > 0:
        now_parts.append(f'In {res["late_span"]}, about {res["wk_l"]}% of your work volume went into week-plus jobs.')
    elif res['high_auto'] and res['att_l'] is not None:
        now_parts.append(f'In {res["late_span"]}, agents started about {res["auto_l"]}% of sessions and put in roughly {round(res["att_l"])} hours for every hour of yours.')
    elif res['wpm_l'] is not None:
        now_parts.append(f'In {res["late_span"]}, your agents averaged about {round(res["wpm_l"])} steps for each message you typed.')
    else:
        now_parts.append(f'In {res["late_span"]}, your biggest finished tasks looked much like where you started.')
    if kwords:
        now_parts.append(f'Your finished work now spans {kwords}.')
    now = ' '.join(now_parts)

    if res['grew_reuse'] and res['reuse_e'] is not None and res['reuse_e'] > 0:
        mult = res['reuse_l'] / res['reuse_e']
        if mult >= 1.8:
            systemized = f'When you caught yourself repeating something, you turned it into a shortcut. Lately you reuse your own skills about {mult:.1f} times as often as in {res["early_span"]}.'
        else:
            systemized = f'You lean on saved skills and rules regularly now, about {round(res["reuse_l"])} times per 100 messages.'
    elif res['system_credits'] >= 10:
        systemized = f'Your own saved rules and checks already carry {res["system_credits"]} habit calls for you without you retyping them.'
    else:
        systemized = 'Most tasks still start from a blank chat instead of a saved shortcut or rule you already built.'

    if res['high_auto']:
        waits = 'Big new builds run well, yet long projects still wait for you to open a fresh chat and nudge them forward when they stall.'
        try_next = 'Pick one active project you keep restarting by hand. Tell your agent to check on it every Monday on its own, handle the small stuff, and ping you only when a real decision needs your yes.'
    elif res['moved_ceiling']:
        waits = 'Your tasks got bigger, yet you still start and check most of them yourself instead of letting a routine run on its own.'
        try_next = 'Pick one job you repeat every week and save the instructions as a reusable skill so you stop retyping the same brief.'
    elif role == 'nondev':
        waits = 'You use AI steadily for familiar day-to-day drafts, while bigger work outside your usual lane stays untouched.'
        try_next = 'Pick one thing you would normally hand to a designer or analyst, like a landing page or a messy spreadsheet, and finish a working first version with AI yourself.'
    else:
        waits = 'Your asks stayed close to small quick fixes, so you rarely hand an agent a whole multi-step job to finish on its own.'
        try_next = 'Pick one whole task you usually split into ten small prompts, write down what finished looks like up front, and let one agent take it end to end.'

    return dict(headline=hl, highlight=hi, started=started, now=now, systemized=systemized, waits=waits, **{'try': try_next})


def narrative_items(narr):
    """Writer-supplied ambition block in narrative.json, for build_report.py's shared number/praise/em-dash checks."""
    amb = (narr or {}).get('ambition')
    if not isinstance(amb, dict): return []
    ev = amb.get('evidence') or []
    out = []
    for k in ('headline', 'started', 'now', 'systemized', 'waits', 'try'):
        if amb.get(k): out.append((f'Ambition ({k})', amb[k], ev))
    return out


def plain_errors(items):
    """Guard G16 + plain-English ambition check: no code-ish tokens and no analyst jargon."""
    errs = scale.plain_errors(items)
    for where, text in items:
        m = JARGON.search(text or '')
        if m:
            errs.append(f'{where} uses "{m.group(0)}", which reads like an analyst report, not a friend talking. Say it in plain words (guard G16).')
    return errs


def check(res, narr):
    """Validate both custom narrative.json ambition text and the built-in fallback against G16."""
    items = [(where, text) for where, text, _ in narrative_items(narr)]
    if res and res.get('ready'):
        card = default_card(res)
        items += [(f'Built-in ambition ({k})', card[k]) for k in ('headline', 'started', 'now', 'systemized', 'waits', 'try')]
    return plain_errors(items)


def numbers(res):
    """Numbers computed here that narrative.json may cite (guard G10)."""
    if not res or not res.get('ready'): return {}
    keep = ('wpm_e', 'wpm_l', 'auto_e', 'auto_l', 'reuse_e', 'reuse_l', 'att_e', 'att_l', 'ho_e', 'ho_l', 'wk_e', 'wk_l', 'system_credits', 'looped_late')
    return {'ambition': {k: res[k] for k in keep if res.get(k) is not None}}


CSS = ('<style>.amb-card{background:#fff;border:2.6px solid var(--ink);border-radius:22px;padding:24px 26px;margin:20px 0;box-shadow:7px 7px 0 var(--ink)}'
       '.amb-hl{font-size:24px;line-height:1.3;font-weight:700;margin:0 0 18px}'
       '.amb-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px 22px;margin:0 0 18px}'
       '.amb-b{border-top:1.4px dashed var(--line);padding-top:10px}'
       '.amb-b h3{font:700 13px/1.3 "JetBrains Mono",ui-monospace,monospace;text-transform:uppercase;margin:0 0 6px;letter-spacing:.03em}'
       '.amb-b p{margin:0;font-size:16px;line-height:1.5}'
       '.amb-try{margin-top:6px}'
       '.amb-card label{display:inline-flex;align-items:center;gap:8px;margin-top:10px;font-size:15px;cursor:pointer}'
       '@media(max-width:700px){.amb-grid{grid-template-columns:1fr}.amb-hl{font-size:20px}}</style>')


def section(res, narr=None):
    """Render the plain-English Ambition v2 card, or a short snapshot note when history is too thin."""
    amb = (narr or {}).get('ambition') if isinstance((narr or {}).get('ambition'), dict) else None
    if not amb and (not res or not res.get('ready')):
        why = (res or {}).get('reason') or 'Add a longer window of sessions to see how much bigger your asks got.'
        return f'<h2>How much bigger your asks got</h2><p>{E(why)}</p>'
    card = dict(default_card(res) if res and res.get('ready') else {})
    if amb:
        for k in ('headline', 'highlight', 'started', 'now', 'systemized', 'waits', 'try'):
            if amb.get(k): card[k] = amb[k]
    hl = E(card.get('headline', ''))
    hi = card.get('highlight')
    if hi and E(hi) in hl:
        hl = hl.replace(E(hi), f'<span class="tape">{E(hi)}</span>', 1)
    start_lbl = f'Where you started ({res["early_span"]})' if (res and res.get('early_span')) else 'Where you started'
    now_lbl = f'Where you are now ({res["late_span"]})' if (res and res.get('late_span')) else 'Where you are now'
    blocks = [
        (start_lbl, card.get('started', '')),
        (now_lbl, card.get('now', '')),
        ('What you stopped doing by hand', card.get('systemized', '')),
        ('What still waits on you', card.get('waits', '')),
    ]
    grid = ''.join(f'<div class="amb-b"><h3>{E(t)}</h3><p>{E(b)}</p></div>' for t, b in blocks if b)
    try_box = (f'<div class="try amb-try"><b>Try this next week:</b> {E(card["try"])}</div>'
               '<label><input type="checkbox" data-k="amb1"> I\'ll try this next week</label>') if card.get('try') else ''
    how = report_nav.fold(
        'How we counted this',
        '<p>Measured on finished work only, against where you started. Small everyday asks never count against you, '
        'and abandoned chats, long debugging loops, and raw session or commit totals are left out (guards G8 and G17).</p>',
    )
    return (f'<h2>How much bigger your asks got</h2>{CSS}'
            f'<div class="amb-card"><p class="amb-hl">{hl}</p><div class="amb-grid">{grid}</div>{try_box}</div>{how}')
