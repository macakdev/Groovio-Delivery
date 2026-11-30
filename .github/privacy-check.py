#!/usr/bin/env python3
"""Keeps personal data out of the repo: home paths, e-mail addresses, tokens and keys.

    python3 -I .github/privacy-check.py --all             every tracked file (CI)
    python3 -I .github/privacy-check.py --staged          the staged content (pre-commit hook)
    python3 -I .github/privacy-check.py --message FILE    a commit message (commit-msg hook)
    python3 -I .github/privacy-check.py --install-hooks   install both hooks into this checkout's .git/hooks

A maintainer can add their own patterns (one regular expression per line, `#` comments) in
`docs/owner/private-patterns.txt`; `docs/` is git-ignored, so that list never leaves their machine.
Allowed: example.com/.org/.invalid addresses, GitHub noreply addresses, the Claude co-author line.
Exit: 0 clean, 1 something found (each hit printed as file:line). Standard library only.
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELF = '.github/privacy-check.py'
OWN = os.path.join(ROOT, 'docs', 'owner', 'private-patterns.txt')
GENERIC = [
    r'/Users/[A-Za-z0-9._-]+',
    r'/home/[A-Za-z0-9._-]+',
    r'~/(Developer|Projects|Documents|Desktop|Downloads)\b',
    r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
    r'\bghp_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}|\bsk-ant-[A-Za-z0-9-]{10,}|\bxox[abp]-[A-Za-z0-9-]{10,}',
    r'-----BEGIN [A-Z ]*PRIVATE KEY-----',
]
ALLOWED = re.compile(r'@example\.(com|org|invalid)|@users\.noreply\.github\.com|noreply@anthropic\.com|'
                     r'git@github\.com|@anthropic-ai/|@fission-ai/', re.I)


def patterns():
    out = list(GENERIC)
    try:
        with open(OWN, encoding='utf-8') as f:
            out += [line.strip() for line in f if line.strip() and not line.lstrip().startswith('#')]
    except OSError:
        pass
    return re.compile('|'.join(f'(?:{p})' for p in out), re.I)


def scan(name, text, rx):
    hits = []
    for n, line in enumerate(text.split('\n'), 1):
        for m in rx.finditer(line):
            if not ALLOWED.search(m.group(0)):
                hits.append(f'{name}:{n}: {m.group(0)}')
    return hits


def git(*args):
    return subprocess.run(['git', '-C', ROOT, *args], capture_output=True, check=True).stdout


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--all', action='store_true')
    g.add_argument('--staged', action='store_true')
    g.add_argument('--message')
    g.add_argument('--install-hooks', action='store_true')
    a = ap.parse_args()
    if a.install_hooks:
        hooks = os.path.join(ROOT, '.git', 'hooks')
        for hook, arg in (('pre-commit', '--staged'), ('commit-msg', '--message "$1"')):
            path = os.path.join(hooks, hook)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(f'#!/bin/sh\nexec python3 -I "$(git rev-parse --show-toplevel)/{SELF}" {arg}\n')
            os.chmod(path, 0o755)
        print('installed: .git/hooks/pre-commit, .git/hooks/commit-msg')
        return 0
    rx = patterns()
    hits = []
    if a.message:
        with open(a.message, encoding='utf-8', errors='replace') as f:
            text = '\n'.join(line for line in f.read().split('\n') if not line.startswith('#'))
        hits = scan('commit message', text, rx)
    else:
        if a.all:
            names = git('ls-files', '-z').decode().split('\0')
            read = lambda n: open(os.path.join(ROOT, n), 'rb').read()
        else:
            names = git('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z').decode().split('\0')
            read = lambda n: git('show', f':{n}')
        for name in names:
            if not name or name == SELF:
                continue
            try:
                data = read(name)
            except (OSError, subprocess.CalledProcessError):
                continue
            if b'\0' in data[:4096]:
                continue  # binary
            hits += scan(name, data.decode('utf-8', 'replace'), rx)
    if hits:
        print('privacy check: personal data found, nothing committed:\n' + '\n'.join(hits[:50]), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
