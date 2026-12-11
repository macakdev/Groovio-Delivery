#!/usr/bin/env python3
"""Ready-made connector operations for the table writes delivery repeats: a state cell, a new row.

The model used to read a whole table as XML to find a row and then compose the
operation by hand (4.7 % of those calls were refused for their shape). This
script takes the row and column from the Markdown snapshot and prints the
exact `update` arguments; the model only sends them.

    doc-ops.py cell <Tab> <row key> <Column>=<value> [<Column>=<value> ...] [--table-id ID] [--repo DIR]
    doc-ops.py row  <Tab> <key column> <Column>=<value> [...] [--table-id ID] [--top] [--repo DIR]
    doc-ops.py column <Tab> <key column> <Column> [<Column> ...] [--table-id ID] [--repo DIR]

`--top` puts the new row first (a newest-first table such as Journal › Releases); Markdown doc only.

`column`: adds the columns the table whose header has <key column> does not have yet, after its last
column, every cell `–` (the optional Tracker columns `model`, `forecast`, `actual`). Columns it already
has are skipped (exit 3 when there is nothing to add). A Claude Doc: it prints the two steps of
`references/docs-ops.md` › Add a column (the insert needs the cell ids of the last column, from one
`view` of the table; then the header cells).

`cell`: the row whose first cell is <row key> (IN-012, R-017, a change-id), in
the table of <Tab> that holds it. `row`: a new row at the end of the table of
<Tab> whose header has <key column>; cells not given are „–“.

Output: one JSON object with `ref`, `engine`, `container` and `payload.ops`,
exactly the arguments of the connector's `update`, plus `current` (the cells as
they stand) and `snapshotRev`. The operations carry `ifRev` = the revision of
the snapshot the row index came from: export the tab right before, so a row
added meanwhile is refused instead of shifting the target.

A table's id is not in the Markdown. The first time, `table` is null and
`todo` says how to get it: one `search` read for the row key shows the
`<table id='…'>` around the hit; pass it once with --table-id and it is
remembered (<git common dir>/groovio/doc/tables.json).

A tab and a column may be given by key (`tracker`, `state`) or by their label
in the doc's language (`Tracker`, `Stav`).

A Markdown doc (`Product doc: <folder>`) has no connector: the same command
writes the cell or the row into the tab's file and prints `applied: true`.

Exit: 0 printed (or applied); 2 tab, table, row or column not found; 3 nothing
to change; 64 an argument that is not `Column=value`. Standard library only;
writes only its own cache, or the Markdown doc.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402


def cache_path(repo):
    return lib.groovio_dir(repo, 'doc', 'tables.json')


def load_cache(repo):
    try:
        with open(cache_path(repo), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return {}


def fail(msg, code=2):
    print('doc-ops: ' + msg, file=sys.stderr)
    return code


def pairs(items):
    out = []
    for item in items:
        if '=' not in item:
            raise ValueError(item)
        k, v = item.split('=', 1)
        out.append((k.strip(), v))
    return out


def text_cell(value):
    return {'type': 'cell', 'content': [{'type': 'paragraph', 'content': [{'type': 'text', 'text': value}] if value else []}]}


def render(cells):
    return '| ' + ' | '.join(c.replace('|', '\\|') if '\\|' not in c else c for c in cells) + ' |'


def apply_markdown(a, name, entry, md, table, row_index, cols, sets):
    """A Markdown doc is written here, not through a connector: the cell or row goes straight into the file."""
    lines = md.split('\n')
    current = {}
    if a.cmd == 'cell':
        at = table['line'] + 1 + row_index  # the header line, the separator, then the rows from 1
        row = lib._cells(lines[at])
        changed = False
        for cname, value in sets:
            i = cols[cname]
            row += [''] * (i + 1 - len(row))
            current[cname] = lib.clean(row[i])
            if current[cname] != value:
                row[i], changed = value, True
        if not changed:
            print(json.dumps({'tab': name, 'row': a.key, 'current': current, 'applied': False}, ensure_ascii=False))
            return 3
        lines[at] = render(row)
    else:
        by_index = {cols[n]: val for n, val in sets}
        cells = [by_index.get(i, '–') for i in range(len(table['header']))]
        at = table['line'] + 2 + (0 if a.top else len(table['rows']))  # --top: newest first (Releases)
        lines.insert(at, render(cells))
        current = dict(zip(table['header'], cells))
    tmp = entry['path'] + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    os.replace(tmp, entry['path'])
    print(json.dumps({'tab': name, 'row': a.key, 'file': entry['id'], 'current': current, 'applied': True},
                     ensure_ascii=False))
    return 0


def add_columns(a, v, name, entry, md, col_names):
    """`column`: the missing columns after the table's last one, every cell `–`."""
    table = lib.find_table(md, col_names(a.key))
    if not table:
        return fail(f'tab "{name}" has no table with a column "{a.key}"')
    labels = [v.label('columns', c) if c in v.en.get('columns', {}) else c for c in a.sets]
    new = [lab for c, lab in zip(a.sets, labels) if lib.col(table, col_names(c)) is None]
    if not new:
        print(json.dumps({'tab': name, 'header': table['header'], 'added': [], 'applied': False}, ensure_ascii=False))
        return 3
    width = len(table['header'])
    if lib.markdown_dir(a.repo):
        lines = md.split('\n')
        at = table['line']
        lines[at] = render(table['header'] + new)
        lines[at + 1] = render(['---'] * (width + len(new)))
        for n in range(len(table['rows'])):
            row = lib._cells(lines[at + 2 + n])
            cells = row + [''] * (width - len(row))
            lines[at + 2 + n] = render(cells[:width] + ['–'] * len(new))
        tmp = entry['path'] + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        os.replace(tmp, entry['path'])
        print(json.dumps({'tab': name, 'file': entry['id'], 'added': new, 'applied': True}, ensure_ascii=False))
        return 0
    table_id = (load_cache(a.repo).get(entry['id']) or {}).get('|'.join(table['header'])) or a.table_id
    rev = entry.get('rev')
    steps = []
    for k, label in enumerate(new):
        steps.append({'op': 'insert', 'target': {'kind': 'blocks', 'ids': [f'<cell id of row {r}, col {width - 1 + k}>'
                                                                        for r in range(len(table['rows']) + 1)]},
                      'side': 'after', 'each': True, 'source': {'as': 'text', 'from': {'kind': 'inline', 'content': ''}}})
        steps.append({'op': 'replace', 'target': {'kind': 'cell', 'table': table_id or '<TABLE_ID>', 'row': 0,
                                                  'col': width + k},
                      'with': {'from': {'kind': 'inline', 'content': label}, 'as': 'text'}})
    print(json.dumps({'tab': name, 'added': new, 'snapshotRev': rev, 'steps': steps,
                      'todo': ['One `view` of the table (read with parentId = the table id) gives the cell ids of its '
                               'last column, header row included: send each insert with them, then the header '
                               'replace, one column at a time (doc-sync › references/docs-ops.md › Add a column); '
                               'fill the new body cells with `–` by `doc-ops.py cell` after a fresh export.']},
                     ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('cell', 'row', 'column'))
    ap.add_argument('tab')
    ap.add_argument('key')
    ap.add_argument('sets', nargs='+')
    ap.add_argument('--table-id')
    ap.add_argument('--top', action='store_true')
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    a = ap.parse_args()
    if a.cmd != 'column':
        try:
            sets = pairs(a.sets)
        except ValueError as e:
            return fail(f'"{e}" is not Column=value', 64)

    v = lib.vocab(a.repo)
    # A tab or column may be given by its key (`tracker`, `state`) or by its label in the doc's language.
    tab_names = v.forms('tabs', a.tab) if a.tab in v.en.get('tabs', {}) else [a.tab]
    col_names = lambda n: v.col(n) if n in v.en.get('columns', {}) else n
    tabs = lib.snapshot_tabs(a.repo)
    name = next((n for n in tab_names if n in tabs), tab_names[0])
    entry = tabs.get(name)
    md = lib.read_tab(a.repo, name, tabs)
    if md is None:
        return fail(f'tab "{a.tab}" is not in the snapshot: export it (doc-sync › Snapshot)')
    if a.cmd == 'column':
        return add_columns(a, v, name, entry, md, col_names)

    table = row_index = None
    if a.cmd == 'cell':
        for t in lib.tables(md):
            for n, r in enumerate(t['rows']):
                if r and lib.clean(r[0]) == a.key:
                    table, row_index = t, n + 1  # row 0 is the header row
                    break
            if table:
                break
        if not table:
            return fail(f'row "{a.key}" is in no table of tab "{name}" (rev {entry["rev"]})')
    else:
        table = lib.find_table(md, col_names(a.key))
        if not table:
            return fail(f'tab "{name}" has no table with a column "{a.key}"')

    cols = {}
    for cname, _ in sets:
        i = lib.col(table, col_names(cname))
        if i is None:
            return fail(f'the table has no column "{cname}"; it has: ' + ' | '.join(table['header']))
        cols[cname] = i

    if lib.markdown_dir(a.repo):
        return apply_markdown(a, name, entry, md, table, row_index, cols, sets)
    if a.top:
        # The connector's insert appends to a table; a first-row shape is not verified (references/docs-ops.md).
        return fail('--top works only for a Markdown doc; in a Claude Doc write a newest-first row as '
                    'doc-sync › references/docs-ops.md shows')

    signature = '|'.join(table['header'])
    cache = load_cache(a.repo)
    per_tab = cache.setdefault(entry['id'], {})
    if a.table_id:
        per_tab[signature] = a.table_id
        os.makedirs(os.path.dirname(cache_path(a.repo)), exist_ok=True)
        with open(cache_path(a.repo), 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=1)
    table_id = per_tab.get(signature)

    rev = entry.get('rev')
    ops, current = [], {}
    if a.cmd == 'cell':
        row = table['rows'][row_index - 1]
        for name, value in sets:
            now = lib.clean(row[cols[name]]) if cols[name] < len(row) else ''
            current[name] = now
            if now == value:
                continue
            ops.append({'op': 'replace',
                        'target': {'kind': 'cell', 'table': table_id or '<TABLE_ID>', 'row': row_index, 'col': cols[name]},
                        'ifRev': rev, 'with': {'from': {'kind': 'inline', 'content': value}, 'as': 'text'}})
        if not ops:
            print(json.dumps({'tab': a.tab, 'row': a.key, 'current': current, 'ops': []}, ensure_ascii=False))
            return 3
    else:
        by_index = {cols[n]: val for n, val in sets}
        cells = [by_index.get(i, '–') for i in range(len(table['header']))]
        ops.append({'op': 'insert', 'target': {'kind': 'blocks', 'ids': [table_id or '<TABLE_ID>']}, 'side': 'end',
                    'source': {'as': 'blocks', 'from': {'kind': 'inline',
                                                        'content': [{'type': 'row', 'content': [text_cell(c) for c in cells]}]}}})
        current = dict(zip(table['header'], cells))

    state = {}
    try:
        with open(lib.doc_state_path(a.repo), encoding='utf-8') as f:
            state = (json.load(f).get('tabs') or {}).get(entry['id']) or {}
    except (OSError, ValueError):
        pass
    node = state.get('node')
    doc = lib.doc_id(lib.claude_md_links(a.repo).get('doc'))
    out = {'tab': a.tab, 'row': a.key, 'snapshotRev': rev, 'current': current, 'table': table_id,
           'ref': {'object': 'node', 'id': node or '<BODY_NODE_ID>'}, 'engine': 'prose',
           'container': {'kind': 'project', 'id': doc}, 'payload': {'ops': ops}}
    todo = []
    if not table_id:
        todo.append(f'The table id is unknown. One read: read(ref = the tab body node, engine = "prose", container, payload = '
                    f'{{"kind":"search","text":"{a.key if a.cmd == "cell" else table["header"][0]}"}}) shows <table id=\'…\'> around '
                    'the hit; run this command again with --table-id <that id> (it is remembered).')
    if not node:
        todo.append('The tab body id is not in the state file (ship.doc_state): a read of the doc (the tab list) gives files[].content.id.')
    if todo:
        out['todo'] = todo
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
