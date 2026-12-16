"""Report section for work volume in person-time (volume.json from volume.py).

One row per month: how long that month's agents took to get through the base month's whole volume, with the
multiple and its 5-95% range. Drawn as a strip like Figure 8 of Anthropic's "Evidence from scaling agents", with a
log-scale bar so a 3x and a 200x year both read. Kind of work is shown beside it, so knowledge work is visible.
"""
import html, json, math, os

E = html.escape
INK, TAPE = '#1f1f1c', '#ffe866'
MONO = 'font-family="JetBrains Mono, ui-monospace, Menlo, monospace"'
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
FULL = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
KIND_WORD = {'software': 'software', 'knowledge': 'research, writing and analysis', 'operations': 'operations and admin', 'conversation': 'quick questions'}


def load(work):
    p = os.path.join(work, 'volume', 'volume.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def span(h):
    if h is None: return '-'
    if h < 1: return f'{h * 60:.0f} min'
    if h < 48: return f'{h:.1f} hours' if h < 10 else f'{h:.0f} hours'
    return f'{h / 24:.0f} days' if h >= 240 else f'{h / 24:.1f} days'


def _strip(v, ms, base, phone):
    """Rows of bars on a log scale. Labels sit in their own column to the right, so the range line never crosses them."""
    W, row, top = (420, 58, 64) if phone else (880, 44, 70)
    l, bar_w = (84, 170) if phone else (110, 430)  # phone: room for "Dec 26*" at 14px
    lab_x = l + bar_w + 16
    lo_all = min([0.1] + [v['months'][m]['x_range_5_95'][0] or 0.1 for m in ms])
    hi_all = max([2.0] + [max(v['months'][m]['x_base_per_day'], v['months'][m]['x_range_5_95'][1]) for m in ms])
    floor = max(min(lo_all, 0.5), 0.1); k = bar_w / math.log10(hi_all * 1.1 / floor)
    X = lambda z: l + k * math.log10(max(z, floor) / floor)
    # Full month name where there is room; the phone plate is too narrow for "September's".
    bm = (MON if phone else FULL)[int(base[5:7]) - 1]
    o = [f'<text x="16" y="30" font-size="{16 if phone else 22}" font-weight="700" {MONO} fill="{INK}">Time to do a month of {bm}\'s work again</text>',
         f'<text x="16" y="52" font-size="{11 if phone else 13}" {MONO} fill="{INK}">{"BAR: TIMES FASTER THAN " + bm.upper() + ", LOG SCALE" if phone else "BAR: HOW MANY TIMES FASTER THAN " + bm.upper() + " (LOG SCALE)"}</text>']
    for i, m in enumerate(ms):
        d = v['months'][m]; y = top + i * row; x = max(d['x_base_per_day'], 0.0); last = i == len(ms) - 1
        lo, hi = d['x_range_5_95']; thin = d['days_observed'] < 20
        o.append(f'<text x="16" y="{y + 22}" font-size="{14 if phone else 16}" {MONO} fill="{INK}">{MON[int(m[5:7]) - 1]} {m[2:4]}{"*" if thin else ""}</text>')
        o.append(f'<rect x="{l}" y="{y + 6}" width="{max(3, X(x) - l):.0f}" height="24" fill="{TAPE if last else "url(#hatchLight)"}" stroke="{INK}" stroke-width="{2 if last else 1.4}" filter="url(#rough2)"/>')
        if hi > lo: o.append(f'<line x1="{X(lo):.0f}" y1="{y + 18}" x2="{X(hi):.0f}" y2="{y + 18}" stroke="{INK}" stroke-width="1.2"/>')
        t1, t2 = span(d['hours_to_match_base']), f'{x:.1f}x ({lo:.1f}-{hi:.1f}x)'
        if phone:
            o.append(f'<text x="{l}" y="{y + 46}" font-size="13" font-weight="{700 if last else 500}" {MONO} fill="{INK}">{t1} · {t2}</text>')
        else:
            o.append(f'<text x="{lab_x}" y="{y + 23}" font-size="{16 if last else 14}" font-weight="{700 if last else 500}" {MONO} fill="{INK}">{t1} · {t2}</text>')
    H = top + len(ms) * row + 16
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Time each month needed to do a month of {bm}\'s work" class="plate-svg">{"".join(o)}</svg>'


def _span_label(ms):
    a, b = FULL[int(ms[0][5:7]) - 1], FULL[int(ms[-1][5:7]) - 1]
    return a if a == b else f'{a} to {b}'


def quality_beside(work, base):
    """One sentence that sets quality next to the volume, never as proof of it (G8).

    Uses only measures that are not label-based or that passed the hand check, and compares
    the first three months with data (from the base month on) with the last three, so one
    thin month (a 50% failure rate on two CI runs) cannot carry the claim. Says so plainly
    when quality got worse."""
    p = os.path.join(work, 'proof.json')
    if not os.path.exists(p): return ''
    m = json.load(open(p, encoding='utf-8')).get('metrics', {})
    parts, moves = [], []
    for key in ('ci_failed', 'corrections'):
        x = m.get(key)
        if not x or x.get('handcheck') == 'failed': continue
        pts = [(mo, val) for mo, val in sorted(x.get('values', {}).items()) if mo >= base and val is not None]
        if len(pts) < 6: continue
        e, l = pts[:3], pts[-3:]
        ev, lv = sum(v for _, v in e) / 3, sum(v for _, v in l) / 3
        rel = (lv - ev) / ev if ev else 0
        move = 0 if abs(rel) < 0.15 else (1 if (lv < ev) == (x.get('better') == 'down') else -1)
        moves.append(move)
        if key == 'ci_failed':
            verb = 'fell' if lv < ev else 'rose'
            parts.append(f'failed automated checks {"held at about " + format(lv, ".0f") + "%" if move == 0 else verb + " from " + format(ev, ".0f") + "% (" + _span_label([a for a, _ in e]) + ") to " + format(lv, ".0f") + "% (" + _span_label([a for a, _ in l]) + ")"}')
        else:
            n = max(1, round(100 / lv)) if lv else 0
            parts.append(f'you corrected your agents {"about as often as before" if move == 0 else ("less often" if move > 0 else "more often")}, about 1 message in {n}' if n else '')
    parts = [x for x in parts if x]
    if not parts: return ''
    lead = 'And it didn\'t get sloppier: ' if min(moves) >= 0 else ('Quality moved both ways: ' if max(moves) > 0 else 'Watch the quality, though: ')
    return lead + ', and '.join(parts) + '.'


def _where_hours(v):
    """Plain account of where the person-hours come from, so nobody reads them as measured."""
    est = v.get('estimators') or {}
    who = ' and '.join(k for k, _ in sorted(est.items(), key=lambda t: -t[1])) if est else 'a language model'
    spread = v.get('reading_spread_median')
    return (f'Where those hours come from: {who} read a cut-down log of each of {v.get("sessions_estimated", 0):,} sampled sessions '
            '(what you asked, what the agents did, files written, time busy) and guessed the hours, guided by fixed anchors '
            'such as about 5 hours for a simple web page and 2 to 3 days for a written-up scan of 20 sources. '
            'Each session got five separate guesses and the middle one counts'
            + (f'; for a typical session the highest guess was {spread:.0f}x the lowest' if spread else '') + '. '
            'Nobody timed a real person, so the hours are a rough size: compare months with each other, '
            'since every month is measured with the same ruler, rather than reading any one total as exact.')


def section(work):
    v = load(work)
    if not v or not v.get('months'): return ''
    base = v['base']
    ms = [m for m in sorted(v['months']) if not v['months'][m].get('incomplete') and v['months'][m]['estimated'] >= 10]
    if len(ms) < 2 or base not in ms: return ''
    lm = v['months'][ms[-1]]; mix = sorted(lm['share_by_kind'].items(), key=lambda t: -t[1])
    mixs = '; '.join(f'{p:.0f}% {KIND_WORD.get(k, k)}' for k, p in mix if p >= 1)  # ';' because kind names hold commas
    week = lm['share_by_length'].get('a workweek or more', 0)
    per = lm.get('person_hours_per_your_hour'); bm = FULL[int(base[5:7]) - 1]; lmn = FULL[int(ms[-1][5:7]) - 1]
    bd = v['months'][base].get('calendar_days', 30)
    # The person-hours are only the ruler that makes months comparable; the chart itself is days to repeat the base month.
    cap = (f'{bm} took you {bd} days of work with your agents. Each row: how many days that month needed to get the same amount of work done, '
           f'how many times faster that is, and the 5-95% range. To compare months, each session\'s work is sized one way: '
           f'the hours a skilled person would need for it without AI. ' + _where_hours(v) + ' '
           + (f'What the work was in {lmn}: {mixs}. ' if mixs else '')
           + f'Big jobs: {week:.0f}% of it came from single tasks that would each take a person a workweek or more.'
           + (' * = a part month.' if any(v['months'][m]['days_observed'] < 20 for m in ms) else '')
           + ' This is volume, not quality: it says how much got done, never that it was good.')
    box = ''
    if per:
        q = quality_beside(work, base)
        box = (f'<div class="memory"><div class="mbig">Each hour of your attention carried about {per:.0f} hours of person-work.</div>'
               f'<p>In {E(lmn)}: the hours a skilled person without AI would need for what got done, divided by the hours you spent steering.'
               + (f' {E(q)}' if q else '') + '</p><p><b>A model\'s estimate, not a stopwatch.</b> Nobody timed a person; '
               'treat the hours as a rough size, and the month-to-month change as the solid part. How the hours are made is under the chart.</p></div>')
    return (f'<h2>How much work got done</h2>{box}<figure class="plate"><div class="dsk">{_strip(v, ms, base, False)}</div>'
            f'<div class="mob">{_strip(v, ms, base, True)}</div><figcaption>{E(cap)}</figcaption></figure>')
