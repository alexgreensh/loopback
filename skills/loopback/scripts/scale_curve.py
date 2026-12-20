"""Elad Gil's curve, drawn for one person: the 99% on a dashed straight line, the 1% on an exponential curve that
pulls away from it, the 0.0001% as a dotted circle at the tip, and the person's own placement (scale.py low and high
rungs) as a highlighted stretch of the curve with their name. A 99% placement sits on the flat start, near the
straight line; a top 0.1% placement sits high on the steep part.

Ported from the hand-drawn hero curve of the ai-top-1-percent-2027 page. Colours come from the report's CSS tokens
(--ink, --line, --tape, --paper), so the figure follows the report's theme. Standard library only, Python 3.9.
"""
import html, math

E = html.escape
W, H = 560, 420
X0, X1 = 48, 512           # where the curve starts and ends across
Y0, RISE = 370, 314        # curve floor and how far it climbs
LINE = ((48, 372), (520, 300))  # the 99%: a dashed straight line
K = 4.5                    # steepness of the exponential
# Where each rung sits along the curve, as a share of the way from start (0) to the lab tip (1).
BANDS = [(0.04, 0.42), (0.42, 0.60), (0.60, 0.75), (0.75, 0.87), (0.87, 0.95)]
LAB_T = 1.0
ONE_T = 0.68               # where the 'the 1%' label hangs, right of the curve, above the straight line
RUNG_WORDS = ['the 99%', 'top 10%', 'top 1%', 'top 0.5%', 'top 0.1%']

CSS = ('<style>.sc-top{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:26px;align-items:center;margin:24px 0}'
       '.sc-top .sc-box{margin:0}.sc-top .sc-big{font-size:34px}'
       '.sc-curve{position:relative;margin:0;background:#fff;border:1.8px solid var(--ink);border-radius:16px;padding:14px 10px 6px}'
       '.sc-curve::before{content:"";position:absolute;top:-10px;left:50%;width:92px;height:20px;margin-left:-46px;background:var(--tape);opacity:.85;transform:rotate(-2deg)}'
       '.sc-curve svg{display:block;width:100%;height:auto}'
       '.sc-curve .ax{stroke:var(--line);stroke-width:2;fill:none}.sc-curve .ln{stroke:var(--ink);opacity:.55;stroke-width:2.5;stroke-dasharray:8 8;fill:none}'
       '.sc-curve .cv{stroke:var(--ink);stroke-width:4.5;fill:none;stroke-linecap:round;stroke-linejoin:round}'
       '.sc-curve .hl{stroke:var(--tape);stroke-width:22;fill:none;stroke-linecap:round;stroke-linejoin:round}'
       '.sc-curve .lead{stroke:var(--ink);stroke-width:1.5;fill:none;stroke-dasharray:4 3}'
       '.sc-curve .dot{fill:var(--ink)}.sc-curve .odot{fill:#fff;stroke:var(--ink);stroke-width:3}'
       '.sc-curve .lab{fill:none;stroke:var(--ink);stroke-width:2.5;stroke-dasharray:3 3;opacity:.7}'
       '.sc-curve text{fill:var(--ink);font-size:18px}.sc-curve .mu{opacity:.68}.sc-curve .b{font-weight:700}.sc-curve .nm{font-size:24px;font-weight:700}'
       '@media(max-width:900px){.sc-top{grid-template-columns:1fr}}</style>')


def point(t):
    """(x, y) on the curve at share t of the way along."""
    y = Y0 - RISE * (math.exp(K * t) - 1) / (math.exp(K) - 1)
    return X0 + t * (X1 - X0), y


def line_y(x):
    (ax, ay), (bx, by) = LINE
    return ay + (by - ay) * (x - ax) / (bx - ax)


def diverge_t():
    """Where the curve climbs past the straight line: the 1% start here."""
    lo, hi = 0.2, 0.9
    for _ in range(40):
        mid = (lo + hi) / 2
        x, y = point(mid)
        lo, hi = (lo, mid) if y < line_y(x) else (mid, hi)
    return (lo + hi) / 2


def segment(res):
    """(t_start, t_end) of the person's highlighted stretch, from scale.py's low and high rungs; None when not placed."""
    if not res or not res.get('placed') or res.get('low') is None or res.get('high') is None: return None
    lo, hi = sorted((max(0, min(4, int(res['low']))), max(0, min(4, int(res['high'])))))
    return BANDS[lo][0], BANDS[hi][1]


def _path(t0, t1, n=40):
    pts = [point(t0 + (t1 - t0) * i / n) for i in range(n + 1)]
    return 'M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)


def where_words(res):
    mid = (res['low'] + res['high']) / 2
    if mid < 1: return 'on the flat start of the curve, close to the straight line'
    if mid < 2.5: return 'where the curve starts to pull away from the straight line'
    return 'high on the steep part of the curve'


def span_words(res):
    lo, hi = RUNG_WORDS[res['low']], RUNG_WORDS[res['high']]
    return lo if lo == hi else f'{lo} to {hi}'


def svg(res, name=None):
    """The curve as inline SVG with the person's stretch highlighted, or '' when there is no placement."""
    seg = segment(res)
    if not seg: return ''
    name = (str(name).strip()[:18] if name else '') or 'You'
    who = 'Your' if name == 'You' else f"{name}'s"
    span = span_words(res)
    t0, t1 = seg
    (sx, sy), (ex, ey) = point(t0), point(t1)
    mx, my = point((t0 + t1) / 2)
    # Name block: up and to the left of the stretch's middle, where a rising curve leaves open space.
    tx, ty = max(56, mx - 230), max(110, my - 70)
    lead_from = (tx + max(len(name) * 13, len(span) * 9.5) + 8, ty + 18)
    if lead_from[0] > mx - 40: lead_from = (min(tx + 30, mx - 20), ty + 36)  # no room to the right: leave from below the text
    dx, dy = point(ONE_T)
    lx, ly = point(LAB_T)
    label = (f"{who} place on Elad Gil's curve of what you get done over time. The 99% improve along a straight line; "
             f"the 1% ride an exponential curve that pulls away from it. {who} stretch, {span}, sits {where_words(res)}. "
             f"The 0.0001%, inside the labs before release, sit at the tip, beyond what anyone's own logs can show.")
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(label)}"><title>{E(label)}</title>',
         f'<path class="ax" d="M{X0} 372 H{W - 24} M{X0} 372 V30"/>',
         f'<text class="mu" x="{X0 + 10}" y="50">what you get done</text>',
         f'<text class="mu" x="{W - 26}" y="400" text-anchor="end">time</text>',
         f'<path class="ln" d="M{LINE[0][0]} {LINE[0][1]} L{LINE[1][0]} {LINE[1][1]}"/>',
         f'<text class="mu" x="{W - 26}" y="356" text-anchor="end">the 99%, a straight line</text>',
         f'<path class="hl" d="{_path(t0, t1)}"/>',
         f'<path class="cv" d="{_path(0, LAB_T, 80)}"/>',
         f'<text class="b" x="{dx + 30:.0f}" y="{dy + 2:.0f}">the 1%</text>',
         f'<circle class="odot" cx="{sx:.1f}" cy="{sy:.1f}" r="7"/><circle class="dot" cx="{ex:.1f}" cy="{ey:.1f}" r="7"/>',
         f'<path class="lead" d="M{lead_from[0]:.0f} {lead_from[1]:.0f} Q{max(lead_from[0], mx - 30):.0f} {lead_from[1]:.0f} {mx - 12:.0f} {my - 8:.0f}"/>',
         f'<text class="nm" x="{tx:.0f}" y="{ty:.0f}">{E(name)}</text>',
         f'<text x="{tx:.0f}" y="{ty + 24:.0f}">{E(span)}</text>',
         f'<circle class="lab" cx="{lx:.1f}" cy="{ly - 4:.1f}" r="9"/>',
         f'<text class="b" x="{lx - 20:.0f}" y="{ly - 16:.0f}" text-anchor="end">the 0.0001%</text>',
         f'<text class="mu" x="{lx - 20:.0f}" y="{ly + 6:.0f}" text-anchor="end">inside the labs, before release</text>',
         '</svg>']
    return ''.join(o)


def figure(res, name=None):
    """The curve on its taped card, ready for the scale section; '' when there is no placement."""
    s = svg(res, name)
    return f'<figure class="sc-curve">{s}</figure>' if s else ''
