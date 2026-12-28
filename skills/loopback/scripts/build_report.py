#!/usr/bin/env python3
"""Build the report: one self-contained HTML file, opened from disk, nothing loaded from the web. Standard library only.

  build_report.py --work WORK [--out FILE] [--draft] [--web-fonts] [--site URL]

Reads meta.json, proof.json, aggregate.json, spotcheck.json and narrative.json from WORK. Refuses to build (unless
--draft, which stamps every page DRAFT) when a guard is open: a label-based number without its hand-check, a missing
judge spot-check, a number in the narrative that no data file contains, a recommendation citing an episode that
does not exist, or an em-dash in the narrative. Each refusal names the fix.
--web-fonts loads Outfit and JetBrains Mono from Google Fonts when the file is opened (a font request, no data).
--site adds a sticky link to the person's own website (or set "site" in narrative.json or meta.json); none by default.
"""
import argparse, datetime, glob, html, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import volume_plate  # noqa: E402
import scale  # noqa: E402  (Elad Gil's scale: placement and climb moves)
import ambition  # noqa: E402  (how much bigger the person's asks got, plain-English ceiling card)
import report_nav  # noqa: E402  (section menu, folded reference blocks, the person's own site link)

INK, TAPE, PAPER, LINE = '#1f1f1c', '#ffe866', '#fbfaf7', '#cbc7bd'
MONO = 'font-family="JetBrains Mono, ui-monospace, Menlo, monospace"'
SANS = 'font-family="Outfit, ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif"'
E = html.escape
# Words that grade the person instead of showing them. A first tester read a page of these as flattery and trusted it less.
PRAISE = re.compile(r"\b(near[- ]perfect|perfect(ly)?|flawless(ly)?|impressive(ly)?|amazing|remarkabl[ey]|excellent|outstanding|incredibl[ey]|exceptional(ly)?|stellar|brilliant(ly)?|superb|masterful|world[- ]class|best[- ]in[- ]class|elite)\b", re.I)

DASH = ' stroke-dasharray="4 4"'  # outside the f-string: a backslash inside one is a syntax error before Python 3.12

def J(work, name, need=True):
    p = os.path.join(work, name)
    if not os.path.exists(p):
        if need: sys.exit(f'Missing {p}. Run the step that makes it (see SKILL.md), then build again.')
        return None
    with open(p, encoding='utf-8') as fh:
        return json.load(fh)

PROOF_ORDER = ['ci_failed', 'tests', 'fix_with_test', 'reverts', 'corrections', 'attention', 'hands_off', 'autonomy', 'reuse', 'work_per_message']
DEV_ONLY = {'ci_failed', 'tests', 'fix_with_test', 'reverts'}

def window_days(meta, agg):
    lo = (meta or {}).get('since') or (agg.get('dates') or [''])[0]
    hi = (meta or {}).get('until') or (agg.get('dates') or ['', ''])[-1]
    if lo and hi and len(lo) >= 10 and len(hi) >= 10:
        try: return (datetime.date.fromisoformat(hi[:10]) - datetime.date.fromisoformat(lo[:10])).days + 1
        except ValueError: pass
    return agg.get('span_days')

def is_snapshot(meta, proof, agg):
    """Under 3 calendar months or under 90 days: report a snapshot instead of year-long trends."""
    if len(proof.get('months') or []) < 3: return True
    d = window_days(meta, agg)
    return d is not None and d < 90

def _metric_renders(k, m, role):
    """True when metric k has enough non-zero monthly data to draw a chart for this role."""
    if k not in PROOF_ORDER or (role == 'nondev' and k in DEV_ONLY): return False
    vals = {mo: v for mo, v in (m.get('values') or {}).items() if v is not None}
    if len(vals) < 3 or not any(vals.values()): return False
    if m.get('counts') and sum(m['counts'].values()) < 10: return False
    return True

def high_padding(proof):
    pad = (proof.get('metrics', {}).get('commits') or {}).get('padding_pct') or {}
    return [(mo, v) for mo, v in sorted(pad.items()) if v is not None and v > 15]

# ---------- guards ---------------------------------------------------------------------------------------------
def allowed_numbers(*objs):
    nums = set()
    def walk(o):
        if isinstance(o, bool) or o is None: return
        if isinstance(o, (int, float)):
            for v in (o, o * 100):
                nums.add(round(v, 1)); nums.add(round(v))
                if 0 < o < 1: nums.add(round(1 / o))
            if o > 1: nums.add(round(100 / o))  # "1 in N" from a percentage
        elif isinstance(o, dict): [walk(v) for v in o.values()]
        elif isinstance(o, list): [walk(v) for v in o]
        elif isinstance(o, str):
            for m in re.findall(r'\d+(?:\.\d+)?', o): nums.add(float(m))
    for o in objs: walk(o)
    return nums

# Hyphenated modifiers ("120-word", "30-day") and technical units ("16px", "50MB") are not statistical claims.
UNIT_NUM = re.compile(
    r'(?<![\w.])\d+(?:\.\d+)?-(?:word|day|minute|min|hour|hr|second|sec|line|step|item|page|point|month|week|char|character|token|bit|byte)s?\b'
    r'|(?<![\w.])\d+(?:\.\d+)?\s?(?:px|em|rem|ms|kb|mb|gb|tb|hz|khz|mhz|ghz|fps|dpi)\b', re.I)
QUOTED_SPAN = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')

def numbers_ok(text, nums, ep_nums=None):
    cleaned = UNIT_NUM.sub(' ', QUOTED_SPAN.sub(' ', text))
    bad = []
    for m in re.finditer(r'(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])', cleaned):
        v = float(m.group(1).replace(',', ''))
        if v <= 12 or 1990 <= v <= 2100: continue  # small counts and years
        if ep_nums and (v in ep_nums or round(v) in ep_nums): continue
        if not any(abs(v - n) <= max(1, 0.02 * abs(n)) for n in nums): bad.append(m.group(1))
    return bad

def norm(t):
    t = t.lower().replace('\u2019', "'").replace('\u2018', "'")
    # Keep Unicode letters and digits (\w minus _) so non-Latin quotes (Hebrew, Arabic, CJK) are verified.
    return ' '.join(re.sub(r"[^\w' ]+|_", ' ', t).split())

def _packet_blocks(work):
    """Map bare session id -> raw packet block text, read once per build."""
    out = {}
    for f in glob.glob(os.path.join(work, 'packets', 'batch-*.md')):
        with open(f, encoding='utf-8', errors='replace') as fh: text = fh.read()
        for blk in re.split(r'(?=\n=== SESSION )', text):
            m = re.match(r'\n?=== SESSION (\S+) start ', blk)
            if m: out.setdefault(m.group(1).split(':', 1)[-1], blk)
    return out

def person_words(work, sessions, blocks=None):
    """Everything the person typed in these sessions, from the packets, normalised for quote matching."""
    blocks = _packet_blocks(work) if blocks is None else blocks
    out = []
    for sid in sessions:
        blk = blocks.get(sid)
        if blk:
            out += re.findall(r'\] PERSON: (.*?)(?=\n\[\d\d-\d\d|\n    agent:|\n--- |\Z)', blk, re.S)  # messages can span lines
    return norm(' '.join(out))

def packet_numbers(sessions, blocks):
    """Numbers appearing in cited session packets, so real task details pass G10."""
    out = set()
    for sid in sessions:
        blk = blocks.get(sid)
        if not blk: continue
        for s in re.findall(r'(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])', blk):
            v = float(s.replace(',', ''))
            out.add(v); out.add(round(v))
    return out

QUOTE = re.compile(r'["\u201c]([^"\u201d]{12,})["\u201d]')

def guards(work, proof, agg, narr, spot, draft, role='both'):
    errs = []
    for k, m in proof['metrics'].items():  # a metric added to proof.json by hand, not through proof.py, lacked these and crashed the build
        gone = [f for f in ('label', 'values', 'label_based', 'handcheck') if f not in m]
        if gone: sys.exit(f'proof.json metric "{k}" is missing {", ".join(gone)}. Rerun proof.py, or give it the fields proof.py add() writes.')
        if m['label_based'] and m['handcheck'] == 'missing' and _metric_renders(k, m, role):
            errs.append(f'"{m["label"]}" is label-based and not hand-checked yet. Read {os.path.join(work, "handcheck")}, set "ok" on each line, run proof.py --apply-handcheck.')
    if not spot:
        errs.append(f'No judge spot-check. Run aggregate.py --spotcheck 5, re-judge, write {os.path.join(work, "spotcheck.json")}.')
    else:
        chk, agr = spot.get('checked') or 0, spot.get('agreed') or 0
        if chk <= 0 or agr / chk < 0.8:
            errs.append(f'Judge spot-check agreement is {agr} of {chk} (needs at least 80%, guard G7). Rescore the worst batch with a note on what the scorer got wrong, aggregate again, and re-check.')
    for x in (agg.get('scorer_check') or {}).get('failed', []):
        errs.append(f'Scorer check failed on {x["batch"]}: {x["why"]}. Rescore that packet, then run aggregate.py again.')
    eps = {}  # episode id -> session id
    for f in glob.glob(os.path.join(work, 'scores', '*.jsonl')):
        with open(f, encoding='utf-8', errors='replace') as fh:
            for l in fh:
                try: e = json.loads(l); eps[e['ep']] = e.get('s', '')
                except (ValueError, KeyError): pass
    blocks = _packet_blocks(work)
    meta_obj = J(work, 'meta.json', False) or {}
    sc = scale.compute(work, proof, agg, meta_obj)
    amb = ambition.compute(work, proof, agg, meta_obj, role)
    nums = allowed_numbers(proof, agg, meta_obj, volume_plate.load(work) or {}, scale.numbers(sc), ambition.numbers(amb))
    ex = narr.get('headline_example') or {}
    text_items = [(narr.get('headline', ''), []), (narr.get('story', ''), []), (ex.get('text', ''), ex.get('evidence') or [])]
    for r in narr.get('recs', []):
        ev = r.get('evidence') or []
        text_items += [(r.get('title', ''), ev), (r.get('why', ''), ev), (r.get('try', ''), ev)]
    for h in narr.get('highlights', []) + narr.get('strengths', []):
        ev = h.get('evidence') or []
        text_items += [(h.get('title', ''), ev), (h.get('text', ''), ev)]
    text_items += [(t, ev) for _, ti, w, tr, ev in scale.narrative_items(narr) for t in (ti, w, tr)]
    text_items += [(t, ev) for _, t, ev in ambition.narrative_items(narr)]
    for t, ev in text_items:
        if '—' in t: errs.append(f'Em-dash in narrative text: "{t[:60]}". Use a comma or a full stop.')
        p = PRAISE.search(t)
        if p: errs.append(f'"{p.group(0)}" in "{t[:60]}" grades the person instead of showing them. Replace it with what happened (report.md, Voice).')
        ep_nums = packet_numbers({eps.get(e) for e in ev if e in eps}, blocks) if ev else None
        b = numbers_ok(t, nums, ep_nums)
        if b: errs.append(f'Number(s) {", ".join(b)} in "{t[:70]}" are not in proof.json or aggregate.json (guard G10). Use the real figure or drop it.')
    hab = {h['id'] for g in agg['groups'] for h in g['habits']}
    def cited(where, ev, need):
        if need and not ev: errs.append(f'{where} cites no episode. Every specific claim needs one: find it with aggregate.py --show.')
        for e in ev or []:
            if e not in eps: errs.append(f'{where} cites episode {e}, which no score file contains.')
    if not ex.get('text'): errs.append('narrative.json needs headline_example: one real task from their sessions that shows the headline at work (report.md).')
    cited('headline_example', ex.get('evidence'), True)
    strong = {h['id'] for g in agg['groups'] for h in g['habits'] if h['enough'] and (h['strict'] or 0) >= 0.7}
    if agg.get('strengths') and not narr.get('strengths'):
        errs.append('narrative.json needs 1 to 3 strengths, each a moment from their own work (report.md). The scorer notes are not shown any more.')
    seen = {}
    for x in narr.get('strengths', []):
        t = x.get('title', '')[:40]
        if x.get('habit') not in strong: errs.append(f'Strength "{t}" names habit {x.get("habit")}, which has no strong score with enough cases.')
        cited(f'Strength "{t}"', x.get('evidence'), True)
    for x in narr.get('strengths', []) + narr.get('highlights', []):
        # A card repeats another when it names the same habit or opens with the same three words.
        keys = {x.get('habit'), ' '.join(re.findall(r'[^\W_]+', x.get('title', '').lower())[:3])} - {None, ''}
        hit = next((seen[k] for k in keys if k in seen), None)
        if hit: errs.append(f'"{x.get("title", "")[:40]}" repeats "{hit}". One card per point.')
        for k in keys: seen.setdefault(k, x.get('title', '')[:40])
    for r in narr.get('recs', []):
        if r.get('habit') not in hab: errs.append(f'Recommendation "{r.get("title", "")[:40]}" names unknown habit {r.get("habit")}.')
        cited(f'Recommendation "{r.get("title", "")[:40]}"', r.get('evidence'), True)
    for where, _, _, _, ev in scale.narrative_items(narr): cited(where, ev, True)
    if isinstance(narr.get('ambition'), dict) and narr['ambition'].get('evidence'):
        cited('Ambition', narr['ambition'].get('evidence'), False)
    errs += scale.check(sc, narr)
    errs += ambition.check(amb, narr)
    # The moment a card describes is its first cited episode; one task never carries two cards. Words in quotation
    # marks are the person's own: they must appear in what the person typed in the cited sessions, so an example
    # can't put words in their mouth or stitch two events into one.
    cards = [('headline_example', ex.get('text', ''), ex.get('evidence') or [])]
    cards += [(f'Strength "{x.get("title", "")[:40]}"', x.get('text', ''), x.get('evidence') or []) for x in narr.get('strengths', [])]
    cards += [(f'Recommendation "{r.get("title", "")[:40]}"', r.get('why', ''), r.get('evidence') or []) for r in narr.get('recs', [])]
    cards += [(where, w, ev) for where, _, w, _, ev in scale.narrative_items(narr)]
    thin_eps = len(eps) < 5  # under 5 episodes, cross-card uniqueness cannot be satisfied alongside recs
    first, rec_first = {}, {}
    for where, text, ev in cards:
        if ev:
            if not thin_eps:
                if ev[0] in first: errs.append(f'{where} opens on the same task as {first[ev[0]]}. Pick a different moment.')
                first.setdefault(ev[0], where)
            elif where.startswith('Recommendation ') and len(narr.get('recs', [])) <= len(eps):
                if ev[0] in rec_first: errs.append(f'{where} opens on the same task as {rec_first[ev[0]]}. Pick a different moment.')
                rec_first.setdefault(ev[0], where)
        heard = None
        for q in QUOTE.findall(text):
            if heard is None: heard = person_words(work, {eps.get(e) for e in ev if e in eps}, blocks)
            for part in re.split(r'\.\.\.|\u2026', q):
                np = norm(part)
                if (len(np.split()) >= 3 or (len(np) >= 12 and any(ord(c) > 127 for c in np))) and np not in heard:
                    errs.append(f'{where} quotes "{part.strip()[:50]}", which is not in what the person typed in its cited sessions. Quote them exactly or drop the quote marks.')
    min_recs = min(3, len(eps)) if eps else 3
    if not min_recs <= len(narr.get('recs', [])) <= 5:
        errs.append(f'narrative.json needs {min_recs} to 5 recommendations.')
    if errs and not draft:
        sys.exit('Report not built. Fix these first (or add --draft for a marked draft):\n- ' + '\n- '.join(errs))
    return errs

# ---------- drawing helpers ------------------------------------------------------------------------------------
DEFS = '''<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<filter id="rough" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="3" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="2.6"/></filter>
<filter id="rough2" x="-5%" y="-10%" width="112%" height="120%"><feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="9" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="2.6"/></filter>
<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#1f1f1c" stroke-width="1.1"/></pattern>
<pattern id="hatchLight" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><line x1="0" y1="0" x2="0" y2="9" stroke="#1f1f1c" stroke-width=".9"/></pattern>
<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M1 1 L9 5 L1 9" fill="none" stroke="#1f1f1c" stroke-width="1.6" stroke-linecap="round"/></marker>
</defs></svg>'''

def pct(x): return '–' if x is None else f'{round(100 * x)}%'
def svg(body, vb, label): return f'<svg viewBox="{vb}" role="img" aria-label="{E(label)}" class="plate-svg">{body}</svg>'
def fig(body, vb, cap, alt): return f'<figure class="plate">{svg(body, vb, alt)}<figcaption>{E(cap)}</figcaption></figure>'

def wrap(text, n):
    words, lines, cur = text.split(), [], ''
    for w in words:
        if len(cur) + len(w) + 1 > n and cur: lines.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    return lines + ([cur] if cur else [])

# ---------- the flow diagram -----------------------------------------------------------------------------------
def icon(kind, x, y):
    """Small ink icons, 44px box with its top-left at x,y."""
    c = f'fill="none" stroke="{INK}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
    cx, cy = x + 22, y + 22
    if kind == 'intent':
        return (f'<circle cx="{cx}" cy="{cy}" r="17" {c}/><circle cx="{cx}" cy="{cy}" r="9" {c}/><circle cx="{cx}" cy="{cy}" r="2.6" fill="{INK}"/>'
                f'<path d="M{cx + 22} {cy - 20} L{cx + 2} {cy - 1} M{cx + 22} {cy - 20} l-7 1 M{cx + 22} {cy - 20} l-1 7" {c}/>')
    if kind == 'context':
        return ''.join(f'<rect x="{x + 6 + i * 5}" y="{y + 4 + i * 5}" width="26" height="32" rx="3" fill="{PAPER}" {c[12:]}/>' for i in range(3)) + \
               f'<path d="M{x + 22} {y + 22} h14 M{x + 22} {y + 28} h10" {c}/>'
    if kind == 'discovery':
        return f'<circle cx="{cx - 4}" cy="{cy - 4}" r="13" {c}/><path d="M{cx + 6} {cy + 6} L{cx + 19} {cy + 19}" {c} stroke-width="4"/>'
    if kind == 'orchestration':
        return (f'<circle cx="{x + 8}" cy="{cy}" r="5" fill="{TAPE}" {c[12:]}/>' + ''.join(
            f'<path d="M{x + 13} {cy} C{x + 24} {cy}, {x + 24} {y + 6 + i * 16}, {x + 34} {y + 6 + i * 16}" {c}/><circle cx="{x + 38}" cy="{y + 6 + i * 16}" r="4" fill="{PAPER}" {c[12:]}/>' for i in range(3)))
    if kind == 'steering':
        sp = ''.join(f'<line x1="{cx + 6 * math.cos(a):.1f}" y1="{cy + 6 * math.sin(a):.1f}" x2="{cx + 21 * math.cos(a):.1f}" y2="{cy + 21 * math.sin(a):.1f}" {c}/>' for a in [i * math.pi / 3 for i in range(6)])
        return f'<circle cx="{cx}" cy="{cy}" r="15" {c}/><circle cx="{cx}" cy="{cy}" r="5" {c}/>' + sp
    return f'<circle cx="{cx}" cy="{cy}" r="18" {c} stroke-dasharray="3 3"/><path d="M{cx - 9} {cy + 1} l6 7 l13 -15" {c} stroke-width="3"/>'

def _use_late(g, snap=False):
    return not snap and g.get('late') is not None and (g.get('late_n') or 0) >= 10

def now(g, snap=False):
    """Where the person is now: the last third of the window when it has enough chances, else the whole window."""
    return g['late'] if _use_late(g, snap) else g['strict']

def now_system(g, snap=False):
    """System-aware score from the same period as now(g), so the tick never mixes two windows."""
    if _use_late(g, snap):
        return g.get('late_system') if g.get('late_system') is not None else g['system']
    return g['system']

def since(agg, snap=False):
    """Plain words for the window the flow numbers cover, instead of "the last third of your window"."""
    if snap: return 'in this snapshot'
    lp = agg.get('periods', {}).get('late') or ['', '']
    return f'since {mname(lp[0][:7])}' if agg.get('flow_late') and lp[0] else 'across your year'

def loop_note(lb):
    n = round(lb * 10)  # "0 in 10" read as a bug to the first tester; say what it means instead
    return 'Fewer than 1 in 10 tasks needed a correction from you' if n == 0 else f'{n} in 10 tasks needed a correction from you'

CHECK_NOTE = 'Checked by someone other than the agent that built it'

def flow(agg, snap=False):
    G = agg['groups']; F = agg['flow'] if snap else (agg.get('flow_late') or agg['flow'])
    scored = [g for g in G if now(g, snap) is not None]
    best = max(scored, key=lambda g: now(g, snap))['id'] if scored else None
    worst = min(scored, key=lambda g: now(g, snap))['id'] if len(scored) > 1 else None
    W, H = 880, 690; bw, bh = 236, 150
    pos = [(40, 110), (322, 110), (604, 110), (604, 410), (322, 410), (40, 410)]  # across, down, back
    o = [f'<text x="40" y="44" font-size="28" font-weight="700" {SANS} fill="{INK}">How your work flows</text>',
         f'<text x="40" y="74" font-size="16" {SANS} fill="{INK}">Six steps every task moves through. Each number: how often you did it when it mattered, {since(agg, snap)}.</text>']
    arrows = [((276, 185), (322, 185)), ((558, 185), (604, 185)), ((722, 260), (722, 410)), ((604, 485), (558, 485)), ((322, 485), (276, 485))]
    o.append('<g filter="url(#rough)">')
    for (x1, y1), (x2, y2) in arrows:
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2 - (4 if x2 > x1 else -4 if x2 < x1 else 0)}" y2="{y2 - (4 if y2 > y1 else 0)}" stroke="{INK}" stroke-width="2" marker-end="url(#arrow)"/>')
    o.append('</g>')
    for (x, y), g in zip(pos, G):
        s, sy = now(g, snap), now_system(g, snap)
        dash = ' stroke-dasharray="7 6"' if g['id'] == worst else ''
        o.append(f'<g filter="url(#rough2)"><rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="16" fill="{PAPER}" stroke="{INK}" stroke-width="2.2"{dash}/></g>')
        if g['id'] == best: o.append(f'<rect x="{x + 14}" y="{y + 14}" width="{len(g["name"]) * 13 + 16}" height="32" rx="4" fill="{TAPE}" transform="rotate(-1.5 {x + 14} {y + 14})"/>')
        o.append(f'<g filter="url(#rough)">{icon(g["id"], x + bw - 62, y + 14)}</g>')
        o.append(f'<text x="{x + 22}" y="{y + 38}" font-size="22" font-weight="700" {SANS} fill="{INK}">{E(g["name"])}</text>')
        for i, ln in enumerate(wrap(g['tagline'], 20)[:2]):
            o.append(f'<text x="{x + 22}" y="{y + 64 + i * 18}" font-size="14" {SANS} fill="{INK}">{E(ln)}</text>')
        mx, my, mw, mh = x + 22, y + bh - 34, bw - 110, 16
        o.append(f'<rect x="{mx}" y="{my}" width="{mw}" height="{mh}" rx="8" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        if s: o.append(f'<rect x="{mx}" y="{my}" width="{mw * s:.0f}" height="{mh}" rx="8" fill="url(#hatch)" stroke="{INK}" stroke-width="1.5"/>')
        if sy and s is not None and sy > s + 0.01:
            o.append(f'<line x1="{mx + mw * sy:.0f}" y1="{my - 5}" x2="{mx + mw * sy:.0f}" y2="{my + mh + 5}" stroke="{INK}" stroke-width="2.4"/>')
        o.append(f'<text x="{x + bw - 22}" y="{my + 15}" text-anchor="end" font-size="22" font-weight="700" {MONO} fill="{INK}">{pct(s)}</text>')
        if g['id'] == worst: o.append(f'<text x="{x + bw / 2}" y="{y + bh + 26}" text-anchor="middle" font-size="15" font-weight="700" {SANS} fill="{INK}">grow here</text>')
    lb = F.get('looped_back')
    if lb:  # corrections loop from Steering back to Intent, through the gap between the rows
        o.append(f'<g filter="url(#rough)"><path d="M 440 410 C 440 352, 400 335, 330 335 L 200 335 C 160 335, 158 300, 158 264" fill="none" stroke="{INK}" stroke-width="1.8" stroke-dasharray="4 6" marker-end="url(#arrow)"/></g>')
        o.append(f'<text x="210" y="325" font-size="15" font-weight="600" {SANS} fill="{INK}">{loop_note(lb)}</text>')
    orch = F.get('orchestrated') or 0
    if orch >= 0.05:
        n = max(2, min(6, round(orch * 10)))
        for i in range(n):
            cx = 652 + i * 28
            o.append(f'<line x1="722" y1="560" x2="{cx}" y2="598" stroke="{INK}" stroke-width="1.2"/><circle cx="{cx}" cy="606" r="8" fill="{TAPE if i == 0 else PAPER}" stroke="{INK}" stroke-width="1.5"/>')
        o.append(f'<text x="840" y="644" text-anchor="end" font-size="15" {SANS} fill="{INK}">{pct(orch)} of tasks handed work to other agents</text>')
    ic = F.get('independent_check')
    if ic is not None:
        o.append(f'<g filter="url(#rough)"><circle cx="70" cy="612" r="20" fill="none" stroke="{INK}" stroke-width="2" stroke-dasharray="3 3"/><path d="M61 613 l6 7 l13 -15" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round"/></g>')
        o.append(f'<text x="100" y="618" font-size="15" {SANS} fill="{INK}">{CHECK_NOTE}: {pct(ic)} of the time</text>')
    cap = 'The dark tick on a bar: the score once your own setup gets credit for checks you deliberately handed to it.'
    alt = 'Six steps of a task: ' + ', '.join(f"{g['name']} {pct(now(g, snap))}" for g in G)
    return fig(''.join(o), f'0 0 {W} {H}', cap, alt)

def flow_mobile(agg, snap=False):
    G = agg['groups']; F = agg['flow'] if snap else (agg.get('flow_late') or agg['flow'])
    scored = [g for g in G if now(g, snap) is not None]
    best = max(scored, key=lambda g: now(g, snap))['id'] if scored else None
    worst = min(scored, key=lambda g: now(g, snap))['id'] if len(scored) > 1 else None
    W, bh, gap, top = 400, 112, 34, 76
    o = [f'<text x="20" y="34" font-size="26" font-weight="700" {SANS} fill="{INK}">How your work flows</text>',
         f'<text x="20" y="58" font-size="15" {SANS} fill="{INK}">How often you did each step, {since(agg, snap)}</text>']
    for i, g in enumerate(G):
        x, y = 20, top + i * (bh + gap); s, sy = now(g, snap), now_system(g, snap)
        dash = ' stroke-dasharray="7 6"' if g['id'] == worst else ''
        o.append(f'<g filter="url(#rough2)"><rect x="{x}" y="{y}" width="360" height="{bh}" rx="16" fill="{PAPER}" stroke="{INK}" stroke-width="2.2"{dash}/></g>')
        if g['id'] == best: o.append(f'<rect x="{x + 12}" y="{y + 12}" width="{len(g["name"]) * 14 + 16}" height="32" rx="4" fill="{TAPE}"/>')
        o.append(f'<g filter="url(#rough)">{icon(g["id"], x + 296, y + 12)}</g>')
        o.append(f'<text x="{x + 20}" y="{y + 36}" font-size="23" font-weight="700" {SANS} fill="{INK}">{E(g["name"])}</text>')
        o.append(f'<text x="{x + 20}" y="{y + 62}" font-size="14" {SANS} fill="{INK}">{E(g["tagline"])}</text>')
        mx, my, mw = x + 20, y + bh - 30, 240
        o.append(f'<rect x="{mx}" y="{my}" width="{mw}" height="16" rx="8" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        if s: o.append(f'<rect x="{mx}" y="{my}" width="{mw * s:.0f}" height="16" rx="8" fill="url(#hatch)" stroke="{INK}" stroke-width="1.5"/>')
        if sy and s is not None and sy > s + 0.01:
            o.append(f'<line x1="{mx + mw * sy:.0f}" y1="{my - 5}" x2="{mx + mw * sy:.0f}" y2="{my + 21}" stroke="{INK}" stroke-width="2.4"/>')
        o.append(f'<text x="{x + 340}" y="{my + 15}" text-anchor="end" font-size="22" font-weight="700" {MONO} fill="{INK}">{pct(s)}</text>')
        if i < len(G) - 1: o.append(f'<line x1="200" y1="{y + bh + 4}" x2="200" y2="{y + bh + gap - 6}" stroke="{INK}" stroke-width="2" marker-end="url(#arrow)" filter="url(#rough)"/>')
        if g['id'] == worst: o.append(f'<text x="{x + 340}" y="{y - 8}" text-anchor="end" font-size="15" font-weight="700" {SANS} fill="{INK}">grow here</text>')
    y = top + len(G) * (bh + gap) + 6; notes = []
    if F.get('looped_back'): notes.append(loop_note(F['looped_back']))
    if (F.get('orchestrated') or 0) >= 0.05: notes.append(f'{pct(F["orchestrated"])} of tasks handed work to other agents')
    if F.get('independent_check') is not None: notes.append(f'{CHECK_NOTE}: {pct(F["independent_check"])}')
    for n in notes:  # a phone-width line holds about 44 characters; longer notes ran off the edge and were clipped
        for ln in wrap(n, 44): o.append(f'<text x="20" y="{y}" font-size="16" font-weight="600" {SANS} fill="{INK}">{E(ln)}</text>'); y += 22
        y += 8
    H = y + 4
    return svg(''.join(o), f'0 0 {W} {H}', 'Six steps of a task: ' + ', '.join(f"{g['name']} {pct(now(g, snap))}" for g in G))

# ---------- monthly bar plate (same look as the essay plates) --------------------------------------------------
MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

def bars(m, months, title, sub, unit='', thin=None, phone=False):
    vals = [m['values'].get(mo) for mo in months]
    real = [v for v in vals if v is not None]
    if len(real) < 3: return ''
    W, H = (420, 400) if phone else (880, 420); l, r, base = (34, 14, 300) if phone else (50, 30, 320); step = (W - l - r) / len(vals); bw = step * .62
    tl = wrap(title, 30) if phone else [title]
    head = 60 + (len(tl[:2]) - 1) * 28 + 34   # room under the title for the tallest bar's label
    top = max(real) or 1; k = (base - head) / top
    o = [f'<text x="{l - 20}" y="{34 + i * 28}" font-size="24" font-weight="700" {SANS} fill="{INK}">{E(t)}</text>' for i, t in enumerate(tl[:2])]
    o += [f'<text x="{l - 20}" y="{60 + (len(tl[:2]) - 1) * 28}" font-size="{12 if phone else 14}" font-weight="600" letter-spacing=".04em" {MONO} fill="{INK}">{E((sub if not phone else sub[:44]).upper())}</text>',
         f'<g filter="url(#rough2)"><line x1="{l - 20}" y1="{base}" x2="{W - r + 10}" y2="{base}" stroke="{INK}" stroke-width="1.8"/></g>']
    last = max(i for i, v in enumerate(vals) if v is not None)
    ok_i = [j for j, v in enumerate(vals) if v is not None and not (thin and months[j] in thin)]
    first_i = ok_i[0] if ok_i else last
    for i, v in enumerate(vals):
        x = l + i * step + (step - bw) / 2; lab = months[i][5:7]
        mon = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'][int(lab) - 1]
        o.append(f'<text x="{x + bw / 2:.0f}" y="{base + 28}" text-anchor="middle" font-size="15" {MONO} fill="{INK}">{mon[0] if phone else mon}</text>')
        if v is None: continue
        few = thin and months[i] in thin
        h = max(2, v * k); fill = 'none' if few else (TAPE if i == last else 'url(#hatchLight)')  # striped bars; a thin month is an empty outline
        o.append(f'<rect x="{x:.0f}" y="{base - h:.0f}" width="{bw:.0f}" height="{h:.0f}" fill="{fill}" stroke="{INK}" stroke-width="{2 if i == last else 1.5}" filter="url(#rough2)"{DASH if few else ""}/>')
        txt = f'{v:,.0f}' if v >= 100 else (f'{v:.1f}' if v % 1 else f'{v:.0f}')
        if phone and i not in (last, first_i): continue
        o.append(f'<text x="{x + bw / 2:.0f}" y="{base - h - 10:.0f}" text-anchor="middle" font-size="{19 if i == last else 15}" font-weight="{700 if i == last else 500}" {MONO} fill="{INK}">{txt}{unit}</text>')
    few_m = [MON[int(months[j][5:7]) - 1] for j, v in enumerate(vals) if v is not None and thin and months[j] in thin]
    if few_m:  # name the months, so one quiet month never makes the whole chart look unreliable
        ms = ' and '.join(few_m) if len(few_m) < 3 else f'{len(few_m)} months'
        ly = base + 50  # a drawn sample of the empty bar, so the key needs no words for how it looks
        o.append(f'<rect x="{l - 20}" y="{ly}" width="14" height="18" fill="none" stroke="{INK}" stroke-width="1.5" stroke-dasharray="4 4"/>')
        o.append(f'<text x="{l + 2}" y="{ly + 14}" font-size="{12 if phone else 14}" {MONO} fill="{INK}">{f"{ms}: too little activity to judge" if phone else f"= {ms}, too little activity to judge"}</text>')
    return o, f'0 0 {W} {H}'

def mname(mo): return f'{MON[int(mo[5:7]) - 1]} {mo[:4]}'
def num(v): return f'{v:,.0f}' if abs(v) >= 100 else (f'{v:.1f}'.rstrip('0').rstrip('.') if v % 1 else f'{v:.0f}')


def parallel_map(proof, phone=False):
    """Nader Dabit's spectrum with the person placed on it, one dot per month. Across: agents a day, every agent
    session including subagents (work runs in waves: 8 agents for one task, 20 for the next, so a count at one moment
    misses it). Up: work commits per million tokens the AI wrote. Aim: the far top-right, many agents and each token
    landing. Across is a log scale because agents a day grows by multiples."""
    A, T = proof['metrics'].get('agents_per_day'), proof['metrics'].get('per_token')
    if not A or not T: return None
    pts = [(mo, A['values'][mo], T['values'][mo]) for mo in proof['months'] if A['values'].get(mo) and T['values'].get(mo)]
    if len(pts) < 3: return None
    W, H = (420, 470) if phone else (880, 560); l, r, t, b = (44, 16, 24, 84) if phone else (70, 30, 30, 90); PW, PH = W - l - r, H - t - b
    XM = 10 ** math.ceil(math.log10(max(p[1] for p in pts) * 3)); YM = max(p[2] for p in pts) * 1.35
    X = lambda v: l + math.log10(max(v, 1)) / math.log10(XM) * PW; Y = lambda v: t + PH - v / YM * PH; fs = 12 if phone else 13
    o = [f'<rect x="{l + PW / 2:.0f}" y="{t}" width="{PW / 2:.0f}" height="{PH / 2:.0f}" fill="url(#hatch)" opacity=".35"/>',
         f'<g filter="url(#rough2)"><line x1="{l}" y1="{t + PH}" x2="{l + PW}" y2="{t + PH}" stroke="{INK}" stroke-width="1.8"/><line x1="{l}" y1="{t}" x2="{l}" y2="{t + PH}" stroke="{INK}" stroke-width="1.8"/></g>']
    for v in [10 ** k for k in range(0, int(math.log10(XM)) + 1)]:
        o.append(f'<text x="{X(v):.0f}" y="{t + PH + 22}" text-anchor="middle" font-size="{fs}" {MONO} fill="{INK}">{v:,}</text>')
    o += [f'<text x="{l + PW / 2:.0f}" y="{H - 24}" text-anchor="middle" font-size="{15 if phone else 16}" font-weight="600" {SANS} fill="{INK}">Agents a day, all of them →</text>',
          f'<text transform="translate({16 if phone else 24} {t + PH / 2:.0f}) rotate(-90)" text-anchor="middle" font-size="{15 if phone else 16}" font-weight="600" {SANS} fill="{INK}">Output per token →</text>',
          f'<circle cx="{l + PW * .92:.0f}" cy="{t + PH * .08:.0f}" r="{18 if phone else 22}" fill="none" stroke="{INK}" stroke-width="1.8" stroke-dasharray="4 5"/>',
          f'<text x="{l + PW * .92:.0f}" y="{t + PH * .08 + (34 if phone else 40):.0f}" text-anchor="middle" font-size="{fs + 1}" font-weight="700" {SANS} fill="{INK}">aim here</text>',
          f'<polyline points="{" ".join(f"{X(x):.0f},{Y(y):.0f}" for _, x, y in pts)}" fill="none" stroke="{INK}" stroke-width="2.2" stroke-dasharray="8 6" filter="url(#rough2)"/>']
    st = 'style="paint-order:stroke;stroke:#fbfaf7;stroke-width:6px"'
    for i, (mo, x, y) in enumerate(pts):
        last = i == len(pts) - 1; cx, cy = X(x), Y(y)
        o.append(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{15 if last else 8}" fill="{TAPE if last else PAPER}" stroke="{INK}" stroke-width="2" filter="url(#rough2)"/>')
        if i == 0 or last:
            left = cx > l + PW * .6; dx, an = (-24, 'end') if left else (22, 'start')
            o.append(f'<text x="{cx + dx:.0f}" y="{cy - 2:.0f}" text-anchor="{an}" font-size="{fs + 2}" font-weight="{700 if last else 600}" {SANS} fill="{INK}" {st}>{MON[int(mo[5:7]) - 1]}</text>')
            o.append(f'<text x="{cx + dx:.0f}" y="{cy + 16:.0f}" text-anchor="{an}" font-size="{fs}" {MONO} fill="{INK}" {st}>{num(x)} a day · {num(y)} per M tokens</text>')
    return ''.join(o), f'0 0 {W} {H}', pts


def proof_section(proof, role, snap=False):
    months = proof['months']; M = proof['metrics']
    thin = {mo for mo, v in M['typed']['values'].items() if (v or 0) < 100}
    order = [k for k in PROOF_ORDER if not (role == 'nondev' and k in DEV_ONLY)]
    plates, stats, dropped = [], [], []
    for k in order:
        m = M.get(k)
        if not m: continue
        if m['handcheck'] == 'failed': dropped.append(f'{m["label"]}: {m.get("why_dropped", "failed its hand-check")}'); continue
        vals = {mo: v for mo, v in m['values'].items() if v is not None}
        if not vals or not any(vals.values()): continue  # drop empty or all-zero charts
        if m.get('counts') and sum(m['counts'].values()) < 10: dropped.append(f'{m["label"]}: fewer than 10 cases in the whole window'); continue
        if len(vals) < 3:
            # In snapshot mode, render single-value summary stats instead of empty chart slots; skip unchecked label metrics (G1).
            if not snap or (m['label_based'] and m['handcheck'] == 'missing'): continue
            items = list(vals.items()); last_mo, last_val = items[-1]
            when = mname(last_mo)
            if len(items) == 2:
                when += f' ({MON[int(items[0][0][5:7]) - 1]}: {num(items[0][1])}{m["unit"]})'
            note = ' · hand-checked estimate' if m['handcheck'] == 'adjusted' else (' · hand-checked' if m['handcheck'] == 'passed' else '')
            card = (f'<div class="stat"><div class="big">{num(last_val)}{E(m["unit"])}</div>'
                    f'<div class="stat-l">{E(m["label"])}</div>'
                    f'<div class="thin">{E(when)}{E(note)}</div></div>')
            stats.append((m['kind'], card))
            continue
        th = thin if k not in ('tests',) else None
        res = bars(m, months, m['label'], m['source'], m['unit'], th)
        if not res: continue
        o, vb = res; po, pvb = bars(m, months, m['label'], m['source'], m['unit'], th, phone=True)
        rv = [(mo, v) for mo, v in vals.items() if mo not in thin] or list(vals.items())
        weak = (max if m['better'] == 'down' else min)(rv, key=lambda t: t[1]) if m['better'] else None
        first, lastv = rv[0], rv[-1]
        cap = f'From {num(first[1])}{m["unit"]} in {mname(first[0])} to {num(lastv[1])}{m["unit"]} in {mname(lastv[0])}.'
        if weak and weak[0] not in (first[0], lastv[0]): cap += f' Worst month: {mname(weak[0])}, at {num(weak[1])}{m["unit"]}.'
        if m['handcheck'] == 'adjusted': cap += ' Shows an estimate from a hand-read sample, not the raw phrase count, so small month-to-month changes are noise.'
        if m['handcheck'] == 'passed': cap += ' Hand-checked.'
        if k == 'attention':
            ah, yh = m['agent_hours'].get(lastv[0]), m['your_hours'].get(lastv[0])
            if ah and yh: cap += f' In {mname(lastv[0])} that was {num(ah)} agent hours from {num(yh)} hours of yours.'
        if k == 'hands_off':
            v = m['peak'].get(lastv[0])
            if v: cap += f' Busiest moment in {mname(lastv[0])}: {v} sessions working at once.'
        alt = f'{m["label"]} by month'
        plates.append((m['kind'], f'<figure class="plate"><div class="dsk">{svg("".join(o), vb, alt)}</div><div class="mob">{svg("".join(po), pvb, alt)}</div><figcaption>{E(cap)}</figcaption></figure>'))
    q_stats = [c for kind, c in stats if kind == 'quality']
    o_stats = [c for kind, c in stats if kind != 'quality']
    if q_stats: plates.append(('quality', f'<div class="stats">{"".join(q_stats)}</div>'))
    if o_stats: plates.append(('leverage', f'<div class="stats">{"".join(o_stats)}</div>'))
    hp = high_padding(proof)
    vol = [(k, M[k]) for k in ('sessions', 'typed', 'commits', 'landed', 'releases') if k in M]
    pills = []
    for k, m in vol:
        tot = sum(v for v in m['values'].values() if v)
        extra = ''
        if k == 'commits' and hp:
            if len(hp) == 1: extra = f' ({num(hp[0][1])}% padding left out in {MON[int(hp[0][0][5:7]) - 1]})'
            else: extra = f' (up to {num(max(v for _, v in hp))}% padding left out)'
        pills.append(f'<div class="vol"><b>{tot:,}</b><span>{E(m["label"].lower() + extra)}</span></div>')
    strip = ''.join(pills)
    return plates, strip, dropped

# ---------- page -----------------------------------------------------------------------------------------------
CSS = '''
:root{--ink:#1f1f1c;--paper:#fbfaf7;--line:#cbc7bd;--tape:#ffe866}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font:18px/1.6 Outfit,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;font-weight:400}
main{max-width:860px;margin:0 auto;padding:56px 22px 96px}
h1{font-size:clamp(38px,6vw,60px);line-height:1.04;letter-spacing:-.02em;margin:0 0 18px;font-weight:700}
h2{font-size:30px;line-height:1.15;margin:72px 0 14px;font-weight:700;letter-spacing:-.01em}
h3{font-size:21px;margin:0 0 6px;font-weight:700}
p{margin:0 0 16px}.dek{font-size:20px;margin-bottom:28px}
.tape{background:linear-gradient(transparent 12%,var(--tape) 12%,var(--tape) 88%,transparent 88%);padding:0 .12em}
.headline{font-size:clamp(24px,3.4vw,32px);line-height:1.3;font-weight:600;margin:28px 0}
.meta{font:15px/1.5 "JetBrains Mono",ui-monospace,Menlo,monospace}
.plate{margin:32px 0}.mob{display:none}.plate-svg{width:100%;height:auto;display:block}
figcaption{font-size:15px;margin-top:8px;text-align:center}
.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}
.card{background:#fff;border:1.8px solid var(--ink);border-radius:16px;padding:18px 20px}
.card .big{font:700 38px/1 "JetBrains Mono",ui-monospace,monospace}
.card .sys{font-size:15px;margin:4px 0 12px}
.hab{display:grid;grid-template-columns:1fr 88px 54px;gap:8px;align-items:center;font-size:15px;padding:5px 0;border-top:1px dashed var(--line)}
.hab .m{height:10px;border:1.4px solid var(--ink);border-radius:6px;overflow:hidden}.hab .m i{display:block;height:100%;background:repeating-linear-gradient(45deg,var(--ink) 0 1.2px,transparent 1.2px 5px)}
.hab .n{font:600 14px "JetBrains Mono",monospace;text-align:right}
.thin{font-size:14px}
.avg{display:flex;justify-content:space-between;align-items:center;font-size:15px;margin:0 0 12px}.avg b{font:600 17px "JetBrains Mono",monospace}
.now{display:flex;justify-content:space-between;align-items:center;background:var(--tape);border-radius:10px;padding:6px 12px;margin:0 0 12px;font-weight:600;font-size:15px}.now b{font:700 22px "JetBrains Mono",monospace}
.vols{display:flex;flex-wrap:wrap;gap:12px;margin:18px 0}.vol{border:1.6px solid var(--ink);border-radius:999px;padding:6px 16px;font-size:15px}.vol b{font-family:"JetBrains Mono",monospace;margin-right:8px}
.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;margin:20px 0}.stat{background:#fff;border:1.8px solid var(--ink);border-radius:16px;padding:16px 18px}.stat .big{font:700 32px/1.1 "JetBrains Mono",ui-monospace,monospace}.stat-l{font-size:16px;font-weight:600;margin:6px 0 4px}
.memory{background:#fff;border:2.6px solid var(--ink);border-radius:22px;padding:30px 30px 22px;margin:56px 0;box-shadow:7px 7px 0 var(--ink)}
.memory h2{margin-top:0}.mrow{display:flex;flex-wrap:wrap;gap:18px;margin:8px 0 18px}.mcol{flex:1 1 300px;border:1.6px dashed var(--ink);border-radius:16px;padding:16px 18px}
.mbig{font-size:34px;line-height:1.2;font-weight:700;margin:6px 0}.mlab{margin:0;font-size:16px}.mcta{font-size:20px;font-weight:700}.mcta a{color:var(--ink)}
.strength{background:#fff;border:1.8px solid var(--ink);border-radius:16px;padding:18px 20px;margin:0 0 14px}
.example{font-size:19px;line-height:1.5;border:1.6px dashed var(--ink);border-radius:14px;padding:14px 18px;margin:-8px 0 28px;background:#fff}
.quote{font-size:16px;border:1.4px dashed var(--ink);border-radius:12px;padding:8px 12px;margin:8px 0 0}
.rec{background:#fff;border:2px solid var(--ink);border-radius:18px;padding:20px 22px;margin:0 0 16px;display:grid;grid-template-columns:44px 1fr;gap:14px}
.rec .num{width:40px;height:40px;border-radius:50%;background:var(--ink);color:#fff;display:flex;align-items:center;justify-content:center;font:700 18px "JetBrains Mono",monospace}
.rec .try{background:var(--tape);border-radius:10px;padding:10px 14px;margin-top:10px}
.rec label{display:flex;gap:10px;align-items:flex-start;margin-top:12px;font-weight:600;cursor:pointer}.rec input{width:20px;height:20px;accent-color:#1f1f1c;margin-top:3px}
.tag{display:inline-block;border:1.4px solid var(--ink);border-radius:999px;padding:1px 10px;font-size:13px;font-weight:600;margin-left:8px;vertical-align:middle}
table{border-collapse:collapse;width:100%;font-size:15px}td{border-top:1px solid var(--line);padding:8px 6px;vertical-align:top}
.draft{position:fixed;top:12px;right:12px;background:var(--tape);border:2px solid var(--ink);border-radius:10px;padding:4px 12px;font-weight:700}
details{border:1.6px solid var(--ink);border-radius:14px;padding:12px 16px;margin:12px 0;background:#fff}summary{font-weight:700;cursor:pointer}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;font-size:15px;font-weight:600;padding-bottom:14px;margin-bottom:40px;border-bottom:1.6px solid var(--ink)}
.topbar a,.credit a{color:var(--ink)}
.credit{margin-top:80px;border:2px solid var(--ink);border-radius:18px;padding:22px 24px;background:#fff}
.credit p{margin:0 0 14px;font-size:18px}.socials{display:flex;flex-wrap:wrap;gap:10px}
.socials a{display:inline-flex;align-items:center;gap:8px;border:1.6px solid var(--ink);border-radius:999px;padding:6px 16px;font-weight:600;font-size:15px;text-decoration:none}
.socials a:hover{background:var(--tape)}.socials svg{width:16px;height:16px}
@media(max-width:700px){.dsk{display:none}.mob{display:block}body{font-size:17px}.cards,.stats{grid-template-columns:1fr}.hab{grid-template-columns:1fr 64px 46px}h2{font-size:26px;margin-top:56px}}
@media print{.rec input{display:none}main{padding-top:0}}
'''

def _period_label(rng, exact=False):
    a, b = rng
    if not a: return ''
    if exact: return f'{a} to {b}' if a != b else a
    return mname(a[:7]) if a[:7] == b[:7] else f'{mname(a[:7])} to {mname(b[:7])}'

def then_now(agg, snap=False):
    """Each habit group where the year started against the latest months: the change the headline is usually about."""
    if snap: return ''
    G = [g for g in agg['groups'] if g.get('early') is not None and g.get('late') is not None]
    if len(G) < 2: return ''
    P = agg.get('periods', {}); e, l = P.get('early') or ['', ''], P.get('late') or ['', '']
    same_mo = bool(e[0] and l[1] and e[0][:7] == l[1][:7])
    grew = max(G, key=lambda g: g['late'] - g['early'])
    W, x0, bw, top, rh = 640, 200, 330, 96, 62
    o = [f'<text x="20" y="38" font-size="26" font-weight="700" {SANS} fill="{INK}">Then and now</text>',
         f'<text x="20" y="66" font-size="15" {SANS} fill="{INK}">Dashed line: {E(_period_label(e, same_mo))}. Bar: {E(_period_label(l, same_mo))}.</text>']
    for i, g in enumerate(G):
        y = top + i * rh; ex, lx = x0 + bw * g['early'], x0 + bw * g['late']
        if g is grew and g['late'] - g['early'] > 0.02:
            o.append(f'<rect x="14" y="{y + 4}" width="{len(g["name"]) * 11.5 + 14}" height="30" rx="4" fill="{TAPE}" transform="rotate(-1.5 14 {y + 4})"/>')
        o.append(f'<text x="20" y="{y + 26}" font-size="20" font-weight="700" {SANS} fill="{INK}">{E(g["name"])}</text>')
        o.append(f'<rect x="{x0}" y="{y + 8}" width="{bw}" height="22" rx="8" fill="none" stroke="{INK}" stroke-width="1.6" filter="url(#rough)"/>')
        o.append(f'<rect x="{x0}" y="{y + 8}" width="{max(4, lx - x0):.0f}" height="22" rx="8" fill="url(#hatch)" stroke="{INK}" stroke-width="1.6" filter="url(#rough)"/>')
        o.append(f'<line x1="{ex:.0f}" y1="{y}" x2="{ex:.0f}" y2="{y + 38}" stroke="{INK}" stroke-width="2.4" stroke-dasharray="4 3"/>')
        d = round(100 * (g['late'] - g['early']))
        o.append(f'<text x="{W - 20}" y="{y + 26}" text-anchor="end" font-size="20" font-weight="700" {MONO} fill="{INK}">{pct(g["late"])}</text>')
        o.append(f'<text x="{W - 20}" y="{y + 46}" text-anchor="end" font-size="13" {MONO} fill="{INK}">{"+" if d > 0 else ""}{d} {"pt" if abs(d) == 1 else "pts"}</text>')
    H = top + len(G) * rh + 6
    alt = 'Then and now: ' + ', '.join(f"{g['name']} {pct(g['early'])} to {pct(g['late'])}" for g in G)
    return fig(''.join(o), f'0 0 {W} {H}', f'{grew["name"]} moved most: {pct(grew["early"])} early in the window, {pct(grew["late"])} lately.', alt)

OPUS_INPUT = 5.0  # reference frontier input price per million tokens (Token Optimizer measure.py)
RECALL_URL = 'https://total-recall.dev'

def big(n):
    if n >= 1e9: return f'{n / 1e9:.1f} billion'
    if n >= 1e6: return f'{n / 1e6:.1f} million'
    return f'{n:,.0f}'

def memory_banner(meta, snap=False):
    """The person's own history against asking a memory for it. Real numbers only: their files' size on disk, and,
    when Total Recall is installed, one search it actually ran on this machine. No number is ever a placeholder."""
    raw = meta.get('scored_raw_bytes') or 0
    if raw < 1e6: return ''
    tok = raw / 4; cost = tok / 1e6 * OPUS_INPUT; n = meta.get('scored_sessions') or meta.get('sessions') or 0
    cost_s = f'${cost:,.0f}' if cost < 1000 else f'${round(cost, -2):,.0f}'
    left = (f'<div class="mcol"><p class="mlab">Raw log size of these {n:,} sessions on disk</p><p class="mbig"><span class="tape">~{big(tok)} tokens</span></p>'
            f'<p class="mlab">estimated from raw session files (including tool outputs and formatting), about {cost_s} at reference frontier input rates (${OPUS_INPUT:g}/M) to re-read in full</p></div>')
    rc = meta.get('recall')
    if rc and rc.get('tokens'):
        fast = f' in {rc["seconds"]:g} seconds' if rc.get('seconds') is not None and rc['seconds'] <= 30 else ''
        x = tok / rc['tokens']
        right = (f'<div class="mcol"><p class="mlab">Asking Total Recall, on this machine</p><p class="mbig"><span class="tape">{rc["tokens"]:,} tokens</span></p>'
                 f'<p class="mlab">one search over the same history, answered{fast}. About {big(x)} times less to read.</p></div>')
        head = 'You already have a memory for all of this.'
    else:
        right = ('<div class="mcol"><p class="mlab">Asking Total Recall instead</p><p class="mbig"><span class="tape">up to 97% fewer</span></p>'
                 '<p class="mlab">tokens than reading everything, on its published benchmark, with 98% on LongMemEval.</p></div>')
        span_word = 'snapshot' if snap else 'year'
        head = f'Your {span_word} is {raw / 1e9:.1f} GB of raw logs. Give your agents a memory for it.' if raw >= 1e9 else 'Give your agents a memory for all of this.'
    return (f'<section class="memory"><h2>{E(head)}</h2><div class="mrow">{left}{right}</div>'
            f'<p>Loopback read your history once to write this. <b>Total Recall</b> keeps it, locally, and brings the right moment back to Claude Code, '
            f'Codex and Hermes on its own, before you think to ask. Nothing leaves your machine, and it costs no tokens until it recalls something.</p>'
            f'<p class="mcta"><a href="{RECALL_URL}" rel="noopener" target="_blank">Get Total Recall at total-recall.dev</a></p>'
            + report_nav.fold('How these tokens were measured', f'<p class="thin">Measured while this report was built from raw session log size on disk (including tool outputs and JSON markup, not just conversation text), '
                              f'estimated at 4 characters a token and priced at a reference rate of ${OPUS_INPUT:g} per million input tokens.</p>') + '</section>')

def scorecard(agg, proof=None, snap=False):
    out = []
    for g in agg['groups']:
        rows = ''
        for h in g['habits']:
            if not h['enough']:
                rows += f'<div class="hab"><span>{E(h["name"])}</span><span class="thin">too few cases</span><span class="n">–</span></div>'; continue
            t = h['trend']; arrow = ''
            if not snap and t.get('early') is not None and t.get('late') is not None:
                d = t['late'] - t['early']; arrow = ' ↑' if d > 0.1 else (' ↓' if d < -0.1 else '')
            rows += f'<div class="hab"><span>{E(h["name"])}</span><span class="m"><i style="width:{100 * h["strict"]:.0f}%"></i></span><span class="n">{pct(h["strict"])}{arrow}</span></div>'
        lt, ln = g.get('late'), g.get('late_n') or 0
        if not snap and lt is not None and ln >= 10 and g['strict'] is not None:  # where they are now leads; the year average is context
            lp = agg.get('periods', {}).get('late') or ['', '']
            when = _period_label(lp) if lp[0] else 'your most recent months'
            head = f'<div class="big">{pct(lt)}</div><p class="sys">{E(when)}, {ln} chances judged</p><div class="avg"><span>Year average</span><b>{pct(g["strict"])}</b></div>'
        else:
            head = f'<div class="big">{pct(g["strict"])}</div><p class="sys">{"across this snapshot" if snap else "across the year"}</p>'
        out.append(f'<div class="card"><h3>{E(g["name"])}</h3><p class="thin">{E(g["tagline"])}</p>{head}{rows}</div>')
    note = ('Bars: each habit across this snapshot.' if snap
            else 'Big number: your most recent months. Bars: each habit across the whole year, with ↑ or ↓ when it moved more than 10 points between your first months and your latest.')
    return '<div class="cards">' + ''.join(out) + f'</div><p class="thin">{note}</p>'

SITE = 'https://alexgreenshpun.com'
SOCIALS = [('LinkedIn', 'https://linkedin.com/in/alexgreensh', '<rect x="2" y="2" width="20" height="20" rx="4" fill="none" stroke="currentColor" stroke-width="2"/><path d="M7 10v7M7 7v.01M11 17v-7M11 13a3 3 0 0 1 6 0v4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
           ('X', 'https://x.com/alexgreensh', '<path d="M4 4l16 16M20 4L4 20" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>'),
           ('GitHub', 'https://github.com/alexgreensh', '<path d="M9 19c-4 1.3-4-2-6-2.5M15 21v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12 12 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')]

def credit():
    links = ''.join(f'<a href="{u}" rel="noopener" target="_blank"><svg viewBox="0 0 24 24" aria-hidden="true">{ic}</svg>{n}</a>' for n, u, ic in SOCIALS)
    return (f'<footer class="credit"><p>Created by <b>Alex Greenshpun</b>. Visit <a href="{SITE}" rel="noopener" target="_blank">alexgreenshpun.com</a> to learn more.</p>'
            f'<div class="socials"><a href="{SITE}" rel="noopener" target="_blank">alexgreenshpun.com</a>{links}</div></footer>')

def page(meta, proof, agg, narr, spot, role, draft, web_fonts, site=None):
    snap = is_snapshot(meta, proof, agg)
    name = narr.get('name')
    if snap: title = f'{name}\'s agent snapshot' if name else 'Your agent snapshot'
    else: title = f'{name}\'s year with agents' if name else 'Your year with agents'
    hl = E(narr.get('headline', ''))
    if narr.get('headline_highlight') and E(narr['headline_highlight']) in hl:
        hl = hl.replace(E(narr['headline_highlight']), f'<span class="tape">{E(narr["headline_highlight"])}</span>', 1)
    plates, strip, dropped = proof_section(proof, role, snap)
    own = os.path.join(WORK_DIR, 'map.html')  # the person's own published version of this chart wins over ours
    pm, pmp = parallel_map(proof), parallel_map(proof, phone=True); pmap = ''
    if os.path.exists(own):
        with open(own, encoding='utf-8', errors='replace') as fh: pmap = fh.read()
    elif pm:
        mo, nx, ny = pm[2][-1]; bd = proof['metrics']['agents_per_day'].get('busiest_day', {}).get(mo)
        cap = (f'Where you sit on Nader Dabit\'s spectrum (a 2x2 map comparing how many agents you run in parallel against how much finished work lands per token), one dot per month. '
               f'Across: agents a day, every agent session including subagents'
               f'{f" (busiest day in {mname(mo)}: {bd:,})" if bd else ""}. Up: commits per million tokens the AI wrote. '
               f'The top-right corner is where the chart says to aim: many agents running, and every token landing.')
        pmap = (f'<figure class="plate"><div class="dsk">{svg(pm[0], pm[1], "Parallel map")}</div><div class="mob">{svg(pmp[0], pmp[1], "Parallel map")}</div>'
                f'<figcaption>{E(cap)}</figcaption></figure>')
    quality = [p for k, p in plates if k == 'quality']; other = [p for k, p in plates if k != 'quality']
    # Each strength is a moment the writer read in the session itself, never the scorer's private 20-word note.
    st = ''.join(f'<div class="strength"><h3>{E(x["title"])}</h3><p>{E(x["text"])}</p></div>' for x in narr.get('strengths', []))
    hi = ''.join(f'<div class="strength"><h3>{E(h["title"])}</h3><p>{E(h["text"])}</p></div>' for h in narr.get('highlights', []))
    recs = ''
    for i, r in enumerate(narr.get('recs', []), 1):
        lvl = {'new': 'starting out', 'pro': 'for pros'}.get(r.get('level'), '')
        recs += (f'<div class="rec"><div class="num">{i}</div><div><h3>{E(r["title"])}{f"<span class=tag>{lvl}</span>" if lvl else ""}</h3>'
                 f'<p>{E(r["why"])}</p><div class="try"><b>Try this:</b> {E(r["try"])}</div>'
                 f'<label><input type="checkbox" data-k="rec{i}"> I\'ll try this next week</label></div></div>')
    hp = high_padding(proof)
    g_list = [
        ('Window', f'{proof["window"][0]} to {proof["window"][1]}' + (' (snapshot)' if snap else '')),
        ('Sources', ', '.join(meta.get('tools', [])) or 'see meta.json'),
        ('Cloud work', f'{meta.get("cloud_in", 0):,} Claude Code web sessions pulled down and counted. '
                       + (f'Not on this machine, so not counted: {", ".join(meta["cloud_missing"])}. If you work there a lot, your agents did more than this report shows.' if meta.get('cloud_missing') else 'No other cloud tools found.')),
        ('Scored', f'{agg["episodes"]:,} tasks from ' + (f'all {meta.get("scored_sessions", agg["sessions"]):,} scoreable sessions'
                 if meta.get('coverage') == 'all' else f'{meta.get("scored_sessions", agg["sessions"])} of {meta.get("pool_size", "?")} scoreable sessions, sampled')
                 + ', judged against 26 habits'),
        ('Credited to your system', f'{agg.get("via", {}).get("system", 0)} habit calls came from your standing rules, skills or memory, and {agg.get("via", {}).get("other-session", 0)} from checks you ran in other sessions on the same work'
                   + (f'; {(agg.get("system_gates") or {}).get("from_delegates")} checks were done by sessions your system launched in other tools' if (agg.get("system_gates") or {}).get("from_delegates") else '')),
        ('Judge check', f'{spot["agreed"]} of {spot["checked"]} re-judged habits agreed with the scorer' if spot else 'not done (draft)'),
        ('Label check', '; '.join(f'{m["label"]}: {m["handcheck"]}' for m in proof['metrics'].values() if m['label_based']) or 'none needed'),
        ('Left out', '; '.join(dropped) or 'nothing failed its checks'),
        ('Too few cases', ', '.join(h['name'] for g in agg['groups'] for h in g['habits'] if not h['enough']) or 'none'),
        ('Not counted as you', f'{proof.get("harness_sessions", 0):,} sessions a test suite started; {proof.get("model_calls", 0):,} plain model calls (graders, evals, pings, memory indexing), counted for no one; {proof.get("system_started", 0):,} sessions your agents and automations started (their prompts are not counted as your messages)'),
        ('Notes', ' '.join(proof.get('notes', [])) or 'none'),
        ('Memory comparison', (f'Your {meta.get("scored_sessions", 0):,} scored sessions take {meta.get("scored_raw_bytes", 0) / 1e9:.2f} GB of raw log files on disk. '
                               + (f'One Total Recall search on this machine returned about {meta["recall"]["tokens"]:,} tokens; the faster of two timed runs took {meta["recall"]["seconds"]:g} seconds.'
                                  if (meta.get('recall') or {}).get('tokens') else 'Total Recall is not installed here, so its published benchmark is shown.'))
                              if meta.get('scored_raw_bytes') else 'not measured in this run'),
        ('Privacy', 'Built on this computer from your own files. Nothing was uploaded.')]
    if hp:
        g_list.insert(7, ('Padding left out', ', '.join(f'{mname(mo)}: {num(v)}%' for mo, v in hp)
                          + ' (reports, logs, version bumps and chore commits excluded from work rates, guard G2)'))
    g_rows = ''.join(f'<tr><td>{E(k)}</td><td>{E(v)}</td></tr>' for k, v in g_list)
    fonts = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&'
             'family=Outfit:wght@400;600;700&display=swap" rel="stylesheet">') if web_fonts else ''
    flow_svg = flow(agg, snap).replace('<figure class="plate">', '<figure class="plate"><div class="dsk">', 1).replace('</svg><figcaption>', '</svg></div><div class="mob">' + flow_mobile(agg, snap) + '</div><figcaption>', 1)
    q_head = 'Quality snapshot' if snap else 'Did the work get better?'
    q_intro = ('Quality numbers from this snapshot. Volume numbers sit apart, because more is not the same as better.' if snap
               else 'Quality numbers first: things that went wrong, or got caught before they could. Volume numbers sit apart, because more is not the same as better.')
    q_empty = ('<p>Not enough activity in this snapshot for quality metrics yet. Add more history to track quality over time.</p>' if snap
               else '<p>No quality numbers had enough data in this window.</p>')
    carry_body = ''.join(x for x in (pmap, ''.join(other)) if x)
    carry_html = f'<h2>How much the agents carry</h2>\n{carry_body}' if carry_body else ''
    missing_copy = (
        'Counts built from phrases in your messages, like telling an assistant it got something wrong, measure how you write, and phrasing changes over time. '
        'Every phrase-based number was read by hand first, and dropped or adjusted when the phrasing could not be trusted. '
        'Charts that need git history, local automation, or three or more months of activity are left out when your files do not have them.'
    ) if role == 'nondev' else (
        'Counts built from labels, like commits titled "fix", measure how people wrote, and writing style changes over a year. '
        'Every number like that was read by hand first, and dropped when the label could not be trusted. '
        'Totals leave out reports, logs and version bumps. Fix counts are never shown as quality: more fixes can just mean your checks caught more before it shipped.'
    )
    main_html = f'''<main>
<div class="topbar"><span>Loopback</span><span>Created by <a href="{SITE}" rel="noopener" target="_blank">Alex Greenshpun</a></span></div>
<h1>{E(title)}</h1>
<p class="dek">{E(narr.get('story', ''))}</p>
<p class="meta">{proof['window'][0]} to {proof['window'][1]} · {agg['episodes']} tasks scored · {', '.join(E(t) for t in meta.get('tools', []))}</p>
<p class="headline">{hl}</p>
{f'<p class="example"><b>For example:</b> {E(narr["headline_example"]["text"])}</p>' if (narr.get('headline_example') or {}).get('text') else ''}
{flow_svg}
<h2>Your six groups of habits</h2>
<p>Each group is scored only on tasks where its habits had a real chance to show up. Short tasks that went fine are not counted against you.</p>
{then_now(agg, snap)}
{scorecard(agg, proof, snap)}
<h2>What you do best</h2>
{st or '<p>Not enough evidence yet to name a strength with confidence. Score more sessions for a sharper read.</p>'}{hi}
{memory_banner(meta, snap)}
<h2>{E(q_head)}</h2>
<p>{E(q_intro)}</p>
{''.join(quality) or q_empty}
<div class="vols">{strip}</div>
{carry_html}
{volume_plate.section(WORK_DIR)}
{ambition.section(ambition.compute(WORK_DIR, proof, agg, meta, role), narr)}
{scale.section(scale.compute(WORK_DIR, proof, agg, meta), narr)}
<h2>Your next moves</h2>
{recs}
<h2>How we counted</h2>
<p>Where these numbers come from, what was left out and how the judge was checked.</p>
{report_nav.fold('Sources, checks and what was left out', f'<table>{g_rows}</table>')}
{report_nav.fold('Why some numbers are missing', f'<p>{E(missing_copy)}</p>')}
{credit()}
</main>'''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>{E(title)}</title>{fonts}<style>{CSS}{report_nav.CSS}</style></head><body>{DEFS}{'<div class="draft">DRAFT</div>' if draft else ''}{report_nav.layout(main_html, title, site)}<script>{report_nav.JS}</script><script>document.querySelectorAll('input[data-k]').forEach(function(c){{var k='ayr-'+c.dataset.k;try{{c.checked=localStorage.getItem(k)==='1';c.onchange=function(){{localStorage.setItem(k,c.checked?'1':'0')}}}}catch(e){{}}}});</script>
</body></html>'''

WORK_DIR = '.'

def main(a):
    global WORK_DIR; WORK_DIR = a.work
    meta = J(a.work, 'meta.json'); proof = J(a.work, 'proof.json'); agg = J(a.work, 'aggregate.json')
    narr = J(a.work, 'narrative.json'); spot = J(a.work, 'spotcheck.json', False)
    role = narr.get('role') or meta.get('role') or 'both'
    errs = guards(a.work, proof, agg, narr, spot, a.draft, role)
    out = a.out or os.path.join(a.work, 'report.html')
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write(page(meta, proof, agg, narr, spot, role, a.draft, a.web_fonts, report_nav.site_url(a.site, narr, meta)))
    print(f'Report written: {out}')
    for e in errs: print('DRAFT, still open:', e)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True); ap.add_argument('--out'); ap.add_argument('--draft', action='store_true'); ap.add_argument('--web-fonts', action='store_true')
    ap.add_argument('--site', help="the person's own website, shown as a sticky link (default: narrative.json or meta.json 'site', else none)")
    main(ap.parse_args())
