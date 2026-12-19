"""Report section for work volume in person-time (volume.json from volume.py).

One small calendar per month: how long that month's agents took to get through the base month's whole volume, with
the multiple and its 5-95% range. Drawn like Figure 8 of Anthropic's "Evidence from scaling agents". Kind of work is shown beside it, so knowledge work is visible.
"""
import calendar, datetime as dt, html, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report_nav  # noqa: E402  (folded reference blocks)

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


def _calendar(v, ms, base):
    """One small calendar per month: the days that month needed to get through the base month's work are filled in,
    the rest of the month stays blank (Figure 8's form). Plain HTML grid, so it reflows from 4 months a row to 2."""
    bm = FULL[int(base[5:7]) - 1]; last = ms[-1]; out = []
    for m in ms:
        d = v['months'][m]; y, mo = int(m[:4]), int(m[5:7])
        ndays = calendar.monthrange(y, mo)[1]; lead = (dt.date(y, mo, 1).weekday() + 1) % 7  # weeks start on Sunday
        need = d['hours_to_match_base'] / 24; x = d['x_base_per_day']
        cells = ['<i class="vc-pad"></i>'] * lead
        for k in range(ndays):
            f = max(0.0, min(1.0, need - k))
            cells.append(f'<i class="vc-day{" on" if f > 0 else ""}" style="--f:{f:.3f}"></i>')
        thin = d['days_observed'] < 20
        # A month still running: the days figure already uses its pace so far; also say where the month lands if that pace holds.
        bh = v['months'][base].get('person_hours') or 0
        proj = d['person_hours'] / d['days_observed'] * ndays / bh if thin and bh and d.get('days_observed') else 0
        out.append(f'<div class="vc-m{" vc-last" if m == last else ""}"><div class="vc-name">{FULL[mo - 1]} {y}{"*" if thin else ""}</div>'
                   f'<div class="vc-head"><b>{E(span(d["hours_to_match_base"]))}</b><span>{x:.1f}x volume{", projected" if thin else ""}</span></div>'
                   f'<div class="vc-grid">{"".join(cells)}</div>'
                   + (f'<div class="vc-proj"><b>Projected</b> for all of {FULL[mo - 1]}: {E(bm)}\'s work in <b>{E(span(d["hours_to_match_base"]))}</b>, '
                      f'if the pace of the first {d["days_observed"]} days holds</div>' if thin and proj else '')
                   + '</div>')
    # Same hand as the report's other plates: mono title over an upper-case mono subtitle, ink hatch for filled days,
    # thin line for empty ones, yellow tape only on the latest month. No card around it.
    css = ('<style>.vc-wrap{margin:8px 0 4px}'
           '.vc-title{font-weight:700;font-size:22px;line-height:1.2;margin:0}'
           '.vc-sub{font:13px/1.4 "JetBrains Mono",ui-monospace,monospace;text-transform:uppercase;margin:4px 0 20px}'
           '.vc{display:grid;grid-template-columns:repeat(4,1fr);gap:28px 24px}'
           '.vc-name{font:13px "JetBrains Mono",ui-monospace,monospace;text-transform:uppercase;opacity:.7}'
           '.vc-head{display:flex;flex-direction:column;margin:2px 0 8px}'
           '.vc-head b{font:700 21px "JetBrains Mono",ui-monospace,monospace;white-space:nowrap;align-self:flex-start}.vc-head span{font:12px "JetBrains Mono",ui-monospace,monospace;white-space:nowrap}'
           '.vc-grid{display:grid;grid-template-columns:repeat(7,1fr);gap:3px}.vc-grid i{display:block;aspect-ratio:1.4;border-radius:2px}'
           '.vc-day{border:1px solid var(--line);background:#fff}'
           '.vc-day.on{border:1.4px solid var(--ink);background:repeating-linear-gradient(135deg,var(--ink) 0 1.4px,transparent 1.4px 5px) 0 0/calc(var(--f)*100%) 100% no-repeat,#fff}'
           '.vc-last .vc-day.on{background:repeating-linear-gradient(135deg,var(--ink) 0 1.4px,transparent 1.4px 5px) 0 0/calc(var(--f)*100%) 100% no-repeat,linear-gradient(var(--tape),var(--tape)) 0 0/calc(var(--f)*100%) 100% no-repeat,#fff}'
           '.vc-last .vc-head b{background:var(--tape);padding:0 5px;border-radius:3px}.vc-proj{font:12px "JetBrains Mono",ui-monospace,monospace;margin-top:8px}'
           '@media(max-width:700px){.vc{grid-template-columns:repeat(2,1fr);gap:22px 16px}.vc-head b{font-size:18px}}</style>')
    return (f'{css}<div class="vc-wrap" role="img" aria-label="Time each month needed to do a month of {bm}\'s work">'
            f'<div class="vc-title">Time to match {bm}\'s volume of work</div>'
            f'<div class="vc-sub">Days each month needed to do {bm}\'s work</div><div class="vc">{"".join(out)}</div></div>')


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
            'Sampled sessions are grouped by size, and each group\'s hours are scaled up by how much agent activity the '
            'whole month had in it, so a month is never ranked by which sessions happened to be picked. '
            + (f'Then {v["real_pace"]["source"].split(";")[0]}: at that pace every month came out about '
               f'{min(v["real_pace"]["factors_by_kind"].values()):.1f} to {max(v["real_pace"]["factors_by_kind"].values()):.1f} times bigger, '
               'code more than writing, and each month was scaled by its own mix of work. ' if v.get('real_pace') else '')
            + 'Nobody timed a real person, so the hours are a rough size: compare months with each other, '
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
    # One honest sentence on sampling error instead of a range on every month (people read ranges as clutter).
    wid = sorted((v['months'][m]['x_range_5_95'][1] - v['months'][m]['x_range_5_95'][0]) / 2 / v['months'][m]['x_base_per_day']
                 for m in ms if m != base and v['months'][m]['x_base_per_day'])
    wid = wid[len(wid) // 2] if wid else 0
    # Legend is a visual key plus short notes; the long method sits in a closed <details>, never a wall of caption text.
    lx = v['months'][ms[-1]]['x_base_per_day']
    part = any(v['months'][m]['days_observed'] < 20 for m in ms)
    key = (f'<div class="vk"><span><i class="vk1"></i>a day of work needed</span><span><i class="vk0"></i>rest of the month</span>'
           f'<span><b>{lx:.1f}x volume</b> = that month did {lx:.1f} times {E(bm)}\'s work per day</span>'
           + ('<span><b>*</b> = month not over yet; its days are a projection from its pace so far</span>' if part else '') + '</div>')
    cols = ['var(--ink)', '#e0a800', '#9a968c', '#cbc7bd']
    segs = [(KIND_WORD.get(k, k), pc, cols[i % 4]) for i, (k, pc) in enumerate(mix) if pc >= 1]
    mixh = ''
    if segs:
        mixh = (f'<div class="vmix"><div class="vmix-t">What {E(lmn)}\'s work was</div><div class="vbar">'
                + ''.join(f'<i style="width:{pc}%;background:{c}"></i>' for _, pc, c in segs) + '</div><div class="vmix-k">'
                + ''.join(f'<span><i style="background:{c}"></i>{pc:.0f}% {E(w)}</span>' for w, pc, c in segs)
                + f'</div><div class="vmix-n">{week:.0f}% came from big single jobs, a workweek or more each for a person</div></div>')
    lt = v['months'][ms[-1]].get('team_fte'); bt = v['months'][ms[0]].get('team_fte')
    measured = ('<b>Measured in:</b> hours a professional would need without AI, at real-world pace (reviews, rewrites, sign-off), estimated by a model.'
                if v.get('real_pace') else '<b>Measured in:</b> hours a skilled person would need without AI, estimated by a model. Nobody timed a person.')
    # Open: the caveats a reader needs next to the number. Folded: how it was measured (report_nav.fold, Alex 2026-12-20).
    notes = [(f'<b>As a team:</b> {E(bm)}\'s work equals about {bt} people working full time; {E(lmn)}\'s, about {lt}.' if lt and bt else ''),
             (f'<b>Give or take:</b> about {wid * 100:.0f}% on a typical month (it is a sample).' if wid else ''),
             '<b>Volume, not quality:</b> it says how much got done, never that it was good.']
    method = [measured]
    rb = [(m, v['months'][m].get('rebuilt', 0)) for m in ms if v['months'][m].get('rebuilt')]
    if rb:
        method.append('<b>Rebuilt from memory:</b> Claude Code had deleted ' + ', '.join(f'{n:,} {calendar.month_name[int(m[5:])]} sessions' for m, n in rb)
                      + '. They are scored from Total Recall\'s summaries, then cut by 26%: in a test, summaries scored that much higher than the full transcripts of the same sessions.')
    method.append(E(_where_hours(v)))
    cap = (key + mixh + '<ul class="vnote">' + ''.join(f'<li>{n}</li>' for n in notes if n) + '</ul>'
           + report_nav.fold('How the hours are measured', '<ul class="vnote">' + ''.join(f'<li>{n}</li>' for n in method) + '</ul>'))
    css = ('<style>.vk{display:flex;flex-wrap:wrap;gap:8px 22px;font-size:14px;margin:14px 0 4px}.vk span{display:flex;align-items:center;gap:7px}'
           '.vk i{width:18px;height:12px;display:inline-block}.vk1{border:1.4px solid var(--ink);background:repeating-linear-gradient(135deg,var(--ink) 0 1.4px,transparent 1.4px 5px),#fff}.vk0{border:1px solid var(--line);background:#fff}'
           '.vmix{margin:16px 0 6px}.vmix-t{font-weight:600;font-size:15px;margin-bottom:6px}'
           '.vbar{display:flex;height:16px;border:1.5px solid var(--ink);border-radius:4px;overflow:hidden}.vbar i{display:block}'
           '.vmix-k{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:14px;margin-top:6px}.vmix-k span{display:flex;align-items:center;gap:6px}'
           '.vmix-k i{width:10px;height:10px;border-radius:50%;display:inline-block}.vmix-n{font-size:14px;opacity:.75;margin-top:4px}'
           '.vnote{font-size:14px;margin:12px 0 6px;padding-left:18px}.vnote li{margin:3px 0}'
           '.vhow{font-size:14px;margin-top:6px}.vhow summary{cursor:pointer;font-weight:600}.vhow p{opacity:.85;margin:6px 0 0}</style>')
    box = ''
    if per:
        q = quality_beside(work, base)
        box = (f'<div class="memory"><div class="mbig">Each hour of your attention carried {per:.0f} hours of person-work.</div>'
               f'<p>In {E(lmn)}: the hours a professional without AI would need at real-world pace for what got done, divided by the hours you spent steering.'
               + (f' {E(q)}' if q else '') + '</p><p><b>A model\'s estimate, not a stopwatch.</b> Nobody timed a person; '
               'treat the hours as a rough size, and the month-to-month change as the solid part. How the hours are measured is folded under the chart.</p></div>')
    return (f'<h2>How much work got done</h2>{box}<figure class="plate">{_calendar(v, ms, base)}{css}<div class="vlegend">{cap}</div></figure>')
