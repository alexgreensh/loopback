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
KIND_WORD = {'software': 'software', 'knowledge': 'research, writing and analysis', 'operations': 'operations and admin', 'conversation': 'quick questions'}


def load(work):
    p = os.path.join(work, 'volume', 'volume.json')
    return json.load(open(p)) if os.path.exists(p) else None


def span(h):
    if h is None: return '-'
    if h < 1: return f'{h * 60:.0f} min'
    if h < 48: return f'{h:.1f} hours' if h < 10 else f'{h:.0f} hours'
    return f'{h / 24:.0f} days' if h >= 240 else f'{h / 24:.1f} days'


def section(work):
    v = load(work)
    if not v or not v.get('months'): return ''
    base = v['base']; ms = [m for m in sorted(v['months']) if m >= base and v['months'][m]['estimated'] >= 10]
    if len(ms) < 2: return ''
    W, row, top, l = 880, 44, 70, 150
    xs = [max(v['months'][m]['x_base_per_day'], 0.01) for m in ms]
    hi = max(max(x for x in xs), 2); k = (W - l - 300) / math.log10(hi * 1.2 / 0.5)
    o = [f'<text x="20" y="32" font-size="22" font-weight="700" {MONO} fill="{INK}">Time to get through {MON[int(base[5:7]) - 1]}\'s work again</text>',
         f'<text x="20" y="56" font-size="13" {MONO} fill="{INK}">PERSON-TIME OF WORK DONE, AS A MULTIPLE OF {MON[int(base[5:7]) - 1].upper()} (LOG SCALE)</text>']
    for i, m in enumerate(ms):
        d = v['months'][m]; y = top + i * row; x = xs[i]; last = i == len(ms) - 1
        w = max(4, k * math.log10(max(x, 0.5) / 0.5)); lo, hi_ = d['x_range_5_95']
        thin = d['days_observed'] < 20
        o.append(f'<text x="20" y="{y + 22}" font-size="16" {MONO} fill="{INK}">{MON[int(m[5:7]) - 1]} {m[2:4]}{"*" if thin else ""}</text>')
        o.append(f'<rect x="{l}" y="{y + 6}" width="{w:.0f}" height="24" fill="{TAPE if last else "url(#hatchLight)"}" stroke="{INK}" stroke-width="{2 if last else 1.4}" filter="url(#rough2)"/>')
        if hi_ > lo:
            a, b = [l + k * math.log10(max(z, 0.5) / 0.5) for z in (lo, hi_)]
            o.append(f'<line x1="{a:.0f}" y1="{y + 18}" x2="{b:.0f}" y2="{y + 18}" stroke="{INK}" stroke-width="1.2"/>')
        o.append(f'<text x="{l + w + 12:.0f}" y="{y + 23}" font-size="{16 if last else 14}" font-weight="{700 if last else 500}" {MONO} fill="{INK}">'
                 f'{span(d["hours_to_match_base"])} · {x:.1f}x ({lo:.1f}-{hi_:.1f}x)</text>')
    H = top + len(ms) * row + 16
    svg = f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Time each month needed to match the base month\'s work" class="plate-svg">{"".join(o)}</svg>'
    lm = v['months'][ms[-1]]; mix = sorted(lm['share_by_kind'].items(), key=lambda t: -t[1])
    mixs = ', '.join(f'{KIND_WORD.get(k, k)} {p:.0f}%' for k, p in mix if p >= 1)
    week = lm['share_by_length'].get('a workweek or more', 0)
    per = lm.get('person_hours_per_your_hour')
    cap = (f'How long a skilled person without AI would need for what your agents delivered, estimated per session by a model '
           f'(median of five readings, {v.get("sessions_estimated", 0):,} sampled sessions), added up per month. Each row: how long that '
           f'month took to match {MON[int(base[5:7]) - 1]}\'s whole volume, its multiple, and the 5-95% range. '
           f'In {MON[int(ms[-1][5:7]) - 1]} the work was {mixs}; {week:.0f}% of it was work that would take a person a week or more.'
           + (f' Each hour of your attention carried about {per:.0f} hours of person-work.' if per else '')
           + ' * = a part month. This is volume, not quality: it says how much got done, never that it was good.')
    return f'<h2>How much work got done</h2><figure class="plate">{svg}<figcaption>{E(cap)}</figcaption></figure>'

