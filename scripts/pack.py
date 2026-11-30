#!/usr/bin/env python3
"""Builds the context pack of one change from the doc snapshot: everything the builder needs, in one file.

    pack.py <change-id> [--repo DIR] [--out DIR] [--stdout]

Writes <out>/brief.md (default out: <repo>/.claude/ship/<change-id>) with the
Tracker row, the brief from Delivery › Briefs, the requirements and criteria
the change delivers, the decisions they cite, the boards it names, the gates
and the `ship:` block. The same pack serves an inline /ship-change, a
ship-worker and the reviewer, so none of them reads the doc. Tabs, columns
and brief lines are found under the labels of the project's language.

Prints the path, the size and one `warning:` line per thing a builder would
trip over (no brief, no "Done when", a board that is not drawn, a cited
decision that is only proposed). Exit: 0 written; 2 the change is not in the
Tracker of the snapshot, or the snapshot is missing. Standard library only.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402
import mirror as mirror_mod  # noqa: E402

TABS = ('tracker', 'briefs', 'requirements', 'decisions', 'design', 'protocol')


def table_md(table, rows):
    def line(cells):
        return '| ' + ' | '.join(cells) + ' |'
    return '\n'.join([line(table['header']), line(['---'] * len(table['header']))] + [line(r) for r in rows])


def brief_section(briefs, cid):
    for level, title, start, end in lib.sections(briefs):
        if f'`{cid}`' in title or lib.clean(title) == cid:
            return lib.section_text(briefs, start + 1, end)
    return None


def any_form(v, group, key):
    return '|'.join(re.escape(f).replace(r'\ ', r'\s*').replace(',', ',?') for f in v.forms(group, key))


def build(repo, cid):
    v = lib.vocab(repo)
    c_ = v.col
    tabs = lib.snapshot_tabs(repo)
    md = {k: lib.read_tab_key(repo, v, k, tabs) for k in TABS}
    entry = {k: lib.tab_entry(v, k, tabs) for k in TABS}
    mirror = mirror_mod.build(repo)
    if mirror is None:
        return None, ['the snapshot has no Tracker: export the tabs (doc-sync › Snapshot)']
    change = next((c for c in mirror['changes'] if c['id'] == cid), None)
    tracker = lib.find_table(md['tracker'], c_('change_id'), c_('state'))
    row = next((r for r in tracker['rows'] if lib.cell(tracker, r, c_('change_id')) == cid), None)
    if change is None or row is None:
        return None, [f'{cid} is not in the Tracker of the snapshot (rev {entry["tracker"]["rev"]})']
    where = lambda *keys: ' › '.join(v.tab(k) for k in keys)
    warn, out = [], [f'# {cid}', '', '## Tracker', '', table_md(tracker, [row])]

    brief = brief_section(md['briefs'], cid) if md['briefs'] else None
    out += ['', f'## Brief ({where("delivery", "briefs")})', '']
    done_when, verification = v.label('brief', 'done_when'), v.label('brief', 'verification')
    if brief:
        out.append(brief)
        if not re.search(any_form(v, 'brief', 'done_when'), brief, re.I):
            warn.append(f'the brief has no "{done_when}"')
        if not re.search(any_form(v, 'brief', 'verification'), brief, re.I):
            warn.append(f'the brief does not say how the result is verified ("{verification}:" V1 to V4)')
    else:
        out.append(f'MISSING. The change has no brief in {where("delivery", "briefs")}.')
        warn.append('no brief: building without one is a gate (scope), not a guess')

    # Requirements: whole sections of the R the row names, and single criteria that end with this change-id.
    rs = set(change['r']) | set(lib.ids_in(brief or '', r'R-\d+'))
    crit, cited = [], brief or ''
    for level, title, start, end in lib.sections(md['requirements'] or ''):
        m = re.match(r'(R-\d+)\b', lib.clean(title))
        if not m:
            continue
        body = lib.section_text(md['requirements'], start, end)
        if m.group(1) in rs:
            crit.append(body)
            cited += body
        else:
            mine = [ln for ln in body.split('\n') if re.match(r'\s*- \[', ln) and re.search(rf'`?{re.escape(cid)}`?', ln)]
            if mine:
                crit.append(body.split('\n')[0] + '\n\n' + '\n'.join(mine))
                cited += '\n'.join(mine)
    out += ['', f'## Acceptance criteria ({v.tab("requirements")})', '',
            '\n\n'.join(crit) if crit else 'No R and no criterion names this change.']
    if not crit:
        warn.append('no acceptance criterion names this change or its R')

    ads = lib.ids_in(cited + ' ' + ' '.join(row), r'AD-\d+')
    out += ['', f'## Decisions ({where("architecture", "decisions")})', '']
    decisions = lib.find_table(md['decisions'] or '', c_('id'), c_('decision'))
    if ads and decisions:
        rows = [r for r in decisions['rows'] if lib.cell(decisions, r, c_('id')) in ads]
        out.append(table_md(decisions, rows))
        for r in rows:
            if v.key('decision_state', lib.cell(decisions, r, c_('state'))) == 'proposed':
                warn.append(f"{lib.cell(decisions, r, c_('id'))} is only proposed, and the brief stands on it")
        for level, title, start, end in lib.sections(md['decisions']):
            m = re.match(r'(AD-\d+)\b', lib.clean(title))
            if m and m.group(1) in ads:
                out += ['', lib.section_text(md['decisions'], start, end)]
        missing = [a for a in ads if a not in {lib.cell(decisions, r, c_('id')) for r in rows}]
        if missing:
            warn.append('cited decisions are not in the register: ' + ', '.join(missing))
    else:
        out.append('Neither the brief nor the criteria cite an AD.')

    out += ['', '## Design', '']
    screens = lib.find_table(md['design'] or '', c_('board'), c_('file'))
    if change['boards']:
        if screens:
            rows = [r for r in screens['rows'] if lib.cell(screens, r, c_('board')) in change['boards']]
            out.append(table_md(screens, rows))
        not_drawn = [b for b in change['boards'] if b not in mirror['boards']]
        if not_drawn:
            warn.append(f'boards not drawn on the page {v.label("canvas", "current")}: ' + ', '.join(not_drawn))
            out += ['', 'Not drawn: ' + ', '.join(not_drawn)]
        if lib.claude_md_links(repo).get('canvas'):
            out += ['', 'Board files: `boards/` next to this file (`canvas.json` maps titles to files).']
        else:
            out += ['', f'No Design canvas: the boards are the image files in the {v.label("columns", "file")} column '
                    'above (paths in the repo); the integrator copies them into `boards/` next to this file.']
    else:
        out.append(f'The change names no board ({v.label("terms", "no_board")}).')
    if md['design'] and entry['design']:
        screens_title = v.label('sections', 'screens')
        heads = [t for lv, t, _, _ in lib.sections(md['design']) if lv == 2 and lib.clean(t) != screens_title]
        out += ['', f"Tokens, rules and principles (the contract): {entry['design']['path']} — sections: "
                + ', '.join(lib.clean(h) for h in heads)]

    out += ['', f'## Gates ({where("delivery", "protocol")})', '']
    protocol = md['protocol']
    gate_titles = re.compile('|'.join([any_form(v, 'sections', 'gates'), any_form(v, 'sections', 'verifications'),
                                       'gate', 'not gates']), re.I)
    if not protocol:
        out.append(f'MISSING. {v.tab("protocol")} is not in the snapshot.')
        warn.append(f'{v.tab("protocol")} (the gates) is not in the snapshot')
    elif len(protocol) <= 8000:
        out.append(re.sub(r'^# .*\n', '', protocol, count=1).strip())
    else:
        keep = [lib.section_text(protocol, s, e) for lv, t, s, e in lib.sections(protocol)
                if lv == 2 and (gate_titles.search(t) or re.search(r'\bG1\b', lib.section_text(protocol, s, e)))]
        out.append('\n\n'.join(keep) or protocol[:8000])

    out += ['', '## ship:', '', '```yaml', lib.ship_text(repo) or '# openspec/config.yaml has no ship: block', '```']
    used = [entry[k] for k in TABS if md[k] is not None]
    out += ['', '## Source', '', 'Doc snapshot: ' + ', '.join(f"{e['name']} rev {e['rev']}" for e in used) + '.']
    return '\n'.join(out) + '\n', warn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('change')
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--out')
    ap.add_argument('--stdout', action='store_true')
    a = ap.parse_args()
    text, warn = build(a.repo, a.change)
    if text is None:
        print('pack: ' + '; '.join(warn), file=sys.stderr)
        return 2
    if a.stdout:
        sys.stdout.write(text)
    else:
        out = a.out or os.path.join(lib.top(a.repo), '.claude', 'ship', a.change)
        os.makedirs(out, exist_ok=True)
        path = os.path.join(out, 'brief.md')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f'pack: {path} ({len(text.encode())} B)')
    for w in warn:
        print('warning: ' + w)
    return 0


if __name__ == '__main__':
    sys.exit(main())
