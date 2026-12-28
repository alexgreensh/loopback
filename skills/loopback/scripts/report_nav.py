#!/usr/bin/env python3
"""Reading layout for the Loopback report: a sticky section menu, folded reference blocks and an optional site link.

Alex, 2026-12-20: "a lot more readable and scrollable". The story and key numbers stay open; method notes, sources
and how-it's-computed blocks fold into <details>. The menu is a sticky left sidebar on wide screens that marks the
section being read, and a top bar with a Sections drawer on phones. The person's own website shows as a sticky link
only when they configure one (`--site`, or `site` in narrative.json or meta.json); it is never hardcoded.
"""
import html, re
from urllib.parse import urlparse

E = html.escape

# Short menu labels for the report's own headings; any other heading keeps its text.
SHORT = {
    'Your six groups of habits': 'Six habit groups',
    'What you do best': 'What you do best',
    'Did the work get better?': 'Did the work get better?',
    'Quality snapshot': 'Quality snapshot',
    'How much the agents carry': 'What agents carry',
    'How much work got done': 'How much got done',
    'How much bigger your asks got': 'How your asks grew',
    "Where you sit on Elad Gil's scale": "Elad Gil's scale",
    'Your next moves': 'Your next moves',
    'How we counted': 'How we counted',
}


def fold(summary, inner, cls='fold'):
    """A reference block, closed until the reader asks for it."""
    return f'<details class="{cls}"><summary>{E(summary)}</summary><div class="fold-body">{inner}</div></details>'


def site_url(flag=None, *sources):
    """The person's own site: the flag first, then a `site` key in any source dict. http(s) only, else None."""
    for v in [flag] + [(s or {}).get('site') for s in sources]:
        v = (v or '').strip()
        if not v: continue
        if '://' not in v: v = 'https://' + v
        u = urlparse(v)
        if u.scheme in ('http', 'https') and u.netloc and '.' in u.netloc and not re.search(r'[\s"<>\'`]', v):
            return v
        raise SystemExit(f'--site / "site" must be a web address like https://example.com, got: {v[:80]}')
    return None


def site_label(url):
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith('www.') else host


def slug(text, seen):
    s = re.sub(r'[^a-z0-9]+', '-', html.unescape(text).lower()).strip('-') or 'section'
    base, n = s, 2
    while s in seen: s = f'{base}-{n}'; n += 1
    seen.add(s)
    return s


H2 = re.compile(r'(?<!class="memory">)<h2>(.*?)</h2>', re.S)


def sections(body):
    """Give each report section heading an id; return the new body and the menu entries (id, label)."""
    seen, items = {'top'}, []

    def tag(m):
        text = re.sub(r'<[^>]+>', '', m.group(1)).strip()
        sid = slug(text, seen)
        items.append((sid, SHORT.get(html.unescape(text), html.unescape(text))))
        return f'<h2 id="{sid}">{m.group(1)}</h2>'
    return H2.sub(tag, body), items


def _links(items):
    return ''.join(f'<li><a href="#{sid}" data-sec="{sid}">{E(label)}</a></li>' for sid, label in items)


def _site_link(site, cls):
    if not site: return ''
    return (f'<a class="lb-site {cls}" href="{E(site)}" rel="noopener" target="_blank">'
            f'<span>{E(site_label(site))}</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17 17 7M9 7h8v8" '
            f'fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></a>')


def layout(main_html, title, site=None):
    """Wrap the report's <main> with the section menu. `main_html` is the full <main>...</main> element."""
    main_html, items = sections(main_html)
    items = [('top', 'Overview')] + items
    links = _links(items)
    side = (f'<nav class="lb-side" aria-label="Report sections"><div class="lb-side-in">'
            f'<a class="lb-brand" href="#top">Loopback</a><p class="lb-title">{E(title)}</p>'
            f'<ol class="lb-toc">{links}</ol>{_site_link(site, "lb-site-side")}</div></nav>')
    top = (f'<header class="lb-bar"><a class="lb-brand" href="#top">Loopback</a>'
           f'<div class="lb-bar-r">{_site_link(site, "lb-site-bar")}'
           f'<details class="lb-drawer"><summary>Sections</summary><ol class="lb-toc">{links}</ol></details></div></header>')
    main_html = main_html.replace('<main>', '<main id="top">', 1)
    return f'{top}<div class="lb-shell">{side}{main_html}</div>'


CSS = '''
html{scroll-behavior:smooth}h2[id],main[id]{scroll-margin-top:24px}
.lb-shell{display:flex;align-items:flex-start;max-width:1220px;margin:0 auto}
.lb-shell main{flex:1 1 auto;min-width:0;margin:0}
.lb-side{flex:0 0 252px;position:sticky;top:0;height:100vh;overflow-y:auto;padding:56px 18px 28px 26px}
.lb-side-in{display:flex;flex-direction:column;min-height:100%}
.lb-brand{font:700 15px/1 "JetBrains Mono",ui-monospace,Menlo,monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--ink);text-decoration:none}
.lb-title{font-size:15px;line-height:1.35;font-weight:600;margin:10px 0 22px}
.lb-toc{list-style:none;margin:0;padding:0;counter-reset:s}
.lb-toc li{margin:0}
.lb-toc a{display:block;padding:7px 12px;margin:0 0 2px;border:1.6px solid transparent;border-radius:10px;font-size:15px;line-height:1.3;color:var(--ink);text-decoration:none}
.lb-toc a:hover{border-color:var(--line);background:#fff}
.lb-toc a[aria-current="true"]{background:var(--tape);border-color:var(--ink);font-weight:600}
.lb-site{display:inline-flex;align-items:center;gap:8px;border:1.6px solid var(--ink);border-radius:999px;padding:7px 14px;font-size:14px;font-weight:600;color:var(--ink);text-decoration:none;background:#fff;white-space:nowrap}
.lb-site:hover{background:var(--tape)}.lb-site svg{width:14px;height:14px;flex:0 0 auto}
.lb-site-side{position:sticky;bottom:0;margin-top:auto;align-self:flex-start;box-shadow:0 0 0 10px var(--paper)}
.lb-side-in>.lb-toc{margin-bottom:24px}
.lb-bar{display:none}
.lb-shell .topbar{justify-content:flex-end}.lb-shell .topbar>span:first-child{display:none}
details.fold{background:transparent;border:1.6px dashed var(--ink);border-radius:14px;padding:0;margin:16px 0}
details.fold>summary{padding:12px 16px;font-size:16px;list-style-position:inside}
details.fold>.fold-body{padding:0 16px 14px}
details.fold>.fold-body>:last-child{margin-bottom:0}
details.fold table{background:#fff;border-radius:10px}
details.fold td{padding:9px 10px}details.fold td:first-child{font-weight:600;width:28%}
details>summary::marker{font-size:.9em}
@media(max-width:1023px){
.lb-side{display:none}.lb-shell{display:block}
.lb-bar{display:flex;position:sticky;top:0;z-index:20;justify-content:space-between;align-items:center;gap:10px;padding:10px 16px;background:var(--paper);border-bottom:1.6px solid var(--ink)}
.lb-bar-r{display:flex;align-items:center;gap:8px;min-width:0}
.lb-drawer{position:static;border:1.6px solid var(--ink);border-radius:999px;margin:0;padding:0;background:#fff}
.lb-drawer>summary{list-style:none;padding:6px 14px;font-size:14px;white-space:nowrap}.lb-drawer>summary::-webkit-details-marker{display:none}
.lb-drawer>summary::after{content:" \\25BE"}
.lb-drawer[open]>summary{background:var(--tape);border-radius:999px}
.lb-drawer>.lb-toc{position:absolute;left:16px;right:16px;top:calc(100% + 6px);background:#fff;border:2px solid var(--ink);border-radius:16px;padding:10px;max-height:70vh;overflow-y:auto;box-shadow:5px 5px 0 var(--ink)}
.lb-site-bar{padding:5px 12px;font-size:13px;min-width:0}.lb-site-bar span{overflow:hidden;text-overflow:ellipsis}
h2[id],main[id]{scroll-margin-top:72px}
.lb-shell main{padding-top:28px}
}
@media(max-width:480px){.lb-bar>.lb-brand{display:none}.lb-bar-r{flex:1 1 auto;justify-content:space-between}}
@media print{.lb-side,.lb-bar{display:none}.lb-shell{display:block}details.fold{border:none}details.fold>.fold-body{display:block}}
'''

JS = '''(function(){var L=[].slice.call(document.querySelectorAll('.lb-toc a[data-sec]'));if(!L.length)return;
var T=L.filter(function(a,i,s){return s.findIndex(function(b){return b.dataset.sec===a.dataset.sec})===i}).map(function(a){return document.getElementById(a.dataset.sec)}).filter(Boolean);
function mark(id){L.forEach(function(a){if(a.dataset.sec===id)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current')})}
function spy(){var y=window.innerHeight*0.3,cur=T[0];T.forEach(function(t){if(t.getBoundingClientRect().top<=y)cur=t});if(cur)mark(cur.id)}
var q=false;window.addEventListener('scroll',function(){if(!q){q=true;requestAnimationFrame(function(){q=false;spy()})}},{passive:true});spy();
var d=document.querySelector('.lb-drawer');L.forEach(function(a){a.addEventListener('click',function(){if(d)d.removeAttribute('open')})});
document.addEventListener('click',function(e){if(d&&d.open&&!d.contains(e.target))d.removeAttribute('open')});})();'''
