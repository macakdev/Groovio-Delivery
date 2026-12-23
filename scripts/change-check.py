#!/usr/bin/env python3
"""The self-check of one change as a script: what must hold before code is written, and before archive.

    change-check.py <change-id> [--repo DIR] [--pack DIR] [--base BRANCH] [--final]
                    [--visible | --not-visible] [--no-validate]
    change-check.py <change-id> --notes [--repo DIR] [--pack DIR]
        no check: the reviewer's notes of review.json go into design.md › `## Review notes`, before archive

Run it in the checkout that holds the change (the main checkout for an inline
/ship-change, the worktree for a worker or the integrator): --repo defaults to the current directory, not
to $CLAUDE_PROJECT_DIR, because a worktree is not the project's root.

Always:
  - `openspec validate <id> --strict` passes;
  - proposal.md, tasks.md, design.md and a spec delta exist (no delta only with `skip_specs: true`);
  - design.md has `## Agent decisions` (in the project's language or English) and `## Measured values` (English);
  - every requirement (R-NNN) of the pack's Tracker row is named in design.md or proposal.md (the criterion →
    requirement mapping; without a pack only a warning);
  - a brief with "Done when" needs a `#### Scenario:` in the spec delta.
With --final (before archive), also:
  - every task is ticked, no gate is open in design.md;
  - nothing is left "not run" (or the project's language's words for it, locale terms.not_run): red for a
    visible change, a warning for any other;
  - a visible change has evidence: `## Evidence` in design.md (or `evidence` in `<pack>/report.json`) naming
    screenshots that exist, each with what it shows;
  - a change that needs a review has `<pack>/review.json` with verdict `pass`, given on the current code (a
    file outside openspec/ changed after the review's `head` needs the review again).

A change is visible when its Tracker row names boards, design.md has `## No board`, or it touches files
matching `ship.ui.paths`. A review is required for a visible change and for a safety-sensitive one: tests
removed or shrunk, check scripts or CI touched, or files matching `ship.review.paths` (and a built-in list
of names: auth, secret, token, keychain, entitlement, privacy, permission, purchase, payment, paywall, license).

Prints one line per finding (`ok:`, `red:`, `warning:`), then `review: required|optional|done — why` and
`verdict: pass|red`. Exit: 0 pass, 1 red, 2 the change folder is missing. Standard library only.
"""
import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

IMAGE = re.compile(r'[^\s`"\'()\[\]]+\.(?:png|jpe?g|gif|webp|heic|mov|mp4)', re.I)
SENSITIVE = re.compile(r'auth|secret|token|keychain|entitlement|privacy|permission|purchase|payment|paywall|licen[sc]e', re.I)
CHECK_FILES = re.compile(r'(^|/)(Makefile|check|justfile)$|(^|/)scripts/(ci|check|test)[^/]*$|^\.github/workflows/|^fastlane/')
TEST_FILE = re.compile(r'(^|/)(tests?|specs?|__tests__|UITests|[A-Za-z]*Tests)(/|$)|[._-](test|spec)\.[a-z]+$|Tests?\.[a-z]+$', re.I)


def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


def as_list(v):
    if not v:
        return []
    return [str(x) for x in v] if isinstance(v, list) else [str(v)]


def write_notes(folder, pack, v):
    """`## Review notes` in design.md from the notes of review.json: the pack is deleted after the archive, the
    design is archived. A note the user has to act on starts `- user · `: /doc-push puts only those into the
    change's `review` row. A note without the flag (an older reviewer) counts as the user's."""
    try:
        with open(os.path.join(pack, 'review.json'), encoding='utf-8') as f:
            findings = json.load(f).get('findings') or []
    except (OSError, ValueError, AttributeError):
        print(f'notes: no review.json in {pack}, nothing written')
        return 0
    path = os.path.join(folder, 'design.md')
    design = read(path)
    if design is None:
        print(f'change-check: {path} does not exist', file=sys.stderr)
        return 2
    one_line = lambda s: re.sub(r'\s+', ' ', str(s or '')).strip()
    notes = [f for f in findings if isinstance(f, dict) and f.get('severity') == 'note' and one_line(f.get('what'))]
    mine = [f for f in notes if f.get('user') is not False]
    rest = [f for f in notes if f.get('user') is False]
    lines = ['- ' + ('user · ' if f in mine else '') + ' · '.join(x for x in (one_line(f.get('where')), one_line(f['what'])) if x)
             for f in mine + rest]
    heading = '|'.join(re.escape(x) for x in v.forms('sections', 'review_notes'))
    design = re.sub(rf'^## (?:{heading})\s*$.*?(?=^## |\Z)', '', design, flags=re.M | re.S).rstrip('\n') + '\n'
    if lines:
        design += f'\n## {v.label("sections", "review_notes")}\n\n' + '\n'.join(lines) + '\n'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(design)
    print(f'notes: {len(lines)} written to design.md, {len(mine)} for the user')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('change')
    ap.add_argument('--repo', default=os.getcwd())
    ap.add_argument('--pack')
    ap.add_argument('--base')
    ap.add_argument('--final', action='store_true')
    ap.add_argument('--visible', action='store_true')
    ap.add_argument('--not-visible', action='store_true')
    ap.add_argument('--no-validate', action='store_true')
    ap.add_argument('--notes', action='store_true')
    a = ap.parse_args()

    top = lib.top(a.repo)
    cid = a.change
    folder = os.path.join(top, 'openspec', 'changes', cid)
    if not os.path.isdir(folder):
        print(f'change-check: {folder} does not exist', file=sys.stderr)
        return 2
    ship = lib.ship(top) or {}
    base = a.base or ship.get('base') or 'main'
    main_top = os.path.dirname(lib.common_dir(top) or os.path.join(top, '.git'))
    pack = a.pack or os.path.join(main_top, '.claude', 'ship', cid)
    if a.notes:
        return write_notes(folder, pack, lib.vocab(top))
    red, lines = [], []

    def ok(msg):
        lines.append('ok: ' + msg)

    def bad(msg):
        red.append(msg)
        lines.append('red: ' + msg)

    def note(msg):
        lines.append('warning: ' + msg)

    v = lib.vocab(top)
    title = lambda key: r'^## (?:' + '|'.join(re.escape(f) for f in v.forms('sections', key)) + r')'
    heading = lambda key: title(key) + r'\s*$'
    open_check = re.compile(r'\b(?:' + '|'.join(re.escape(f) + r'\w*' for f in v.forms('terms', 'not_run')) + r')', re.I)
    resolved = re.compile('|'.join(re.escape(f) for f in v.forms('terms', 'resolved')), re.I)

    # 1. openspec validate
    exe = os.environ.get('GROOVIO_OPENSPEC') or shutil.which('openspec')
    if a.no_validate:
        pass
    elif not exe:
        bad('the openspec CLI is not on PATH: validate cannot run')
    else:
        r = subprocess.run([exe, 'validate', cid, '--strict'], cwd=top, capture_output=True, text=True)
        if r.returncode == 0:
            ok('openspec validate --strict')
        else:
            tail = ' | '.join((r.stdout + r.stderr).strip().splitlines()[-3:])
            bad(f'openspec validate --strict fails: {tail[:300]}')

    # 2. artifacts
    design = read(os.path.join(folder, 'design.md'))
    tasks = read(os.path.join(folder, 'tasks.md'))
    proposal = read(os.path.join(folder, 'proposal.md'))
    for name, body in (('proposal.md', proposal), ('tasks.md', tasks), ('design.md', design)):
        if body is None:
            bad(f'{name} is missing')
    deltas = []
    for root, _, files in os.walk(os.path.join(folder, 'specs')):
        deltas += [os.path.join(root, f) for f in files if f.endswith('.md')]
    skip_specs = bool(re.search(r'^skip_specs:\s*true', read(os.path.join(folder, '.openspec.yaml')) or '', re.M))
    if not deltas and not skip_specs:
        bad('no spec delta (and .openspec.yaml has no skip_specs: true)')
    scenarios = sum(len(re.findall(r'^#### Scenario:', read(p) or '', re.M)) for p in deltas)

    # 3. design.md sections
    design = design or ''
    for key, name in (('agent_decisions', v.label('sections', 'agent_decisions')), (None, 'Measured values')):
        pattern = heading(key) if key else r'^## Measured values\s*$'
        if not re.search(pattern, design, re.M):
            bad(f'design.md has no section "## {name}"')

    # 4. the brief's requirements are mapped
    brief = read(os.path.join(pack, 'brief.md'))
    boards = False
    if brief is None:
        note(f'the pack {pack}/brief.md is missing: the mapping to the brief is not checked (pack.py {cid})')
    else:
        m = re.search(r'^## Tracker\s*\n(.*?)(?=^## )', brief, re.S | re.M)
        row_r = lib.ids_in(m.group(1) if m else '', r'R-\d+')
        missing = [r for r in row_r if r not in design and r not in (proposal or '')]
        if missing:
            bad('neither design.md nor proposal.md names requirements of the brief: ' + ', '.join(missing))
        elif row_r:
            ok('the requirements of the brief are in the design: ' + ', '.join(row_r))
        done_when = '|'.join(re.escape(f).replace(r'\ ', r'\s*').replace(',', ',?') for f in v.forms('brief', 'done_when'))
        if re.search(done_when, brief, re.I) and not skip_specs and scenarios == 0:
            bad(f'the brief has "{v.label("brief", "done_when")}", but the delta has no "#### Scenario:"')
        d = re.search(r'^## Design\s*\n(.*?)(?=^## )', brief, re.S | re.M)
        boards = bool(d and re.search(r'^\| *(?!Board\b|-)', d.group(1), re.M))

    # changed files against the base
    changed, numstat = [], []
    out = subprocess.run(['git', '-C', top, 'diff', '--numstat', f'{base}...HEAD'], capture_output=True, text=True)
    for line in out.stdout.splitlines():
        parts = line.split('\t')
        if len(parts) == 3:
            add = int(parts[0]) if parts[0].isdigit() else 0
            rem = int(parts[1]) if parts[1].isdigit() else 0
            numstat.append((parts[2], add, rem))
            changed.append(parts[2])
    code = [f for f in changed if not f.startswith('openspec/')]

    # 5. visible?
    ui_paths = as_list((ship.get('ui') or {}).get('paths') if isinstance(ship.get('ui'), dict) else None)
    by_path = [f for f in code if any(fnmatch.fnmatch(f, g) for g in ui_paths)]
    why_visible = []
    if boards:
        why_visible.append('the Tracker row names boards')
    if re.search(heading('no_board'), design, re.M):
        why_visible.append(f'design.md has "## {v.label("sections", "no_board")}"')
    if by_path:
        why_visible.append(f'changes UI files ({by_path[0]}' + (f' and {len(by_path) - 1} more' if len(by_path) > 1 else '') + ')')
    visible = (bool(why_visible) or a.visible) and not a.not_visible
    if a.visible and not why_visible:
        why_visible.append('--visible')

    # 6. safety-sensitive?
    why_safety = []
    shrunk = [f for f, add, rem in numstat if TEST_FILE.search(f) and rem > add and rem >= 5]
    gone = subprocess.run(['git', '-C', top, 'diff', '--name-only', '--diff-filter=D', f'{base}...HEAD'],
                          capture_output=True, text=True).stdout.split('\n')
    gone = [f for f in gone if f and TEST_FILE.search(f)]
    if gone:
        why_safety.append(f'tests deleted ({gone[0]})')
    elif shrunk:
        why_safety.append(f'tests shrank ({shrunk[0]})')
    checks = [f for f in code if CHECK_FILES.search(f)]
    if checks:
        why_safety.append(f'changes check scripts ({checks[0]})')
    review_paths = as_list((ship.get('review') or {}).get('paths') if isinstance(ship.get('review'), dict) else None)
    sensitive = [f for f in code if any(fnmatch.fnmatch(f, g) for g in review_paths)
                 or (SENSITIVE.search(os.path.basename(f)) and not TEST_FILE.search(f))]
    if sensitive:
        why_safety.append(f'sensitive files ({sensitive[0]})')
    needs_review = visible or bool(why_safety)
    why_review = ('visible: ' + '; '.join(why_visible) if visible else '') + \
                 ('; ' if visible and why_safety else '') + ('safety: ' + '; '.join(why_safety) if why_safety else '')

    review_state = 'required' if needs_review else 'optional'
    if a.final:
        # 7. tasks, gate
        tasks = tasks or ''
        todo = re.findall(r'^\s*- \[(?! *[xX] *\])[^\]]*\]', tasks, re.M)
        done = re.findall(r'^\s*- \[ *[xX] *\]', tasks, re.M)
        if todo:
            bad(f'unticked tasks: {len(todo)} of {len(todo) + len(done)}')
        else:
            ok(f'tasks {len(done)}/{len(done)}')
        gate = re.search(r'^## Gate\s*\n(.*)', design, re.S | re.M)
        if gate and not resolved.search(gate.group(1)):
            bad('design.md has an open gate (## Gate without "resolved")')

        # 8. open checks (the reviewer's notes are not the builder's claims)
        own = re.sub(heading('review_notes') + r'.*?(?=^## |\Z)', '', design, flags=re.M | re.S)
        open_lines = [ln.strip() for body in (own, tasks) for ln in body.split('\n') if open_check.search(ln)
                      and not re.match(r'\s*(#|>)', ln)]
        if open_lines:
            msg = f'{len(open_lines)} lines say that something was not run or not verified: "{open_lines[0][:140]}"'
            (bad if visible else note)(msg)

        # 9. evidence for a visible change
        if visible:
            ev = re.search(title('evidence') + r'\s*\n(.*?)(?=^## |\Z)', design, re.S | re.M)
            entries, lost = [], []
            for ln in (ev.group(1).split('\n') if ev else []):
                for p in IMAGE.findall(ln):
                    cand = [p] if os.path.isabs(p) else [os.path.join(top, p), os.path.join(pack, p), os.path.join(main_top, p)]
                    said = len(IMAGE.sub('', ln).strip(' -*:|`'))
                    if not any(os.path.exists(c) for c in cand):
                        lost.append(p)
                    elif said >= 15:
                        entries.append(p)
            try:
                with open(os.path.join(pack, 'report.json'), encoding='utf-8') as f:
                    for e in json.load(f).get('evidence') or []:
                        p = e.get('file') if isinstance(e, dict) else None
                        if p and len((e.get('shows') or '').strip()) >= 15 and \
                                any(os.path.exists(c) for c in ([p] if os.path.isabs(p) else [os.path.join(top, p), os.path.join(pack, p)])):
                            entries.append(p)
            except (OSError, ValueError, AttributeError):
                pass
            if entries:
                ok(f'evidence: {len(set(entries))} shots with a description')
            else:
                how = (ship.get('ui') or {}).get('run') if isinstance(ship.get('ui'), dict) else None
                bad('a visible change has no evidence: ' + (f'run `{how}`' if how else 'the project has no ship.ui; make shots with what the project has')
                    + f', read them (Read) and in design.md › "## {v.label("sections", "evidence")}" write for each file what it shows'
                    + (f' (files do not exist: {", ".join(lost[:3])})' if lost else ''))

        # 10. the review
        if needs_review:
            try:
                with open(os.path.join(pack, 'review.json'), encoding='utf-8') as f:
                    review = json.load(f)
            except (OSError, ValueError):
                review = None
            head = lib.git(top, 'rev-parse', 'HEAD')
            if not review:
                bad(f'the change needs a review ({why_review}) and {pack}/review.json is missing')
            elif review.get('verdict') != 'pass':
                blockers = [f.get('what', '?') for f in review.get('findings') or [] if f.get('severity') == 'blocker']
                bad('the review did not pass: ' + ('; '.join(blockers)[:300] or str(review.get('verdict'))))
            else:
                review_state = 'done'
                since = review.get('head')
                if since and since != head:
                    later = lib.git(top, 'diff', '--name-only', f'{since}..HEAD').split('\n')
                    later = [f for f in later if f and not f.startswith('openspec/')]
                    if later:
                        review_state = 'required'
                        bad(f'the code changed after the review ({later[0]}' + (f' and {len(later) - 1} more' if len(later) > 1 else '')
                            + '): the reviewer has to look again')

    print('\n'.join(lines))
    print(f'review: {review_state}' + (f' — {why_review}' if why_review else ''))
    print('verdict: ' + ('red' if red else 'pass'))
    return 1 if red else 0


if __name__ == '__main__':
    sys.exit(main())
