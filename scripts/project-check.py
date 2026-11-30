#!/usr/bin/env python3
"""Is this project up to date with the plugin? One line per thing that is not.

    project-check.py [--repo DIR]      the project (default: $CLAUDE_PROJECT_DIR, else the current git top level)
    project-check.py --all             every project that has this plugin installed (installed_plugins.json)

Checks, in order:
  - plugin   the plugin running here is older than the one its marketplace offers;
  - config   `ship.plugin` in openspec/config.yaml (the version the project's config was last upgraded to) is
             missing or older than the plugin running here;
  - doc      .claude/doc-state.json is not on the schema this plugin writes (blocks lanes that write the doc);
  - ignore   a .gitignore line the plugin needs is missing;
  - key      a `ship:` key this plugin no longer reads (DEPRECATED below);
  - skill    a project skill or command with the name of a plugin skill (it competes for the same sentences).

Output: `outdated: <what> — <how to fix>` or `blocking: …` per finding, nothing when up to date.
Exit: 0 up to date (or not a project of this plugin), 1 outdated, 2 outdated and blocking doc writes.
Read-only; stdlib only.
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_SCHEMA = 2
IGNORE = ('.claude/.doc-push-pending', '.claude/worktrees/', '.claude/ship/')
# ship: keys a version removed or renamed: key → what to do instead. Empty while nothing is deprecated.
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


def ship_block(repo):
    try:
        lines = open(os.path.join(repo, 'openspec', 'config.yaml'), encoding='utf-8').read().split('\n')
    except OSError:
        return None
    out, inside = [], False
    for line in lines:
        if line.startswith('ship:'):
            inside = True
            continue
        if inside and line and not line.startswith((' ', '#')):
            break
        if inside:
            out.append(line)
    return '\n'.join(out) if inside else None


def check(repo):
    findings = []
    name = manifest(ROOT).get('name', 'plugin')
    running = manifest(ROOT).get('version', '0')
    try:
        claude_md = open(os.path.join(repo, 'CLAUDE.md'), encoding='utf-8').read()
    except OSError:
        claude_md = ''
    block = ship_block(repo)
    if 'Product doc:' not in claude_md and block is None:
        return findings  # not a project of this plugin

    mkt, available = offered()
    if available and version(available) > version(running):
        findings.append(('outdated', f'plugin {name} {running}, {available} is available',
                         f'claude plugin marketplace update {mkt} and claude plugin update {name}@{mkt} --scope project '
                         f'in the project, then a new session and /{name}:upgrade'))

    if block is not None:
        m = re.search(r'^  plugin:\s*["\']?([0-9][0-9.]*)', block, re.M)
        if not m:
            findings.append(('outdated', 'the project config has no ship.plugin (the version it was last brought up '
                             'to)', f'/{name}:upgrade'))
        elif version(m.group(1))[:2] < version(running)[:2]:  # a patch release asks no config change
            findings.append(('outdated', f'the project config is for {m.group(1)}, the plugin is {running}',
                             f'/{name}:upgrade'))
        for key, instead in DEPRECATED.items():
            if re.search(rf'^\s*{re.escape(key)}:', block, re.M):
                findings.append(('outdated', f'ship.{key} is no longer used', instead))
        if not re.search(r'^  lang:', block, re.M):
            findings.append(('outdated', 'ship.lang is not set (the language of the doc and of the conversation)',
                             f'/{name}:upgrade'))

    try:
        schema = json.load(open(os.path.join(repo, '.claude', 'doc-state.json'), encoding='utf-8')).get('schema', 1)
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
    return 1 if findings else 0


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
                if rc == 0:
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
