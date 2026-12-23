#!/usr/bin/env python3
"""Builds the router mirror `<git common dir>/groovio/tracker.json` from the doc snapshot.

Reads the Markdown tabs the snapshot keeps (doc-snapshot.py for a Claude Doc, the files themselves for a
Markdown doc): Tracker, Map (Inbox), Requirements (Overview), Design (Screens), Decisions and Briefs, under
the labels of the project's language (`ship.lang`, locale/<lang>.json). Schema 2: states and Inbox kinds
are language-neutral keys (`archived`, `decision`); the label the doc used stays beside them
(`stateLabel`), and `brief` says whether Delivery › Briefs has a brief for the change.

    mirror.py [--repo DIR] [--print] [--max-age MINUTES]

Without --print it writes the mirror and says what it holds in one line.
Exit: 0 written; 2 the snapshot has no Tracker tab (export the tabs first);
3 a tab it needs is older than --max-age.
Standard library only.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

CLOSED = {'done', 'rejected'}
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)+')
TABS = ('tracker', 'map', 'inbox', 'requirements', 'design', 'decisions', 'briefs')


def brief_ids(briefs):
    """Change-ids that have a brief: a heading of Briefs holding the id (in code ticks, or alone)."""
    out = set()
    for _, title, _, _ in lib.sections(briefs):
        for m in re.finditer(r'`([a-z0-9]+(?:-[a-z0-9]+)+)`', title):
            out.add(m.group(1))
        t = lib.clean(title)
        if re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)+', t):
            out.add(t)
    return out


SIZE_TAGS = ('spike', 'protocol', 'format', 'journal', 'performance')


def brief_sizes(briefs, v):
    """{change-id: (size, tag)} from each brief's `**Size:** S|M|L [(tag)]` line (the project's label)."""
    label = '|'.join(re.escape(f) for f in v.forms('brief', 'size'))
    line = re.compile(r'\*\*(?:' + label + r'):?\*\*:?\s*([SML])\b(?:\s*\(\s*([a-z]+)\s*\))?', re.I)
    out = {}
    for _, title, start, end in lib.sections(briefs):
        m = re.search(r'`([a-z0-9]+(?:-[a-z0-9]+)+)`', title)
        cid = m.group(1) if m else lib.clean(title)
        if not SLUG.fullmatch(cid or ''):
            continue
        s = line.search(lib.section_text(briefs, start + 1, end))
        if s:
            tag = (s.group(2) or '').lower()
            out[cid] = (s.group(1).upper(), tag if tag in SIZE_TAGS else '')
    return out


def build(repo):
    v = lib.vocab(repo)
    c_ = v.col
    tabs = lib.snapshot_tabs(repo)
    md = {k: lib.read_tab_key(repo, v, k, tabs) for k in TABS}
    tracker = lib.find_table(md['tracker'], c_('change_id'), c_('state')) if md['tracker'] else None
    if not tracker:
        return None
    no_board = {f.lower() for f in v.forms('terms', 'no_board')}
    not_drawn = re.compile('|'.join(re.escape(f) for f in v.forms('terms', 'not_drawn')), re.I)
    briefs = brief_ids(md['briefs']) if md['briefs'] is not None else None
    sizes = brief_sizes(md['briefs'], v) if md['briefs'] is not None else {}
    warnings = []

    priorities, r_boards = {}, {}
    overview = lib.find_table(md['requirements'], c_('id'), c_('priority')) if md['requirements'] else None
    for row in (overview or {}).get('rows', []):
        rid, p = lib.cell(overview, row, c_('id')), lib.cell(overview, row, c_('priority'))
        if re.fullmatch(r'R-\d+', rid):
            if p:
                priorities[rid] = p
            if lib.col(overview, c_('board')) is not None:
                r_boards[rid] = lib.split_list(row[lib.col(overview, c_('board'))])

    boards, titles = [], set()
    screens = lib.find_table(md['design'], c_('board'), c_('file')) if md['design'] else None
    for row in (screens or {}).get('rows', []):
        title, file = lib.cell(screens, row, c_('board')), lib.cell(screens, row, c_('file'))
        if not title:
            continue
        titles.add(title)
        if file not in lib.NONE and not not_drawn.search(file) and not not_drawn.search(' '.join(row)):
            boards.append(title)

    def board_list(text):
        """Board titles of a cell. A title may hold a comma („Icon, parts and boxes“): join what Screens knows."""
        parts, out, i = lib.split_list(text), [], 0
        while i < len(parts):
            for n in (3, 2):
                joined = ', '.join(parts[i:i + n])
                if len(parts[i:i + n]) == n and joined in titles:
                    out.append(joined)
                    i += n
                    break
            else:
                out.append(parts[i])
                i += 1
        return [b for b in out if b.lower() not in no_board]

    wave_i = lib.col(tracker, c_('wave'))
    boards_i, deps_i = lib.col(tracker, c_('boards')), lib.col(tracker, c_('depends_on'))
    # optional columns (1.1): the user's model override, the forecast and the actual cost
    extra = {k: lib.col(tracker, c_(k)) for k in ('model', 'forecast', 'actual')}
    changes = []
    for row in tracker['rows']:
        cid = lib.cell(tracker, row, c_('change_id'))
        if not cid or cid in lib.NONE:
            continue
        rs = lib.ids_in(lib.cell(tracker, row, c_('r')), r'R-\d+')
        deps = []
        for d in (lib.split_list(row[deps_i]) if deps_i is not None and deps_i < len(row) else []):
            if SLUG.fullmatch(d):
                deps.append(d)
            else:
                warnings.append(f'{cid}: "{v.label("columns", "depends_on")}" has "{d}", which is not a change-id')
        if boards_i is not None:
            mine = board_list(row[boards_i] if boards_i < len(row) else '')
        else:  # a Tracker without Boards: the boards of the requirements the change delivers
            mine = [b for r in rs for b in r_boards.get(r, []) if b.lower() not in no_board]
            mine = list(dict.fromkeys(mine))
        label = lib.cell(tracker, row, c_('state'))
        if label and not v.key('tracker_state', label):
            warnings.append(f'{cid}: "{v.label("columns", "state")}" is "{label[:60]}", which is not a Tracker state: '
                            'the router leaves the change out')
        c = {'id': cid, 'capability': lib.cell(tracker, row, c_('capability')), 'r': rs, 'dependsOn': deps,
             'state': v.key('tracker_state', label) or ('proposed' if not label else 'other'), 'stateLabel': label,
             'wave': lib.clean(row[wave_i]) if wave_i is not None and wave_i < len(row) else '',
             'boards': mine}
        if briefs is not None:
            c['brief'] = cid in briefs
        if cid in sizes:
            c['size'], c['tag'] = sizes[cid]
        for k, i in extra.items():
            if i is not None and i < len(row) and lib.clean(row[i]) not in lib.NONE:
                c[k] = lib.clean(row[i])
        changes.append(c)

    ad_changes = {}
    decisions = lib.find_table(md['decisions'], c_('id'), c_('change_id')) if md['decisions'] else None
    for row in (decisions or {}).get('rows', []):
        ad = lib.cell(decisions, row, c_('id'))
        if re.fullmatch(r'AD-\d+', ad):
            ad_changes[ad] = lib.split_list(row[lib.col(decisions, c_('change_id'))])

    inbox = []
    known = {c['id'] for c in changes}
    table = None
    for name in ('inbox', 'map'):
        table = lib.find_table(md[name], c_('id'), c_('state'), c_('change_id')) if md[name] else None
        if table:
            break
    for row in (table or {}).get('rows', []):
        rid, label = lib.cell(table, row, c_('id')), lib.cell(table, row, c_('state'))
        state = v.key('inbox_state', label)
        if not re.fullmatch(r'IN-\d+', rid) or state in CLOSED:
            continue
        if not state:
            warnings.append(f'{rid}: "{v.label("columns", "state")}" is "{label[:60]}", which is not an Inbox state: '
                            'the row counts as open')
        kind_label = lib.cell(table, row, c_('kind')) if lib.col(table, c_('kind')) is not None else ''
        kind = v.key('inbox_kind', kind_label) or kind_label
        if kind_label and not v.key('inbox_kind', kind_label):
            warnings.append(f'{rid}: "{v.label("columns", "kind")}" is "{kind_label[:60]}", which is not an Inbox kind')
        ids = lib.split_list(row[lib.col(table, c_('change_id'))])
        text = lib.cell(table, row, c_('text'))
        if kind == 'decision':
            for ad in lib.ids_in(text + ' ' + lib.cell(table, row, c_('refs')), r'AD-\d+'):
                for cid in ad_changes.get(ad, []):
                    if cid in known and cid not in ids:
                        ids.append(cid)
        inbox.append({'id': rid, 'type': kind, 'state': state or label, 'changeIds': ids,
                      'text': text if len(text) <= 140 else text[:139] + '…'})

    used = {k: lib.tab_entry(v, k, tabs) for k in TABS if md[k] is not None}
    return {'schema': 2, 'lang': v.lang,
            'writtenAt': datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),
            'builtBy': 'mirror.py', 'revs': {e['id']: e['rev'] for e in used.values()},
            'snapshotAt': {e['name']: e['at'] for e in used.values()},
            'changes': changes, 'priorities': priorities, 'boards': boards, 'inbox': inbox, 'warnings': warnings}


def stale(mirror, minutes):
    now = datetime.now(timezone.utc)
    old = []
    for name, at in mirror['snapshotAt'].items():
        try:
            age = (now - datetime.fromisoformat(at)).total_seconds() / 60
        except ValueError:
            continue
        if age > minutes:
            old.append(f'{name} ({int(age)} min)')
    return old


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--print', action='store_true')
    ap.add_argument('--max-age', type=float)
    a = ap.parse_args()
    mirror = build(a.repo)
    if mirror is None:
        print('mirror: the snapshot has no Tracker tab with a Change-id | Status table — export the tabs '
              '(doc-sync › Snapshot)', file=sys.stderr)
        return 2
    if a.max_age is not None:
        old = stale(mirror, a.max_age)
        if old:
            print('mirror: the snapshot is old: ' + ', '.join(old) + ' — export those tabs again', file=sys.stderr)
            return 3
    if a.print:
        print(json.dumps(mirror, ensure_ascii=False, indent=1))
        return 0
    path = lib.groovio_dir(a.repo, 'tracker.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(mirror, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    open_rows = [c for c in mirror['changes'] if c['state'] not in ('archived', 'rejected')]
    no_brief = [c['id'] for c in open_rows if c.get('brief') is False]
    print(f"mirror: {len(mirror['changes'])} changes ({len(open_rows)} open), {len(mirror['boards'])} boards, "
          f"{len(mirror['inbox'])} open Inbox rows"
          + (f"; no brief: {', '.join(no_brief)}" if no_brief else '') + f' → {path}')
    for w in mirror['warnings']:
        print('warning: ' + w)
    return 0


if __name__ == '__main__':
    sys.exit(main())
