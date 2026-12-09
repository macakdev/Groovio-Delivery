#!/usr/bin/env python3
"""The project's language and the locale files.

    language.py lang [--repo DIR]          the project's language (ship.lang; before 1.0 without it: sk; else en)
    language.py labels [--repo DIR]        every label of the doc in that language, as JSON (group → key → label)
    language.py check [FILE ...]           check locale files against locale/en.json (default: every file in locale/
                                         and the project's .claude/groovio-locale.json when --repo is given)
    language.py template LANG              a new locale file to translate: en.json with "lang" set, on stdout
    language.py guess [--repo DIR]         the language the existing doc is written in, from its tab names
                                           (snapshot, Markdown files, the state file): `<lang> <hits>/<tabs>`

A locale file holds the labels the product doc uses (tabs, sections, columns, values, brief lines, header
lines, terms) and the `ui` lines a skill prints as they are (the router). A value may be a list: the first
form is written, every form is read. A language the plugin has no file for gets one in the project:
/init writes `.claude/groovio-locale.json` from `template` and `check` must pass on it.

`check` fails on: a missing group or key in ui (a missing label only warns: it falls back to English), a
`ui` line whose {placeholders} differ from English, an empty label, two keys of one value group sharing a
form (the doc could not be read back), a missing "lang", invalid JSON. Exit: 0 ok, 1 errors (`guess`: 1 when
it cannot tell), 64 usage (`template` without LANG). Standard library only.
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

GROUPS = ('tabs', 'sections', 'canvas', 'columns', 'brief', 'header', 'terms')


def forms(v):
    return [v] if isinstance(v, str) else list(v) if isinstance(v, list) else []


def check(path, en):
    errors, warnings = [], []
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return [f'{path}: {e}'], []
    if not data.get('lang'):
        errors.append('no "lang"')
    for g in GROUPS:
        for k in en.get(g, {}):
            v = (data.get(g) or {}).get(k)
            if v is None:
                warnings.append(f'{g}.{k} missing (English is used)')
            elif not forms(v) or not all(isinstance(x, str) and x.strip() for x in forms(v)):
                errors.append(f'{g}.{k} is empty')
    for g, keys in en.get('values', {}).items():
        mine = (data.get('values') or {}).get(g) or {}
        seen = {}
        for k in keys:
            if k not in mine:
                warnings.append(f'values.{g}.{k} missing (English is used)')
                continue
            if not forms(mine[k]) or not all(isinstance(x, str) and x.strip() for x in forms(mine[k])):
                errors.append(f'values.{g}.{k} is empty')
            for f in forms(mine[k]):
                if f.lower() in seen and seen[f.lower()] != k:
                    errors.append(f'values.{g}: "{f}" is a form of both {seen[f.lower()]} and {k}')
                seen[f.lower()] = k
    for k, text in en.get('ui', {}).items():
        mine = (data.get('ui') or {}).get(k)
        if mine is None:
            errors.append(f'ui.{k} missing')
            continue
        want, have = set(re.findall(r'\{(\w+)\}', text)), set(re.findall(r'\{(\w+)\}', mine))
        if want != have:
            errors.append(f'ui.{k}: placeholders {sorted(have)} differ from English {sorted(want)}')
    return errors, warnings


def guess(repo):
    """Which locale's tab labels the doc's tab names match best (for /upgrade of a project without ship.lang)."""
    top = lib.top(repo) or repo
    names = set(lib.snapshot_tabs(top))
    try:
        with open(lib.doc_state_path(top), encoding='utf-8') as f:
            names |= {t.get('name') for t in (json.load(f).get('tabs') or {}).values() if t.get('name')}
    except (OSError, ValueError):
        pass
    if not names:
        print('unknown: no tab names (no snapshot, no Markdown doc, no tabs in the state file)')
        return 1
    locales = {}
    for path in sorted(glob.glob(os.path.join(lib.LOCALE_DIR, '*.json'))) + \
            [os.path.join(top, lib.PROJECT_LOCALE)]:
        try:
            with open(path, encoding='utf-8') as f:
                d = json.load(f)
            locales[d['lang']] = {x.lower() for v in (d.get('tabs') or {}).values() for x in forms(v)}
        except (OSError, ValueError, KeyError):
            continue
    low = {n.lower() for n in names}
    # Labels two languages share (Tracker, Delivery, Inbox) say nothing: count only the distinctive ones.
    score = {lang: len((labels - set().union(*(l for k, l in locales.items() if k != lang))) & low)
             for lang, labels in locales.items()}
    best = max(score, key=score.get)
    if not score[best]:
        print(f'unknown: none of {len(names)} tab names is distinctive for a known language')
        return 1
    print(f'{best} {score[best]}/{len(names)}')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('lang', 'labels', 'check', 'template', 'guess'))
    ap.add_argument('args', nargs='*')
    ap.add_argument('--repo')
    a = ap.parse_args()
    repo = a.repo or os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd()
    if a.cmd == 'lang':
        print(lib.project_lang(repo))
        return 0
    if a.cmd == 'labels':
        v = lib.vocab(repo)
        out = {g: {k: v.label(g, k) for k in v.en.get(g, {})} for g in GROUPS}
        out['values'] = {g: {k: v.value(g, k) for k in keys} for g, keys in v.en.get('values', {}).items()}
        print(json.dumps({'lang': v.lang, 'labels': out}, ensure_ascii=False, indent=1))
        return 0
    en = lib.load_locale('en') or {}
    if a.cmd == 'guess':
        return guess(repo)
    if a.cmd == 'template':
        if not a.args:
            print('language.py template LANG', file=sys.stderr)
            return 64
        print(json.dumps(dict(en, lang=a.args[0], name=''), ensure_ascii=False, indent=2))
        return 0
    files = a.args or sorted(glob.glob(os.path.join(lib.LOCALE_DIR, '*.json')))
    if not a.args and a.repo:
        own = os.path.join(lib.top(repo) or repo, lib.PROJECT_LOCALE)
        if os.path.exists(own):
            files.append(own)
    bad = 0
    for path in files:
        errors, warnings = check(path, en)
        name = os.path.relpath(path)
        for w in warnings:
            print(f'{name}: warning: {w}')
        for e in errors:
            print(f'{name}: error: {e}')
        if not errors:
            print(f'{name}: ok')
        bad += bool(errors)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
