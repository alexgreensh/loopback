"""Fill months whose Claude Code transcripts were deleted, from Total Recall's session summaries.

Claude Code deletes transcripts after 30 days unless cleanupPeriodDays is raised. Helper-agent (subagent) files often
survive, so such a month looks busy but holds none of the sessions the person actually ran. Total Recall, when
installed, keeps a summary of every session it indexed (files changed, outputs, what happened). A summary is not a
transcript, so each one is estimated whole and marked as rebuilt in its packet header. Read-only; nothing is written
to Total Recall.
"""
import datetime as dt, glob, os, re, sqlite3

from collect import _sqlite_uri, red


def recall_db():
    for base in (os.environ.get('TOTAL_RECALL_HOME'), os.path.expanduser('~/.claude/total-recall'), os.path.expanduser('~/.total-recall')):
        if base and os.path.isfile(os.path.join(base, 'recall.db')): return os.path.join(base, 'recall.db')
    return None


def gap_months(recs):
    """Months where Claude Code helper sessions exist from before the first surviving main session: the main
    transcripts of those days were deleted, so the month cannot be compared until it is filled."""
    cc = [r for r in recs if r['tool'] == 'claude-code']
    mains = [r['start'][:10] for r in cc if not r['subagent']]
    if not mains: return {}
    first = min(mains)
    early = [r for r in cc if r['subagent'] and r['start'][:10] < first]
    out = {}
    for r in early: out.setdefault(r['month'], first)
    return out  # month -> first day a main transcript survives


def rebuilt_sessions(months, have_ids, max_chars=12000):
    """Yield (id, month, packet text) for deleted main Claude Code sessions in the gap months."""
    db = recall_db()
    if not db or not months: return
    con = sqlite3.connect(_sqlite_uri(db), uri=True)
    try:
        rows = con.execute("select session_id, date, time_start, time_end, summary_path, jsonl_path from sessions_meta "
                           "where source_harness = 'claude-code' and coalesce(parent_session_id, '') = '' and date >= ? and date <= ?",
                           (min(months) + '-01', max(months) + '-31')).fetchall()
    except sqlite3.Error:
        return
    finally:
        con.close()
    kids = {}  # helper-agent transcripts often outlive their parent's: their work is counted in their own sessions
    for f in glob.glob(os.path.join(os.path.expanduser('~/.claude/projects'), '*', '*', 'subagents', '*.jsonl')):
        k = f.split(os.sep)[-3]; kids[k] = kids.get(k, 0) + 1
    for sid, day, t0, t1, sp, jp in rows:
        mo = (day or '')[:7]
        if mo not in months or day >= months[mo] or sid in have_ids: continue
        if jp and os.path.exists(jp): continue  # transcript still on disk: the normal collector reads it
        if not sp or not os.path.isfile(sp): continue
        text = open(sp, encoding='utf-8', errors='replace').read()
        body = re.sub(r'^---\n.*?\n---\n', '', text, flags=re.S)  # front matter: keep only the readable lists below
        files = re.findall(r'^\s+- "(.+?)"', text.split('\n---', 1)[0], re.M)
        head = (f"=== SESSION claude-code:{sid}\nmonth {mo} | started by the person | REBUILT: the transcript was deleted; "
                f"below is Total Recall's summary of it, {day} {t0 or '?'} to {t1 or '?'} | files changed or written {len(files)}"
                + (f" | it started {kids[sid]} helper agents whose own sessions are counted separately: the summary credits "
                   f"their work to this session, so count only this session's own share (briefing, reviewing and combining "
                   f"their results, and what it clearly did itself)" if kids.get(sid) else ''))
        yield sid, mo, head + '\n' + red('\n'.join(files[:60]) + '\n' + body, max_chars)
