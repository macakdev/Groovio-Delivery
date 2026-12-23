"""Tests for scripts/project-check.py. Run: python3 -I tests/test_project_check.py"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = os.path.join(ROOT, 'scripts', 'project-check.py')
spec = importlib.util.spec_from_file_location('project_check', CHECK)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
RUNNING = json.load(open(os.path.join(ROOT, '.claude-plugin', 'plugin.json')))['version']
NAME = json.load(open(os.path.join(ROOT, '.claude-plugin', 'plugin.json')))['name']


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


class ProjectCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, 'home')
        self.repo = os.path.join(self.tmp.name, 'proj')
        os.makedirs(os.path.join(self.home, '.claude', 'plugins'))
        os.makedirs(self.repo)
        subprocess.run(['git', 'init', '-q', self.repo], check=True)
        write(os.path.join(self.repo, 'CLAUDE.md'), 'Product doc: https://claude.ai/code/artifact/doc-1\n')
        write(os.path.join(self.repo, '.gitignore'), '.claude/.doc-push-pending\n.claude/worktrees/\n.claude/ship/\n')
        write(os.path.join(self.repo, '.claude', 'doc-state.json'), '{"schema": 2}\n')
        self.config(f'  plugin: {RUNNING}\n')

    def tearDown(self):
        self.tmp.cleanup()

    def config(self, extra, lang='  lang: en\n'):
        write(os.path.join(self.repo, 'openspec', 'config.yaml'),
              'schema: spec-driven\nship:\n  base: main\n  ci: make ci\n' + lang + extra + '\n# rules\nrules: {}\n')

    def test_config_without_lang(self):
        self.config(f'  plugin: {RUNNING}\n', lang='')
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn('ship.lang is not set', out)

    def marketplace(self, version):
        loc = os.path.join(self.tmp.name, 'mkt')
        write(os.path.join(loc, '.claude-plugin', 'marketplace.json'),
              json.dumps({'name': 'm', 'plugins': [{'name': NAME, 'source': './'}]}))
        write(os.path.join(loc, '.claude-plugin', 'plugin.json'), json.dumps({'name': NAME, 'version': version}))
        write(os.path.join(self.home, '.claude', 'plugins', 'known_marketplaces.json'),
              json.dumps({'m': {'installLocation': loc}}))

    def run_check(self, *args):
        env = dict(os.environ, HOME=self.home)
        env.pop('CLAUDE_PROJECT_DIR', None)
        r = subprocess.run([sys.executable, '-I', CHECK, '--repo', self.repo, *args], capture_output=True, text=True,
                           env=env)
        return r.returncode, r.stdout

    def test_up_to_date_is_silent(self):
        self.assertEqual(self.run_check(), (0, ''))

    def test_not_a_project_of_the_plugin(self):
        os.remove(os.path.join(self.repo, 'CLAUDE.md'))
        os.remove(os.path.join(self.repo, 'openspec', 'config.yaml'))
        self.assertEqual(self.run_check(), (0, ''))

    def test_newer_plugin_offered(self):
        self.marketplace('99.0.0')
        rc, out = self.run_check()
        self.assertEqual(rc, 0)  # an offer, not a reason to stop a lane
        self.assertIn(f'notice: plugin {NAME} {RUNNING}, 99.0.0 is available', out)
        self.assertIn(f'claude plugin update {NAME}@m --scope project', out)

    def test_same_plugin_offered_is_fine(self):
        self.marketplace(RUNNING)
        self.assertEqual(self.run_check(), (0, ''))

    def test_config_without_plugin_key(self):
        self.config('')
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn('has no ship.plugin', out)

    def test_config_of_an_older_version(self):
        self.config('  plugin: 0.0.1\n')
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn(f'is for 0.0.1, the plugin is {RUNNING}', out)

    def test_config_that_misses_nothing_is_a_notice(self):
        self.config(f'  plugin: {check.CONFIG_SINCE}.0\n')
        rc, out = self.run_check()
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith('notice: the project config is for'), out)
        self.assertNotIn('outdated:', out)

    def test_config_since_covers_every_deprecated_key(self):
        since = check.version(check.CONFIG_SINCE)[:2]
        self.assertLessEqual(since, check.version(RUNNING)[:2])
        for key, (gone, instead) in check.DEPRECATED.items():
            self.assertGreaterEqual(since, check.version(gone)[:2], key)
            self.assertTrue(instead, key)

    def test_config_of_an_older_patch_is_fine(self):
        major, minor = RUNNING.split('.')[:2]
        self.config(f'  plugin: {major}.{minor}.0\n')
        self.assertEqual(self.run_check(), (0, ''))

    def test_schema_1_blocks(self):
        write(os.path.join(self.repo, '.claude', 'doc-state.json'), '{}\n')
        rc, out = self.run_check()
        self.assertEqual(rc, 2)
        self.assertTrue(out.startswith('blocking: the product doc is on schema 1'))

    def test_ship_block_read_as_yaml(self):
        # A comment after `ship:`, quoted values and four-space indentation are the same config.
        write(os.path.join(self.repo, 'openspec', 'config.yaml'),
              f'ship:   # delivery\n    base: main\n    lang: "en"   # language\n    plugin: \'{RUNNING}\'\n')
        self.assertEqual(self.run_check(), (0, ''))

    def test_schema_read_from_ship_doc_state(self):
        self.config(f'  plugin: {RUNNING}\n  doc_state: state/doc.json\n')
        write(os.path.join(self.repo, 'state', 'doc.json'), '{"schema": 2}\n')
        write(os.path.join(self.repo, '.claude', 'doc-state.json'), '{}\n')
        self.assertEqual(self.run_check(), (0, ''))

    def test_missing_gitignore_lines(self):
        write(os.path.join(self.repo, '.gitignore'), '.claude/.doc-push-pending\n')
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn('.gitignore lacks .claude/worktrees/, .claude/ship/', out)

    def test_competing_skill_and_command(self):
        write(os.path.join(self.repo, '.claude', 'skills', 'route', 'SKILL.md'), 'old\n')
        write(os.path.join(self.repo, '.claude', 'commands', 'ship-change.md'), 'old\n')
        write(os.path.join(self.repo, '.claude', 'skills', 'openspec-propose', 'SKILL.md'), 'fine\n')
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn('.claude/skills/route competes with the plugin skill route', out)
        self.assertIn('.claude/commands/ship-change.md competes with the plugin skill ship-change', out)
        self.assertNotIn('openspec-propose', out)

    def test_all_lists_installed_projects(self):
        write(os.path.join(self.home, '.claude', 'plugins', 'installed_plugins.json'), json.dumps(
            {'plugins': {f'{NAME}@m': [{'projectPath': self.repo, 'version': RUNNING}]}}))
        env = dict(os.environ, HOME=self.home)
        r = subprocess.run([sys.executable, '-I', CHECK, '--all'], capture_output=True, text=True, env=env)
        self.assertEqual((r.returncode, r.stdout), (0, f'proj ({RUNNING}): up to date\n'))


if __name__ == '__main__':
    unittest.main(verbosity=1)
