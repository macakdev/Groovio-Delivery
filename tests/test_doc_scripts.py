"""Tests for the doc snapshot and what reads it: doc-snapshot.py, mirror.py, pack.py, doc-ops.py,
preflight.py, change-check.py and groovio_lib.py. Run: python3 -I tests/test_doc_scripts.py"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'scripts')
sys.path.insert(0, S)
import groovio_lib as lib  # noqa: E402

DOC = '11111111-2222-3333-4444-555555555555'

TRACKER = '''# Tracker

**Autorita:** kanonický

| Change-id | Capability | R | Závisí od | Stav | Commit | Dátum | Vlna | Boardy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `add-base` | base | R-001 | – | archivované | abc1234 | 2026-11-01 | 1 | – |
| `add-export` | export | R-002, R-003 | `add-base` | návrh | – | – | 2 | Export.Dialog, Export, hotovo |
| `add-sync` | sync | R-004 až R-006 | `add-base`, R-009 | návrh | – | – | 2 | bez boardu |
| `add-themes` | themes | R-007 | – | návrh | – | – | 3 | Settings.Themes; farby chýbajú |
'''

ZADANIA = '''# Zadania

## Vlna 2

### `add-export`

**Rozsah:** export do PDF (AD-02). **Mimo rozsahu:** tlač. **Hotové, keď:** PDF má všetky strany. **Overenie:** V2.

### `add-themes`

**Rozsah:** tmavá téma.
'''

POZIADAVKY = '''# Požiadavky

## Prehľad

| ID | Požiadavka | Priorita | Board | Stav | Change-id |
| --- | --- | --- | --- | --- | --- |
| R-002 | Export | P0 | Export.Dialog | schválené | `add-export` |
| R-004 | Sync | P2 | – | schválené | – |
| R-007 | Témy | P1 | Settings.Themes | schválené | – |

## P0

### R-002 Export do PDF

Používateľ vie exportovať.

- [ ] PDF má všetky strany — `add-export`
- [ ] Názov súboru je názov dokumentu — `add-export`

### R-010 Tlač

- [ ] Tlač z dialógu exportu — `add-export`
- [ ] Tlač z menu — `add-print`
'''

ROZHODNUTIA = '''# Rozhodnutia

| ID | Rozhodnutie | Stav | Nahrádza | Dátum | Change-id |
| --- | --- | --- | --- | --- | --- |
| AD-01 | Lokálne dáta | prijaté | – | 2026-11-01 | – |
| AD-02 | PDF cez systémovú tlač | navrhnuté | – | 2026-11-02 | `add-export` |
| AD-03 | Sync cez iCloud | navrhnuté | – | 2026-11-02 | `add-sync` |

## Zdôvodnenie

### AD-02 PDF cez systémovú tlač

**Prečo:** bez závislosti.
'''

DIZAJN = '''# Dizajn

## Zásady

Natívna navigácia.

## Obrazovky

| Board | Súbor | R | Route | Poznámka |
| --- | --- | --- | --- | --- |
| Export.Dialog | ExportDialog | R-002 | /export | – |
| Export, hotovo | ExportDone | R-002 | /export | – |
| Settings.Themes | – | R-007 | /settings | nenakreslený |
'''

MAPA = '''# Mapa

## Inbox

| ID | Dátum | Typ | Zmena | Odkazy | Stav | Change-id |
| --- | --- | --- | --- | --- | --- | --- |
| IN-001 | 2026-11-02 | rozhodnutie | Potvrdiť AD-03 | AD-03 | nové | – |
| IN-002 | 2026-11-02 | zmena | Export | R-002 | hotové | `add-export` |
| IN-003 | 2026-11-03 | overenie | Over export na zariadení | R-002 | nové | `add-base` |

## Taby

| Tab | Autorita |
| --- | --- |
| Mapa | kanonický |
'''

PROTOKOL = '''# Protokol

## Brány

- **G1 Rozsah:** zadanie sa nedá splniť.
- **G7 Zaseknutie:** tri pokusy.
'''

CONFIG = '''schema: spec-driven
context: |
  Stack: Swift.
ship:
  base: main                       # the base
  branch: change/<change-id>
  doc_state: .claude/doc-state.json
  ci: xcodebuild -scheme App -destination 'platform=iOS Simulator,name=iPhone 17 Pro' test   # full
  ci_exclusive: true
  ui:
    run: make ui-smoke
    screenshots: out/ui
    paths:
      - Sources/UI/*
  hooks:
    - when: once per change
      run: make ui-flows
      exclusive: true
    - when: a task changes bindings
      run: make bindings
  heavy: 'make (ci|ui-smoke)( |$)|xcodebuild\\b'
  env_error: "Timed out # not a comment|Authentication canceled"
  parallel: 2
  plugin: 0.8.0   # written by /upgrade
rules:
  proposal:
    - Keep it short
'''


def slurp(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as f:
        return f.read()


def run(script, *args, cwd=None, stdin=None, env=None):
    r = subprocess.run([sys.executable, '-I', os.path.join(S, script), *args], capture_output=True, text=True,
                       cwd=cwd, input=stdin, env=env)
    return r.returncode, r.stdout, r.stderr


def export_result(name, body, rev=5, doc=DOC):
    return {'verdict': 'allow', 'rev': rev,
            'data': {'name': name + '.md', 'format': 'markdown', 'bytes': len(body.encode()),
                     'bytes_b64': base64.b64encode(body.encode()).decode()},
            'frame': {'slug': doc, 'url': 'https://claude.ai/artifact/' + doc}}


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.realpath(os.path.join(self.tmp.name, 'proj'))
        os.makedirs(os.path.join(self.repo, 'openspec', 'changes', 'archive', '2026-11-01-add-base'))
        os.makedirs(os.path.join(self.repo, '.claude'))
        git = ['git', '-C', self.repo]
        subprocess.run(['git', 'init', '-q', '-b', 'main', self.repo], check=True)
        subprocess.run(git + ['config', 'user.email', 't@example.com'], check=True)
        subprocess.run(git + ['config', 'user.name', 'T'], check=True)
        self.write('CLAUDE.md', f'# P\n\nProduct doc: https://claude.ai/code/artifact/{DOC}\n')
        self.write('openspec/config.yaml', CONFIG)
        self.write('.gitignore', '.claude/.doc-push-pending\n.claude/worktrees/\n.claude/ship/\n')
        self.write('.claude/doc-state.json', json.dumps({'schema': 2, 'tabs': {'t-tracker': {'name': 'Tracker', 'node': 'n-tracker'}}}))
        self.write('openspec/changes/archive/2026-11-01-add-base/.keep', '')
        subprocess.run(git + ['add', '-A'], check=True)
        subprocess.run(git + ['commit', '-qm', 'base'], check=True)
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def hook(self, tab_id, name, body, rev=5, doc=DOC, response=None, container=None):
        result = export_result(name, body, rev, doc)
        event = {'hook_event_name': 'PostToolUse', 'tool_name': 'mcp__claude_ai_Claude_Docs__export', 'cwd': self.repo,
                 'tool_input': {'container': {'kind': 'project', 'id': container or doc}, 'file': tab_id, 'format': 'markdown'},
                 'tool_response': response if response is not None else
                 [{'type': 'text', 'text': '<note/>'}, {'type': 'text', 'text': json.dumps(result)}]}
        return run('doc-snapshot.py', 'hook', stdin=json.dumps(event), env=self.env)

    def snapshot(self):
        for tab_id, name, body in (('t-tracker', 'Tracker', TRACKER), ('t-zadania', 'Zadania', ZADANIA),
                                   ('t-poz', 'Požiadavky', POZIADAVKY), ('t-roz', 'Rozhodnutia', ROZHODNUTIA),
                                   ('t-diz', 'Dizajn', DIZAJN), ('t-mapa', 'Mapa', MAPA), ('t-prot', 'Protokol', PROTOKOL)):
            rc, out, err = self.hook(tab_id, name, body)
            self.assertEqual(rc, 0, err)


class Lib(unittest.TestCase):
    def test_ship_block(self):
        ship = lib.parse_block(CONFIG.split('ship:\n', 1)[1].split('\nrules:', 1)[0])
        self.assertEqual(ship['base'], 'main')
        self.assertEqual(ship['ci'], "xcodebuild -scheme App -destination 'platform=iOS Simulator,name=iPhone 17 Pro' test")
        self.assertIs(ship['ci_exclusive'], True)
        self.assertEqual(ship['ui'], {'run': 'make ui-smoke', 'screenshots': 'out/ui', 'paths': ['Sources/UI/*']})
        self.assertEqual(ship['hooks'], [{'when': 'once per change', 'run': 'make ui-flows', 'exclusive': True},
                                         {'when': 'a task changes bindings', 'run': 'make bindings'}])
        self.assertEqual(ship['heavy'], 'make (ci|ui-smoke)( |$)|xcodebuild\\b')
        self.assertEqual(ship['env_error'], 'Timed out # not a comment|Authentication canceled')
        self.assertEqual(ship['parallel'], 2)
        self.assertEqual(ship['plugin'], '0.8.0')

    def test_ids_and_lists(self):
        self.assertEqual(lib.ids_in('R-004 až R-006, R-001', r'R-\d+'), ['R-001', 'R-004', 'R-005', 'R-006'])
        self.assertEqual(lib.split_list('`a-b`, c-d; poznámka, ďalšia'), ['a-b', 'c-d'])
        self.assertEqual(lib.split_list('–'), [])
        self.assertEqual(lib.doc_id('https://claude.ai/artifact/Nazov-JNpC3EqmgyoNKzyZsh15jB'), 'JNpC3EqmgyoNKzyZsh15jB')

    def test_tables_and_sections(self):
        t = lib.find_table(TRACKER, 'Change-id', 'Stav')
        self.assertEqual(len(t['rows']), 4)
        self.assertEqual(lib.cell(t, t['rows'][1], 'Change-id'), 'add-export')
        titles = [title for _, title, _, _ in lib.sections(ZADANIA)]
        self.assertEqual(titles, ['Zadania', 'Vlna 2', '`add-export`', '`add-themes`'])


class Snapshot(Project):
    def test_hook_stores_the_tab_and_replaces_the_output(self):
        rc, out, _ = self.hook('t-tracker', 'Tracker', TRACKER, rev=61)
        o = json.loads(out)['hookSpecificOutput']
        self.assertEqual(o['hookEventName'], 'PostToolUse')
        text = o['updatedMCPToolOutput'][0]['text']
        self.assertIn('rev 61', text)
        self.assertNotIn('bytes_b64', out)
        path = os.path.join(self.repo, '.git', 'groovio', 'doc', 't-tracker.md')
        self.assertEqual(slurp(path), TRACKER)
        rc, out, _ = run('doc-snapshot.py', 'status', '--json', '--repo', self.repo)
        self.assertEqual(json.loads(out)['tabs'][0]['rev'], 61)

    def test_another_doc_passes_through(self):
        rc, out, _ = self.hook('t-x', 'Other', 'x', doc='99999999-2222-3333-4444-555555555555')
        self.assertEqual((rc, out), (0, ''))
        self.assertFalse(os.path.exists(os.path.join(self.repo, '.git', 'groovio', 'doc')))

    def test_a_result_saved_to_a_file_is_read_from_it(self):
        big = os.path.join(self.tmp.name, 'result.txt')
        with open(big, 'w', encoding='utf-8') as f:
            f.write('<note/>\n' + json.dumps(export_result('Rozhodnutia', ROZHODNUTIA, rev=9)))
        rc, out, _ = self.hook('t-roz', 'Rozhodnutia', '', response=f'Error: result (88,941 characters) exceeds maximum allowed tokens. Output has been saved to {big}\nFormat: …')
        self.assertIn('rev 9', out)
        self.assertEqual(lib.read_tab(self.repo, 'Rozhodnutia'), ROZHODNUTIA)

    def test_parallel_hooks_lose_nothing(self):
        procs = []
        for i in range(8):
            event = {'cwd': self.repo, 'tool_input': {'container': {'id': DOC}, 'file': f't-{i}', 'format': 'markdown'},
                     'tool_response': [{'type': 'text', 'text': json.dumps(export_result(f'Tab{i}', f'# {i}\n'))}]}
            p = subprocess.Popen([sys.executable, '-I', os.path.join(S, 'doc-snapshot.py'), 'hook'], stdin=subprocess.PIPE,
                                 stdout=subprocess.DEVNULL, env=self.env, text=True)
            p.stdin.write(json.dumps(event))
            p.stdin.close()
            procs.append(p)
        for p in procs:
            p.wait()
        self.assertEqual(len(lib.snapshot_tabs(self.repo)), 8)

    def test_diff_since_mark(self):
        self.hook('t-tracker', 'Tracker', TRACKER)
        run('doc-snapshot.py', 'mark', '--repo', self.repo)
        self.assertIn('no change', run('doc-snapshot.py', 'diff', '--repo', self.repo)[1])
        self.hook('t-tracker', 'Tracker', TRACKER.replace('| návrh | – | – | 3 |', '| pozastavené | – | – | 3 |'), rev=6)
        out = run('doc-snapshot.py', 'diff', '--repo', self.repo)[1]
        self.assertIn('## Tracker', out)
        self.assertIn('+| `add-themes` | themes | R-007 | – | pozastavené', out)


class Stamp(Project):
    def test_stamp_updates_and_creates_the_state_file(self):
        self.snapshot()
        rc, out, err = run('doc-snapshot.py', 'stamp', '--rev', 'Tracker=9', '--pushed', 'HEAD', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        state = json.loads(slurp(self.repo, '.claude', 'doc-state.json'))
        self.assertEqual(state['tabs']['t-tracker'], {'name': 'Tracker', 'node': 'n-tracker', 'rev': 9})
        self.assertEqual(state['tabs']['t-mapa'], {'name': 'Mapa', 'rev': 5})
        self.assertEqual(state['schema'], 2)
        self.assertTrue(state['pushedCommit'] and state['pulledAt'])
        os.remove(os.path.join(self.repo, '.claude', 'doc-state.json'))
        run('doc-snapshot.py', 'stamp', '--repo', self.repo)
        state = json.loads(slurp(self.repo, '.claude', 'doc-state.json'))
        self.assertEqual(state['schema'], 2)  # the Inbox already has Typ: a new doc is on schema 2
        self.assertEqual(state['doc'], f'https://claude.ai/code/artifact/{DOC}')
        self.assertTrue(state['pushedCommit'])


class MirrorAndPack(Project):
    def setUp(self):
        super().setUp()
        self.snapshot()

    def mirror(self):
        rc, out, err = run('mirror.py', '--repo', self.repo, '--print')
        self.assertEqual(rc, 0, err)
        return json.loads(out)

    def test_changes(self):
        m = self.mirror()
        c = {x['id']: x for x in m['changes']}
        self.assertEqual(c['add-export']['r'], ['R-002', 'R-003'])
        self.assertEqual(c['add-export']['dependsOn'], ['add-base'])
        self.assertEqual(c['add-export']['boards'], ['Export.Dialog', 'Export, hotovo'])  # a title with a comma
        self.assertEqual(c['add-sync']['r'], ['R-004', 'R-005', 'R-006'])
        self.assertEqual(c['add-sync']['boards'], [])
        self.assertEqual(c['add-sync']['dependsOn'], ['add-base'])  # R-009 is not a change-id
        self.assertTrue(any('R-009' in w for w in m['warnings']))
        self.assertEqual(c['add-themes']['boards'], ['Settings.Themes'])
        self.assertEqual({k: v['brief'] for k, v in c.items()},
                         {'add-base': False, 'add-export': True, 'add-sync': False, 'add-themes': True})

    def test_boards_priorities_inbox(self):
        m = self.mirror()
        self.assertEqual(m['boards'], ['Export.Dialog', 'Export, hotovo'])  # Settings.Themes is not drawn
        self.assertEqual(m['priorities'], {'R-002': 'P0', 'R-004': 'P2', 'R-007': 'P1'})
        rows = {r['id']: r for r in m['inbox']}
        self.assertEqual(sorted(rows), ['IN-001', 'IN-003'])  # hotové is left out
        self.assertEqual(rows['IN-001']['changeIds'], ['add-sync'])  # through AD-03
        self.assertEqual(rows['IN-003']['type'], 'verify')  # schema 2: keys, not the doc's labels
        self.assertEqual(m['lang'], 'sk')  # no ship.lang: a project from before 1.0

    def test_router_reads_it(self):
        self.assertEqual(run('mirror.py', '--repo', self.repo)[0], 0)
        rc, out, _ = run('route.py', '--repo', self.repo, '--json')
        r = json.loads(out)
        self.assertEqual(r['buckets']['ready'], ['add-export'])
        self.assertEqual(r['buckets']['brief'], ['add-sync'])
        self.assertEqual(r['buckets']['design'], ['add-themes'])
        self.assertEqual(r['verify'], [['IN-003', ['add-base']]])
        text = run('route.py', '--repo', self.repo)[1]
        self.assertIn('Chýba zadanie: add-sync', text)
        self.assertIn('Na overenie:  IN-003', text)

    def test_no_tracker(self):
        os.remove(os.path.join(self.repo, '.git', 'groovio', 'doc', 't-tracker.md'))
        self.assertEqual(run('mirror.py', '--repo', self.repo)[0], 2)

    def test_pack(self):
        rc, out, err = run('pack.py', 'add-export', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertIn('AD-02 is only proposed', out)
        text = slurp(self.repo, '.claude', 'ship', 'add-export', 'brief.md')
        for part in ('## Tracker', '**Rozsah:** export do PDF', '### R-002 Export do PDF', '- [ ] Tlač z dialógu exportu',
                     '| AD-02 |', '**Prečo:** bez závislosti.', '| Export.Dialog | ExportDialog |', 'G7 Zaseknutie', 'ci_exclusive: true'):
            self.assertIn(part, text)
        self.assertNotIn('Tlač z menu', text)  # a criterion of another change
        self.assertNotIn('AD-03', text)

    def test_pack_without_a_brief(self):
        rc, out, _ = run('pack.py', 'add-sync', '--repo', self.repo, '--stdout')
        self.assertEqual(rc, 0)
        self.assertIn('warning: no brief', out)
        self.assertEqual(run('pack.py', 'nope', '--repo', self.repo)[0], 2)

    def test_doc_ops_cell(self):
        rc, out, _ = run('doc-ops.py', 'cell', 'Tracker', 'add-export', 'Stav=v práci', '--repo', self.repo)
        o = json.loads(out)
        self.assertEqual(o['ref'], {'object': 'node', 'id': 'n-tracker'})
        self.assertEqual(o['payload']['ops'], [{'op': 'replace', 'target': {'kind': 'cell', 'table': '<TABLE_ID>', 'row': 2, 'col': 4},
                                               'ifRev': 5, 'with': {'from': {'kind': 'inline', 'content': 'v práci'}, 'as': 'text'}}])
        self.assertIn('todo', o)
        rc, out, _ = run('doc-ops.py', 'cell', 'Tracker', 'add-export', 'Stav=v práci', '--table-id', 'abc.12', '--repo', self.repo)
        rc, out, _ = run('doc-ops.py', 'cell', 'Tracker', 'add-themes', 'Stav=v práci', 'Commit=abc', '--repo', self.repo)
        o = json.loads(out)
        self.assertNotIn('todo', o)  # the table id is remembered
        self.assertEqual([op['target'] for op in o['payload']['ops']],
                         [{'kind': 'cell', 'table': 'abc.12', 'row': 4, 'col': 4}, {'kind': 'cell', 'table': 'abc.12', 'row': 4, 'col': 5}])
        self.assertEqual(run('doc-ops.py', 'cell', 'Tracker', 'add-export', 'Stav=návrh', '--repo', self.repo)[0], 3)
        self.assertEqual(run('doc-ops.py', 'cell', 'Tracker', 'nope', 'Stav=x', '--repo', self.repo)[0], 2)

    def test_doc_ops_row(self):
        rc, out, _ = run('doc-ops.py', 'row', 'Mapa', 'Typ', 'ID=IN-004', 'Typ=overenie', 'Stav=nové', '--table-id', 't.1', '--repo', self.repo)
        op = json.loads(out)['payload']['ops'][0]
        cells = [c['content'][0]['content'][0]['text'] for c in op['source']['from']['content'][0]['content']]
        self.assertEqual(cells, ['IN-004', '–', 'overenie', '–', '–', 'nové', '–'])
        self.assertEqual(op['target'], {'kind': 'blocks', 'ids': ['t.1']})

    def test_preflight(self):
        run('mirror.py', '--repo', self.repo)
        rc, out, err = run('preflight.py', '--repo', self.repo, env=dict(self.env, GROOVIO_OPENSPEC='/usr/bin/true'))
        o = json.loads(out)
        self.assertEqual(o['ship']['ui']['run'], 'make ui-smoke')
        self.assertEqual(o['git']['onBase'], True)
        self.assertEqual(o['git']['archived'], 1)
        self.assertEqual(o['state']['tabs']['Tracker']['node'], 'n-tracker')
        self.assertIn('Tracker', o['snapshot'])
        self.assertEqual(o['mirror']['builtBy'], 'mirror.py')
        self.assertTrue(any('ci_task' in h for h in o['hints']))
        self.assertFalse(any('ship.ui' in h for h in o['hints']))
        self.assertEqual(o['stops'], [])
        self.assertIn('older than', o['openspec']['problem'])  # /usr/bin/true prints no version
        self.assertEqual((o['lang'], o['backend']), ('sk', 'claude-docs'))  # ship.plugin 0.8.0, no ship.lang
        self.assertEqual(o['vocab']['tabs']['briefs'], 'Zadania')
        self.assertEqual(o['vocab']['values']['tracker_state']['archived'], 'archivované')

    def test_preflight_workers(self):
        for cid, st in (('add-a', 'running'), ('add-b', 'proposed'), ('add-c', 'gate'), ('add-d', 'ready')):
            self.write(f'.claude/ship/{cid}/report.json', json.dumps({'change': cid, 'status': st}))
        rc, out, _ = run('preflight.py', '--repo', self.repo, env=dict(self.env, GROOVIO_OPENSPEC='/usr/bin/true'))
        self.assertEqual([(w['change'], w['status']) for w in json.loads(out)['workers']],
                         [('add-a', 'running'), ('add-b', 'proposed'), ('add-c', 'gate')])

    def test_preflight_old_schema_stops_all_but_the_push(self):
        path = os.path.join(self.repo, '.claude', 'doc-state.json')
        with open(path, encoding='utf-8') as f:
            state = json.load(f)
        state['schema'] = 1
        self.write('.claude/doc-state.json', json.dumps(state))
        env = dict(self.env, GROOVIO_OPENSPEC='/usr/bin/true')
        rc, out, _ = run('preflight.py', '--repo', self.repo, env=env)
        self.assertEqual(rc, 1)
        self.assertTrue(any(s.startswith('blocking: the product doc is on schema 1') for s in json.loads(out)['stops']))
        rc, out, _ = run('preflight.py', '--repo', self.repo, '--allow-old-schema', env=env)
        o = json.loads(out)
        self.assertEqual((rc, o['stops']), (0, []))
        self.assertTrue(any(s.startswith('blocking: the product doc is on schema 1') for s in o['outdated']))

    def test_preflight_stops(self):
        self.write('openspec/config.yaml', 'schema: spec-driven\nship:\n  base: main\n')
        rc, out, _ = run('preflight.py', '--repo', self.repo)
        self.assertEqual(rc, 1)
        self.assertTrue(any('branch, ci, doc_state' in s for s in json.loads(out)['stops']))


class ChangeCheck(Project):
    def setUp(self):
        super().setUp()
        self.snapshot()
        run('pack.py', 'add-export', '--repo', self.repo)
        git = ['git', '-C', self.repo]
        subprocess.run(git + ['switch', '-qc', 'change/add-export'], check=True)
        base = 'openspec/changes/add-export/'
        self.write(base + 'proposal.md', '# add-export\n\nR-002, R-003\n')
        self.write(base + 'tasks.md', '## 1. Export\n\n- [x] 1.1 PDF\n- [ ] 1.2 Názov\n')
        self.write(base + 'design.md', '# Design\n\nR-002 → Requirement: export; R-003 → none\n\n## Rozhodnutia agenta\n\n–\n\n## Measured values\n\n–\n')
        self.write(base + 'specs/export/spec.md', '## ADDED Requirements\n\n### Requirement: Export\n\n#### Scenario: PDF\n- **WHEN** x\n- **THEN** y\n')
        self.write('Sources/Core/Export.swift', 'let x = 1\n')
        subprocess.run(git + ['add', '-A'], check=True)
        subprocess.run(git + ['commit', '-qm', 'add-export: 1'], check=True)

    def check(self, *args):
        return run('change-check.py', 'add-export', '--repo', self.repo, '--no-validate', *args)

    def commit(self, msg='x'):
        subprocess.run(['git', '-C', self.repo, 'add', '-A'], check=True)
        subprocess.run(['git', '-C', self.repo, 'commit', '-qm', msg], check=True)

    def test_before_code(self):
        rc, out, _ = self.check()
        self.assertEqual(rc, 0, out)
        self.assertIn('review: required — visible: the Tracker row names boards', out)
        self.assertIn('verdict: pass', out)

    def test_missing_sections_and_mapping(self):
        self.write('openspec/changes/add-export/design.md', '# Design\n')
        self.write('openspec/changes/add-export/proposal.md', '# add-export\n\nR-002\n')
        rc, out, _ = self.check()
        self.assertEqual(rc, 1)
        self.assertIn('"## Rozhodnutia agenta"', out)
        self.assertIn('names requirements of the brief: R-003', out)

    def test_final_needs_tasks_evidence_and_review(self):
        rc, out, _ = self.check('--final')
        self.assertEqual(rc, 1)
        self.assertIn('unticked tasks: 1 of 2', out)
        self.assertIn('a visible change has no evidence: run `make ui-smoke`', out)
        self.assertIn('review.json is missing', out)

    def test_final_passes_with_evidence_and_review(self):
        base = 'openspec/changes/add-export/'
        self.write(base + 'tasks.md', '- [x] 1.1 PDF\n- [X] 1.2 Názov\n')
        self.write('out/ui/export.png', 'png')
        self.write(base + 'design.md', slurp(self.repo, base, 'design.md')
                   + '\n## Dôkazy\n\n- `out/ui/export.png`: dialóg exportu s tromi stranami, zhodný s boardom Export.Dialog\n')
        self.commit()
        head = subprocess.run(['git', '-C', self.repo, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        self.write('.claude/ship/add-export/review.json', json.dumps({'verdict': 'pass', 'head': head, 'findings': []}))
        rc, out, _ = self.check('--final')
        self.assertEqual(rc, 0, out)
        self.assertIn('review: done', out)
        self.assertIn('evidence: 1 shots', out)
        # code changed after the review: it must be looked at again
        self.write('Sources/Core/Export.swift', 'let x = 2\n')
        self.commit()
        rc, out, _ = self.check('--final')
        self.assertEqual(rc, 1)
        self.assertIn('the code changed after the review', out)

    def test_open_check_is_red_for_a_visible_change(self):
        base = 'openspec/changes/add-export/'
        self.write(base + 'design.md', slurp(self.repo, base, 'design.md')
                   + '\n## Open checks\n\n- G4 screenshots: not run, need a window\n')
        rc, out, _ = self.check('--final')
        self.assertIn('red: 1 lines say that something was not run', out)

    def test_safety_sensitive_change_needs_a_review(self):
        self.write('Tests/ExportTests.swift', '\n'.join(f'test{i}' for i in range(20)) + '\n')
        self.commit()
        subprocess.run(['git', '-C', self.repo, 'switch', '-q', 'main'], check=True)
        subprocess.run(['git', '-C', self.repo, 'merge', '-q', '--ff-only', 'change/add-export'], check=True)
        subprocess.run(['git', '-C', self.repo, 'switch', '-qc', 'change/add-export-2'], check=True)
        self.write('Tests/ExportTests.swift', 'test0\n')
        self.write('Sources/Core/KeychainStore.swift', 'x\n')
        self.commit()
        rc, out, _ = self.check('--not-visible')
        self.assertIn('review: required — safety: tests shrank (Tests/ExportTests.swift); sensitive files (Sources/Core/KeychainStore.swift)', out)

    def test_plain_change_needs_no_review(self):
        rc, out, _ = self.check('--not-visible')
        self.assertIn('review: optional', out)
        self.assertEqual(run('change-check.py', 'nope', '--repo', self.repo)[0], 2)


# ---- an English project whose product doc is a Markdown folder in the repo -------------------------

EN_TABS = {
    '00-Map.md': '''# Map

## Inbox

| ID | Date | Kind | Item | Refs | Status | Change-id |
| --- | --- | --- | --- | --- | --- | --- |
| IN-001 | 2026-11-02 | decision | Confirm AD-03 | AD-03 | new | – |
| IN-002 | 2026-11-02 | change | Export | R-002 | done | `add-export` |
| IN-003 | 2026-11-03 | verify | Check export on a device | R-002 | new | `add-base` |
''',
    '02-Requirements.md': '''# Requirements

## Overview

| ID | Requirement | Priority | Board | Status | Change-id |
| --- | --- | --- | --- | --- | --- |
| R-002 | Export | P0 | Export.Dialog | approved | `add-export` |
| R-004 | Sync | P2 | – | approved | – |
| R-007 | Themes | P1 | Settings.Themes | approved | – |

## P0

### R-002 Export to PDF

- [ ] The PDF has every page — `add-export`
''',
    '03.1-Decisions.md': '''# Decisions

| ID | Decision | Status | Supersedes | Date | Change-id |
| --- | --- | --- | --- | --- | --- |
| AD-02 | PDF through the system print | proposed | – | 2026-11-02 | `add-export` |
| AD-03 | Sync through iCloud | proposed | – | 2026-11-02 | `add-sync` |
''',
    '04-Design.md': '''# Design

## Principles

Native navigation.

## Screens

| Board | File | R | Route | Note |
| --- | --- | --- | --- | --- |
| Export.Dialog | ExportDialog | R-002 | /export | – |
| Settings.Themes | – | R-007 | /settings | not drawn |
''',
    '05.1-Protocol.md': '''# Protocol

## Gates

- **G1 Scope:** the brief cannot be met.
''',
    '05.2-Tracker.md': '''# Tracker

| Change-id | Capability | R | Depends on | Status | Commit | Date | Wave | Boards |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `add-base` | base | R-001 | – | archived | abc1234 | 2026-11-01 | 1 | – |
| `add-export` | export | R-002 | `add-base` | proposed | – | – | 2 | Export.Dialog |
| `add-sync` | sync | R-004 to R-006 | `add-base` | proposed | – | – | 2 | no board |
| `add-themes` | themes | R-007 | – | proposed | – | – | 3 | Settings.Themes |
| `add-later` | later | R-008 | – | paused | – | – | 4 | – |
''',
    '05.3-Briefs.md': '''# Briefs

### `add-export`

**Scope:** export to PDF (AD-02). **Out of scope:** printing. **Done when:** the PDF has every page. **Verification:** V2.

### `add-themes`

**Scope:** a dark theme.
''',
}


class MarkdownEnglish(unittest.TestCase):
    """`ship.lang: en` and `Product doc: product/`: no connector, no snapshot, the files are the doc."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.realpath(os.path.join(self.tmp.name, 'proj'))
        os.makedirs(os.path.join(self.repo, 'openspec', 'changes', 'archive', '2026-11-01-add-base'))
        git = ['git', '-C', self.repo]
        subprocess.run(['git', 'init', '-q', '-b', 'main', self.repo], check=True)
        subprocess.run(git + ['config', 'user.email', 't@example.com'], check=True)
        subprocess.run(git + ['config', 'user.name', 'T'], check=True)
        self.write('CLAUDE.md', '# P\n\nProduct doc: product/\n')
        self.write('openspec/config.yaml', 'schema: spec-driven\ncontext: |\n  Stack: web.\nship:\n  base: main\n'
                   '  branch: change/<change-id>\n  doc_state: .claude/doc-state.json\n  ci: make ci\n  lang: en\n'
                   '  plugin: 1.0.0\nrules:\n  proposal:\n    - Keep it short\n')
        for name, body in EN_TABS.items():
            self.write('product/' + name, body)
        self.write('product/README.md', '# Product doc\n')
        self.write('openspec/changes/archive/2026-11-01-add-base/.keep', '')
        subprocess.run(git + ['add', '-A'], check=True)
        subprocess.run(git + ['commit', '-qm', 'base'], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def test_tabs_are_the_files(self):
        tabs = lib.snapshot_tabs(self.repo)
        self.assertEqual(sorted(tabs), ['Briefs', 'Decisions', 'Design', 'Map', 'Protocol', 'Requirements', 'Tracker'])
        self.assertEqual(tabs['Tracker']['id'], os.path.join('product', '05.2-Tracker.md'))

    def test_mirror_in_keys(self):
        rc, out, err = run('mirror.py', '--repo', self.repo, '--print')
        self.assertEqual(rc, 0, err)
        m = json.loads(out)
        self.assertEqual(m['lang'], 'en')
        states = {c['id']: c['state'] for c in m['changes']}
        self.assertEqual(states, {'add-base': 'archived', 'add-export': 'proposed', 'add-sync': 'proposed',
                                  'add-themes': 'proposed', 'add-later': 'paused'})
        sync = next(c for c in m['changes'] if c['id'] == 'add-sync')
        self.assertEqual((sync['r'], sync['boards'], sync['brief']), (['R-004', 'R-005', 'R-006'], [], False))
        self.assertEqual(m['boards'], ['Export.Dialog'])
        self.assertEqual({r['id']: r['type'] for r in m['inbox']}, {'IN-001': 'decision', 'IN-003': 'verify'})
        self.assertIn('add-sync', next(r for r in m['inbox'] if r['id'] == 'IN-001')['changeIds'])  # through AD-03

    def test_router_speaks_english(self):
        self.assertEqual(run('mirror.py', '--repo', self.repo)[0], 0)
        text = run('route.py', '--repo', self.repo)[1]
        self.assertIn('Ready (1): add-export (P0)', text)
        self.assertIn('No brief:     add-sync — Delivery › Briefs has no brief for it', text)
        self.assertIn('Waiting on design: add-themes → Settings.Themes', text)
        self.assertIn('Paused:       add-later (paused)', text)
        self.assertIn('To verify:    IN-003 → add-base (/verify)', text)

    def test_pack(self):
        rc, out, err = run('pack.py', 'add-export', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertIn('warning: AD-02 is only proposed', out)
        self.assertNotIn('the brief has no', out)
        brief = slurp(self.repo, '.claude', 'ship', 'add-export', 'brief.md')
        self.assertIn('## Brief (Delivery › Briefs)', brief)
        self.assertIn('G1 Scope', brief)

    def test_doc_ops_writes_the_file(self):
        rc, out, err = run('doc-ops.py', 'cell', 'tracker', 'add-export', 'state=in progress', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertTrue(json.loads(out)['applied'])
        self.assertIn('| `add-export` | export | R-002 | `add-base` | in progress |', slurp(self.repo, 'product', '05.2-Tracker.md'))
        rc, out, err = run('doc-ops.py', 'row', 'Map', 'ID', 'ID=IN-004', 'Kind=change', 'Item=Dark icons', 'Status=new',
                           '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertIn('| IN-004 | – | change | Dark icons | – | new | – |\n', slurp(self.repo, 'product', '00-Map.md'))
        self.assertEqual(run('doc-ops.py', 'cell', 'tracker', 'add-export', 'state=in progress', '--repo', self.repo)[0], 3)

    def test_doc_ops_top_row(self):
        self.write('product/08-Journal.md', '# Journal\n\n## Releases\n\n| Build | Date | Changes | Fixes | Note |\n'
                                            '| --- | --- | --- | --- | --- |\n| 1 | 2026-11-01 | add-base | – | – |\n')
        rc, _, err = run('doc-ops.py', 'row', 'journal', 'build', 'build=2', 'date=2026-11-30', '--top', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertIn('| --- | --- | --- | --- | --- |\n| 2 | 2026-11-30 | – | – | – |\n| 1 |', slurp(self.repo, 'product', '08-Journal.md'))

    def test_language_guess(self):
        self.assertEqual(run('language.py', 'guess', '--repo', self.repo)[1].split()[0], 'en')

    def test_preflight(self):
        rc, out, _ = run('preflight.py', '--repo', self.repo, env=dict(os.environ, GROOVIO_OPENSPEC='/usr/bin/true'))
        o = json.loads(out)
        self.assertEqual((o['lang'], o['backend'], o['stops']), ('en', 'markdown', []))
        self.assertEqual(o['vocab']['tabs']['briefs'], 'Briefs')

    def test_want_needs_no_export(self):
        out = run('doc-snapshot.py', 'want', '--repo', self.repo)[1]
        self.assertIn('nothing to export (Markdown doc)', out)


class Init(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.realpath(os.path.join(self.tmp.name, 'app'))
        subprocess.run(['git', 'init', '-q', '-b', 'main', self.repo], check=True)
        for rel, text in (('Makefile', 'ci:\n\tnpm test\ntest-fast:\n\tx\nui-smoke:\n\tx\ndeploy:\n\tx\nlint:\n\tx\n'),
                          ('package.json', '{"scripts": {"test": "vitest run", "test:e2e": "playwright test"}}')):
            with open(os.path.join(self.repo, rel), 'w', encoding='utf-8') as f:
                f.write(text)

    def tearDown(self):
        self.tmp.cleanup()

    def test_detect(self):
        rc, out, err = run('init.py', 'detect', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        o = json.loads(out)
        self.assertEqual(o['stack'], ['make', 'node'])
        s = o['ship']
        self.assertEqual((s['base'], s['ci'], s['ci_task'], s['ui'], s['release']),
                         ('main', 'make ci', 'make test-fast', {'run': 'make ui-smoke'}, {'run': 'make deploy'}))
        self.assertIn('en', o['languages'])

    def test_not_a_git_repository(self):
        plain = os.path.join(self.tmp.name, 'plain')
        os.makedirs(plain)
        rc, _, err = run('init.py', 'detect', '--repo', plain, env=dict(os.environ, GIT_CEILING_DIRECTORIES=self.tmp.name))
        self.assertEqual(rc, 1)
        self.assertIn('not a git repository', err)

    def test_apply_markdown_in_slovak(self):
        rc, out, err = run('init.py', 'apply', '--repo', self.repo, '--lang', 'sk', '--doc', 'product/',
                           '--set', 'ui.screenshots=out/ui', '--set', 'parallel=3')
        self.assertEqual(rc, 0, err)
        ship = lib.ship(self.repo)
        self.assertEqual((ship['lang'], ship['parallel'], ship['ui']), ('sk', 3, {'run': 'make ui-smoke', 'screenshots': 'out/ui'}))
        self.assertIn('Product doc: product/', slurp(self.repo, 'CLAUDE.md'))
        self.assertIn('.claude/worktrees/', slurp(self.repo, '.gitignore'))
        self.assertEqual(sorted(lib.snapshot_tabs(self.repo))[:3], ['Architektúra', 'Delivery', 'Denník'])
        self.assertIn('| Change-id | Capability | R | Závisí od | Stav |', slurp(self.repo, 'product', '05.2-Tracker.md'))
        o = json.loads(run('preflight.py', '--repo', self.repo, env=dict(os.environ, GROOVIO_OPENSPEC='/usr/bin/true'))[1])
        self.assertEqual((o['lang'], o['backend'], o['stops']), ('sk', 'markdown', []))
        rc, out, err = run('mirror.py', '--repo', self.repo, '--print')
        self.assertEqual((rc, json.loads(out)['changes']), (0, []))
        self.assertEqual(run('init.py', 'apply', '--repo', self.repo, '--lang', 'sk', '--doc', 'product/')[0], 1)

    def test_unknown_language_needs_a_project_locale(self):
        rc, _, err = run('init.py', 'apply', '--repo', self.repo, '--lang', 'de', '--doc', 'product/')
        self.assertEqual(rc, 1)
        self.assertIn('language.py template de', err)
        os.makedirs(os.path.join(self.repo, '.claude'))
        de = json.loads(run('language.py', 'template', 'de')[1])
        de['tabs']['tracker'] = 'Verlauf'
        with open(os.path.join(self.repo, '.claude', 'groovio-locale.json'), 'w', encoding='utf-8') as f:
            json.dump(de, f)
        rc, out, err = run('init.py', 'apply', '--repo', self.repo, '--lang', 'de', '--doc', 'docs/product/')
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.exists(os.path.join(self.repo, 'docs', 'product', '05.2-Verlauf.md')))


class QuickStart(Init):
    """The README's first run as the skills call the scripts: init, commit, stamp, capture, route, pack."""

    def git(self, *args):
        return subprocess.run(['git', '-C', self.repo, *args], capture_output=True, text=True, check=True).stdout

    def test_first_run(self):
        self.git('config', 'user.email', 't@example.com')
        self.git('config', 'user.name', 'T')
        rc, _, err = run('init.py', 'apply', '--repo', self.repo, '--lang', 'en', '--doc', 'product/')
        self.assertEqual(rc, 0, err)
        self.git('add', '-A')
        self.git('commit', '-qm', 'chore: groovio-delivery (init)')
        rc, _, err = run('doc-snapshot.py', 'stamp', '--pushed', 'HEAD', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        # stamp rewrites the state file; the init skill commits it alone (a state-file-only commit is a sync
        # commit), or the first /ship-wave stops on a dirty checkout.
        self.assertEqual(self.git('status', '--porcelain').split(), ['M', '.claude/doc-state.json'])
        self.git('commit', '-qm', 'chore: doc-push', '--', '.claude/doc-state.json')
        self.assertEqual(self.git('status', '--porcelain'), '')
        # Capture a feature: a requirement-less Tracker row and an Inbox row, then route and pack it.
        for args in (('row', 'tracker', 'change_id', 'change_id=`add-export`', 'capability=export', 'state=proposed'),
                     ('row', 'map', 'id', 'id=IN-001', 'kind=change', 'text=Export to PDF', 'state=new',
                      'change_id=`add-export`')):
            rc, out, err = run('doc-ops.py', *args, '--repo', self.repo)
            self.assertEqual(rc, 0, err)
        self.assertEqual(run('mirror.py', '--repo', self.repo)[0], 0)
        text = run('route.py', '--repo', self.repo)[1]
        self.assertIn('No brief:     add-export', text)
        rc, out, err = run('pack.py', 'add-export', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertIn('warning: no brief', out)
        o = json.loads(run('preflight.py', '--repo', self.repo, env=dict(os.environ, GROOVIO_OPENSPEC='/usr/bin/true'))[1])
        self.assertEqual((o['stops'], o['state']['unsynced']), ([], 0))


class Languages(unittest.TestCase):
    def test_plugin_locales_pass_the_check(self):
        rc, out, _ = run('language.py', 'check')
        self.assertEqual(rc, 0, out)

    def test_a_broken_translation_fails(self):
        with tempfile.TemporaryDirectory() as d:
            en = json.loads(slurp(ROOT, 'locale', 'en.json'))
            en['lang'] = 'de'
            en['ui']['route.ready'] = 'Bereit: {items}'  # {n} lost
            en['values']['tracker_state']['archived'] = 'proposed'  # two keys, one form
            path = os.path.join(d, 'de.json')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(en, f)
            rc, out, _ = run('language.py', 'check', path)
            self.assertEqual(rc, 1)
            self.assertIn('placeholders', out)
            self.assertIn('is a form of both', out)

    def test_project_locale_overrides(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['git', 'init', '-q', d], check=True)
            os.makedirs(os.path.join(d, 'openspec'))
            os.makedirs(os.path.join(d, '.claude'))
            with open(os.path.join(d, 'openspec', 'config.yaml'), 'w', encoding='utf-8') as f:
                f.write('ship:\n  base: main\n  lang: de\n')
            with open(os.path.join(d, '.claude', 'groovio-locale.json'), 'w', encoding='utf-8') as f:
                json.dump({'lang': 'de', 'tabs': {'briefs': 'Aufträge'}}, f)
            v = lib.vocab(d)
            self.assertEqual((v.lang, v.tab('briefs'), v.tab('tracker')), ('de', 'Aufträge', 'Tracker'))

    def test_legacy_projects_stay_slovak(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['git', 'init', '-q', d], check=True)
            os.makedirs(os.path.join(d, 'openspec'))
            for conf, want in (('  plugin: 0.9.2\n', 'sk'), ('  plugin: 1.0.0\n', 'en'), ('', 'en'),
                               ('  plugin: 0.9.2\n  lang: en\n', 'en')):
                with open(os.path.join(d, 'openspec', 'config.yaml'), 'w', encoding='utf-8') as f:
                    f.write('ship:\n  base: main\n' + conf)
                self.assertEqual(lib.project_lang(d), want, conf)


if __name__ == '__main__':
    unittest.main()
