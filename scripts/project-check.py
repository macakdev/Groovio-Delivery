#!/usr/bin/env python3
"""Is this project up to date with the plugin? One line per thing that is not.

    project-check.py [--repo DIR]      the project (default: $CLAUDE_PROJECT_DIR, else the current git top level)
    project-check.py --all             every project that has this plugin installed (installed_plugins.json)

Checks, in order:
  - plugin   the plugin running here is older than the one its marketplace offers (a notice);
  - config   `ship.plugin` in openspec/config.yaml (the version the project's config was last upgraded to) is
             missing, or older than CONFIG_SINCE, the last version that asked a project to change something. Older
             than the plugin running here, but not than that: a notice;
  - key      a `ship:` key this plugin no longer reads (DEPRECATED below);
  - lang     `ship.lang` is not set;
  - doc      the sync state file (`ship.doc_state`) is not on the schema this plugin writes (blocks the lanes that
             write the doc; route, doc-pull and the quiet doc-push go on: preflight.py --allow-old-schema);
  - ignore   a .gitignore line the plugin needs is missing;
  - skill    a project skill or command with the name of a plugin skill (it competes for the same sentences).

Output: `outdated: <what> — <how to fix>` or `blocking: …` per finding, `notice: …` for what no lane has
to stop on, nothing when up to date.
Exit: 0 up to date or only notices (or not a project of this plugin), 1 outdated, 2 outdated and blocking doc writes.
Read-only; stdlib only.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_SCHEMA = 2
IGNORE = ('.claude/.doc-push-pending', '.claude/worktrees/', '.claude/ship/')
# The last version that asked something of a project (a required key, a .gitignore line, a doc change). Raise it only
# with such a version: the lanes of every project below it stop until /upgrade.
CONFIG_SINCE = '1.0'
# ship: keys a version removed or renamed: key → (that version, what to do instead). Empty while nothing is
# deprecated. CONFIG_SINCE must not be older than any of these versions (tested).
DEPRECATED = {}


def version(text):
    return tuple(int(x) for x in re.findall(r'\d+', text or '')[:3]) or (0,)


def manifest(root):
    try:
        return json.load(open(os.path.join(root, '.claude-plugin', 'plugin.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def offered():
    """(marketplace name, version) the marketplace offers for this plugin, if it can be read."""
    name = manifest(ROOT).get('name')
    try:
        known = json.load(open(os.path.expanduser('~/.claude/plugins/known_marketplaces.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return None, None
    for mkt, entry in known.items():
        loc = (entry or {}).get('installLocation')
        if not loc:
            continue
        try:
            listing = json.load(open(os.path.join(loc, '.claude-plugin', 'marketplace.json'), encoding='utf-8'))
        except (OSError, ValueError):
            continue
        for p in listing.get('plugins', []):
            src = p.get('source')
            if p.get('name') == name and isinstance(src, str):
                return mkt, manifest(os.path.normpath(os.path.join(loc, src))).get('version')
    return None, None


def check(repo):
    findings = []
    name = manifest(ROOT).get('name', 'plugin')
    running = manifest(ROOT).get('version', '0')
    try:
        claude_md = open(os.path.join(repo, 'CLAUDE.md'), encoding='utf-8').read()
    except OSError:
        claude_md = ''
    block = lib.ship_text(repo, root=repo)
    ship = lib.parse_block(block) if block is not None else {}
    if 'Product doc:' not in claude_md and block is None:
        return findings  # not a project of this plugin

    mkt, available = offered()
    if available and version(available) > version(running):
        findings.append(('notice', f'plugin {name} {running}, {available} is available',
                         f'claude plugin marketplace update {mkt} and claude plugin update {name}@{mkt} --scope project '
                         f'in the project, then a new session and /{name}:upgrade'))

    if block is not None:
        plugin = str(ship.get('plugin') or '')
        if not re.match(r'[0-9][0-9.]*', plugin):
            findings.append(('outdated', 'the project config has no ship.plugin (the version it was last brought up '
                             'to)', f'/{name}:upgrade'))
        elif version(plugin)[:2] < version(CONFIG_SINCE)[:2]:
            findings.append(('outdated', f'the project config is for {plugin}, the plugin is {running}',
                             f'/{name}:upgrade'))
        elif version(plugin)[:2] < version(running)[:2]:  # a patch release is not even worth a notice
            findings.append(('notice', f'the project config is for {plugin}, the plugin is {running}; nothing has to '
                             'change', f'/{name}:upgrade offers the new optional keys, when it suits'))
        for key, (_, instead) in DEPRECATED.items():
            if re.search(rf'^\s*{re.escape(key)}:', block, re.M):
                findings.append(('outdated', f'ship.{key} is no longer used', instead))
        if not ship.get('lang'):
            findings.append(('outdated', 'ship.lang is not set (the language of the doc and of the conversation)',
                             f'/{name}:upgrade'))

    try:
        schema = json.load(open(lib.doc_state_path(repo), encoding='utf-8')).get('schema', 1)
    except (OSError, ValueError):
        schema = None
    if 'Product doc:' in claude_md and schema is not None and schema != DOC_SCHEMA:
        findings.append(('blocking', f'the product doc is on schema {schema}, the plugin writes schema {DOC_SCHEMA}',
                         f'the user runs /{name}:doc-migrate --dry-run, then for real'))

    missing = []
    for line in IGNORE:
        probe = line + ('x' if line.endswith('/') else '')
        r = subprocess.run(['git', '-C', repo, 'check-ignore', '-q', probe], capture_output=True)
        if r.returncode == 1:
            missing.append(line)
    if missing:
        findings.append(('outdated', '.gitignore lacks ' + ', '.join(missing), f'/{name}:upgrade'))

    plugin_skills = set(os.listdir(os.path.join(ROOT, 'skills'))) if os.path.isdir(os.path.join(ROOT, 'skills')) else set()
    for kind, folder, strip in (('skill', 'skills', ''), ('command', 'commands', '.md')):
        d = os.path.join(repo, '.claude', folder)
        if not os.path.isdir(d):
            continue
        for entry in sorted(os.listdir(d)):
            base = entry[:-len(strip)] if strip and entry.endswith(strip) else entry
            if base in plugin_skills:
                findings.append(('outdated', f'project {kind} .claude/{folder}/{entry} competes with the plugin skill '
                                 f'{base}', f'/{name}:upgrade (removes it after the user agrees)'))
    return findings


def report(repo, label=None):
    findings = check(repo)
    for level, what, fix in findings:
        print(f'{(label + ": ") if label else ""}{level}: {what} — {fix}')
    if any(level == 'blocking' for level, _, _ in findings):
        return 2
    return 1 if any(level == 'outdated' for level, _, _ in findings) else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo')
    ap.add_argument('--all', action='store_true')
    args = ap.parse_args()
    if args.all:
        name = manifest(ROOT).get('name')
        try:
            installed = json.load(open(os.path.expanduser('~/.claude/plugins/installed_plugins.json'), encoding='utf-8'))
        except (OSError, ValueError):
            installed = {'plugins': {}}
        worst = 0
        for key, rows in sorted(installed.get('plugins', {}).items()):
            if key.split('@')[0] != name:
                continue
            for row in rows:
                path = row.get('projectPath')
                if not path or not os.path.isdir(path):
                    continue
                label = f'{os.path.basename(path)} ({row.get("version", "?")})'
                rc = report(path, label)
                if rc == 0 and not check(path):
                    print(f'{label}: up to date')
                worst = max(worst, rc)
        return worst
    repo = args.repo or os.environ.get('CLAUDE_PROJECT_DIR')
    if not repo:
        r = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
        repo = r.stdout.strip() or os.getcwd()
    return report(repo)


if __name__ == '__main__':
    sys.exit(main())
