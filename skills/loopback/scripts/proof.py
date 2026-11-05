#!/usr/bin/env python3
"""Proof numbers with the guards built in. Standard library only; git and gh are optional.

  proof.py --work WORK [--role dev|nondev|both] [--email ADDR ...] [--repos DIR ...] [--ci]
  proof.py --work WORK --apply-handcheck

Writes WORK/proof.json and, for every label-based count, WORK/handcheck/<metric>.jsonl: items to read by hand.
Label-based counts (corrections spotted by phrases, fixes spotted by commit titles) measure how people WROTE, and
writing style drifts over a year. Each hand-check file mixes items the label caught and items it did not, so the
true rate can be estimated in both directions. Set "ok" on every line, then run --apply-handcheck.

Repos come from the folders your agent sessions ran in (plus any --repos), never from a blind scan of your disk.
--ci reads GitHub Actions history with `gh run list` (read-only; it never starts a run).
"""
import argparse, collections, datetime as dt, json, os, random, re, subprocess, sys

CORR = re.compile(r"^(no[,.! ]|nope|wrong|that'?s (not|wrong)|not what i|you (missed|forgot|didn'?t)|why did you|stop\b|undo|revert that|"
                  r"still (broken|wrong|not)|doesn'?t work|didn'?t work|try again)", re.I)
FIX = re.compile(r'^(fix|hotfix|bugfix)\b', re.I)
PAD = re.compile(r'^(docs?|chore|ci|build|release|bump|record|report|log|wip|style|merge)\b|^v?\d+\.\d+\.\d+$|\bbump (the )?version\b|'
                 r'\b(status|integration|handover|unit|session|progress) (log|report|notes?)\b', re.I)
REVERT = re.compile(r'^revert\b', re.I)
TEST = re.compile(r'(^|/)(tests?|__tests__|spec|specs)/|(^|/)test_[^/]+\.py$|_test\.(py|go|rb)$|\.(test|spec)\.[jt]sx?$|Tests?\.(swift|kt|java|cs)$', re.I)
AGENT_EMAILS = {'noreply@anthropic.com'}

def q(d): return f'{d[:4]}-Q{(int(d[5:7]) - 1) // 3 + 1}'

def run(cmd, cwd=None, timeout=120):
    try: return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception: return ''

def months_between(a, b):
    y, m = int(a[:4]), int(a[5:7]); out = []
    while f'{y}-{m:02d}' <= b[:7]:
        out.append(f'{y}-{m:02d}'); m += 1
        if m == 13: y, m = y + 1, 1
    return out

def prior_verdicts(work, name):
    """Verdicts already given in an earlier run, keyed by item. Re-running must never throw away hand-reading."""
    path, old = f'{work}/handcheck/{name}.jsonl', {}
    if os.path.exists(path):
        for l in open(path):
            try: o = json.loads(l)
            except ValueError: continue
            if o.get('ok') is not None: old[(o.get('id'), o.get('text'))] = o['ok']
    return old

def handcheck_items(name, labelled, unlabelled, work, per=25, per_unl=40):
    """labelled/unlabelled: {quarter: [items]}. Writes a mixed sample to read by hand. Misses are rarer than
    false hits, so the unlabelled sample is bigger: it decides whether the label drifted. Items judged in an
    earlier run are reused first, so a re-run only asks for new reading where the data changed."""
    random.seed(13); lines = []; old = prior_verdicts(work, name)
    for qu in sorted(set(labelled) | set(unlabelled)):
        for kind, pool, n in (('labelled', labelled.get(qu, []), per), ('unlabelled', unlabelled.get(qu, []), per_unl)):
            seen = [it for it in pool if (it['id'], it['text']) in old][:n]
            rest = [it for it in pool if (it['id'], it['text']) not in old]
            pick = seen + random.sample(rest, min(n - len(seen), len(rest)))
            for it in pick: lines.append({'quarter': qu, 'kind': kind, **it, 'ok': old.get((it['id'], it['text']))})
    return lines

def write_handcheck(path, items):
    # Keep answers already given, so a rerun never wipes a finished hand check.
    done = {}
    if os.path.exists(path):
        for l in open(path):
            try: x = json.loads(l); done[(x.get('id'), x.get('text'))] = x.get('ok')
            except ValueError: pass
    for it in items:
        if done.get((it.get('id'), it.get('text'))) is not None: it['ok'] = done[(it.get('id'), it.get('text'))]
    with open(path, 'w') as f:
        for it in items: f.write(json.dumps(it) + '\n')

HARNESS = re.compile(r'^(/private)?/var/folders/|^/tmp/|pytest-of-|/T/tmp|/\.?cache/', re.I)  # same rule as collect.py

def load_sessions(work):
    out, bad = [], 0
    for l in open(work + '/sessions.jsonl'):
        try: out.append(json.loads(l))
        except ValueError: bad += 1
    if bad: print(f'Note: skipped {bad} unreadable lines in sessions.jsonl.')
    return out

def busy_spans(r, gap=900):
    """Stretches where a session was actually working: events no more than 15 minutes apart. A session left open
    overnight is not 'running' all night."""
    ts = sorted(dt.datetime.fromisoformat(t[:19]) for t, _ in r['typed'] + r['actions'] + r.get('replies', []) if t)
    spans = []
    for t in ts:
        if spans and (t - spans[-1][1]).total_seconds() <= gap: spans[-1][1] = t
        else: spans.append([t, t])
    return [(a, b + dt.timedelta(seconds=60)) for a, b in spans]

def _union_hours(iv):
    tot, cur = 0.0, None
    for a, b in sorted(iv):
        if cur and a <= cur[1]: cur[1] = max(cur[1], b)
        else:
            if cur: tot += (cur[1] - cur[0]).total_seconds()
            cur = [a, b]
    if cur: tot += (cur[1] - cur[0]).total_seconds()
    return tot / 3600

def _ts(L): return [dt.datetime.fromisoformat(t[:19]) for t, _ in L if t]

_ROOT = {}
SKIP_DIRS = {'scratchpad', 'images', 'tmp', 'temp', 'test', 'tests', 'rust', 'memory', 'stubs', 'docs', 'data', 'Prompts', 'projects', 'Projects', 'PROJECTS', 'Desktop', 'Documents', 'Downloads', 'src', 'code', 'repos', 'work', 'scripts', 'tmp'}
def _remote_name(gitdir):
    """Repo name from its origin URL, so worktrees, clones and plugin copies of one repo count once."""
    try: cfg = open(os.path.join(gitdir, 'config')).read()
    except OSError: return None
    m = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', cfg)
    return re.sub(r'\.git$', '', m.group(1).rstrip('/')).rsplit('/', 1)[-1].rsplit(':', 1)[-1] if m else None

def project_of(cwd):
    """(name, has_remote) for the project a session worked in: a git repo by its origin name, else the folder.
    None for home, hidden and catch-all folders."""
    if not cwd or '[...]' in cwd: return None  # a path cut short when stored; can't tell its project
    if cwd in _ROOT: return _ROOT[cwd]
    home, d, out = os.path.expanduser('~'), cwd.rstrip('/'), None
    while d and d != home and d != '/':
        g = d + '/.git'
        if os.path.isfile(g):  # a worktree points at its main repo
            try: g = open(g).read().split('gitdir:', 1)[1].strip().split('/worktrees/')[0]
            except (OSError, IndexError): g = ''
        if os.path.isdir(g):
            rn = _remote_name(g); nm = rn or os.path.basename(d)
            out = None if nm.startswith(('.', '_')) else (nm, bool(rn)); break
        d = os.path.dirname(d)
    if out is None:
        b = os.path.basename(cwd.rstrip('/'))
        out = None if cwd.rstrip('/') == home or b in SKIP_DIRS or len(b) < 3 or b.startswith(('.', '_')) or '[...]' in cwd else (b, False)
    _ROOT[cwd] = out; return out

def universal(work, months):
    sess = load_sessions(work)
    if sess and 'noise' not in sess[0]:  # older runs predate the noise and relay marks
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from collect import mark_templates; mark_templates(sess)
    m = {mo: collections.Counter() for mo in months}
    lab, unl = collections.defaultdict(list), collections.defaultdict(list)
    day_ev = collections.defaultdict(list); att = collections.defaultdict(list); days = collections.defaultdict(set); day_all = collections.defaultdict(list)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from collect import RELAY
    for r in sess:
        if r['month'] not in m: continue
        k = m[r['month']]
        if r.get('harness') or HARNESS.search(r.get('cwd') or ''): k['harness'] += 1; continue  # a test suite ran it, not you
        if r.get('noise'): k['model_calls'] += 1; continue  # a grader, eval, ping or indexing call: not work by anyone
        k['all_sessions'] += 1; k['actions'] += len(r['actions']); k['out_tok'] += r.get('out_tok') or 0
        spans = busy_spans(r); k['agent_sec'] += sum((b - a).total_seconds() for a, b in spans)  # agents' working time, subagents included
        for a, b in spans: days[r['month']].add(a.date()); day_all[a.date()] += [(a, 1), (b, -1)]
        mine = (r['interactive'] or r.get('relayed')) and not r.get('templated') and not r['subagent']
        yours = [t for t, x in r['typed'] if t and (mine or RELAY.match(x))]  # your messages, including ones relayed from your phone
        att[r['month']] += [(a, b) for a, b in busy_spans({'typed': [[t, ''] for t in yours], 'actions': []})]
        if r['subagent']: k['subagent_sessions'] += 1; continue  # runs inside a session; not a session of its own
        for a, b in spans: day_ev[a.date()] += [(a, 1), (b, -1)]
        k['sessions'] += 1
        k['skill_uses'] += sum(a[1].startswith(('Skill:', 'slash:')) for a in r['actions'])
        if not mine: k['system_started'] += 1; k['hands_off'] += 1; continue  # automation and template prompts are not the person typing
        for t, x in r['typed']:
            k['typed'] += 1; hit = bool(CORR.match(x)); k['corr_label'] += hit
            (lab if hit else unl)[q(r['month'])].append({'id': r['id'], 'text': x[:240]})
    peaks = collections.defaultdict(list)
    for d, ev in day_ev.items():
        cur = top = 0
        for _, step in sorted(ev, key=lambda e: (e[0], e[1])): cur += step; top = max(top, cur)
        peaks[d.isoformat()[:7]].append(top)
    for mo, L in peaks.items():
        if mo in m: L.sort(); m[mo]['parallel'] = L[len(L) // 2]; m[mo]['peak'] = L[-1]; m[mo]['active_days'] = len(L)
    busy = collections.defaultdict(list)
    for d, ev in day_all.items():  # every agent at once, subagents included: the across axis of the parallel map
        cur = top = 0
        for _, step in sorted(ev, key=lambda e: (e[0], e[1])): cur += step; top = max(top, cur)
        busy[d.isoformat()[:7]].append(top)
    for mo, L in busy.items():
        if mo in m and len(L) >= 5: L.sort(); m[mo]['busy'] = L[int(len(L) * .9)]
    per_day = collections.Counter()
    for r in sess:
        if r['month'] in m and not (r.get('harness') or HARNESS.search(r.get('cwd') or '')): per_day[r['start'][:10]] += 1
    for d, n in per_day.items(): m[d[:7]]['busiest_day'] = max(m[d[:7]].get('busiest_day', 0), n)
    for mo in m:
        m[mo]['att_hours'] = round(_union_hours(att[mo]), 1); m[mo]['agent_hours'] = round(m[mo]['agent_sec'] / 3600, 1)
        m[mo]['days'] = len(days[mo])
    return m, handcheck_items('corrections', lab, unl, work)

def repos_from_sessions(work, extra):
    seen = set(); out = []
    cwds = {r.get('cwd') for r in load_sessions(work)} | set(extra or [])
    for c in cwds:
        if not c or not os.path.isdir(c): continue
        common = run(['git', '-C', c, 'rev-parse', '--path-format=absolute', '--git-common-dir']).strip()
        if not common: continue
        top = os.path.dirname(common) if common.endswith('/.git') else common
        if top not in seen and os.path.isdir(top): seen.add(top); out.append(top)
    return sorted(out)

def git_metrics(work, months, emails, repos):
    since, until = months[0] + '-01', months[-1] + '-31T23:59:59'
    m = {mo: collections.Counter() for mo in months}; seen = set()
    lab, unl = collections.defaultdict(list), collections.defaultdict(list)
    for repo in repos:
        log = run(['git', '-C', repo, 'log', '--all', '--no-merges', f'--since={since}', f'--until={until}', '--name-only',
                   '--format=@@%H\t%ae\t%aI\t%s\t%(trailers:key=Co-authored-by,valueonly,separator=;)'], timeout=300)
        cur = None
        for line in log.splitlines() + ['@@END']:
            if line.startswith('@@'):
                if cur and cur['h'] not in seen and cur['mo'] in m:
                    seen.add(cur['h']); k = m[cur['mo']]; s = cur['s']; qu = q(cur['mo'])
                    if PAD.search(s): k['padding'] += 1
                    else:
                        k['work'] += 1; k['revert'] += bool(REVERT.match(s)); f = bool(FIX.match(s)); k['fix_label'] += f
                        k['fix_label_with_test'] += f and any(TEST.search(x) for x in cur['files'])
                        (lab if f else unl)[qu].append({'id': cur['h'][:10], 'text': s[:200]})
                if line == '@@END': break
                h, ae, ad, s, co = (line[2:].split('\t') + [''] * 5)[:5]
                mine = ae.lower() in emails or ae.lower() in AGENT_EMAILS or any(e in co.lower() for e in emails)
                cur = {'h': h, 'mo': ad[:7], 's': s, 'files': []} if mine else None
            elif cur is not None and line.strip(): cur['files'].append(line.strip())
        for mo in months:  # test files in the tree at each month end
            rev = run(['git', '-C', repo, 'rev-list', '-1', f'--before={mo}-28T23:59:59', 'HEAD']).strip()
            if rev: m[mo]['test_files'] += sum(1 for f in run(['git', '-C', repo, 'ls-tree', '-r', '--name-only', rev]).splitlines() if TEST.search(f))
    return m, handcheck_items('fixes', lab, unl, work)

def default_refs(repo):
    # Local main plus origin's copy, so merges done on GitHub and merges done locally both count.
    head = run(['git', '-C', repo, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD']).strip()
    names = [head.split('/', 1)[1]] if head else ['main', 'master']
    return [r for n in names for r in (n, 'origin/' + n) if run(['git', '-C', repo, 'rev-parse', '--verify', '-q', r]).strip()]

def landed_metrics(months, emails, repos):
    # One landed change = one first-parent commit on main: a merge, a squash, or a direct push.
    # Squash merges get new hashes, so this never compares against branch commits.
    since, until = months[0] + '-01', months[-1] + '-31T23:59:59'
    m = {mo: collections.Counter() for mo in months}; seen = set(); used = 0
    for repo in repos:
        refs = default_refs(repo)
        if not refs: continue
        used += 1
        log = run(['git', '-C', repo, 'log', *refs, '--first-parent', f'--since={since}', f'--until={until}',
                   '--format=%H\t%P\t%ae\t%aI\t%s\t%(trailers:key=Co-authored-by,valueonly,separator=;)'], timeout=300)
        for line in log.splitlines():
            h, par, ae, ad, s, co = (line.split('\t') + [''] * 6)[:6]
            if h in seen or ad[:7] not in m: continue
            seen.add(h); merge = len(par.split()) > 1
            mine = ae.lower() in emails or ae.lower() in AGENT_EMAILS or any(e in co.lower() for e in emails)
            if not (mine or merge) or (not merge and PAD.search(s)): continue
            m[ad[:7]]['merge' if merge else 'direct'] += 1
    return m, used

def release_metrics(months, repos):
    """Version tags (v1.2, 0.3.0) per product: shipped releases. Volume, never proof of quality or ambition (guard G8).
    Clones of one repo share an origin, so each tag counts once; -core / -v2 style repos fold into one product."""
    seen = {}
    for repo in repos:
        url = run(['git', '-C', repo, 'remote', 'get-url', 'origin']).strip()
        g = re.search(r'[:/]([^/:]+?)(?:\.git)?$', url)
        if not g: continue
        prod = re.sub(r'[-_](core|v\d+|main|app|installer)$', '', g.group(1).lower())
        for l in run(['git', '-C', repo, 'for-each-ref', 'refs/tags', '--format=%(creatordate:short) %(refname:short)']).splitlines():
            d, _, t = l.partition(' ')
            if months[0] <= d[:7] <= months[-1] and re.match(r'v?\d+\.\d+', t): seen[(prod, re.sub(r'^v', '', t))] = d[:7]
    by_mo = collections.Counter(seen.values()); by_prod = collections.Counter(p for p, _ in seen)
    return {mo: by_mo.get(mo, 0) for mo in months}, dict(by_prod.most_common())

def ci_metrics(months, repos):
    if 'Logged in' not in run(['gh', 'auth', 'status'], timeout=30) + run(['gh', 'auth', 'status'], timeout=30): return None
    m = {mo: collections.Counter() for mo in months}; used = []
    for repo in repos:
        url = run(['git', '-C', repo, 'remote', 'get-url', 'origin']).strip()
        g = re.search(r'github\.com[:/]([^/]+/[^/.]+)', url)
        if not g: continue
        slug = g.group(1); br = run(['gh', 'repo', 'view', slug, '--json', 'defaultBranchRef', '-q', '.defaultBranchRef.name'], timeout=60).strip() or 'main'
        try: runs = json.loads(run(['gh', 'run', 'list', '-R', slug, '--branch', br, '--limit', '1000', '--json', 'conclusion,createdAt'], timeout=120) or '[]')
        except ValueError: continue
        if runs: used.append(slug)
        for x in runs:
            mo = x['createdAt'][:7]
            if mo in m and x['conclusion'] in ('success', 'failure'): m[mo][x['conclusion']] += 1
    return m, used

def series(m, f): return {mo: f(v) for mo, v in m.items()}
def ratio(a, b, scale=1): return (round(scale * a / b, 2) if b else None)

def build(a):
    meta = json.load(open(a.work + '/meta.json')) if os.path.exists(a.work + '/meta.json') else {}
    months = months_between(meta.get('since', a.since), meta.get('until', a.until))
    u, hc_corr = universal(a.work, months)
    P = {'window': [months[0], months[-1]], 'months': months, 'metrics': {}, 'notes': [],
         'harness_sessions': sum(v['harness'] for v in u.values()), 'model_calls': sum(v['model_calls'] for v in u.values()), 'system_started': sum(v['system_started'] for v in u.values())}
    def add(key, label, kind, vals, better, unit='', label_based=False, source='', extra=None):
        P['metrics'][key] = {'label': label, 'kind': kind, 'values': vals, 'better': better, 'unit': unit,
                             'label_based': label_based, 'handcheck': 'missing' if label_based else 'n/a', 'source': source, **(extra or {})}
    add('sessions', 'Sessions, yours and your system\'s', 'volume', series(u, lambda v: v['sessions']), None, source='session logs')
    add('typed', 'Messages you typed', 'volume', series(u, lambda v: v['typed']), None, source='session logs')
    add('work_per_message', 'Agent actions per message you typed', 'leverage', series(u, lambda v: ratio(v['actions'], v['typed'])), 'up', source='session logs, subagents included')
    add('autonomy', 'Sessions started by your agents and automations, not by you', 'leverage',
        series(u, lambda v: ratio(v['system_started'], v['sessions'], 100)), 'up', '%',
        source='scheduled, scripted and orchestrator-started, over all sessions')
    add('attention', 'Hours your agents worked for each hour of your attention', 'leverage',
        series(u, lambda v: ratio(v['agent_hours'], v['att_hours']) if v['att_hours'] >= 10 else None), 'up',
        source='agent working time over your typing time; idle gaps cut',
        extra={'agent_hours': series(u, lambda v: v['agent_hours']), 'your_hours': series(u, lambda v: v['att_hours'])})
    add('hands_off', 'Sessions a day that ran without you', 'leverage',
        series(u, lambda v: ratio(v['hands_off'], v['days']) if v['days'] >= 5 else None), 'up',
        source='no message from you in them; average per active day',
        extra={'peak': series(u, lambda v: v.get('peak'))})
    add('agents_per_day', 'Agents a day', 'map', series(u, lambda v: ratio(v['all_sessions'], v['days']) if v['days'] >= 5 else None), 'up',
        source='every agent session that ran, subagents included, averaged over active days',
        extra={'busiest_day': series(u, lambda v: v.get('busiest_day'))})
    add('parallel', 'Sessions working at the same time, on a typical day', 'context',
        series(u, lambda v: v['parallel'] if v['active_days'] >= 5 else None), None, source='session logs, median of each day\'s peak')
    add('reuse', 'Saved skills and commands used per 100 messages', 'habit', series(u, lambda v: ratio(v['skill_uses'], v['typed'], 100)), 'up', source='session logs')
    add('corrections', 'Messages telling an agent it got something wrong, per 100', 'quality', series(u, lambda v: ratio(v['corr_label'], v['typed'], 100)), 'down',
        label_based=True, source='your messages, matched by phrases like "no," and "that\'s wrong"')
    os.makedirs(a.work + '/handcheck', exist_ok=True)
    write_handcheck(a.work + '/handcheck/corrections.jsonl', hc_corr)
    if a.role in ('dev', 'both'):
        emails = {e.lower() for e in a.email or []} | {x.strip().lower() for x in [run(['git', 'config', '--global', 'user.email'])] if x.strip()}
        repos = repos_from_sessions(a.work, a.repos)
        P['repos'] = len(repos); P['emails'] = len(emails)
        if not emails: P['notes'].append('No git email found: pass --email so your commits can be told apart from other people\'s.')
        if repos and emails:
            g, hc_fix = git_metrics(a.work, months, emails, repos)
            pad = series(g, lambda v: ratio(v['padding'], v['padding'] + v['work'], 100))
            add('commits', 'Commits by you and your agents (work only)', 'volume', series(g, lambda v: v['work']), None, source=f'git, {len(repos)} repos', extra={'padding_pct': pad})
            add('per_token', 'Commits per million tokens the AI wrote', 'map',
                {mo: (round(g[mo]['work'] / (u[mo]['out_tok'] / 1e6), 1) if u[mo]['out_tok'] >= 2e5 else None) for mo in months}, 'up',
                source='work commits over output tokens from every agent session')
            add('tests', 'Test files in your repos', 'quality', series(g, lambda v: v['test_files']), 'up', source='git tree at each month end')
            add('fix_with_test', 'Fixes that shipped with a test', 'quality', series(g, lambda v: ratio(v['fix_label_with_test'], v['fix_label'], 100)), 'up', '%',
                label_based=True, source='git, commits titled as fixes')
            add('reverts', 'Commits that undid earlier work, per 100', 'quality', series(g, lambda v: ratio(v['revert'], v['work'], 100)), 'down', source='git',
                extra={'counts': series(g, lambda v: v['revert'])})
            rv, rp = release_metrics(months, repos)
            if rp: add('releases', 'Versioned releases you shipped', 'volume', rv, None, source='version tags in your repos, each counted once', extra={'products': rp})
            lm, lused = landed_metrics(months, emails, repos)
            add('landed', 'Changes that landed on your main branch', 'volume', series(lm, lambda v: v['merge'] + v['direct']), None,
                source=f'git, main branch of {lused} repos: merges, squashes and direct pushes, reports and version bumps left out',
                extra={'merges': series(lm, lambda v: v['merge'])})
            P['fix_share_raw'] = series(g, lambda v: ratio(v['fix_label'], v['work'], 100))  # never charted as quality (guard G3)
            write_handcheck(a.work + '/handcheck/fixes.jsonl', hc_fix)
            if a.ci:
                c = ci_metrics(months, repos)
                if c: add('ci_failed', 'Automated checks that failed', 'quality', series(c[0], lambda v: ratio(v['failure'], v['success'] + v['failure'], 100)), 'down', '%',
                          source=f'GitHub Actions on the main branch, {len(c[1])} repos')
                else: P['notes'].append('Skipped CI: gh is not signed in. Run `gh auth login` and add --ci to include failed checks.')
        elif not repos: P['notes'].append('No git repos found in the folders your sessions ran in. Pass --repos to add some.')
    json.dump(P, open(a.work + '/proof.json', 'w'), indent=1)
    hc = [f for f in os.listdir(a.work + '/handcheck')]
    print(f'proof.json written ({len(P["metrics"])} metrics, {months[0]} to {months[-1]}).')
    print(f'Hand-check needed before the report: {", ".join(hc)} in {a.work}/handcheck/. Set "ok" on every line, then run --apply-handcheck.')
    for n in P['notes']: print('Note:', n)

def apply(a):
    P = json.load(open(a.work + '/proof.json'))
    for key, fn in (('corrections', 'corrections.jsonl'), ('fix_with_test', 'fixes.jsonl')):
        if key not in P['metrics']: continue
        path = f'{a.work}/handcheck/{fn}'; items = [json.loads(l) for l in open(path)] if os.path.exists(path) else []
        M = P['metrics'][key]
        if not items or any(i.get('ok') is None for i in items):
            M['handcheck'] = 'missing'; print(f'{key}: {sum(i.get("ok") is None for i in items)} items still unread in {path}'); continue
        by = collections.defaultdict(lambda: collections.Counter())
        for i in items: by[i['quarter']][(i['kind'], bool(i['ok']))] += 1
        prec, miss = {}, {}
        for qu, c in by.items():
            l = c[('labelled', True)] + c[('labelled', False)]; u = c[('unlabelled', True)] + c[('unlabelled', False)]
            prec[qu] = c[('labelled', True)] / l if l else None; miss[qu] = c[('unlabelled', True)] / u if u else None
        M['precision'] = prec; M['miss_rate'] = miss
        bad = [qu for qu, p in prec.items() if p is not None and p < 0.8]
        drift = [qu for qu, r in miss.items() if r is not None and r > 0.05]
        if key == 'fix_with_test':
            M['handcheck'] = 'failed' if bad else 'passed'
            mr = [r for r in miss.values() if r is not None]
            if mr and max(mr) - min(mr) >= 0.2:  # the 1-in-8 trap: fixes stopped being titled "fix"
                lo, hi = min(miss, key=lambda k: miss[k] if miss[k] is not None else 9), max(miss, key=lambda k: miss[k] or 0)
                P['notes'].append(f'Commit titles drifted: fixes written without the word "fix" went from {round(100 * miss[lo])}% of untitled commits in {lo} '
                                  f'to {round(100 * miss[hi])}% in {hi}. Counting fixes by title would mislead, so the report never shows a fix count.')
            if bad: M['why_dropped'] = f'Commit titles marked as fixes were real fixes less than 80% of the time in {", ".join(sorted(bad))}.'
        else:
            # corrections: estimate the true rate from precision and miss rate per quarter
            if bad or drift:
                M['handcheck'] = 'adjusted'
                est = {}
                for mo, v in M['values'].items():
                    qu = q(mo); p, r = prec.get(qu), miss.get(qu)
                    if v is None or p is None or r is None: est[mo] = None; continue
                    lab = v / 100; est[mo] = round(100 * (p * lab + r * (1 - lab)), 2)
                M['raw_values'] = M['values']; M['values'] = est
                M['why_adjusted'] = 'The phrase match missed or mis-caught corrections, so the chart shows the hand-checked estimate.'
            else: M['handcheck'] = 'passed'
        print(f'{key}: hand-check {M["handcheck"]}')
    json.dump(P, open(a.work + '/proof.json', 'w'), indent=1)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True); ap.add_argument('--role', default='both', choices=['dev', 'nondev', 'both'])
    ap.add_argument('--email', action='append'); ap.add_argument('--repos', action='append'); ap.add_argument('--ci', action='store_true')
    ap.add_argument('--since'); ap.add_argument('--until'); ap.add_argument('--apply-handcheck', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(a.work + '/sessions.jsonl'): sys.exit(f'No sessions.jsonl in {a.work}. Run collect.py extract --out {a.work} first.')
    if not a.apply_handcheck and not os.path.exists(a.work + '/meta.json') and not (a.since and a.until):
        sys.exit('No window known. Run collect.py extract (it writes meta.json) or pass --since and --until.')
    apply(a) if a.apply_handcheck else build(a)
