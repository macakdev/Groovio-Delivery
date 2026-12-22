#!/usr/bin/env python3
"""Local snapshot of the product doc: each tab as Markdown, by revision.

The Claude Docs connector exports one tab as Markdown (`export`, format
"markdown"). Markdown is a third of the size of the XML a `read` returns and
needs no ids, which is all the router, the context pack and the gate list
need. A PostToolUse hook stores every such export of the project's product
doc in the git common dir (never tracked, shared by every worktree) and
replaces the result the model sees with one line, so a whole tab costs the
context about 300 characters. The delivery scripts read the files.

    doc-snapshot.py hook                     the PostToolUse hook (stdin: hook JSON)
    doc-snapshot.py ingest [FILE...]         store export results kept in files, or one on stdin
    doc-snapshot.py want [--json]            the tabs delivery reads, with their tab ids when known
    doc-snapshot.py status [--json]          what is stored: tab, rev, bytes, when
    doc-snapshot.py path <tab name|tab id>   the stored file of one tab
    doc-snapshot.py mark                     remember the current files as "seen" (the end of a pull)
    doc-snapshot.py diff [<tab name>...]     what changed since `mark`, as a unified diff per tab
    doc-snapshot.py stamp [--pushed COMMIT] [--rev TAB=N ...]
                                             write the snapshot's revisions and `pulledAt` into the state file
                                             (`ship.doc_state`, default .claude/doc-state.json; created when
                                             missing); --rev = the revision of a tab just written (its ack);
                                             --pushed sets pushedCommit

Every command but `hook` takes --repo DIR (default: $CLAUDE_PROJECT_DIR, else the current directory). The
hook finds the project in $CLAUDE_PROJECT_DIR, else the hook input's `cwd`, else the current directory.

Files: <git common dir>/groovio/doc/<tab id>.md, <tab id>.meta.json and seen/<tab id>.md
  meta: {"id": "<tab id>", "doc": "<doc id>", "name": "Tracker", "rev": 61, "bytes": 3660, "at": "<ISO>", "file": "<tab id>.md"}
  plus "export": the name as the connector gave it, when that has the doc's title in front ("App – Tracker")

The hook acts only in a project whose CLAUDE.md names the exported doc as its
`Product doc:`; any other export passes through untouched. It never writes to
the doc. Standard library only.
"""
import argparse
import base64
import difflib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

# The tabs delivery reads on every run. Anything else is exported when a lane needs it.
WANTED = ('map', 'requirements', 'decisions', 'design', 'protocol', 'tracker', 'briefs')


def project_doc(repo):
    return lib.doc_id(lib.claude_md_links(repo).get('doc'))


def find_export(value, depth=0):
    """The export result inside whatever shape a tool result has: a dict, an MCP content array, or JSON in a string."""
    if depth > 6:
        return None
    if isinstance(value, dict):
        data = value.get('data')
        if isinstance(data, dict) and 'bytes_b64' in data:
            return value
        if 'bytes_b64' in value:
            return {'data': value}
        for v in value.values():
            hit = find_export(v, depth + 1)
            if hit:
                return hit
    elif isinstance(value, list):
        for v in value:
            hit = find_export(v, depth + 1)
            if hit:
                return hit
    elif isinstance(value, str) and 'bytes_b64' in value:
        start = value.find('{')
        while start != -1:
            try:
                obj, _ = json.JSONDecoder().raw_decode(value[start:])
            except ValueError:
                start = value.find('{', start + 1)
                continue
            hit = find_export(obj, depth + 1)
            if hit:
                return hit
            start = value.find('{', start + 1)
    return None


def result_ids(result):
    frame = result.get('frame') or {}
    ids = {lib.doc_id(frame.get(k)) for k in ('url', 'artifactUrl') if frame.get(k)}
    if frame.get('slug'):
        ids.add(frame['slug'])
    return ids


def save(repo, result, tab_id, same_doc=False):
    """Store one export result. Returns its index entry, or None when it is not this project's doc."""
    data = result.get('data') or {}
    if data.get('format') not in (None, 'markdown') or 'bytes_b64' not in data:
        return None
    mine = project_doc(repo)
    d = lib.groovio_dir(repo, 'doc')
    if not mine or not d or not (same_doc or mine in result_ids(result)):
        return None
    try:
        body = base64.b64decode(data['bytes_b64'])
    except ValueError:
        return None
    os.makedirs(d, exist_ok=True)
    tab_id = tab_id or data.get('tab')
    raw = re.sub(r'\.md$', '', data.get('name') or tab_id or 'tab')
    key = tab_id or raw
    name = lib.tab_names(repo, {key: raw})[key]
    fname = re.sub(r'[^A-Za-z0-9._-]', '_', key) + '.md'
    with open(os.path.join(d, fname), 'wb') as f:
        f.write(body)
    entry = {'name': name, 'rev': result.get('rev'), 'bytes': len(body),
             'at': datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'), 'file': fname}
    if name != raw:
        entry['export'] = raw  # kept: the title is worked out from all tabs, and later exports can correct it
    # One meta file per tab: parallel exports mean parallel hooks, and a shared index would lose entries.
    meta = os.path.join(d, fname[:-3] + '.meta.json')
    tmp = f'{meta}.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dict(entry, id=key, doc=mine), f, ensure_ascii=False)
    os.replace(tmp, meta)
    return dict(entry, path=os.path.join(d, fname), id=key)


def hook():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    tool_input = event.get('tool_input') or {}
    if tool_input.get('format') != 'markdown':
        return 0
    response = event.get('tool_response')
    result = find_export(response)
    if not result:
        # A result over the inline limit never reaches the model: the client saves it to a file and the
        # response is a sentence naming that file. Read the export from there.
        m = re.search(r'saved to (/[^\n"]+?\.(?:txt|json))', json.dumps(response, ensure_ascii=False))
        if m:
            try:
                with open(m.group(1), encoding='utf-8', errors='replace') as f:
                    result = find_export(f.read())
            except OSError:
                result = None
    if not result:
        return 0
    repo = os.environ.get('CLAUDE_PROJECT_DIR') or event.get('cwd') or os.getcwd()
    container = (tool_input.get('container') or {}).get('id') or ''
    entry = save(repo, result, tool_input.get('file'), same_doc=lib.doc_id(container) == project_doc(repo))
    if not entry:
        return 0
    line = (f"Tab \"{entry['name']}\" rev {entry['rev']} ({entry['bytes']} B Markdown) is saved in {entry['path']}. "
            'Its content is not put into the context: scripts read it (mirror.py, pack.py, doc-ops.py), or Read or '
            'grep that file.')
    json.dump({'hookSpecificOutput': {'hookEventName': 'PostToolUse',
                                      'updatedMCPToolOutput': [{'type': 'text', 'text': line}]}},
              sys.stdout, ensure_ascii=False)
    return 0


def ingest(repo, files):
    texts = []
    if files:
        for p in files:
            with open(p, encoding='utf-8', errors='replace') as f:
                texts.append(f.read())
    else:
        texts.append(sys.stdin.read())
    done = 0
    for text in texts:
        result = find_export(text)
        entry = save(repo, result, None) if result else None
        if not entry:
            print("ingest: no export of this project's product doc", file=sys.stderr)
            continue
        print(f"{entry['name']}: rev {entry['rev']}, {entry['bytes']} B → {entry['path']}")
        done += 1
    return 0 if done else 1


def diff(repo, names):
    tabs = lib.snapshot_tabs(repo)
    seen = lib.groovio_dir(repo, 'doc', 'seen')
    any_change = False
    for name in names or sorted(tabs):
        e = tabs.get(name)
        if not e:
            continue
        new = (lib.read_tab(repo, name, tabs) or '').split('\n')
        try:
            with open(os.path.join(seen, e['file']), encoding='utf-8') as f:
                old = f.read().split('\n')
        except OSError:
            print(f'## {name}: new tab (not in the snapshot before the last pull), {len(new)} lines')
            any_change = True
            continue
        lines = list(difflib.unified_diff(old, new, 'before', 'now', n=1, lineterm=''))[2:]
        if lines:
            any_change = True
            print(f'## {name}')
            print('\n'.join(line if len(line) <= 400 else line[:400] + ' …' for line in lines))
    if not any_change:
        print('no change since the last pull')
    return 0


def stamp(repo, pushed, revs):
    top = lib.top(repo)
    path = lib.doc_state_path(top)
    try:
        with open(path, encoding='utf-8') as f:
            state = json.load(f)
        fresh = False
    except (OSError, ValueError):
        state, fresh = {}, True
    links = lib.claude_md_links(top)
    state.setdefault('doc', links.get('doc'))
    if links.get('canvas'):
        state.setdefault('canvas', links['canvas'])
    tabs = lib.snapshot_tabs(repo)
    by_name = {}
    for name, e in tabs.items():
        cur = state.setdefault('tabs', {}).setdefault(e['id'], {})
        cur['name'] = name
        if e.get('rev') is not None and e['rev'] >= (cur.get('rev') or 0):
            cur['rev'] = e['rev']
        by_name[name] = cur
    if not lib.markdown_dir(repo):
        names = lib.tab_names(repo)
        for key, cur in (state.get('tabs') or {}).items():  # a tab that is not in the snapshot may have a bad name too
            if cur.get('name'):
                cur['name'] = names.get(key, cur['name'])
    for item in revs or []:
        name, _, n = item.partition('=')
        if name in by_name and n.isdigit():
            by_name[name]['rev'] = max(int(n), by_name[name].get('rev') or 0)
    state['pulledAt'] = datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')
    if fresh:
        # A doc born from project-docs already has the Inbox column Typ: it is on schema 2 from the start.
        v = lib.vocab(repo)
        inbox = lib.find_table(lib.read_tab_key(repo, v, 'inbox', tabs) or lib.read_tab_key(repo, v, 'map', tabs) or '',
                               v.col('id'), v.col('state'), v.col('change_id'))
        if inbox and lib.col(inbox, v.col('kind')) is not None:
            state['schema'] = 2
        pushed = pushed or 'HEAD'
    if pushed:
        state['pushedCommit'] = lib.git(top, 'rev-parse', '--short', pushed) or state.get('pushedCommit')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print(f"{os.path.relpath(path, top)}: {len(state.get('tabs') or {})} tabs, pulledAt {state['pulledAt']}"
          + (f", pushedCommit {state['pushedCommit']}" if pushed else '') + (' (created)' if fresh else ''))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('hook', 'ingest', 'status', 'path', 'want', 'mark', 'diff', 'stamp'))
    ap.add_argument('--pushed')
    ap.add_argument('--rev', action='append')
    ap.add_argument('args', nargs='*')
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'hook':
        return hook()
    if a.cmd == 'ingest':
        return ingest(a.repo, a.args)
    if a.cmd == 'diff':
        return diff(a.repo, a.args)
    if a.cmd == 'stamp':
        return stamp(a.repo, a.pushed, a.rev)
    d = lib.groovio_dir(a.repo, 'doc')
    tabs = lib.snapshot_tabs(a.repo)
    if a.cmd == 'mark':
        if not tabs:
            return 0
        os.makedirs(os.path.join(d, 'seen'), exist_ok=True)
        for e in tabs.values():
            shutil.copyfile(e['path'], os.path.join(d, 'seen', e['file']))
        return 0
    if a.cmd == 'path':
        key = a.args[0] if a.args else ''
        e = tabs.get(key) or next((t for t in tabs.values() if t['id'] == key), None)
        if not e:
            print(f'doc-snapshot: tab "{key}" is not in the snapshot', file=sys.stderr)
            return 1
        print(e['path'])
        return 0
    if a.cmd == 'want' and lib.markdown_dir(a.repo):
        # A Markdown doc is its own snapshot: nothing to export, the files are read as they are.
        v = lib.vocab(a.repo)
        rows = [{'name': v.tab(k), 'id': (lib.tab_entry(v, k, tabs) or {}).get('id'),
                 'rev': (lib.tab_entry(v, k, tabs) or {}).get('rev'), 'export': False} for k in WANTED]
        if a.json:
            print(json.dumps(rows, ensure_ascii=False))
        else:
            for r in rows:
                print(f"{r['name']}\t{r['id'] or '(no file yet)'}\tnothing to export (Markdown doc)")
        return 0
    if a.cmd == 'want':
        labels = lib.tab_names(a.repo)
        state = {labels.get(k): k for k in lib.state_tabs(a.repo)}
        v = lib.vocab(a.repo)
        names = [next((f for f in v.forms('tabs', k) if f in tabs or f in state), v.tab(k)) for k in WANTED]
        rows = [{'name': n, 'id': (tabs.get(n) or {}).get('id') or state.get(n), 'rev': (tabs.get(n) or {}).get('rev')}
                for n in names]
        if a.json:
            print(json.dumps(rows, ensure_ascii=False))
        else:
            for r in rows:
                print(f"{r['name']}\t{r['id'] or '? (tab list: a read of the doc)'}\trev {r['rev'] if r['rev'] is not None else '–'}")
        return 0
    rows = [{k: e[k] for k in ('name', 'id', 'rev', 'bytes', 'at', 'path')} for _, e in sorted(tabs.items())]
    if a.json:
        print(json.dumps({'doc': lib.snapshot_index(a.repo).get('doc'), 'tabs': rows}, ensure_ascii=False))
    elif not rows:
        print('the snapshot is empty: export the tabs (doc-sync › Snapshot)')
    else:
        for e in rows:
            print(f"{e['name']}\trev {e['rev']}\t{e['bytes']} B\t{e['at']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
