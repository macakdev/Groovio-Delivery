#!/usr/bin/env python3
"""Everything a lane checks before it starts, in one call and one JSON document.

    preflight.py [--repo DIR] [--text] [--allow-old-schema]

Replaces a dozen separate reads (CLAUDE.md, every `ship:` key, git status, the
state file, the project check, the mirror's age, left-over workers). Read-only.

Keys of the output:
  stops     things without which no lane may go on (missing `Product doc:`, missing required `ship:` keys,
            the project check's `blocking:` lines); empty = go. With --allow-old-schema (route, doc-pull and the quiet doc-push)
            a doc on an old schema is not a stop: they work without the Inbox's Kind column
  openspec  {found, version, ok, problem}: `problem` stops the lanes that write OpenSpec artifacts
  outdated  the project check's lines (`outdated:` / `blocking:`), as lanes show them before asking
  notices   its `notice:` lines (a newer version that asks nothing of the project): one line in the report, never a stop
  hints     setup that weakens quality (no ship.ui with boards drawn, no rules, no ci_task, ...); never a stop
  lang      the project's language (`ship.lang`); the user is spoken to in it and the doc is written in it
  vocab     the labels of the doc in that language (tabs, columns, values, brief lines, sections, terms)
  backend   `claude-docs` (Product doc: is a claude.ai URL) or `markdown` (a folder in the repo; `backendRules` is then the
            file that says what differs, step by step: the lane reads it before going on)
  doc, canvas, ship (the parsed block), plugin, openspec, git, state, snapshot, mirror, workers

Exit: 0 no stops, 1 stops. Standard library only.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRED = ('base', 'branch', 'ci', 'doc_state')
OPENSPEC_MIN = (2, 0)


def minutes_since(iso):
    try:
        return int((datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds() / 60)
    except (TypeError, ValueError):
        return None


def openspec():
    exe = os.environ.get('GROOVIO_OPENSPEC') or shutil.which('openspec')
    if not exe:
        return {'found': False}
    try:
        out = subprocess.run([exe, '--version'], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {'found': False}
    m = re.search(r'(\d+)\.(\d+)\.(\d+)', out)
    version = tuple(int(x) for x in m.groups()) if m else ()
    return {'found': True, 'version': '.'.join(map(str, version)), 'ok': version[:2] >= OPENSPEC_MIN}


def hints(repo, ship, mirror):
    top = lib.top(repo)
    out = []
    ship = ship or {}
    if mirror and mirror.get('boards') and not (ship.get('ui') or {}).get('run'):
        out.append('ship.ui is missing although the product has drawn boards: visible changes cannot be verified (screenshots)')
    if not ship.get('ci_task'):
        out.append('ship.ci_task is missing: after each task either the full check runs or only a guess of the affected tests')
    try:
        with open(os.path.join(top, 'openspec', 'config.yaml'), encoding='utf-8') as f:
            config = f.read()
    except OSError:
        config = ''
    if not re.search(r'^rules:\s*\S*\s*$', config, re.M) or re.search(r'^rules:\s*\{\}\s*$', config, re.M):
        out.append('openspec/config.yaml has no rules: artifacts follow only the general OpenSpec instructions')
    if not re.search(r'^context:', config, re.M):
        out.append('openspec/config.yaml has no context (stack, artifact language, architecture rules)')
    try:
        size = os.path.getsize(os.path.join(top, 'CLAUDE.md'))
    except OSError:
        size = 0
    if not ship.get('claude_md_budget') and size > 12000:
        out.append(f'CLAUDE.md has {size} B and ship.claude_md_budget is not set')
    foreign = sorted(glob.glob(os.path.join(top, '.claude', 'commands', 'speckit*')))
    if foreign or os.path.isdir(os.path.join(top, '.specify')):
        out.append('the project has another spec system (speckit): its commands compete with OpenSpec')
    if ship.get('release') is None and git_tags(top):
        out.append('ship.release is missing although the repo has release tags: /release has nothing to run')
    return out


def git_tags(top):
    return bool(lib.git(top, 'tag', '-l', 'build-*', 'v[0-9]*'))


def project_check(repo):
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'project-check.py'), '--repo', repo],
                       capture_output=True, text=True)
    return [line for line in r.stdout.splitlines() if line.strip()]


SCHEMA_LINE = 'blocking: the product doc is on schema'


def collect(repo, allow_old_schema=False):
    top = lib.top(repo)
    links = lib.claude_md_links(top)
    ship = lib.ship(top)
    out = {'repo': top, 'doc': links.get('doc'), 'canvas': links.get('canvas'), 'ship': ship, 'stops': []}
    v = lib.vocab(top)
    out['lang'] = v.lang
    out['backend'] = lib.backend(links.get('doc'))
    if out['backend'] == 'markdown':
        out['backendRules'] = os.path.join(ROOT, 'skills', 'doc-sync', 'references', 'markdown-doc.md')
    out['vocab'] = {g: {k: v.label(g, k) for k in v.en.get(g, {})}
                    for g in ('tabs', 'sections', 'canvas', 'columns', 'brief', 'header', 'terms')}
    out['vocab']['values'] = {g: {k: v.value(g, k) for k in keys} for g, keys in v.en.get('values', {}).items()}
    try:
        with open(os.path.join(ROOT, '.claude-plugin', 'plugin.json'), encoding='utf-8') as f:
            out['plugin'] = {'version': json.load(f).get('version'), 'root': ROOT}
    except (OSError, ValueError):
        out['plugin'] = {'root': ROOT}
    if not links.get('doc'):
        out['stops'].append('CLAUDE.md has no line "Product doc: <url or folder>"')
    if ship is None:
        out['stops'].append('openspec/config.yaml has no ship: block')
    else:
        missing = [k for k in REQUIRED if not ship.get(k)]
        if missing:
            out['stops'].append('ship: required keys missing: ' + ', '.join(missing))
    # Not a stop for every lane: only the ones that write OpenSpec artifacts (ship-change, ship-wave) need it.
    out['openspec'] = openspec()
    if not out['openspec'].get('found'):
        out['openspec']['problem'] = 'the openspec CLI is not on PATH'
    elif not out['openspec'].get('ok'):
        out['openspec']['problem'] = (f"openspec CLI {out['openspec']['version']} is older than "
                                      f"{'.'.join(map(str, OPENSPEC_MIN))}")

    found = project_check(top)
    out['outdated'] = [line for line in found if not line.startswith('notice:')]
    out['notices'] = [line for line in found if line.startswith('notice:')]
    # An old doc schema stops the lanes that need the Inbox's Kind column. Route, doc-pull and the quiet doc-push
    # (--allow-old-schema) work without it, so the user sees the state and no archived change is lost before
    # the migration.
    out['stops'] += [line for line in out['outdated']
                     if line.startswith('blocking:') and not (allow_old_schema and line.startswith(SCHEMA_LINE))]

    base = (ship or {}).get('base')
    branch = lib.git(top, 'rev-parse', '--abbrev-ref', 'HEAD')
    dirty = [line[3:] for line in lib.git(top, 'status', '--porcelain').splitlines() if line.strip()]
    changes_dir = os.path.join(top, 'openspec', 'changes')
    open_changes = sorted(n for n in os.listdir(changes_dir) if n != 'archive' and not n.startswith('.')
                          and os.path.isdir(os.path.join(changes_dir, n))) if os.path.isdir(changes_dir) else []
    out['git'] = {'branch': branch, 'base': base, 'onBase': bool(base) and branch == base, 'dirty': dirty[:20],
                  'dirtyCount': len(dirty), 'openChanges': open_changes,
                  'archived': len(glob.glob(os.path.join(changes_dir, 'archive', '*')))}

    state_path = os.path.join(top, (ship or {}).get('doc_state') or '.claude/doc-state.json')
    try:
        with open(state_path, encoding='utf-8') as f:
            state = json.load(f)
        pushed = state.get('pushedCommit')
        unsynced = None
        if pushed and lib.git(top, 'rev-parse', '-q', '--verify', f'{pushed}^{{commit}}'):
            unsynced = 0
            md_dir = lib.markdown_dir(top)
            folder = os.path.relpath(md_dir, top) + os.sep if md_dir else None
            for c in lib.git(top, 'log', '--no-merges', '--format=%H', f'{pushed}..HEAD').split():
                files = lib.git(top, 'diff-tree', '--no-commit-id', '--name-only', '-r', c).split('\n')
                # The sync commits themselves: only the state file, and for a Markdown doc its folder.
                if any(f and f != os.path.relpath(state_path, top) and not (folder and f.startswith(folder))
                       for f in files):
                    unsynced += 1
        names = lib.tab_names(top)
        out['state'] = {'path': state_path, 'schema': state.get('schema', 1), 'pulledAt': state.get('pulledAt'),
                        'pushedCommit': pushed, 'unsynced': unsynced,
                        'tabs': {names.get(k): {'id': k, 'node': v.get('node')} for k, v in (state.get('tabs') or {}).items()}}
    except (OSError, ValueError):
        out['state'] = None

    tabs = lib.snapshot_tabs(top)
    out['snapshot'] = {n: {'rev': e.get('rev'), 'ageMin': minutes_since(e.get('at'))} for n, e in sorted(tabs.items())}
    mirror_path = lib.groovio_dir(top, 'tracker.json')
    mirror = None
    try:
        with open(mirror_path, encoding='utf-8') as f:
            mirror = json.load(f)
        out['mirror'] = {'path': mirror_path, 'ageMin': minutes_since(mirror.get('writtenAt')),
                         'builtBy': mirror.get('builtBy', 'model')}
    except (OSError, ValueError, TypeError):
        out['mirror'] = None

    workers = []
    for f in sorted(glob.glob(os.path.join(top, '.claude', 'ship', '*', 'report.json'))):
        try:
            with open(f, encoding='utf-8') as fh:
                r = json.load(fh)
        except (OSError, ValueError):
            continue
        if r.get('status') in ('running', 'proposed', 'gate'):
            workers.append({k: r.get(k) for k in ('change', 'status', 'agentId', 'startedAt', 'tasks')})
    out['workers'] = workers
    out['hints'] = hints(top, ship, mirror)
    return out


def text(o):
    lines = []
    for s in o['stops']:
        lines.append('STOP: ' + s)
    lines.append(f"lang: {o['lang']} (speak to the user and write the doc in it; labels: preflight.py without --text, key vocab)")
    rules = o.get('backendRules')
    lines.append(f"backend: {o['backend']}" + (f' (read {rules} before the next step: what differs with it)' if rules else ''))
    if o['openspec'].get('problem'):
        lines.append('openspec: ' + o['openspec']['problem'] + ' (a stop for ship-change and ship-wave)')
    for s in o['outdated']:
        if not s.startswith('blocking:'):
            lines.append(s)
    lines += o['notices']
    g = o['git']
    lines.append(f"git: {g['branch']}" + ('' if g['onBase'] else f" (base is {g['base']})")
                 + (f", {g['dirtyCount']} uncommitted changes" if g['dirtyCount'] else ', clean')
                 + (f", open changes: {', '.join(g['openChanges'])}" if g['openChanges'] else ''))
    if o['state']:
        lines.append(f"doc: schema {o['state']['schema']}, unsynced commits: {o['state']['unsynced']}")
    lines.append('snapshot: ' + (', '.join(f"{n} rev {e['rev']} ({e['ageMin']} min)" for n, e in o['snapshot'].items()) or 'empty'))
    for w in o['workers']:
        lines.append(f"worker: {w['change']} ({w['status']})")
    for h in o['hints']:
        lines.append('hint: ' + h)
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--text', action='store_true')
    ap.add_argument('--allow-old-schema', action='store_true',
                    help='route, doc-pull, doc-push: a doc on an old schema is not a stop')
    a = ap.parse_args()
    o = collect(a.repo, allow_old_schema=a.allow_old_schema)
    print(text(o) if a.text else json.dumps(o, ensure_ascii=False))
    return 1 if o['stops'] else 0


if __name__ == '__main__':
    sys.exit(main())
