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


def section(work):
    v = load(work)
    if not v or not v.get('months'): return ''
    base = v['base']
    ms = [m for m in sorted(v['months']) if not v['months'][m].get('incomplete') and v['months'][m]['estimated'] >= 10]
    if len(ms) < 2 or base not in ms: return ''
    lm = v['months'][ms[-1]]; mix = sorted(lm['share_by_kind'].items(), key=lambda t: -t[1])
    mixs = ', '.join(f'{KIND_WORD.get(k, k)} {p:.0f}%' for k, p in mix if p >= 1)
    week = lm['share_by_length'].get('a workweek or more', 0)
    per = lm.get('person_hours_per_your_hour'); bm = FULL[int(base[5:7]) - 1]; lmn = FULL[int(ms[-1][5:7]) - 1]
    bd = v['months'][base].get('calendar_days', 30)
    # The person-hours are only the ruler that makes months comparable; the chart itself is days to repeat the base month.
    cap = (f'{bm} took you {bd} days of work with your agents. Each row: how many days that month needed to get the same amount of work done, '
           f'how many times faster that is, and the 5-95% range. To compare months, each session\'s work is sized one way: '
           f'the hours a skilled person would need for it without AI, estimated by a model (median of five readings, '
           f'{v.get("sessions_estimated", 0):,} sampled sessions). '
           + (f'In {lmn} the work was {mixs}; ' if mixs else f'In {lmn}, ')
           + f'{week:.0f}% of it would take a person a workweek or more.'
           + (f' Each hour of your attention carried about {per:.0f} hours of person-work.' if per else '')
           + (' * = a part month.' if any(v['months'][m]['days_observed'] < 20 for m in ms) else '')
           + ' This is volume, not quality: it says how much got done, never that it was good.')
    return (f'<h2>How much work got done</h2><figure class="plate"><div class="dsk">{_strip(v, ms, base, False)}</div>'
            f'<div class="mob">{_strip(v, ms, base, True)}</div><figcaption>{E(cap)}</figcaption></figure>')
