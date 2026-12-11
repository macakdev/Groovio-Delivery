#!/usr/bin/env python3
"""Sets a project up for groovio-delivery: what /init runs after the user chose a language and a doc.

    init.py detect [--repo DIR]
        JSON: the stack, the commands found (Makefile targets, package.json scripts, ./check, go, cargo,
        pytest, xcodebuild, Godot), a proposed `ship:` block, the base branch, what already exists.
    init.py apply --lang LANG --doc DOC [--canvas URL] [--set KEY=VALUE ...] [--no-skeleton] [--dry-run]
        Writes: `Product doc:` (and `Design canvas:`) in CLAUDE.md, the `ship:` block in openspec/config.yaml
        (the proposal from detect, then every --set; a dotted key sets a nested one: --set ui.run='make ui'),
        the .gitignore lines, .claude/doc-state.json, and for a Markdown doc (DOC is a folder such as
        `product/`) the skeleton: one file per tab, labelled in LANG. Never overwrites a file it would
        replace: an existing `ship:` block or `Product doc:` line stops it (that project wants /upgrade).

LANG must have a locale: the plugin's locale/<lang>.json, or the project's .claude/groovio-locale.json
(written before apply for any other language, see language.py template). Prints what it wrote.
Exit: 0 done; 1 refused (already set up, unknown language); 64 usage. Standard library only.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

IGNORE = ('.claude/.doc-push-pending', '.claude/worktrees/', '.claude/ship/')
# Markdown doc files: ordering prefix, tab key. Sub-tabs (x.1, x.2) sort under their parent.
SKELETON = (('00', 'map'), ('01', 'product'), ('02', 'requirements'), ('03', 'architecture'),
            ('03.1', 'decisions'), ('04', 'design'), ('05', 'delivery'), ('05.1', 'protocol'), ('05.2', 'tracker'),
            ('05.3', 'briefs'), ('06', 'roadmap'), ('07', 'knowledge'), ('08', 'journal'))
AUTHORITY = {'roadmap': 'working', 'journal': 'historical'}


def plugin_version():
    try:
        with open(os.path.join(lib.PLUGIN_ROOT, '.claude-plugin', 'plugin.json'), encoding='utf-8') as f:
            return json.load(f).get('version') or '0'
    except (OSError, ValueError):
        return '0'


def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


# ---- detect -------------------------------------------------------------------------------------------

def make_targets(top):
    text = read(os.path.join(top, 'Makefile')) or ''
    return [m.group(1) for m in re.finditer(r'^([A-Za-z0-9][\w.-]*)\s*:(?!=)', text, re.M)]


def npm_runner(top):
    for lock, runner in (('pnpm-lock.yaml', 'pnpm'), ('yarn.lock', 'yarn'), ('bun.lockb', 'bun'), ('bun.lock', 'bun')):
        if os.path.exists(os.path.join(top, lock)):
            return runner
    return 'npm'


def first(names, have):
    return next((n for n in names if n in have), None)


def detect(top):
    stack, ship, notes = [], {}, []
    heavy = []
    targets = make_targets(top)
    pkg = None
    try:
        pkg = json.loads(read(os.path.join(top, 'package.json')) or 'null')
    except ValueError:
        notes.append('package.json is not valid JSON')
    scripts = (pkg or {}).get('scripts') or {}

    if targets:
        stack.append('make')
        t = first(('ci', 'check', 'test'), targets)
        if t:
            ship['ci'] = f'make {t}'
        t = first(('test-fast', 'test-unit', 'unit', 'test'), targets)
        if t and f'make {t}' != ship.get('ci'):
            ship['ci_task'] = f'make {t}'
        t = first(('ui-smoke', 'e2e', 'ui', 'test-ui'), targets)
        if t:
            ship['ui'] = {'run': f'make {t}'}
        t = first(('deploy', 'release'), targets)
        if t:
            ship['release'] = {'run': f'make {t}'}
        heavy_targets = [t for t in targets if re.fullmatch(r'(ci|check|test|test-\w+|build|e2e|ui[\w-]*|bench)', t)
                         and t not in ('test-fast', 'lint')]
        if heavy_targets:
            heavy.append('make (' + '|'.join(sorted(set(heavy_targets))) + r')\b')
    if os.access(os.path.join(top, 'check'), os.X_OK):
        stack.append('./check')
        ship.setdefault('ci', './check')
        heavy.append(r'\./check\b')
    if pkg is not None:
        stack.append('node')
        run = npm_runner(top)
        call = lambda s: f'{run} test' if s == 'test' and run != 'bun' else f'{run} run {s}'
        s = first(('ci', 'check', 'test'), scripts)
        if s:
            ship.setdefault('ci', call(s))
        s = first(('test:unit', 'test:fast', 'unit', 'test'), scripts)
        if s and call(s) != ship.get('ci'):
            ship.setdefault('ci_task', call(s))
        s = first(('test:e2e', 'e2e', 'test:ui', 'playwright'), scripts)
        if s:
            ship.setdefault('ui', {'run': call(s)})
        s = first(('deploy', 'release'), scripts)
        if s:
            ship.setdefault('release', {'run': call(s)})
        heavy.append(rf'{run} (run )?(test|build|ci|check|e2e)\b|playwright test|vitest run')
    if os.path.exists(os.path.join(top, 'go.mod')):
        stack.append('go')
        ship.setdefault('ci', 'go vet ./... && go test ./...')
        heavy.append(r'go (test|build)\b')
    if os.path.exists(os.path.join(top, 'Cargo.toml')):
        stack.append('rust')
        ship.setdefault('ci', 'cargo test')
        heavy.append(r'cargo (test|build)\b')
    if any(os.path.exists(os.path.join(top, f)) for f in ('pyproject.toml', 'setup.py', 'requirements.txt')):
        stack.append('python')
        ship.setdefault('ci', 'python -m pytest')
        heavy.append(r'(python -m )?pytest\b')
    if os.path.exists(os.path.join(top, 'Package.swift')) or any(n.endswith(('.xcodeproj', '.xcworkspace'))
                                                                 for n in os.listdir(top)):
        stack.append('swift')
        heavy.append(r'xcodebuild\b|swift (test|build)\b')
        if 'ci' not in ship:
            notes.append('Xcode project without a Makefile or ./check: name the full check command '
                         '(xcodebuild … test needs a scheme and a destination)')
    if os.path.exists(os.path.join(top, 'project.godot')):
        stack.append('godot')
        heavy.append(r'godot\b.*--headless')
    if heavy:
        ship['heavy'] = '|'.join(dict.fromkeys(heavy))
    if 'ci' not in ship:
        notes.append('no full check found: ship.ci is required, ask the user for the command that builds and tests')
    return stack, ship, notes


def base_branch(top):
    head = lib.git(top, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD')
    if head:
        return head.split('/', 1)[-1]
    for b in ('main', 'master', 'trunk', 'develop'):
        if lib.git(top, 'rev-parse', '-q', '--verify', f'refs/heads/{b}'):
            return b
    return lib.git(top, 'rev-parse', '--abbrev-ref', 'HEAD') or 'main'


def proposal(top):
    stack, ship, notes = detect(top)
    block = {'base': base_branch(top), 'branch': 'change/<change-id>', 'doc_state': '.claude/doc-state.json'}
    block.update(ship)
    block.update({'parallel': 2, 'slots': 1})
    return stack, block, notes


# ---- apply --------------------------------------------------------------------------------------------

def yaml_scalar(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if s == '' or re.search(r'[:#\[\]{},&*!|>\'"%@`]|^\s|\s$|^[-?]', s) or s.lower() in ('true', 'false', 'null', 'yes', 'no'):
        return "'" + s.replace("'", "''") + "'"
    return s


def yaml_block(d, indent=2):
    out = []
    for k, v in d.items():
        if isinstance(v, dict):
            out.append(' ' * indent + f'{k}:')
            out += yaml_block(v, indent + 2)
        elif isinstance(v, list):
            out.append(' ' * indent + f'{k}: [' + ', '.join(yaml_scalar(x) for x in v) + ']')
        else:
            out.append(' ' * indent + f'{k}: {yaml_scalar(v)}')
    return out


def set_key(d, dotted, value):
    parts = dotted.split('.')
    for p in parts[:-1]:
        if not isinstance(d.get(p), dict):
            d[p] = {}
        d = d[p]
    if value.isdigit():
        value = int(value)
    elif value in ('true', 'false'):
        value = value == 'true'
    d[parts[-1]] = value


def table(v, *keys):
    head = [v.label('columns', k) for k in keys]
    return '| ' + ' | '.join(head) + ' |\n| ' + ' | '.join('---' for _ in head) + ' |\n'


def header(v, key, today):
    authority = v.value('authority', AUTHORITY.get(key, 'canonical'))
    return (f"# {v.tab(key)}\n\n**{v.label('header', 'authority')}:** {authority} · "
            f"**{v.label('header', 'valid_as_of')}:** {today}\n\n**{v.label('header', 'for_agent')}:** –\n")


def skeleton(v, today):
    """{file name: content}: the tabs every project has, with the fixed tables and nothing in them."""
    s = lambda k: v.label('sections', k)
    nothing = v.label('terms', 'nothing_yet')
    body = {
        'map': f"\n## {s('links')}\n\n{nothing}\n\n## {v.tab('inbox')}\n\n"
               + table(v, 'id', 'date', 'kind', 'text', 'refs', 'state', 'change_id')
               + f"\n## {s('tab_registry')}\n\n" + table(v, 'tab', 'authority', 'valid_as_of', 'contents')
               + f"\n## {s('id_glossary')}\n\n" + table(v, 'id', 'what', 'note'),
        'requirements': f"\n## {s('overview')}\n\n" + table(v, 'id', 'requirement', 'priority', 'board', 'state', 'change_id'),
        'decisions': '\n' + table(v, 'id', 'decision', 'state', 'supersedes', 'date', 'change_id')
                     + f"\n## {s('rationale')}\n\n{nothing}\n",
        'design': f"\n## {s('principles')}\n\n{nothing}\n\n## {s('screens')}\n\n"
                  + table(v, 'board', 'file', 'r', 'route', 'note'),
        'protocol': f"\n## {s('gates')}\n\n{nothing}\n\n## {s('checks')}\n\n{nothing}\n\n"
                    f"## {s('verifications')}\n\n{nothing}\n",
        'tracker': '\n' + table(v, 'change_id', 'capability', 'r', 'depends_on', 'state', 'commit', 'date', 'wave', 'boards',
                                'model', 'forecast', 'actual'),
        'journal': f"\n## {s('releases')}\n\n" + table(v, 'build', 'date', 'changes', 'fixes', 'note'),
    }
    out = {}
    for prefix, key in SKELETON:
        out[f'{prefix}-{v.tab(key)}.md'] = header(v, key, today) + body.get(key, f'\n{nothing}\n')
    return out


def apply(top, a):
    v = lib.vocab(top, lang=a.lang)
    if v.lang != a.lang or (not lib.load_locale(a.lang) and not os.path.exists(os.path.join(top, lib.PROJECT_LOCALE))):
        return 1, [f'no locale for "{a.lang}": write {lib.PROJECT_LOCALE} first (language.py template {a.lang}), '
                   'translate its values and run language.py check']
    claude_md = read(os.path.join(top, 'CLAUDE.md'))
    config = read(os.path.join(top, 'openspec', 'config.yaml'))
    if claude_md and re.search(r'^Product doc:', claude_md, re.M):
        return 1, ['CLAUDE.md already has a Product doc: line: the project is set up, run /upgrade instead']
    if config and re.search(r'^ship:', config, re.M):
        return 1, ['openspec/config.yaml already has a ship: block: run /upgrade instead']
    stack, block, _ = proposal(top)
    for item in a.set or []:
        k, _, val = item.partition('=')
        set_key(block, k.strip(), val)
    block['lang'] = a.lang
    block['plugin'] = plugin_version()
    did, writes = [], {}

    links = f'Product doc: {a.doc}\n' + (f'Design canvas: {a.canvas}\n' if a.canvas else '')
    writes['CLAUDE.md'] = (claude_md.rstrip('\n') + '\n\n' if claude_md else '# CLAUDE.md\n\n') + links
    ship_text = 'ship:\n' + '\n'.join(yaml_block(block)) + '\n'
    if config is None:
        language = v.data.get('name') or a.lang
        config = ('schema: spec-driven\n\ncontext: |\n'
                  f"  Stack: {', '.join(stack) or 'describe it'}.\n"
                  f'  Write every artifact (proposal, design, tasks, specs) in {language}.\n\n')
    writes['openspec/config.yaml'] = config.rstrip('\n') + '\n\n' + ship_text
    ignore = read(os.path.join(top, '.gitignore')) or ''
    missing = [line for line in IGNORE if line not in ignore.split('\n')]
    if missing:
        writes['.gitignore'] = ignore.rstrip('\n') + ('\n' if ignore.strip() else '') + '\n'.join(missing) + '\n'
    state_rel = block.get('doc_state') or '.claude/doc-state.json'
    if not os.path.exists(os.path.join(top, state_rel)):
        state = {'doc': a.doc, 'schema': 2, 'tabs': {}}
        if a.canvas:
            state['canvas'] = a.canvas
        writes[state_rel] = json.dumps(state, ensure_ascii=False, indent=2) + '\n'
    if lib.backend(a.doc) == 'markdown' and not a.no_skeleton:
        folder = a.doc.strip().rstrip('/')
        today = date.today().isoformat()
        existing = os.path.join(top, folder)
        if os.path.isdir(existing) and any(lib.tab_name(f) for f in os.listdir(existing) if f.lower() != 'readme.md'):
            return 1, [f'{folder}/ already holds Markdown tabs: point --doc at it with --no-skeleton, or choose another folder']
        for name, text in skeleton(v, today).items():
            writes[f'{folder}/{name}'] = text
        writes[f'{folder}/README.md'] = (f'# {folder}\n\nThe product doc of this project, one file per tab '
                                         '(groovio-delivery, project-docs structure). Edit it freely; the delivery '
                                         'lanes read and write it.\n')
    for rel, text in writes.items():
        did.append(rel)
        if a.dry_run:
            continue
        path = os.path.join(top, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
    return 0, (['dry run, would write:'] if a.dry_run else ['wrote:']) + did + ['', ship_text]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('detect', 'apply'))
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--lang')
    ap.add_argument('--doc')
    ap.add_argument('--canvas')
    ap.add_argument('--set', action='append')
    ap.add_argument('--no-skeleton', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    # lib.top falls back to the folder itself; init needs a real repository.
    top = lib.git(a.repo, 'rev-parse', '--show-toplevel')
    if not top:
        print('init: not a git repository (git init first)', file=sys.stderr)
        return 1
    if a.cmd == 'detect':
        stack, block, notes = proposal(top)
        print(json.dumps({'repo': top, 'stack': stack, 'ship': block, 'notes': notes,
                          'has': {'claudeMd': os.path.exists(os.path.join(top, 'CLAUDE.md')),
                                  'openspec': os.path.isdir(os.path.join(top, 'openspec')),
                                  'productDoc': bool(lib.claude_md_links(top).get('doc')),
                                  'projectLocale': os.path.exists(os.path.join(top, lib.PROJECT_LOCALE))},
                          'languages': sorted(f[:-5] for f in os.listdir(lib.LOCALE_DIR) if f.endswith('.json')),
                          'plugin': plugin_version()}, ensure_ascii=False, indent=1))
        return 0
    if not a.lang or not a.doc:
        print('init apply needs --lang and --doc', file=sys.stderr)
        return 64
    rc, lines = apply(top, a)
    print('\n'.join(lines), file=sys.stderr if rc else sys.stdout)
    return rc


if __name__ == '__main__':
    sys.exit(main())
