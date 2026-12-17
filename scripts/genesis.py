#!/usr/bin/env python3
"""The deterministic half of /genesis: render the definition and the plan as doc tabs, read them back,
gate the architecture decisions, check the planner's plan against the doc.

    genesis.py render <definition.json | plan.json> --tab requirements|decisions|screens|tracker|briefs
                      [--forecast <estimate.json>] [--write] [--repo DIR]
    genesis.py read-doc [--out FILE] [--repo DIR]
    genesis.py gate <definition.json> [--dry-run] [--json] [--repo DIR]
    genesis.py check-plan <plan.json> [--definition FILE] [--repo DIR] [--json]

definition.json (written by the main thread from the accepted draft, step 6): plan.json without `changes`,
each decision with `blocks`: what it holds back, a list of `stack`, `skeleton`, `data`, `testing` (these
four decide how the phase is cut into changes, so they are structural), requirement ids, or the `spike-…`
change that will decide it; `[]` for nothing.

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
plan.json may carry `doc_issues`: [{"id": "R-003", "problem": "…", "proposal": "…"}], what the planner found
wrong in the doc; it never changes the doc's requirements itself.

read-doc: Requirements (ids, titles, priorities, boards, sentences, criteria), Decisions (ids, states, titles,
decisions, why) and Design › Screens as the doc holds them, in the definition's shape, plus `files` (the tab
files of Product, Requirements, Architecture, Decisions, Design, Roadmap). The planner reads this, never the
draft. A Claude Doc is read from the snapshot: export those tabs first.

gate: the architecture gate. Every decision of the doc (with --dry-run: of the definition) is accepted,
rejected or superseded, or proposed with an open Inbox `decision` row naming it; a proposed decision that
blocks `stack`, `skeleton`, `data` or `testing` is an error (decide it before the skeleton and the plan);
a decision of the doc missing from the definition, or one without `blocks`, is an error. Prints the table
AD | state | blocks | Inbox row, the errors, then `verdict: pass | fail`.

check-plan: change-ids are slugs and unique, requirement and decision ids well formed and unique;
every change names known requirements, decisions and boards, a size S, M or L, a tag from spike,
protocol, format, journal, performance or none, and a full brief (Scope, Out of scope, Done when,
Verification V1–V4); dependencies are known (in the plan, or archived in the repo) and acyclic;
every requirement has 2–5 criteria, every criterion a change, every P0 requirement a change, every
change 2–5 criteria. Against the doc (with --definition: that file, for a dry run): the same
requirement ids, priorities and criteria (the doc is the source), the same decision ids and states, the
same boards; a change citing a rejected decision, or a proposed one without depending on a spike that
decides it, is an error. Prints `error:` and `warning:` lines (or JSON), then `verdict: pass | fail`.

render: one tab's content after its header, under the labels of the project's language (`ship.lang`):
Requirements (overview table, then the P0/P1/P2 sections with criteria ending in their change-ids),
Decisions (register and rationale), the Screens table of Design (boards not drawn yet), Tracker (every
column, the optional Model, Forecast and Actual included, Wave = dependency level; `--forecast` takes
`forecast.py estimate --plan … --json` for the Forecast cells), Briefs (one per change, Size line
included). `--write` (Markdown doc only): replaces that part of the tab's file (the whole body after
the header, for Design only the Screens section); a Claude Doc: print, and the main thread sends it.

Exit: 0; 1 check-plan or gate failed; 2 a plan, tab, doc or file that cannot be read. Standard library only.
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
STRUCTURAL = ('stack', 'skeleton', 'data', 'testing')
CLOSED_INBOX = {'done', 'rejected'}  # closed Inbox states, as mirror.py reads them
DOC_FILES = ('product', 'requirements', 'architecture', 'decisions', 'design', 'roadmap')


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


# ---- the doc as the source: read-doc, gate, check-plan against it ----------------------------------

CRIT = re.compile(r'^\s*[-*]\s+(?:\[[ xX]\]\s+)?(.*?)\s*$')
OWNERS = re.compile(r'\s+[—–-]\s+(?:[a-z0-9]+(?:-[a-z0-9]+)+(?:\s*,\s*[a-z0-9]+(?:-[a-z0-9]+)+)*|–|-)\s*$')


def norm(text):
    """A criterion as plain text: no checkbox, no trailing change-ids, whitespace collapsed."""
    return re.sub(r'\s+', ' ', OWNERS.sub('', lib.clean(text or ''))).strip()


def crit_text(c):
    return c if isinstance(c, str) else (c or {}).get('text', '')


def state_key(v, label):
    """A decision state label as its key; `superseded → AD-05` is superseded."""
    k = v.key('decision_state', label)
    if k:
        return k
    low = lib.clean(label).lower()
    for k in ('superseded', 'rejected', 'accepted', 'proposed'):
        if any(low.startswith(f.lower()) for f in v.forms('values.decision_state', k)):
            return k
    return low or 'proposed'


def none_or(v, text, *extra):
    t = lib.clean(text)
    return '' if t in lib.NONE or t.lower() in [e.lower() for e in extra] else t


def read_doc(repo, v, tabs=None):
    """Requirements, Decisions and Design › Screens as the doc holds them, in the definition's shape."""
    if not lib.claude_md_links(repo).get('doc'):
        raise FileNotFoundError('CLAUDE.md has no Product doc: line')
    tabs = tabs if tabs is not None else lib.snapshot_tabs(repo)
    md = {k: lib.read_tab_key(repo, v, k, tabs) for k in ('requirements', 'decisions', 'design')}
    if md['requirements'] is None or md['decisions'] is None:
        raise FileNotFoundError(f'the doc has no {v.tab("requirements")} or {v.tab("decisions")} tab '
                                '(a Claude Doc: export them first)')
    c_ = v.col
    no_board = v.forms('terms', 'no_board')
    reqs = {}
    over = lib.find_table(md['requirements'], c_('id'), c_('priority'))
    for row in (over or {}).get('rows', []):
        rid = lib.cell(over, row, c_('id'))
        if re.fullmatch(r'R-\d+', rid):
            reqs[rid] = {'id': rid, 'title': lib.cell(over, row, c_('requirement')),
                         'priority': lib.cell(over, row, c_('priority')).upper(), 'sentence': '',
                         'board': none_or(v, lib.cell(over, row, c_('board')), *no_board), 'criteria': []}
    lines = md['requirements'].split('\n')
    prio = ''
    for level, title, start, end in lib.sections(md['requirements']):
        title = lib.clean(title)
        if level == 2:
            prio = title.upper() if re.fullmatch(r'P[0-2]', title.upper()) else ''
        m = re.match(r'(R-\d+)\b\s*(.*)$', title)
        if level < 3 or not m:
            continue
        r = reqs.setdefault(m.group(1), {'id': m.group(1), 'title': m.group(2), 'priority': prio, 'sentence': '',
                                         'board': '', 'criteria': []})
        r['title'] = r['title'] or m.group(2)
        r['priority'] = r['priority'] or prio
        sentence = []
        for line in lines[start + 1:end]:
            c = CRIT.match(line)
            if c:
                r['criteria'].append(norm(c.group(1)))
            elif line.strip() and not r['criteria']:
                sentence.append(line.strip())
        r['sentence'] = ' '.join(sentence)
    decs = {}
    dt = lib.find_table(md['decisions'], c_('id'), c_('state'))
    for row in (dt or {}).get('rows', []):
        ad = lib.cell(dt, row, c_('id'))
        if re.fullmatch(r'AD-\d+', ad):
            decs[ad] = {'id': ad, 'title': '', 'decision': lib.cell(dt, row, c_('decision')),
                        'state': state_key(v, lib.cell(dt, row, c_('state'))), 'why': '', 'against_spec': ''}
    alt = lambda k: '|'.join(re.escape(f) for f in v.forms('header', k))
    for level, title, start, end in lib.sections(md['decisions']):
        m = re.match(r'(AD-\d+)\b\s*(.*)$', lib.clean(title))
        if level < 3 or not m or m.group(1) not in decs:
            continue
        d = decs[m.group(1)]
        d['title'] = m.group(2)
        body = ' '.join(x.strip() for x in md['decisions'].split('\n')[start + 1:end] if x.strip())
        w = re.search(rf'\*\*(?:{alt("why")}):\*\*\s*(.*?)\s*(?:\*\*(?:{alt("against_spec")}):\*\*\s*(.*))?$', body)
        if w:
            d['why'], d['against_spec'] = w.group(1), (w.group(2) or '').strip()
    screens = []
    st = lib.find_table(md['design'], c_('board'), c_('r')) if md['design'] else None
    for row in (st or {}).get('rows', []):
        b = lib.cell(st, row, c_('board'))
        if b and b not in lib.NONE:
            screens.append({'board': b, 'r': lib.ids_in(lib.cell(st, row, c_('r')), r'R-\d+'),
                            'route': none_or(v, lib.cell(st, row, c_('route'))),
                            'note': none_or(v, lib.cell(st, row, c_('note')), *v.forms('terms', 'not_drawn'))})
    files = {k: e['path'] for k in DOC_FILES for e in [lib.tab_entry(v, k, tabs)] if e}
    return {'requirements': list(reqs.values()), 'decisions': list(decs.values()), 'screens': screens, 'files': files}


def inbox_decisions(repo, v, tabs=None):
    """{AD id: [open Inbox `decision` rows that name it in Item or Refs]}."""
    c_, t = v.col, None
    for key in ('inbox', 'map'):
        md = lib.read_tab_key(repo, v, key, tabs)
        t = lib.find_table(md, c_('id'), c_('state'), c_('change_id')) if md else None
        if t:
            break
    out = {}
    for row in (t or {}).get('rows', []):
        rid = lib.cell(t, row, c_('id'))
        if not re.fullmatch(r'IN-\d+', rid) or v.key('inbox_state', lib.cell(t, row, c_('state'))) in CLOSED_INBOX:
            continue
        kind = lib.cell(t, row, c_('kind'))
        if (v.key('inbox_kind', kind) or kind) != 'decision':
            continue
        for ad in lib.ids_in(lib.cell(t, row, c_('text')) + ' ' + lib.cell(t, row, c_('refs')), r'AD-\d+'):
            out.setdefault(ad, []).append(rid)
    return out


def gate(definition, decisions, inbox, dry_run=False):
    """The architecture gate: (errors, rows of AD | state | blocks | Inbox row)."""
    err, rows = [], []
    blocks = {d.get('id'): d.get('blocks') for d in definition.get('decisions', [])}
    seen = set()
    for d in decisions:
        ad, state = d['id'], d.get('state') or 'proposed'
        seen.add(ad)
        b = blocks.get(ad)
        if ad not in blocks:
            err.append(f'{ad} is in the doc but not in the definition: add it there with its blocks')
        elif not isinstance(b, list):
            err.append(f'{ad} has no blocks list in the definition (what it holds back; [] for nothing)')
            b = None
        structural = [x for x in (b or []) if x in STRUCTURAL]
        owners = inbox.get(ad, [])
        if state in ('accepted', 'rejected', 'superseded'):
            pass
        elif structural:
            err.append(f'{ad} ({", ".join(structural)}) is {state}: accept or reject it before the skeleton and '
                       'the plan; a spike cannot keep it open')
        elif not owners and not dry_run:
            err.append(f'{ad} is {state} and no open Inbox decision row names it: accept or reject it, or add the '
                       'row with what it blocks')
        rows.append([ad, state, ', '.join(b) if b else '–', ', '.join(owners) or '–'])
    for ad in blocks:
        if ad not in seen:
            err.append(f'{ad} is in the definition but not in the doc')
    return err, rows


def check_against(plan, ref):
    """The plan against the doc (or the definition in a dry run): the doc is the source of requirements,
    decisions and boards."""
    err, warn = [], []
    ref_r = {r['id']: r for r in ref.get('requirements', [])}
    plan_r = {r.get('id'): r for r in plan['requirements']}
    crit = criteria_of(plan)
    for rid in plan_r:
        if rid not in ref_r:
            err.append(f'{rid} is in the plan but not in the doc: the doc is the source of requirements')
    for rid, r in ref_r.items():
        p = plan_r.get(rid)
        if p is None:
            err.append(f'{rid} is in the doc but not in the plan')
            continue
        if (p.get('priority') or '') != (r.get('priority') or ''):
            err.append(f'{rid} is {r.get("priority") or "?"} in the doc and {p.get("priority") or "?"} in the plan')
        if sorted(norm(crit_text(c)) for c in r.get('criteria', [])) != sorted(norm(t) for i, t, _ in crit if i == rid):
            err.append(f'{rid}: the criteria differ from the doc (copy them as the doc has them; a problem with '
                       'them goes into doc_issues)')
    ref_d = {d['id']: d for d in ref.get('decisions', [])}
    plan_d = {d.get('id'): d for d in plan['decisions']}
    for ad in plan_d:
        if ad not in ref_d:
            err.append(f'{ad} is in the plan but not in the doc')
    for ad, d in ref_d.items():
        p = plan_d.get(ad)
        if p is None:
            err.append(f'{ad} is in the doc but not in the plan')
        elif (p.get('state') or 'proposed') != (d.get('state') or 'proposed'):
            err.append(f'{ad} is {d.get("state") or "proposed"} in the doc and {p.get("state") or "proposed"} in the plan')
    ref_b = {s.get('board') for s in ref.get('screens', [])}
    plan_b = {s.get('board') for s in plan['screens']}
    for b in sorted(plan_b - ref_b):
        err.append(f'board {b} is in the plan but not in the doc\'s screens')
    for b in sorted(ref_b - plan_b):
        err.append(f'board {b} is in the doc\'s screens but not in the plan')
    deps = {c['id']: list(c.get('depends_on', [])) for c in plan['changes'] if 'id' in c}
    spikes = {c['id'] for c in plan['changes'] if c.get('tag') == 'spike' or str(c.get('id', '')).startswith('spike-')}

    def upstream(i):
        out, todo = set(), list(deps.get(i, []))
        while todo:
            d = todo.pop()
            if d not in out:
                out.add(d)
                todo += deps.get(d, [])
        return out
    for c in plan['changes']:
        cid = c.get('id', '?')
        for ad in (c.get('brief') or {}).get('ad', []):
            state = (ref_d.get(ad) or {}).get('state')
            if state in ('rejected', 'superseded'):
                err.append(f'{cid} stands on {ad}, which is {state}')
            elif state not in (None, 'accepted') and cid not in spikes and not upstream(cid) & spikes:
                err.append(f'{cid} stands on {ad}, which is {state}: depend on the spike that decides it, or decide it')
    for i in plan.get('doc_issues') or []:
        warn.append(f'doc issue {i.get("id", "?")}: {i.get("problem", "")} (one edit of the doc, then check again)')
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
    ap.add_argument('command', choices=('check-plan', 'render', 'read-doc', 'gate'))
    ap.add_argument('plan', nargs='?')
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--tab', choices=tuple(TAB_KEY))
    ap.add_argument('--forecast')
    ap.add_argument('--definition')
    ap.add_argument('--out')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    v = lib.vocab(a.repo)
    if a.command == 'read-doc':
        try:
            doc = read_doc(a.repo, v)
        except FileNotFoundError as e:
            print(f'genesis: {e}', file=sys.stderr)
            return 2
        text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
        if a.out:
            with open(a.out, 'w', encoding='utf-8') as f:
                f.write(text)
            print(f'written: {a.out} ({len(doc["requirements"])} requirements, {len(doc["decisions"])} decisions, '
                  f'{len(doc["screens"])} screens)')
        else:
            sys.stdout.write(text)
        return 0
    if not a.plan:
        print(f'genesis: {a.command} needs a file', file=sys.stderr)
        return 2
    try:
        plan = load(a.plan)
        ref = load(a.definition) if a.definition else None
    except (OSError, ValueError) as e:
        print(f'genesis: cannot read {e.filename if isinstance(e, OSError) else a.plan}: {e}', file=sys.stderr)
        return 2
    if a.command == 'gate':
        try:
            if a.dry_run:
                decisions, inbox = plan['decisions'], {}
            else:
                tabs = lib.snapshot_tabs(a.repo)
                decisions, inbox = read_doc(a.repo, v, tabs)['decisions'], inbox_decisions(a.repo, v, tabs)
        except FileNotFoundError as e:
            print(f'genesis: {e}', file=sys.stderr)
            return 2
        err, rows = gate(plan, decisions, inbox, a.dry_run)
        if a.json:
            print(json.dumps({'decisions': [dict(zip(('id', 'state', 'blocks', 'inbox'), r)) for r in rows],
                              'errors': err, 'verdict': 'fail' if err else 'pass'}, ensure_ascii=False))
        else:
            print(table(['AD', 'state', 'blocks', 'Inbox'], rows) if rows else 'no decisions')
            for e in err:
                print('error: ' + e)
            print(f'verdict: {"fail" if err else "pass"} ({len(rows)} decisions'
                  f'{", from the definition (dry run)" if a.dry_run else ""})')
        return 1 if err else 0
    if a.command == 'check-plan':
        if ref is None:
            try:
                ref = read_doc(a.repo, v)
            except FileNotFoundError as e:
                print(f'genesis: {e} (a dry run: --definition <run>/definition.json)', file=sys.stderr)
                return 2
        err, warn = check(plan, a.repo)
        e2, w2 = check_against(plan, ref)
        err, warn = err + e2, warn + w2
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
