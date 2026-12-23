"""Tests for the doc snapshot and what reads it: doc-snapshot.py, mirror.py, pack.py, doc-ops.py,
preflight.py, change-check.py and groovio_lib.py. Run: python3 -I tests/test_doc_scripts.py"""
import base64
import http.client
import importlib.util
import json
import os
import re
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


class TitledExports(Project):
    """Since 2026-12-22 the connector names an export `<doc title> – <tab name>.md`."""
    T = 'app.dev – '

    def state(self, **tabs):
        self.write('.claude/doc-state.json', json.dumps(
            {'schema': 2, 'tabs': {k.replace('_', '-'): {'name': n, 'rev': 1} for k, n in tabs.items()}}))

    def names(self):
        return {e['id']: n for n, e in lib.snapshot_tabs(self.repo).items()}

    def meta(self, tab_id):
        return json.loads(slurp(self.repo, '.git', 'groovio', 'doc', tab_id + '.meta.json'))

    def stamped(self):
        rc, _, err = run('doc-snapshot.py', 'stamp', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        return {k: t['name'] for k, t in json.loads(slurp(self.repo, '.claude', 'doc-state.json'))['tabs'].items()}

    def test_with_and_without_the_title_the_name_is_the_same(self):
        for name in ('Tracker', self.T + 'Tracker'):
            rc, out, _ = self.hook('t-tracker', name, TRACKER)
            self.assertIn('Tab \\"Tracker\\" rev 5', out)
            self.assertEqual(self.meta('t-tracker')['name'], 'Tracker')
            self.assertEqual(self.stamped(), {'t-tracker': 'Tracker'})

    def test_a_tab_not_in_the_state_file(self):
        self.hook('t-diz', self.T + 'Dizajn', DIZAJN)            # a label of the project's language
        self.hook('t-copy', self.T + 'Copy', '# Copy\n')         # no label: the title is known from the other tab
        self.assertEqual(self.names(), {'t-diz': 'Dizajn', 't-copy': 'Copy'})
        self.assertEqual(self.stamped(), {'t-tracker': 'Tracker', 't-diz': 'Dizajn', 't-copy': 'Copy'})

    def test_order_of_exports_does_not_matter(self):
        self.hook('t-copy', self.T + 'Copy', '# Copy\n')         # nothing tells the title yet
        self.assertEqual(self.names(), {'t-copy': self.T + 'Copy'})
        self.hook('t-tracker', self.T + 'Tracker', TRACKER)
        self.assertEqual(self.names(), {'t-copy': 'Copy', 't-tracker': 'Tracker'})

    def test_a_tab_whose_own_name_has_the_separator(self):
        self.state(t_tracker='Tracker', t_old='Nápady – Tracker')
        for title in ('', self.T):
            self.hook('t-old', title + 'Nápady – Tracker', '# N\n')
            self.hook('t-new', title + 'Trh – Copy', '# T\n')
            self.hook('t-tracker', title + 'Tracker', TRACKER)
            want = {'t-old': 'Nápady – Tracker', 't-new': 'Trh – Copy', 't-tracker': 'Tracker'}
            self.assertEqual(self.names(), want)
            self.assertEqual(self.stamped(), want)

    def test_a_renamed_tab(self):
        self.state(t_tracker='Tracker', t_mapa='Mapa', t_diz='Dizajn', t_copy='Copy')
        self.hook('t-tracker', self.T + 'Tracker', TRACKER)
        self.hook('t-mapa', self.T + 'Mapa', MAPA)
        self.hook('t-copy', self.T + 'Texty', '# Texty\n')
        self.hook('t-diz', self.T + 'Nový – Dizajn', DIZAJN)     # ends with the old name
        want = {'t-tracker': 'Tracker', 't-mapa': 'Mapa', 't-copy': 'Texty', 't-diz': 'Nový – Dizajn'}
        self.assertEqual(self.names(), want)
        self.assertEqual(self.stamped(), want)

    def test_a_renamed_doc(self):
        self.state(t_tracker='Tracker', t_copy='Copy')
        self.hook('t-tracker', self.T + 'Tracker', TRACKER)
        self.hook('t-copy', 'Nová – app – Copy', '# Copy\n')
        self.assertEqual(self.names(), {'t-tracker': 'Tracker', 't-copy': 'Copy'})

    def test_bad_names_already_stored_heal(self):
        self.snapshot()
        for tab_id in ('t-diz', 't-mapa'):                       # as 1.1.1 wrote them
            m = self.meta(tab_id)
            self.write(f'.git/groovio/doc/{tab_id}.meta.json', json.dumps(dict(m, name=self.T + m['name'])))
        self.state(t_tracker='Tracker', t_diz=self.T + 'Dizajn', t_copy=self.T + 'Copy')  # t-copy: not in the snapshot
        self.assertEqual((self.names()['t-diz'], self.names()['t-mapa']), ('Dizajn', 'Mapa'))
        rc, out, _ = run('preflight.py', '--repo', self.repo, env=dict(self.env, GROOVIO_OPENSPEC='/usr/bin/true'))
        self.assertEqual(sorted(json.loads(out)['state']['tabs']), ['Copy', 'Dizajn', 'Tracker'])
        state = self.stamped()
        self.assertEqual((state['t-diz'], state['t-mapa'], state['t-copy']), ('Dizajn', 'Mapa', 'Copy'))
        self.hook('t-diz', self.T + 'Dizajn', DIZAJN, rev=6)
        self.assertEqual(self.meta('t-diz')['name'], 'Dizajn')

    def test_want_finds_the_id_behind_a_bad_name_in_the_state_file(self):
        self.state(t_diz=self.T + 'Dizajn')
        out = run('doc-snapshot.py', 'want', '--json', '--repo', self.repo)[1]
        self.assertEqual({r['name']: r['id'] for r in json.loads(out)}['Dizajn'], 't-diz')

    def test_ingest_stores_under_the_tab_id_of_the_result(self):
        result = export_result(self.T + 'Dizajn', DIZAJN)
        result['data']['tab'] = 't-diz'
        rc, out, err = run('doc-snapshot.py', 'ingest', '--repo', self.repo, stdin=json.dumps(result))
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.names(), {'t-diz': 'Dizajn'})

    def test_the_scripts_find_the_tabs(self):
        plain = self.hook
        self.hook = lambda tab_id, name, body: plain(tab_id, self.T + name, body)
        self.snapshot()
        rc, out, err = run('mirror.py', '--repo', self.repo, '--print')
        self.assertEqual(rc, 0, err)
        self.assertEqual(len(json.loads(out)['changes']), 4)
        rc, out, err = run('pack.py', 'add-export', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        rc, out, err = run('doc-ops.py', 'row', 'design', 'board', 'board=Export.New', '--repo', self.repo)
        self.assertEqual(rc, 0, err)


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

    def test_unknown_labels_are_named(self):
        self.assertFalse([w for w in self.mirror()['warnings'] if 'state' in w or 'kind' in w])
        self.hook('t-tracker', 'Tracker', TRACKER.replace('| návrh | – | – | 3 |', '| odložené do v2 | – | – | 3 |'), rev=6)
        self.hook('t-mapa', 'Mapa', MAPA.replace('| overenie | Over export', '| hocičo | Over export')
                  .replace('| AD-03 | nové |', '| AD-03 | čaká |'), rev=6)
        text = '\n'.join(self.mirror()['warnings'])
        self.assertIn('add-themes: "Stav" is "odložené do v2", which is not a Tracker state', text)
        self.assertIn('IN-001: "Stav" is "čaká", which is not an Inbox state', text)
        self.assertIn('IN-003: "Typ" is "hocičo", which is not an Inbox kind', text)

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
        self.assertNotIn('backendRules', o)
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

    def test_review_notes_outlive_the_pack(self):
        path = ('openspec', 'changes', 'add-export', 'design.md')
        before = slurp(self.repo, *path)
        self.assertIn('nothing written', self.check('--notes')[1])
        note = lambda what, **kw: dict({'severity': 'note', 'where': 'a.swift:1', 'what': what}, **kw)
        self.write('.claude/ship/add-export/review.json', json.dumps({'verdict': 'pass', 'findings': [
            note('test not run on a slow\nmachine', user=False), note('the board has two buttons, the app one', user=True),
            note('an older reviewer says no flag'), {'severity': 'blocker', 'what': 'fixed'}]}))
        rc, out, err = self.check('--notes')
        self.assertEqual(rc, 0, err)
        self.assertIn('notes: 3 written to design.md, 2 for the user', out)
        want = (before + '\n## Poznámky recenzie\n\n- user · a.swift:1 · the board has two buttons, the app one\n'
                '- user · a.swift:1 · an older reviewer says no flag\n- a.swift:1 · test not run on a slow machine\n')
        self.assertEqual(slurp(self.repo, *path), want)
        self.check('--notes')
        self.assertEqual(slurp(self.repo, *path), want)              # written once, replaced after a second pass
        self.assertNotIn('something was not run', self.check('--final')[1])   # a note is not the builder's claim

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

    def test_doc_ops_column(self):
        rc, out, err = run('doc-ops.py', 'column', 'tracker', 'change_id', 'model', 'forecast', 'actual', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertEqual(json.loads(out)['added'], ['Model', 'Forecast', 'Actual'])
        t = slurp(self.repo, 'product', '05.2-Tracker.md')
        self.assertIn('| Wave | Boards | Model | Forecast | Actual |\n| --- | --- | --- | --- | --- | --- | --- | --- | --- '
                      '| --- | --- | --- |\n| `add-base` | base | R-001 | – | archived | abc1234 | 2026-11-01 | 1 | – | – | – | – |', t)
        self.assertEqual(run('doc-ops.py', 'column', 'tracker', 'change_id', 'forecast', '--repo', self.repo)[0], 3)
        rc, out, err = run('doc-ops.py', 'cell', 'tracker', 'add-export', 'forecast=$3.00', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        m = json.loads(run('mirror.py', '--repo', self.repo, '--print')[1])
        self.assertEqual(next(c for c in m['changes'] if c['id'] == 'add-export')['forecast'], '$3.00')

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
        self.assertTrue(o['backendRules'].endswith('doc-sync/references/markdown-doc.md'))
        self.assertTrue(os.path.isfile(o['backendRules']))
        self.assertEqual(o['vocab']['tabs']['briefs'], 'Briefs')

    def test_want_needs_no_export(self):
        out = run('doc-snapshot.py', 'want', '--repo', self.repo)[1]
        self.assertIn('nothing to export (Markdown doc)', out)


def cost_md(size, model, usd, tok_m, visible=False, forecast=2.5, category='–', reason='–'):
    vis = ' · visible' if visible else ''
    return (f'# Design\n\n## Agent decisions\n\nnone\n\n## Cost\n\n- forecast: {size} · {model}{vis} · ${forecast:.2f} · '
            f'9.8M tok (priors)\n- actual: ${usd:.2f} · {tok_m:.1f}M tok · wave · {model}×2 · workers 2 · reviewers 0 · '
            f'calls 99 · end ctx 120k\n- variance: +0 % (ok)\n- category: {category}\n- reason: {reason}\n')


class Forecast(unittest.TestCase):
    """forecast.py on the English Markdown project: estimate, the model router, freeze, actual, calibrate."""

    setUp = MarkdownEnglish.setUp
    tearDown = MarkdownEnglish.tearDown
    write = MarkdownEnglish.write

    def env(self):
        # HOME without installed_plugins.json: nothing is pooled from the machine's real projects
        return dict(os.environ, HOME=self.tmp.name, CLAUDE_PROJECT_DIR=self.repo)

    def fc(self, *args, cwd=None):
        return run('forecast.py', *args, cwd=cwd, env=self.env())

    def test_priors_size_and_router(self):
        rc, out, err = self.fc('estimate', 'add-export', '--json', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        o = json.loads(out)
        e = o['changes'][0]
        self.assertEqual((e['size'], e['model'], e['modelReason'], e['visible'], e['source']),
                         ('M', 'sonnet', 'default', True, 'priors'))
        self.assertAlmostEqual(e['usd'], 2.88)                      # 2.4 × 1.2 (visible)
        self.assertIn('no size line', o['warnings'][0])
        self.write('product/05.3-Briefs.md', EN_TABS['05.3-Briefs.md'].replace(
            '**Verification:** V2.', '**Verification:** V2. **Size:** S (protocol) — a new file header.'))
        e = json.loads(self.fc('estimate', 'add-export', '--json', '--repo', self.repo)[1])['changes'][0]
        self.assertEqual((e['size'], e['tag'], e['model'], e['modelReason']), ('S', 'protocol', 'opus', 'protocol'))
        self.assertAlmostEqual(e['usd'], 5.04)                      # 1.4 × 3 × 1.2
        self.assertEqual(self.fc('model', 'add-export', '--repo', self.repo)[1].strip(), 'opus (protocol)')

    def test_reason_only_beyond_double_or_half(self):
        spec = importlib.util.spec_from_file_location('forecast', os.path.join(ROOT, 'scripts', 'forecast.py'))
        f = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(f)
        limit = f.threshold({})
        self.assertEqual([f.beyond(x, 2.0, limit) for x in (0.9, 1.0, 2.8, 4.0, 4.1)], ['under', 'ok', 'ok', 'ok', 'over'])
        self.assertEqual(f.beyond(2.8, 2.0, f.threshold({'forecast': {'variance': 30}})), 'over')  # the key still rules
        self.assertEqual(f.threshold({'forecast': {'variance': 'x'}}), limit)

    def test_user_model_column_and_mirror(self):
        self.write('product/05.2-Tracker.md', '''# Tracker

| Change-id | Capability | R | Depends on | Status | Commit | Date | Wave | Boards | Model | Forecast | Actual |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `add-export` | export | R-002 | – | proposed | – | – | 2 | Export.Dialog | – | $3.00 | – |
| `add-sync` | sync | R-004 | – | proposed | – | – | 2 | no board | opus | – | – |
| `spike-cache` | cache | R-009 | `add-sync` | proposed | – | – | 3 | – | – | – | – |
''')
        m = json.loads(run('mirror.py', '--repo', self.repo, '--print')[1])
        by = {c['id']: c for c in m['changes']}
        self.assertEqual((by['add-sync'].get('model'), by['add-export'].get('forecast')), ('opus', '$3.00'))
        self.assertNotIn('actual', by['add-export'])
        self.assertEqual(self.fc('model', 'add-sync', '--repo', self.repo)[1].strip(), 'opus (user)')
        self.assertEqual(self.fc('model', 'spike-cache', '--repo', self.repo)[1].strip(), 'opus (spike)')
        rc, out, err = self.fc('estimate', '--all', '--parallel', '2', '--json', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        t = json.loads(out)['totals']
        self.assertEqual((t['changes'], t['rounds'], t['criticalPath']), (3, 2, ['add-sync', 'spike-cache']))
        self.assertAlmostEqual(t['usd'], 2.88 + 7.2 + 7.2)          # export visible; sync and spike on opus

    def test_cells_of_an_archived_change_agree(self):
        # planned for a sonnet wave, built inline on opus: the row must not keep the planned forecast
        self.write('product/05.2-Tracker.md', '''# Tracker

| Change-id | Capability | R | Depends on | Status | Commit | Date | Wave | Boards | Model | Forecast | Actual |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `add-export` | export | R-002 | – | archived | – | – | 2 | – | – | S · sonnet · $2.22 | – |
''')
        self.write('openspec/changes/archive/2026-12-21-add-export/design.md', '''# Design

## Cost

- forecast: S (format) · opus · inline · visible · $5.76 · 13.8M tok (priors)
- actual: $4.97 · 10.8M tok · inline · opus×1 · workers 0 · reviewers 1 · calls 62 · end ctx 90k
- variance: -14 % (ok)
- category: gate
- reason: One gate.
''')
        rc, out, err = self.fc('cells', 'add-export', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "add-export model='opus' forecast='S (format) · opus · inline · $5.76' "
                                      "actual='$4.97 (-14 %, gate)'")
        c = json.loads(self.fc('cells', '--all', '--json', '--repo', self.repo)[1])['add-export']
        rc, out, err = run('doc-ops.py', '--repo', self.repo, 'cell', 'tracker', 'add-export',
                           *(f'{k}={v}' for k, v in c.items()), env=self.env())
        self.assertEqual(rc, 0, out + err)
        self.assertIn('| opus | S (format) · opus · inline · $5.76 | $4.97 (-14 %, gate) |',
                      slurp(os.path.join(self.repo, 'product', '05.2-Tracker.md')))
        self.assertEqual(self.fc('cells', 'add-sync', '--repo', self.repo)[0], 2)   # nothing archived under that id

    def test_freeze_is_never_rewritten(self):
        rc, out, err = self.fc('estimate', 'add-export', '--freeze', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        path = os.path.join(self.repo, '.claude', 'ship', 'add-export', 'forecast.json')
        first = json.loads(slurp(path))
        self.assertEqual(first['size'], 'M')
        self.write('product/05.3-Briefs.md', EN_TABS['05.3-Briefs.md'].replace('**Verification:** V2.',
                                                                               '**Verification:** V2. **Size:** L'))
        out = self.fc('estimate', 'add-export', '--freeze', '--repo', self.repo)[1]
        self.assertIn('already frozen', out)
        self.assertEqual(json.loads(slurp(path)), first)

    def test_actual_writes_cost_and_calibrate_reads_it(self):
        git = ['git', '-C', self.repo]
        subprocess.run(git + ['commit', '-q', '--allow-empty', '-m', 'chore: doc-pull add-export'], check=True)
        subprocess.run(git + ['switch', '-qc', 'change/add-export'], check=True)
        self.write('openspec/changes/add-export/design.md', '# Design\n\n## Agent decisions\n\nnone\n')
        self.write('openspec/changes/add-export/tasks.md', '- [x] 1.1 export\n- [x] 1.2 name\n')
        subprocess.run(git + ['add', '-A'], check=True)
        subprocess.run(git + ['commit', '-qm', 'add-export: propose'], check=True)
        # built inline in an opus session: the session's model, the inline mode
        self.assertEqual(self.fc('estimate', 'add-export', '--freeze', '--inline', 'claude-opus-5-5', '--repo', self.repo)[0], 0)
        # one inline opus session that names the change, after the claim; Claude Code's price $27
        enc = ''.join(c if c.isalnum() else '-' for c in self.repo)
        pdir = os.path.join(self.tmp.name, 'projects')
        os.makedirs(os.path.join(pdir, enc))
        now = __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        with open(os.path.join(pdir, enc, 's.jsonl'), 'w', encoding='utf-8') as f:
            f.write(json.dumps({'type': 'user', 'timestamp': now, 'message': {'content': '/ship-change add-export'}}) + '\n')
            f.write(json.dumps({'type': 'assistant', 'timestamp': now, 'requestId': 'r1', 'message': {
                'id': 'm1', 'model': 'claude-opus-5-5', 'usage': {'input_tokens': 1000, 'output_tokens': 10}}}) + '\n')
            f.write(json.dumps({'type': 'cost-state', 'totalCostUSD': 27.0}) + '\n')
        args = ('actual', 'add-export', '--projects-dir', pdir)
        rc, out, err = self.fc(*args, '--write', cwd=self.repo)
        self.assertEqual(rc, 1, out + err)                          # +212 %: needs a category and a reason
        self.assertIn('$27.00 is outside $4.32–17.28', err)         # half to double of the forecast
        self.assertIn('- range: $4.75–13.82 (above)', out)
        self.assertIn('- forecast: M · opus · inline · visible · $8.64', out)
        self.assertIn('- variance: +212 % (over)', out)
        self.assertIn('tasks: 2/2 (planned 2 at propose)', out)
        self.assertEqual(self.fc(*args, '--category', 'luck', '--reason', 'x', '--write', cwd=self.repo)[0], 1)
        rc, out, err = self.fc(*args, '--category', 'rework', '--reason', 'Two review rounds.', '--write', cwd=self.repo)
        self.assertEqual(rc, 0, err)
        design = slurp(self.repo, 'openspec', 'changes', 'add-export', 'design.md')
        self.assertIn('## Cost\n\n- forecast: M · opus · inline · visible · $8.64 · 19.0M tok (priors)\n'
                      '- range: $4.75–13.82 (above)\n- actual: $27.00 · '
                      '0.0M tok · inline · opus×1', design)
        self.assertIn('- category: rework\n- reason: Two review rounds.', design)
        # archived, plus five more: the (M, sonnet, not visible) bucket replaces the priors
        os.rename(os.path.join(self.repo, 'openspec', 'changes', 'add-export'),
                  os.path.join(self.repo, 'openspec', 'changes', 'archive', '2026-12-01-add-export'))
        for i, usd in enumerate((3.0, 4.0, 5.0, 6.0, 7.0)):
            self.write(f'openspec/changes/archive/2026-12-0{i + 2}-add-x{i}/design.md', cost_md('M', 'sonnet', usd, 20.0))
        rc, out, err = self.fc('calibrate', '--json', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        c = json.loads(out)
        self.assertEqual((c['changes'], c['categories']['rework']['n']), (6, 1))
        b = next(b for b in c['buckets'] if not b['visible'])
        self.assertEqual((b['n'], b['median'], b['used']), (5, 5.0, True))
        e = json.loads(self.fc('estimate', 'add-sync', '--json', '--repo', self.repo)[1])['changes'][0]
        self.assertEqual((e['usd'], e['source']), (5.0, 'project n=5'))
        self.assertEqual((e['low'], e['high']), (2.75, 8.0))         # five changes: never narrower than the band
        # sections without a range line (before 1.3) count against today's band around their $2.50: 3.0 and 4.0 fit
        self.assertEqual(c['inRange'], 2)
        self.assertEqual(e['tok'], 20_000_000)                       # 4M tok per $ in those changes
        # an inline build never takes the wave's buckets, and the inline run did not touch them
        e = json.loads(self.fc('estimate', 'add-sync', '--inline', 'sonnet', '--json', '--repo', self.repo)[1])['changes'][0]
        self.assertEqual((e['mode'], e['source'], e['usd']), ('inline', 'priors', 2.4))
        self.assertTrue(any({'size': 'M', 'model': 'opus', 'mode': 'inline', 'visible': True, 'n': 1}.items() <= b.items()
                            for b in c['buckets']))

    def test_plan(self):
        self.write('plan.json', json.dumps({'changes': [
            {'id': 'add-skeleton', 'size': 'S', 'depends_on': []},
            {'id': 'add-list', 'size': 'M', 'boards': ['List.Main'], 'depends_on': ['add-skeleton']},
            {'id': 'add-sync', 'size': 'L', 'tag': 'protocol', 'depends_on': ['add-skeleton']}]}))
        rc, out, err = self.fc('estimate', '--plan', os.path.join(self.repo, 'plan.json'), '--json', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        o = json.loads(out)
        self.assertEqual([c['model'] for c in o['changes']], ['sonnet', 'sonnet', 'opus'])
        self.assertEqual(o['totals']['rounds'], 2)                   # level 0: 1, level 1: 2 at --parallel 2
        self.assertEqual(o['totals']['criticalPath'][0], 'add-skeleton')


class Decisions(unittest.TestCase):
    """decisions.py on the English Markdown project: collect, check, the page over HTTP, done."""

    setUp = MarkdownEnglish.setUp
    tearDown = MarkdownEnglish.tearDown
    write = MarkdownEnglish.write

    def collect(self, *args):
        rc, out, err = run('decisions.py', 'collect', *args, '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        return json.loads(out)

    def items(self, run_dir, items, **page):
        with open(os.path.join(run_dir, 'items.json'), 'w', encoding='utf-8') as f:
            json.dump(dict(page, items=items), f)

    def gate(self, **gate):
        self.write('.claude/ship/add-themes/report.json', json.dumps({'change': 'add-themes', 'status': 'gate', 'gate': dict(
            {'id': 'G2', 'question': 'Which colours?', 'options': ['System', 'Own palette'],
             'recommendation': 'System', 'what': 'The brief names none.'}, **gate)}))

    def serve(self, run_dir):
        """(process, port, secret path) of a page being served."""
        p = subprocess.Popen([sys.executable, '-I', os.path.join(S, 'decisions.py'), 'serve', run_dir, '--no-open',
                              '--timeout', '0.5', '--repo', self.repo], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (p.kill(), p.communicate()))
        m = re.search(r'http://127\.0\.0\.1:(\d+)(/\S+/)', p.stdout.readline())
        self.assertTrue(m)
        return p, int(m.group(1)), m.group(2)

    def http(self, port, method, path, body=None, **headers):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
        self.addCleanup(c.close)
        c.request(method, path, None if body is None else json.dumps(body),
                  dict({'Content-Type': 'application/json'} if body is not None else {}, **headers))
        r = c.getresponse()
        return r.status, r.read()

    def test_collect_order_and_sources(self):
        self.gate()
        self.write('product/00-Map.md', EN_TABS['00-Map.md'].replace('| Confirm AD-03 |', '| Confirm AD-03 ' + 'x' * 200 + ' |')
                   + '| IN-004 | 2026-11-03 | review | Check the wording of R-004 | R-004 | new | – |\n'
                   + '| IN-005 | 2026-11-03 | decision | BA-01: drop themes | – | new | `add-themes` |\n')
        self.write('product/05.2-Tracker.md', EN_TABS['05.2-Tracker.md'].replace(
            '| `add-themes` | themes | R-007 | – |', '| `add-themes` | themes | R-007 | `add-sync` |'))
        o = self.collect()
        by = {i['id']: i for i in o['items']}
        # the gate first, then what holds the critical path (sync → themes), then the rest
        self.assertEqual([i['id'] for i in o['items']], ['G2 add-themes', 'IN-001', 'IN-005', 'AD-02'])
        self.assertEqual(o['backlog'], ['IN-004'])                         # it blocks nothing: only its id
        self.assertEqual((by['IN-001']['blocks'], by['IN-001']['then'], by['IN-001']['critical'], by['IN-001']['ads']),
                         (['add-sync'], 1, True, ['AD-03']))               # AD-03 is not asked a second time
        self.assertTrue(by['IN-001']['question'].endswith('x' * 200))      # in full, not as the mirror cuts it
        self.assertIn('Sync through iCloud', by['IN-001']['about']['AD-03'])
        self.assertEqual(by['AD-02']['blocks'], ['add-export'])
        self.assertEqual([x['title'] for x in by['IN-005']['options']], ['Accept', 'Accept with changes', 'Reject'])
        self.assertEqual((by['G2 add-themes']['recommended'], by['G2 add-themes']['complete']), ('a', True))
        self.assertNotIn('IN-003', by)                                     # a verify row is not a decision
        self.assertEqual([i['id'] for i in self.collect('add-sync')['items']], ['IN-001'])
        self.assertEqual([i['id'] for i in self.collect('AD-03')['items']], ['IN-001'])
        self.gate(answer='System')
        self.assertNotIn('G2 add-themes', [i['id'] for i in self.collect()['items']])

    def test_backlog_needs_nothing_from_the_model(self):
        self.write('product/03.1-Decisions.md', EN_TABS['03.1-Decisions.md']
                   + '| AD-04 | Dates in UTC | proposed | – | 2026-11-02 | – |\n\n### AD-04 Dates in UTC\n\n**Why:** one format.\n')
        o = self.collect()
        self.assertEqual(o['backlog'], ['AD-04'])
        self.items(o['run'], [{'id': 'IN-001', 'recommended': 'a', 'options': [{'title': 'x'}, {'title': 'y'}]},
                              {'id': 'AD-02', 'skip': True},
                              {'id': 'X', 'question': 'q', 'recommended': None, 'options': [{'title': 'x'}, {'title': 'y'}]}])
        p, port, base = self.serve(o['run'])
        self.assertIn('Why: one format.', self.http(port, 'GET', base)[1].decode())
        self.http(port, 'POST', base + 'send', {'AD-04': {'choice': ['a']}})
        a = json.loads(p.communicate(timeout=20)[0])
        self.assertEqual([(x['id'], x['state']) for x in a['answers']],    # the backlog last, also behind an added item
                         [('IN-001', 'open'), ('X', 'open'), ('AD-04', 'answered')])
        self.assertEqual([i['id'] for i in self.collect('AD-04')['items']], ['AD-04'])   # asked for by name: a full card

    def test_every_id_has_its_detail(self):
        self.write('product/03.1-Decisions.md', EN_TABS['03.1-Decisions.md']
                   + '\n### AD-03 Sync through iCloud\n\n**Why:** no server, see R-002 and `add-base`.\n\n- [x] tried\n')
        self.gate()
        r = self.collect()['run']
        self.items(r, [{'id': 'IN-001', 'recommended': 'a', 'context': 'AD-99 is nowhere, G1 is.',
                        'options': [{'title': 'x'}, {'title': 'y'}]}, {'id': 'AD-02', 'recommended': 'a'}])
        _, port, base = self.serve(r)
        page = self.http(port, 'GET', base)[1].decode()
        d = json.loads(re.search(r'^const D = (.*);$', page, re.M).group(1))
        t = d['terms']
        self.assertEqual(t['AD-03'], {'title': 'Sync through iCloud', 'where': os.path.join('product', '03.1-Decisions.md'),
                                      'facts': [['Status', 'proposed'], ['Date', '2026-11-02'], ['Change-id', 'add-sync']],
                                      'text': 'Why: no server, see R-002 and add-base.\n\n☑ tried'})
        self.assertIn('☐ The PDF has every page', t['R-002']['text'])      # named only inside another detail
        self.assertEqual((t['G1']['title'], t['G1']['text']), ('Scope', 'the brief cannot be met.'))
        self.assertIn('a dark theme', t['add-themes']['text'])             # a change: its Tracker row and its brief
        self.assertIn(['Status', 'archived'], t['add-base']['facts'])
        self.assertNotIn('AD-99', t)
        self.assertIsNone(d['doc'])                                        # a Markdown doc has no address to open
        self.assertEqual(next(i for i in d['items'] if i['id'] == 'IN-001')['refs'], ['AD-03'])
        self.write('product/05.1-Protocol.md', '# Protocol\n\n| Gate | When |\n| --- | --- |\n| G1 | The brief cannot be met |\n')
        _, port, base = self.serve(r)
        self.assertIn('"G1": {"title": "The brief cannot be met"', self.http(port, 'GET', base)[1].decode())
        # a Claude Doc has an address; without its snapshot the page works, only without details
        self.write('CLAUDE.md', 'Product doc: https://claude.ai/code/artifact/00000000-0000-4000-8000-000000000000\n')
        _, port, base = self.serve(r)
        other = json.loads(re.search(r'^const D = (.*);$', self.http(port, 'GET', base)[1].decode(), re.M).group(1))
        self.assertEqual((other['terms'], other['doc'][:26]), ({}, 'https://claude.ai/code/art'))
        self.assertNotIn(self.repo, page)

    def test_runs(self):
        first, second = self.collect('--empty'), self.collect('--empty')
        self.assertEqual(first['items'], [])
        self.assertNotEqual(first['run'], second['run'])                   # also within the same second
        rc, out, _ = run('decisions.py', 'serve', first['run'], '--no-open', '--repo', self.repo)
        self.assertEqual((rc, out.strip()), (1, 'error: there is nothing to decide in this run'))
        self.assertEqual(run('decisions.py', 'done', first['run'])[0], 2)  # no answers yet
        self.assertEqual(run('decisions.py', 'serve', '/nonexistent', '--repo', self.repo)[0], 2)

    def test_check_names_every_error(self):
        r = self.collect('--empty')['run']
        ok = {'title': 'x'}
        self.items(r, [{'id': 'A', 'question': 'q', 'options': [ok]},
                       {'id': 'B', 'question': '', 'options': [ok, ok], 'recommended': 'z'},
                       {'id': 'C', 'question': 'q', 'options': [ok, {'title': 'y', 'image': '/etc/hosts', 'flow': 'a → b'}]}])
        rc, out, _ = run('decisions.py', 'serve', r, '--no-open', '--repo', self.repo)
        self.assertEqual(rc, 1)
        for line in ('A: needs 2 to 6 options', 'B: no question', "B: recommended 'z' is not an option",
                     'C: no recommended option', 'C: option b: flow must be a list', 'C: option b: image /etc/hosts is not an image'):
            self.assertIn('error: ' + line, out)

    def test_server_start_asks_no_dns(self):
        code = ('import socket, sys; sys.path.insert(0, sys.argv[1]); import decisions\n'
                'def lookup(*a): raise SystemExit("looked up a name")\n'
                'socket.getfqdn = socket.gethostbyaddr = lookup\n'
                's = decisions.Server(("127.0.0.1", 0), None); print(s.server_name); s.server_close()')
        r = subprocess.run([sys.executable, '-I', '-c', code, S], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, '127.0.0.1'), r.stderr)

    def test_no_page_in_a_remote_or_headless_session(self):
        r = self.collect('IN-001')['run']
        self.items(r, [{'id': 'IN-001', 'recommended': 'a', 'options': [{'title': 'x'}, {'title': 'y'}]}])
        for env in ({'SSH_CONNECTION': '1 2 3 4'}, {'CLAUDE_CODE_REMOTE': 'true'}, {'CLAUDE_CODE_ENTRYPOINT': 'sdk-cli'}):
            self.assertEqual(run('decisions.py', 'serve', r, '--repo', self.repo, env=dict(os.environ, **env))[0], 4, env)

    def test_page_draft_send_done(self):
        self.gate()
        o = self.collect()
        r = o['run']
        self.write('board.png', 'not really a picture')
        board = os.path.join(self.repo, 'board.png')
        self.items(r, [
            {'id': 'IN-001', 'question': 'How to sync? </script><b>', 'recommended': 'a', 'why': 'No server.', 'options': [
                {'title': 'iCloud', 'image': board}, {'title': 'A server'}]},
            {'id': 'AD-02', 'recommended': 'a'},
            {'id': 'X', 'question': 'Which ones?', 'multi': True, 'recommended': None,
             'options': [{'title': 'one'}, {'title': 'two'}, {'title': 'three'}]}])
        p, port, base = self.serve(r)
        code, body = self.http(port, 'GET', base)
        page = body.decode()
        self.assertEqual(code, 200)
        self.assertEqual(page.count('</script>'), 1)                       # the doc's text cannot end the script
        self.assertNotIn(self.repo, page)                                  # no local path reaches the page
        self.assertEqual(self.http(port, 'GET', base + 'image/0'), (200, b'not really a picture'))
        # without the secret path, from another host name, as another content type, a file nobody listed
        self.assertEqual(self.http(port, 'GET', '/')[0], 404)
        self.assertEqual(self.http(port, 'GET', base, Host=f'evil.example:{port}')[0], 404)
        self.assertEqual(self.http(port, 'POST', '/x/send', {})[0], 404)
        self.assertEqual(self.http(port, 'POST', base + 'send', {}, **{'Content-Type': 'text/plain'})[0], 404)
        self.assertEqual(self.http(port, 'GET', base + 'image/1')[0], 404)
        self.assertEqual(self.http(port, 'GET', base + 'image/../items.json')[0], 404)
        picks = {'G2 add-themes': {'choice': ['b'], 'note': 'two colours'}, 'IN-001': {'choice': ['a', 'b']},
                 'AD-02': {'choice': ['b'], 'note': ' '}, 'X': {'choice': ['c', 'a', 'zz']}, 'unknown': {'choice': ['a']}}
        self.assertEqual(self.http(port, 'POST', base + 'draft', picks)[0], 200)
        self.assertIn('two colours', self.http(port, 'GET', base)[1].decode())   # a reload keeps the clicks
        self.assertEqual(self.http(port, 'POST', base + 'send', picks)[0], 200)
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 0, err)
        a = json.loads(out)
        by = {x['id']: x for x in a['answers']}
        self.assertEqual(a['counts'], {'answered': 3, 'later': 0, 'open': 1})
        self.assertEqual((by['IN-001']['choice'], by['IN-001']['titles'], by['IN-001']['why'], by['IN-001']['ads']),
                         (['a'], ['iCloud'], 'No server.', ['AD-03']))
        self.assertEqual(by['AD-02']['state'], 'open')                     # "with changes" without the changes
        self.assertEqual(by['X']['choice'], ['a', 'c'])
        report = json.loads(slurp(self.repo, '.claude', 'ship', 'add-themes', 'report.json'))
        self.assertEqual(report['gate']['answer'], 'Own palette — two colours')
        # sent and not yet written into the doc: the next session finds it, and serving it again gives the answers
        self.assertEqual(self.collect('--empty')['unprocessed'], [r])
        rc, out, _ = run('decisions.py', 'serve', r, '--repo', self.repo)
        self.assertEqual((rc, json.loads(out)), (0, a))
        self.assertEqual(run('decisions.py', 'done', r)[0], 0)
        self.assertEqual(self.collect('--empty')['unprocessed'], [])

    def test_timeout_keeps_the_draft(self):
        r = self.collect('IN-001')['run']
        self.items(r, [{'id': 'IN-001', 'recommended': 'a', 'options': [{'title': 'x'}, {'title': 'y'}]}])
        rc, _, err = run('decisions.py', 'serve', r, '--no-open', '--timeout', '0.002', '--repo', self.repo)
        self.assertEqual(rc, 3)
        self.assertIn('serve the same run again', err)
        self.assertFalse(os.path.exists(os.path.join(r, 'answers.json')))


class Readiness(unittest.TestCase):
    """readiness.py on the English Markdown project: what a wave would stop on, and the wave's answers."""

    setUp = MarkdownEnglish.setUp
    tearDown = MarkdownEnglish.tearDown
    write = MarkdownEnglish.write

    def rd(self, *args):
        return run('readiness.py', *args, '--repo', self.repo, env=dict(os.environ, HOME=self.tmp.name))

    def test_audit(self):
        rc, out, err = self.rd('--json')
        self.assertEqual(rc, 0, err)
        o = json.loads(out)
        by = {c['id']: c for c in o['changes']}
        self.assertEqual(sorted(by), ['add-export', 'add-sync', 'add-themes'])     # add-later is paused
        self.assertEqual({k: c['status'] for k, c in by.items()},
                         {'add-export': 'question', 'add-sync': 'question', 'add-themes': 'blocked'})
        what = lambda cid, level: [x['what'] for x in by[cid]['findings'] if x['level'] == level]
        self.assertIn('the brief has no "Size" line', what('add-export', 'fix'))
        self.assertIn('1 acceptance criteria (2–5 map one-to-one to scenarios)', what('add-export', 'fix'))
        self.assertTrue(any('AD-02 is only proposed' in w for w in what('add-export', 'question')))
        self.assertTrue(any('ship.ui.run is not set' in w for w in what('add-export', 'risk')))
        self.assertEqual(what('add-sync', 'question'), ['open decision IN-001 blocks it'])
        self.assertIn('no brief', what('add-sync', 'fix'))
        self.assertTrue(what('add-themes', 'blocked')[0].startswith('board Settings.Themes is not drawn'))
        w = o['wave']
        self.assertEqual((w['openReviewRows'], w['reviewLimit']), (1, 8))
        self.assertEqual(w['forecast']['changes'], 3)
        text = self.rd()[1]
        self.assertIn('add-themes: blocked', text)
        self.assertIn('forecast: 3 changes ≈ $', text)

    def test_verification_needs_an_agreement(self):
        self.write('product/05.3-Briefs.md', EN_TABS['05.3-Briefs.md'].replace(
            '**Verification:** V2.', '**Verification:** V3 on a phone. **Size:** S'))
        by = {c['id']: c for c in json.loads(self.rd('add-export', '--json')[1])['changes']}
        self.assertEqual(list(by), ['add-export'])
        self.assertTrue(any('agree now whether after archive' in x['what'] for x in by['add-export']['findings']))
        self.write('product/05.3-Briefs.md', EN_TABS['05.3-Briefs.md'].replace(
            '**Verification:** V2.', '**Verification:** V3 on a phone, after archive. **Size:** S'))
        f = json.loads(self.rd('add-export', '--json')[1])['changes'][0]['findings']
        self.assertFalse(any('after archive' in x['what'] for x in f))

    def test_record_and_check(self):
        self.assertEqual(self.rd('check')[0], 3)
        rc, out, err = self.rd('record', '--wave', 'add-export,add-sync', '--focus', 'later', '--budget', '40')
        self.assertEqual(rc, 0, err)
        rc, out, _ = self.rd('check')
        self.assertEqual(rc, 0, out)
        self.assertEqual((json.loads(out)['focus'], json.loads(out)['budget']), ('later', 40.0))
        # the claim changes the state cells only: the record still holds
        self.assertEqual(run('doc-ops.py', 'cell', 'tracker', 'add-export', 'state=in progress', '--repo', self.repo)[0], 0)
        self.assertEqual(self.rd('check', 'add-export')[0], 0)
        self.assertIn('not in the record: add-themes', self.rd('check', 'add-themes')[1])
        self.write('product/05.3-Briefs.md', EN_TABS['05.3-Briefs.md'].replace('printing', 'printing and mail'))
        rc, out, _ = self.rd('check')
        self.assertEqual((rc, out.strip()), (3, 'stale: the briefs or Tracker rows changed since'))


PLAN = {
    'requirements': [
        {'id': 'R-001', 'title': 'Notes list', 'priority': 'P0', 'sentence': 'The user sees their notes.',
         'board': 'List.Main', 'criteria': ['The list shows every note', 'The newest note is first']},
        {'id': 'R-002', 'title': 'Sync', 'priority': 'P1', 'sentence': 'Notes sync between devices.',
         'criteria': [{'text': 'A note made on one device appears on the other', 'changes': ['add-sync']},
                      {'text': 'A conflict keeps both versions', 'changes': ['add-sync']}]}],
    'decisions': [{'id': 'AD-01', 'title': 'Local store', 'decision': 'SQLite on the device', 'state': 'accepted',
                   'why': 'Offline first.', 'against_spec': '–'}],
    'screens': [{'board': 'List.Main', 'r': ['R-001'], 'route': '/'}],
    'changes': [
        {'id': 'add-list', 'capability': 'list', 'r': ['R-001'], 'depends_on': [], 'size': 'M', 'boards': ['List.Main'],
         'size_why': 'one screen and a store',
         'brief': {'scope': 'the notes list', 'out_of_scope': 'search', 'done_when': 'the list shows every note',
                   'verification': 'V2', 'ad': ['AD-01']}},
        {'id': 'add-sync', 'capability': 'sync', 'r': ['R-002'], 'depends_on': ['add-list'], 'size': 'L',
         'tag': 'protocol', 'boards': [],
         'brief': {'scope': 'sync', 'out_of_scope': 'sharing', 'done_when': 'a note appears on the other device',
                   'verification': 'V3 on two phones, after archive', 'ad': ['AD-01']}}],
}


class Genesis(unittest.TestCase):
    """genesis.py: the planner's plan checked, then rendered into a fresh English Markdown doc."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.realpath(os.path.join(self.tmp.name, 'app'))
        subprocess.run(['git', 'init', '-q', '-b', 'main', self.repo], check=True)
        with open(os.path.join(self.repo, 'Makefile'), 'w', encoding='utf-8') as f:
            f.write('ci:\n\ttrue\n')
        rc, _, err = run('init.py', 'apply', '--repo', self.repo, '--lang', 'en', '--doc', 'product/')
        self.assertEqual(rc, 0, err)
        self.plan = os.path.join(self.tmp.name, 'plan.json')
        self.save(PLAN)

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, plan):
        with open(self.plan, 'w', encoding='utf-8') as f:
            json.dump(plan, f)

    def g(self, *args):
        return run('genesis.py', *args, '--repo', self.repo, env=dict(os.environ, HOME=self.tmp.name))

    def definition(self, **decision):
        """PLAN without changes, as the main thread writes it in step 6, each decision with `blocks`."""
        d = {k: json.loads(json.dumps(PLAN[k])) for k in ('requirements', 'decisions', 'screens')}
        for r in d['requirements']:
            r['criteria'] = [c if isinstance(c, str) else c['text'] for c in r['criteria']]
        d['decisions'][0]['blocks'] = ['data']
        d['decisions'][0].update(decision)
        path = os.path.join(self.tmp.name, 'definition.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(d, f)
        return path

    def write_definition(self, definition):
        for tab in ('requirements', 'decisions', 'screens'):
            rc, out, err = self.g('render', definition, '--tab', tab, '--write')
            self.assertEqual(rc, 0, out + err)

    def test_read_doc_gives_back_the_definition(self):
        self.write_definition(self.definition())
        rc, out, err = self.g('read-doc')
        self.assertEqual(rc, 0, err)
        doc = json.loads(out)
        self.assertEqual([(r['id'], r['priority'], r['criteria']) for r in doc['requirements']],
                         [('R-001', 'P0', ['The list shows every note', 'The newest note is first']),
                          ('R-002', 'P1', ['A note made on one device appears on the other',
                                           'A conflict keeps both versions'])])
        self.assertEqual(doc['requirements'][0]['sentence'], 'The user sees their notes.')
        self.assertEqual(doc['decisions'], [{'id': 'AD-01', 'title': 'Local store', 'decision': 'SQLite on the device',
                                             'state': 'accepted', 'why': 'Offline first.', 'against_spec': '–'}])
        self.assertEqual(doc['screens'], [{'board': 'List.Main', 'r': ['R-001'], 'route': '/', 'note': ''}])
        self.assertTrue(doc['files']['architecture'].endswith('03-Architecture.md'))

    def test_gate(self):
        definition = self.definition(state='proposed')
        self.write_definition(definition)
        rc, out, _ = self.g('gate', definition)
        self.assertEqual(rc, 1)
        self.assertIn('| AD-01 | proposed | data | – |', out)
        self.assertIn('error: AD-01 (data) is proposed: accept or reject it before the skeleton and the plan', out)
        # not structural: an open Inbox decision row is its owner
        definition = self.definition(state='proposed', blocks=['R-002', 'spike-sync-merge'])
        self.assertIn('no open Inbox decision row names it', self.g('gate', definition)[1])
        self.assertEqual(self.g('gate', definition, '--dry-run')[0], 0)
        rc, _, err = run('doc-ops.py', 'row', 'map', 'id', 'id=IN-001', 'date=2026-12-17', 'kind=decision',
                         'text=AD-01: conflict policy, blocks R-002 until spike-sync-merge', 'refs=AD-01', 'state=new',
                         'change_id=–', '--repo', self.repo)
        self.assertEqual(rc, 0, err)
        rc, out, _ = self.g('gate', definition)
        self.assertEqual(rc, 0, out)
        self.assertIn('| AD-01 | proposed | R-002, spike-sync-merge | IN-001 |', out)
        # accepted passes; a decision the definition does not know fails
        self.write_definition(self.definition())
        self.assertEqual(self.g('gate', self.definition())[0], 0)
        with open(definition, 'w', encoding='utf-8') as f:
            json.dump({'decisions': []}, f)
        self.assertIn('AD-01 is in the doc but not in the definition', self.g('gate', definition)[1])

    def test_check_plan(self):
        rc, out, _ = self.g('check-plan', self.plan)                    # the doc is still the empty skeleton
        self.assertEqual(rc, 1)
        self.assertIn('error: R-001 is in the plan but not in the doc', out)
        self.write_definition(self.definition())
        rc, out, err = self.g('check-plan', self.plan)
        self.assertEqual(rc, 0, out + err)
        self.assertIn('warning: add-sync is L', out)
        self.assertIn('verdict: pass (2 changes, 2 requirements, 1 decisions)', out)
        bad = json.loads(json.dumps(PLAN))
        bad['changes'][0]['depends_on'] = ['add-sync']                       # a cycle
        bad['changes'][1]['brief'].pop('out_of_scope')
        bad['changes'][1]['size'] = 'XL'
        bad['changes'][1]['boards'] = ['Sync.Status']
        bad['requirements'].append({'id': 'R-003', 'title': 'Share', 'priority': 'P0', 'criteria': ['a', 'b']})
        self.save(bad)
        rc, out, _ = self.g('check-plan', self.plan, '--json')
        self.assertEqual(rc, 1)
        errors = json.loads(out)['errors']
        for e in ('dependency cycle: add-list → add-sync → add-list', 'add-sync: the brief has no out_of_scope',
                  'add-sync: size "XL" is not S, M or L', 'add-sync names board Sync.Status, which is not in screens',
                  'R-003 is P0 and no change delivers it', 'R-003: the criterion "a" has no change',
                  'R-003 is in the plan but not in the doc: the doc is the source of requirements'):
            self.assertIn(e, errors)

    def test_check_plan_against_the_doc(self):
        self.write_definition(self.definition())
        bad = json.loads(json.dumps(PLAN))
        bad['requirements'][0]['criteria'][1] = 'The oldest note is first'
        bad['requirements'][1]['priority'] = 'P0'
        bad['decisions'][0]['state'] = 'proposed'
        bad['doc_issues'] = [{'id': 'R-001', 'problem': 'the order is not checkable'}]
        self.save(bad)
        rc, out, _ = self.g('check-plan', self.plan)
        self.assertEqual(rc, 1)
        for e in ('error: R-001: the criteria differ from the doc', 'error: R-002 is P1 in the doc and P0 in the plan',
                  'error: AD-01 is accepted in the doc and proposed in the plan',
                  'warning: doc issue R-001: the order is not checkable'):
            self.assertIn(e, out)
        # a change on a proposed decision must wait for the spike that decides it
        self.write_definition(self.definition(state='proposed'))
        plan = json.loads(json.dumps(PLAN))
        plan['decisions'][0]['state'] = 'proposed'
        self.save(plan)
        self.assertIn('error: add-list stands on AD-01, which is proposed: depend on the spike that decides it',
                      self.g('check-plan', self.plan)[1])
        plan['changes'].insert(0, {'id': 'spike-store', 'capability': 'store', 'r': ['R-001'], 'depends_on': [],
                                   'size': 'S', 'tag': 'spike', 'boards': [],
                                   'brief': {'scope': 's', 'out_of_scope': 'o', 'done_when': 'd', 'verification': 'V1',
                                             'ad': ['AD-01']}})
        plan['changes'][1]['depends_on'] = ['spike-store']
        self.save(plan)
        out = self.g('check-plan', self.plan)[1]
        self.assertNotIn('stands on', out)
        # a dry run checks against the definition, not the doc
        self.assertEqual(self.g('check-plan', self.plan, '--definition', self.definition(state='proposed'))[1], out)

    def test_render_and_write_then_the_scripts_read_it(self):
        out = self.g('render', self.plan, '--tab', 'requirements')[1]
        self.assertIn('| R-001 | Notes list | P0 | List.Main | approved | `add-list` |', out)
        self.assertIn('### R-002 Sync\n\nNotes sync between devices.\n\n- [ ] A note made on one device appears on the '
                      'other — `add-sync`', out)
        est = os.path.join(self.tmp.name, 'est.json')
        rc, fout, err = run('forecast.py', 'estimate', '--plan', self.plan, '--json', '--repo', self.repo,
                            env=dict(os.environ, HOME=self.tmp.name))
        self.assertEqual(rc, 0, err)
        with open(est, 'w', encoding='utf-8') as f:
            f.write(fout)
        for tab in ('requirements', 'decisions', 'screens', 'briefs'):
            self.assertEqual(self.g('render', self.plan, '--tab', tab, '--write')[0], 0)
        rc, out, err = self.g('render', self.plan, '--tab', 'tracker', '--forecast', est, '--write')
        self.assertEqual(rc, 0, err)
        tracker = slurp(self.repo, 'product', '05.2-Tracker.md')
        self.assertIn('**For the agent:** –\n\n| Change-id |', tracker)
        self.assertIn('| `add-sync` | sync | R-002 | `add-list` | proposed | – | – | 2 | no board | – | L · opus · $13.50 | – |',
                      tracker)
        self.assertIn('**Size:** L (protocol)', slurp(self.repo, 'product', '05.3-Briefs.md'))
        self.assertIn('| List.Main | – | R-001 | / | not drawn |', slurp(self.repo, 'product', '04-Design.md'))
        m = json.loads(run('mirror.py', '--repo', self.repo, '--print')[1])
        by = {c['id']: c for c in m['changes']}
        self.assertEqual((by['add-sync']['size'], by['add-sync']['tag'], by['add-list']['brief']), ('L', 'protocol', True))
        self.assertEqual(m['priorities'], {'R-001': 'P0', 'R-002': 'P1'})
        r = json.loads(run('readiness.py', '--json', '--repo', self.repo, env=dict(os.environ, HOME=self.tmp.name))[1])
        by = {c['id']: c for c in r['changes']}
        self.assertEqual({k: c['status'] for k, c in by.items()}, {'add-list': 'blocked', 'add-sync': 'risk'})
        self.assertIn({'level': 'waits', 'what': 'waits on add-list'}, by['add-sync']['findings'])
        self.assertIn({'level': 'risk', 'what': 'size L: consider splitting it'}, by['add-sync']['findings'])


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
        self.assertIn('| Change-id | Capability | R | Závisí od | Stav | Commit | Dátum | Vlna | Boardy | Model | Odhad | '
                      'Skutočnosť |', slurp(self.repo, 'product', '05.2-Tracker.md'))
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
