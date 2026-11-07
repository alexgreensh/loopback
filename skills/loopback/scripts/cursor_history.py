"""Cursor history, read locally and read-only. Standard library only.

Two places, both on this machine:
- Cursor IDE (Agent and Composer chats): a SQLite key-value store, User/globalStorage/state.vscdb.
  composerData:<chat id> holds the chat (name, createdAt, the ordered list of its messages) and
  bubbleId:<chat id>:<message id> holds each message (type 1 = the person, 2 = the agent; text; tool calls).
- Cursor CLI (cursor-agent): ~/.cursor/projects/<slug>/agent-transcripts/<chat id>/<chat id>.jsonl, one
  Anthropic-style message per line ({role, message: {content: [text | tool_use]}}). Subagent runs sit in a
  subagents/ folder below the chat.

Cursor publishes no schema for either, so every field is read defensively: a format change drops a field,
never invents one. The IDE database is opened read-only (mode=ro), because Cursor may be running.
"""
import datetime as dt, glob, json, os, re, sqlite3, sys

HOME = os.path.expanduser('~')
QUERY_TAG = re.compile(r'</?(user_query|user_info|attached_files|additional_data|system_reminder)>', re.I)


def ide_root():
    if sys.platform == 'darwin': return HOME + '/Library/Application Support/Cursor/User'
    if sys.platform.startswith('win'): return os.path.join(os.environ.get('APPDATA') or HOME + '/AppData/Roaming', 'Cursor', 'User')
    xdg = os.environ.get('XDG_CONFIG_HOME')
    return (xdg + '/Cursor/User') if xdg and os.path.isdir(xdg + '/Cursor/User') else HOME + '/.config/Cursor/User'


def cli_root(): return os.environ.get('CURSOR_CONFIG_DIR') or HOME + '/.cursor'


def _ts(v):
    """Cursor writes Unix milliseconds in some versions and ISO strings in others."""
    if isinstance(v, (int, float)) and v > 0:
        try: return dt.datetime.fromtimestamp(v / 1000 if v > 1e11 else v).isoformat()[:19]
        except (OverflowError, OSError, ValueError): return ''
    if isinstance(v, str) and len(v) >= 19 and v[4] == '-': return v[:19]
    return ''


def _json(v):
    if v is None: return None
    try: return json.loads(v if isinstance(v, str) else bytes(v).decode('utf-8', 'ignore'))
    except (ValueError, TypeError): return None


def _new(sid, cwd=None):
    return {'tool': 'cursor', 'id': sid, 'typed': [], 'actions': [], 'replies': [], 'subagent': False,
            'interactive': True, 'cwd': cwd, 'out_tok': 0}


def _uri_path(u):
    if isinstance(u, dict): u = u.get('fsPath') or u.get('path') or u.get('external') or ''
    u = str(u or '')
    return u[7:] if u.startswith('file://') else (u or None)


def ide_sessions(root=None):
    db = os.path.join(root or ide_root(), 'globalStorage', 'state.vscdb')
    if not os.path.isfile(db): return []
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try:
        tables = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
        if 'cursorDiskKV' not in tables: return []
        heads = {}
        if 'composerHeaders' in tables:  # newer builds: one row per chat, with its workspace and a subagent flag
            for cid, sub, val in con.execute('select composerId, isSubagent, value from composerHeaders'):
                v = _json(val) or {}
                ws = v.get('workspaceIdentifier') or {}
                heads[cid] = (bool(sub), _uri_path(ws.get('uri') if isinstance(ws, dict) else None))
        out = []
        for key, val in con.execute("select key, value from cursorDiskKV where key >= 'composerData:' and key < 'composerData;'"):
            c = _json(val)
            if not isinstance(c, dict): continue
            cid = key[len('composerData:'):]
            sub, cwd = heads.get(cid, (False, None))
            s = _new(cid, cwd); s['subagent'] = sub or bool(c.get('isSubagent'))
            t0 = _ts(c.get('createdAt')); tl = _ts(c.get('lastUpdatedAt')) or t0
            order = [h.get('bubbleId') for h in c.get('fullConversationHeadersOnly') or [] if isinstance(h, dict)]
            bubbles = {}
            if order:
                lo, hi = f'bubbleId:{cid}:', f'bubbleId:{cid};'
                for k, v in con.execute('select key, value from cursorDiskKV where key >= ? and key < ?', (lo, hi)):
                    b = _json(v)
                    if isinstance(b, dict): bubbles[k[len(lo):]] = b
                seq = [bubbles[b] for b in order if b in bubbles]
            else:
                seq = [b for b in c.get('conversation') or [] if isinstance(b, dict)]  # older builds keep messages inline
            n = len(seq)
            for i, b in enumerate(seq):
                # Messages often carry no time of their own; place them evenly between the chat's first and last update.
                t = _ts(b.get('createdAt')) or (t0 if n < 2 or not tl or tl <= t0 else _between(t0, tl, i / (n - 1)))
                if not s['cwd'] and b.get('workspaceProjectDir'): s['cwd'] = _uri_path(b['workspaceProjectDir'])
                text = (b.get('text') or b.get('rawText') or '').strip()
                tool = b.get('toolFormerData')
                if b.get('type') == 1:
                    if text: s['typed'].append((t, QUERY_TAG.sub('', text).strip()))
                    continue
                tc = b.get('tokenCount') or {}
                if isinstance(tc, dict): s['out_tok'] += int(tc.get('outputTokens') or 0)
                if isinstance(tool, dict) and tool.get('name'):
                    nm = str(tool['name'])
                    s['actions'].append((t, 'Subagent' if nm in ('task', 'task_v2', 'run_subagent') else nm))
                elif text: s['replies'].append((t, text))
            if s['typed'] or s['actions'] or s['replies']: out.append(s)
        return out
    finally:
        con.close()


def _between(a, b, f):
    x, y = dt.datetime.fromisoformat(a), dt.datetime.fromisoformat(b)
    return (x + (y - x) * f).isoformat()[:19]


def cli_files(root=None):
    base = os.path.join(root or cli_root(), 'projects', '*', 'agent-transcripts')
    return sorted(set(glob.glob(base + '/*.jsonl') + glob.glob(base + '/*/*.jsonl') + glob.glob(base + '/*/subagents/*.jsonl')))


def _slug_dir(path):
    """projects/<slug>/agent-transcripts/...: the slug is the folder path with '/' turned into '-'. Dashes inside
    folder names make it ambiguous, so the guess is kept only when that folder exists."""
    slug = path.split(os.sep + 'agent-transcripts' + os.sep)[0].rsplit(os.sep, 1)[-1]
    guess = '/' + slug.replace('-', '/')
    return guess if os.path.isdir(guess) else None


def cli_session(path):
    """A CLI transcript has no times inside it: the file's creation and last write bound the chat."""
    st = os.stat(path)
    t0 = _ts(getattr(st, 'st_birthtime', 0) or st.st_ctime); tl = _ts(st.st_mtime)
    if not t0 or t0 > tl: t0 = tl
    s = _new(os.path.basename(path)[:-6], _slug_dir(path))
    s['subagent'] = os.path.basename(os.path.dirname(path)) == 'subagents'
    rows = []
    for line in open(path, errors='ignore'):
        try: d = json.loads(line)
        except ValueError: continue
        if isinstance(d, dict): rows.append(d)
    n = len(rows)
    for i, d in enumerate(rows):
        t = t0 if n < 2 or t0 == tl else _between(t0, tl, i / (n - 1))
        m = d.get('message') if isinstance(d.get('message'), dict) else {}
        content = m.get('content') if m else d.get('content')
        if isinstance(content, str): content = [{'type': 'text', 'text': content}]
        role = d.get('role') or m.get('role')
        for c in content or []:
            if not isinstance(c, dict): continue
            if c.get('type') == 'tool_use':
                nm = str(c.get('name') or '?')
                s['actions'].append((t, 'Subagent' if nm.lower() in ('task', 'subagent') else nm))
            elif c.get('type') == 'text' and (c.get('text') or '').strip():
                x = QUERY_TAG.sub('', c['text']).strip()
                if not x: continue
                if role == 'user': s['typed'].append((t, x))
                elif role == 'assistant': s['replies'].append((t, x))
    return s


def present():
    """Where Cursor history exists, for discover(): (label, count) pairs."""
    found = []
    if os.path.isfile(os.path.join(ide_root(), 'globalStorage', 'state.vscdb')): found.append('Cursor IDE')
    if cli_files(): found.append('Cursor CLI')
    return found
