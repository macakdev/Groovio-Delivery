#!/usr/bin/env python3
"""The deterministic half of /genesis: check the planner's plan.json, render it as doc tabs.

    genesis.py check-plan <plan.json> [--repo DIR] [--json]
    genesis.py render <plan.json> --tab requirements|decisions|screens|tracker|briefs
                      [--forecast <estimate.json>] [--write] [--repo DIR]

plan.json (written by the genesis-planner agent; keys English, values in the project's language):

    {"requirements": [{"id": "R-001", "title": "…", "priority": "P0", "sentence": "…", "board": "List.Main",
                       "criteria": [{"text": "…", "changes": ["add-list"]}, …]}],
     "decisions":    [{"id": "AD-01", "title": "…", "decision": "…", "state": "accepted | proposed",
                       "why": "…", "against_spec": "…"}],
     "screens":      [{"board": "List.Main", "r": ["R-001"], "route": "/", "note": ""}],
     "changes":      [{"id": "add-list", "capability": "list", "r": ["R-001"], "depends_on": [],
                       "size": "S | M | L", "tag": "" , "size_why": "…", "boards": ["List.Main"] or [],
                       "brief": {"scope": "…", "out_of_scope": "…", "done_when": "…",
                                 "verification": "V1 … V4 …", "ad": ["AD-01"]}}]}

A criterion may leave out `changes`: it then belongs to every change that lists its requirement.

check-plan: change-ids are slugs and unique, requirement and decision ids well formed and unique;
every change names known requirements, decisions and boards, a size S, M or L, a tag from spike,
protocol, format, journal, performance or none, and a full brief (Scope, Out of scope, Done when,
Verification V1–V4); dependencies are known (in the plan, or archived in the repo) and acyclic;
every requirement has 2–5 criteria, every criterion a change, every P0 requirement a change, every
change 2–5 criteria. Prints `error:` and `warning:` lines (or JSON), then `verdict: pass | fail`.

render: one tab's content after its header, under the labels of the project's language (`ship.lang`):
Requirements (overview table, then the P0/P1/P2 sections with criteria ending in their change-ids),
Decisions (register and rationale), the Screens table of Design (boards not drawn yet), Tracker (every
column, the optional Model, Forecast and Actual included, Wave = dependency level; `--forecast` takes
`forecast.py estimate --plan … --json` for the Forecast cells), Briefs (one per change, Size line
included). `--write` (Markdown doc only): replaces that part of the tab's file (the whole body after
the header, for Design only the Screens section); a Claude Doc: print, and the main thread sends it.

Exit: 0; 1 check-plan failed; 2 a plan, tab or file that cannot be read. Standard library only.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)+')
TAGS = ('', 'spike', 'protocol', 'format', 'journal', 'performance')
BRIEF = ('scope', 'out_of_scope', 'done_when', 'verification')


def load(path):
    with open(path, encoding='utf-8') as f:
        plan = json.load(f)
    for k in ('requirements', 'decisions', 'screens', 'changes'):
        plan.setdefault(k, [])
    return plan


def criteria_of(plan):
    """[(requirement id, criterion text, [change-ids])]: a criterion without `changes` belongs to every change
    that lists its requirement."""
    out = []
    for r in plan['requirements']:
        owners = [c['id'] for c in plan['changes'] if r['id'] in c.get('r', [])]
        for crit in r.get('criteria', []):
            if isinstance(crit, str):
                crit = {'text': crit}
            out.append((r['id'], crit.get('text', ''), list(crit.get('changes') or owners)))
    return out


def archived(repo):
    return {re.sub(r'^\d{4}-\d{2}-\d{2}-', '', d)
            for d in os.listdir(os.path.join(lib.top(repo), 'openspec', 'changes', 'archive'))} \
        if os.path.isdir(os.path.join(lib.top(repo), 'openspec', 'changes', 'archive')) else set()


def check(plan, repo):
    err, warn = [], []
    rids = [r.get('id', '') for r in plan['requirements']]
    adids = [d.get('id', '') for d in plan['decisions']]
    cids = [c.get('id', '') for c in plan['changes']]
    boards = {s.get('board') for s in plan['screens']}
    for kind, ids, pat in (('requirement', rids, r'R-\d{3}'), ('decision', adids, r'AD-\d{2,}'),
                           ('change', cids, SLUG.pattern)):
        for i in ids:
            if not re.fullmatch(pat, i):
                err.append(f'{kind} id "{i}" is not of the form {pat}')
        for i in {i for i in ids if ids.count(i) > 1}:
            err.append(f'{kind} id {i} is used more than once')
    done = archived(repo)
    crit = criteria_of(plan)
    for r in plan['requirements']:
        n = len([c for c in crit if c[0] == r['id']])
        if not 2 <= n <= 5:
            err.append(f'{r["id"]} has {n} criteria (2–5)')
        if r.get('priority') not in ('P0', 'P1', 'P2'):
            err.append(f'{r["id"]}: priority "{r.get("priority")}" is not P0, P1 or P2')
        if r.get('priority') == 'P0' and not any(r['id'] in c.get('r', []) for c in plan['changes']):
            err.append(f'{r["id"]} is P0 and no change delivers it')
    for rid, text, owners in crit:
        if not owners:
            err.append(f'{rid}: the criterion "{text[:50]}" has no change')
        for o in owners:
            if o not in cids:
                err.append(f'{rid}: the criterion "{text[:50]}" names an unknown change {o}')
    for c in plan['changes']:
        cid = c.get('id', '?')
        if not c.get('r'):
            err.append(f'{cid} names no requirement')
        for r in c.get('r', []):
            if r not in rids:
                err.append(f'{cid} names an unknown requirement {r}')
        for d in c.get('depends_on', []):
            if d not in cids and d not in done:
                err.append(f'{cid} depends on {d}, which is neither in the plan nor archived')
        if (c.get('size') or '').upper() not in ('S', 'M', 'L'):
            err.append(f'{cid}: size "{c.get("size")}" is not S, M or L')
        if (c.get('tag') or '') not in TAGS:
            err.append(f'{cid}: tag "{c.get("tag")}" is not one of ' + ', '.join(t for t in TAGS if t))
        brief = c.get('brief') or {}
        for k in BRIEF:
            if not str(brief.get(k) or '').strip():
                err.append(f'{cid}: the brief has no {k}')
        if brief.get('verification') and not re.search(r'\bV[1-4]\b', brief['verification']):
            err.append(f'{cid}: the verification names no level V1–V4')
        for a in brief.get('ad', []):
            if a not in adids:
                err.append(f'{cid} cites an unknown decision {a}')
        for b in c.get('boards', []):
            if b not in boards:
                err.append(f'{cid} names board {b}, which is not in screens')
        n = len([x for x in crit if cid in x[2]])
        if not 2 <= n <= 5:
            (err if n < 1 else warn).append(f'{cid} delivers {n} criteria (2–5 map one-to-one to scenarios)')
        if (c.get('size') or '').upper() == 'L':
            warn.append(f'{cid} is L: split it unless it cannot be')
    # cycles
    deps = {c['id']: [d for d in c.get('depends_on', []) if d in cids] for c in plan['changes'] if 'id' in c}
    state = {}

    def visit(i, path):
        if state.get(i) == 1:
            err.append('dependency cycle: ' + ' → '.join(path + [i]))
            return
        if state.get(i) == 2:
            return
        state[i] = 1
        for d in deps.get(i, []):
            visit(d, path + [i])
        state[i] = 2
    for i in deps:
        visit(i, [])
    return err, warn


def level_of(plan):
    deps = {c['id']: c.get('depends_on', []) for c in plan['changes']}
    memo = {}

    def lv(i, seen=()):
        if i in memo:
            return memo[i]
        if i in seen or i not in deps:
            return 0
        memo[i] = 1 + max((lv(d, seen + (i,)) for d in deps[i] if d in deps), default=0)
        return memo[i]
    return {i: lv(i) for i in deps}


def row(cells):
    return '| ' + ' | '.join(str(c).replace('|', '\\|') for c in cells) + ' |'


def table(header, rows):
    return '\n'.join([row(header), row(['---'] * len(header))] + [row(r) for r in rows])


def code_list(ids):
    return ', '.join(f'`{i}`' for i in ids) or '–'


def render(plan, tab, v, forecast=None):
    col = lambda k: v.label('columns', k)
    none = v.label('terms', 'none')
    st = lambda group, key: v.value(group, key)
    crit = criteria_of(plan)
    if tab == 'requirements':
        owners = {r['id']: sorted({o for rid, _, os_ in crit if rid == r['id'] for o in os_}) for r in plan['requirements']}
        out = [f'## {v.label("sections", "overview")}', '',
               table([col(k) for k in ('id', 'requirement', 'priority', 'board', 'state', 'change_id')],
                     [[r['id'], r.get('title', ''), r.get('priority', 'P1'), r.get('board') or none,
                       st('requirement_state', 'approved'), code_list(owners[r['id']])] for r in plan['requirements']])]
        for p in ('P0', 'P1', 'P2'):
            rs = [r for r in plan['requirements'] if r.get('priority') == p]
            if not rs:
                continue
            out += ['', f'## {p}']
            for r in rs:
                out += ['', f'### {r["id"]} {r.get("title", "")}', '', r.get('sentence', ''), '']
                out += [f'- [ ] {text} — {code_list(os_)}' for rid, text, os_ in crit if rid == r['id']]
        return '\n'.join(out) + '\n'
    if tab == 'decisions':
        out = [table([col(k) for k in ('id', 'decision', 'state', 'supersedes', 'date', 'change_id')],
                     [[d['id'], d.get('decision', ''), st('decision_state', d.get('state') or 'proposed'), none, none,
                       code_list([c['id'] for c in plan['changes'] if d['id'] in (c.get('brief') or {}).get('ad', [])])]
                      for d in plan['decisions']]),
               '', f'## {v.label("sections", "rationale")}']
        for d in plan['decisions']:
            out += ['', f'### {d["id"]} {d.get("title", "")}', '',
                    f'**{v.label("header", "why")}:** {d.get("why", "")} '
                    f'**{v.label("header", "against_spec")}:** {d.get("against_spec") or none}']
        return '\n'.join(out) + '\n'
    if tab == 'screens':
        not_drawn = v.label('terms', 'not_drawn')
        return table([col(k) for k in ('board', 'file', 'r', 'route', 'note')],
                     [[s['board'], none, ', '.join(s.get('r', [])) or none, s.get('route') or none,
                       s.get('note') or not_drawn] for s in plan['screens']]) + '\n'
    if tab == 'tracker':
        lv = level_of(plan)
        est = {e['change']: e for e in (forecast or {}).get('changes', [])}
        keys = ('change_id', 'capability', 'r', 'depends_on', 'state', 'commit', 'date', 'wave', 'boards',
                'model', 'forecast', 'actual')
        rows = []
        for c in plan['changes']:
            e = est.get(c['id'])
            rows.append([f'`{c["id"]}`', c.get('capability', ''), ', '.join(c.get('r', [])),
                         code_list(c.get('depends_on', [])), st('tracker_state', 'proposed'), none, none,
                         str(lv.get(c['id'], 1)), ', '.join(c.get('boards', [])) or v.label('terms', 'no_board'),
                         c.get('model') or none, f'{e["size"]} · {e["model"]} · ${e["usd"]:.2f}' if e else none, none])
        return table([col(k) for k in keys], rows) + '\n'
    if tab == 'briefs':
        b = lambda k: v.label('brief', k)
        out = []
        for c in plan['changes']:
            br = c.get('brief') or {}
            tag = f' ({c["tag"]})' if c.get('tag') else ''
            why = f' — {c["size_why"]}' if c.get('size_why') else ''
            out += [f'### `{c["id"]}`', '',
                    f'**{b("scope")}:** {br.get("scope", "")}', f'**{b("out_of_scope")}:** {br.get("out_of_scope", "")}',
                    f'**{b("done_when")}:** {br.get("done_when", "")}',
                    f'**{b("verification")}:** {br.get("verification", "")}',
                    f'**{b("decisions")}:** {", ".join(br.get("ad", [])) or none}. '
                    f'**{b("boards")}:** {", ".join(c.get("boards", [])) or v.label("terms", "no_board")}',
                    f'**{b("size")}:** {(c.get("size") or "M").upper()}{tag}{why}', '']
        return '\n'.join(out)
    raise ValueError(tab)


TAB_KEY = {'requirements': 'requirements', 'decisions': 'decisions', 'screens': 'design', 'tracker': 'tracker',
           'briefs': 'briefs'}


def write(repo, v, tab, body):
    tabs = lib.snapshot_tabs(repo)
    entry = lib.tab_entry(v, TAB_KEY[tab], tabs)
    if not entry or not entry.get('path'):
        raise FileNotFoundError(f'the doc has no {v.tab(TAB_KEY[tab])} tab file')
    with open(entry['path'], encoding='utf-8') as f:
        text = f.read()
    if tab == 'screens':
        title = re.escape(v.label('sections', 'screens'))
        m = re.search(rf'^## {title}\s*$.*?(?=^## |\Z)', text, re.M | re.S)
        new = f'## {v.label("sections", "screens")}\n\n{body}\n'
        text = text[:m.start()] + new + text[m.end():] if m else text.rstrip('\n') + '\n\n' + new
    else:
        agent = re.escape(v.label('header', 'for_agent'))
        m = re.search(rf'^\*\*{agent}:\*\*.*$', text, re.M)
        head = text[:m.end()] if m else text.split('\n', 1)[0]
        text = head + '\n\n' + body
    with open(entry['path'], 'w', encoding='utf-8') as f:
        f.write(text if text.endswith('\n') else text + '\n')
    return entry['path']


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('check-plan', 'render'))
    ap.add_argument('plan')
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--tab', choices=tuple(TAB_KEY))
    ap.add_argument('--forecast')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        plan = load(a.plan)
    except (OSError, ValueError) as e:
        print(f'genesis: cannot read {a.plan}: {e}', file=sys.stderr)
        return 2
    if a.command == 'check-plan':
        err, warn = check(plan, a.repo)
        if a.json:
            print(json.dumps({'errors': err, 'warnings': warn, 'verdict': 'fail' if err else 'pass'}, ensure_ascii=False))
        else:
            for e in err:
                print('error: ' + e)
            for w in warn:
                print('warning: ' + w)
            print(f'verdict: {"fail" if err else "pass"} ({len(plan["changes"])} changes, '
                  f'{len(plan["requirements"])} requirements, {len(plan["decisions"])} decisions)')
        return 1 if err else 0
    if not a.tab:
        print('genesis: render needs --tab', file=sys.stderr)
        return 2
    v = lib.vocab(a.repo)
    forecast = None
    if a.forecast:
        with open(a.forecast, encoding='utf-8') as f:
            forecast = json.load(f)
    body = render(plan, a.tab, v, forecast)
    if a.write:
        if not lib.markdown_dir(a.repo):
            print('genesis: --write is for a Markdown doc; with a Claude Doc send the printed Markdown through the '
                  'connector', file=sys.stderr)
            return 2
        try:
            print(f'written: {write(a.repo, v, a.tab, body)}')
        except FileNotFoundError as e:
            print(f'genesis: {e}', file=sys.stderr)
            return 2
        return 0
    sys.stdout.write(body)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
