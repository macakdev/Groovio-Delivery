"""scripts/usage.py: worker cost per change and the 5-hour peak, from transcripts."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, '..', 'scripts', 'usage.py')


def call(ts, model, mid, cr=0, cw=0, inp=0, out=0):
    return json.dumps({'type': 'assistant', 'timestamp': ts, 'requestId': 'r' + mid,
                       'message': {'id': mid, 'model': model,
                                   'usage': {'input_tokens': inp, 'cache_read_input_tokens': cr,
                                             'cache_creation_input_tokens': cw, 'output_tokens': out}}})


class Usage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='usage-')
        self.repo = os.path.join(self.tmp, 'proj')
        os.makedirs(self.repo)
        enc = ''.join(c if c.isalnum() else '-' for c in os.path.realpath(self.repo))
        self.pdir = os.path.join(self.tmp, 'projects')
        sess = os.path.join(self.pdir, enc, 's1')
        os.makedirs(os.path.join(sess, 'subagents'))
        # the integrator: one call, written twice (a transcript repeats a call per content block)
        line = call('2026-11-20T08:00:00Z', 'claude-opus-5-5', 'm0', inp=1000)
        # Claude Code's price of the whole session (subagents included): the last cost-state wins.
        # Weight of all its calls is 3_102_499 (the old worker's call included), so 1e-5 USD per unit.
        cost = [json.dumps({'type': 'cost-state', 'totalCostUSD': usd}) for usd in (1.0, 31.02499)]
        self.write(os.path.join(self.pdir, enc, 's1.jsonl'), [line, line] + cost)
        # propose worker (opus) and apply worker (sonnet) of add-x; a reviewer; one call before --since
        self.agent(sess, 'a1', {'agentType': 'groovio-delivery:ship-worker', 'description': 'ship add-x'},
                   [call('2026-11-20T09:00:00Z', 'claude-opus-5-5', 'm1', cr=10_000_000),
                    call('2026-11-20T09:01:00Z', 'claude-opus-5-5', 'm2', inp=100_000)])
        self.agent(sess, 'a2', {'agentType': 'groovio-delivery:ship-worker', 'description': 'ship add-x apply'},
                   [call('2026-11-20T10:00:00Z', 'claude-sonnet-5-5', 'm3', out=1_000_000)])
        self.agent(sess, 'a3', {'agentType': 'groovio-delivery:ship-reviewer', 'description': 'review add-x'},
                   [call('2026-11-20T11:00:00Z', 'claude-opus-5-5', 'm4', inp=500)])
        self.agent(sess, 'a4', {'agentType': 'groovio-delivery:ship-worker', 'description': 'ship add-old'},
                   [call('2026-11-01T09:00:00Z', 'claude-opus-5-5', 'm5', inp=999)])
        # a worktree session of the same project counts for the day totals
        wt = os.path.join(self.pdir, enc + '--claude-worktrees-add-x')
        os.makedirs(wt)
        self.write(os.path.join(wt, 's2.jsonl'), [call('2026-11-20T23:00:00Z', 'claude-haiku-5-5', 'm6', inp=1000)])

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, path, lines):
        with open(path, 'w') as fh:
            fh.write('\n'.join(lines) + '\n')

    def agent(self, sess, name, meta, lines):
        self.write(os.path.join(sess, 'subagents', f'agent-{name}.jsonl'), lines)
        with open(os.path.join(sess, 'subagents', f'agent-{name}.meta.json'), 'w') as fh:
            json.dump(meta, fh)

    def run_json(self):
        p = subprocess.run([sys.executable, '-I', SCRIPT, '--repo', self.repo, '--since', '2026-11-15',
                            '--projects-dir', self.pdir, '--json'], capture_output=True, text=True, check=True,
                           env=dict(os.environ, TZ='UTC'))
        return json.loads(p.stdout)

    def test_workers_per_change(self):
        o = self.run_json()
        self.assertEqual(set(o['changes']), {'add-x'})       # the reviewer and the old worker are not counted
        c = o['changes']['add-x']
        self.assertEqual(c['workers'], 2)
        self.assertEqual(c['models'], {'opus': 1, 'sonnet': 1})
        self.assertEqual(c['calls'], 3)
        self.assertEqual(c['endctx'], 100_000)               # the propose worker's last call
        # opus: 10M cache reads at 0.2/4 + 100k; sonnet: 1M output at 10/4
        self.assertAlmostEqual(c['w'], 500_000 + 100_000 + 2_500_000)
        self.assertAlmostEqual(c['usd'], 31.0)

    def test_tokens_and_reviewer(self):
        c = self.run_json()['changes']['add-x']
        self.assertEqual(c['tok'], 10_000_000 + 100_000 + 1_000_000)   # raw: cache reads count in full
        self.assertEqual(c['reviewers'], 1)
        self.assertEqual(c['review']['calls'], 1)
        self.assertAlmostEqual(c['review']['w'], 500)

    def test_change_with_workers(self):
        p = subprocess.run([sys.executable, '-I', SCRIPT, '--repo', self.repo, '--projects-dir', self.pdir,
                            '--change', 'add-x', '--json'], capture_output=True, text=True, check=True)
        o = json.loads(p.stdout)
        self.assertEqual(o['mode'], 'wave')
        self.assertEqual((o['workers'], o['reviewers'], o['extraWorkers'], o['calls']), (2, 1, 0, 4))
        self.assertAlmostEqual(o['w'], 3_100_500)                       # workers and the reviewer
        self.assertEqual(o['tok'], 11_100_500)
        self.assertIsNone(o['window'])                                  # the integrator never counts

    def test_roles_add_up_to_the_session(self):
        for name in ('2026-11-19-add-x', '2026-11-20-add-z', '2026-11-01-add-old'):
            os.makedirs(os.path.join(self.repo, 'openspec', 'changes', 'archive', name))
        enc = ''.join(c if c.isalnum() else '-' for c in os.path.realpath(self.repo))
        sess = os.path.join(self.pdir, enc, 's3')
        os.makedirs(os.path.join(sess, 'subagents'))

        def typed(ts, text):
            return json.dumps({'type': 'user', 'timestamp': ts, 'message': {'content': text}})

        def skill(ts, name, mid):
            d = json.loads(call(ts, 'claude-opus-5-5', mid, inp=100))
            d['message']['content'] = [{'type': 'tool_use', 'name': 'Skill', 'input': {'skill': name}}]
            return json.dumps(d)
        self.write(os.path.join(self.pdir, enc, 's3.jsonl'), [
            call('2026-11-20T08:00:00Z', 'claude-opus-5-5', 'n0', inp=100),                       # no lane yet
            typed('2026-11-20T08:01:00Z', '<command-name>/groovio-delivery:ship-wave</command-name>'),
            call('2026-11-20T08:02:00Z', 'claude-opus-5-5', 'n1', inp=300),
            skill('2026-11-20T08:03:00Z', 'groovio-delivery:doc-push', 'n2'),                     # inside the wave
            typed('2026-11-20T08:04:00Z', '<command-name>/clear</command-name>'),                 # not a lane
            skill('2026-11-20T08:05:00Z', 'groovio-delivery:decide', 'n3'),
            json.dumps({'type': 'cost-state', 'totalCostUSD': 0.012})])                           # 1200 units: 1e-5 each
        self.agent(sess, 'b1', {'agentType': 'groovio-delivery:ship-reviewer', 'description': 'Re-review add-x screens'},
                   [call('2026-11-20T08:06:00Z', 'claude-opus-5-5', 'n4', inp=400)])
        self.agent(sess, 'b2', {'agentType': 'Explore', 'description': 'find it'},
                   [call('2026-11-20T08:07:00Z', 'claude-opus-5-5', 'n5', inp=200)])
        args = [sys.executable, '-I', SCRIPT, '--repo', self.repo, '--projects-dir', self.pdir, '--since', '2026-11-15']
        o = json.loads(subprocess.run(args + ['--roles', '--json'], capture_output=True, text=True, check=True).stdout)
        self.assertEqual({k: v['calls'] for k, v in o['lanes'].items()}, {'none': 3, 'ship-wave': 2, 'decide': 1})
        self.assertEqual({k: v['calls'] for k, v in o['roles'].items()},
                         {'main': 6, 'workers': 3, 'reviewers': 2, 'other agents': 1})
        self.assertEqual(list(o['agents']), ['Explore'])
        # nothing is lost and nothing counts twice: the roles are the sessions' price
        self.assertAlmostEqual(o['usd'], sum(v['usd'] for v in o['roles'].values()))
        self.assertAlmostEqual(o['usd'], sum(d['usd'] for d in self.run_json()['days'].values()))
        self.assertAlmostEqual(o['roles']['main']['usd'], sum(v['usd'] for v in o['lanes'].values()))
        self.assertEqual(o['archived'], 2)
        self.assertAlmostEqual(o['perChange']['withMainThread'] - o['perChange']['agents'], 0.004 / 2)
        text = subprocess.run(args + ['--roles'], capture_output=True, text=True, check=True).stdout
        self.assertIn('2 changes archived: $', text)
        # a reviewer whose description only mentions the change counts for it
        self.assertEqual(self.run_json()['changes']['add-x']['reviewers'], 2)

    def test_days_and_peak(self):
        d = self.run_json()['days']
        total = 1000 + 600_000 + 2_500_000 + 500 + 25   # the integrator's duplicate line counts once
        self.assertEqual(len(d), 1)
        day = next(iter(d.values()))
        self.assertAlmostEqual(day['weight'], total)
        # 08:00–11:00 fall in one 5-hour window; 23:00 does not
        self.assertAlmostEqual(day['peak5h'], total - 25)
        # the worktree session has no cost-state: it is priced at the project's median rate (1e-5 per unit)
        self.assertAlmostEqual(day['usd'], total * 1e-5)

    def test_text_output(self):
        p = subprocess.run([sys.executable, '-I', SCRIPT, '--repo', self.repo, '--since', '2026-11-15',
                            '--projects-dir', self.pdir], capture_output=True, text=True, check=True)
        self.assertIn('add-x', p.stdout)
        self.assertIn('opus×1 sonnet×1', p.stdout)
        self.assertIn('1 changes, average 3.1 weight, $31.0 per change', p.stdout)

    def test_symlinked_project_path(self):
        # Claude Code may name the folder after the path as given; a symlink to the project still finds it.
        link = os.path.join(self.tmp, 'link')
        os.symlink(self.repo, link)
        enc = ''.join(c if c.isalnum() else '-' for c in os.path.realpath(self.repo))
        shutil.move(os.path.join(self.pdir, enc), os.path.join(self.pdir, ''.join(c if c.isalnum() else '-' for c in link)))
        p = subprocess.run([sys.executable, '-I', SCRIPT, '--repo', link, '--projects-dir', self.pdir,
                            '--since', '2026-11-20', '--json'], capture_output=True, text=True)
        self.assertIn('add-x', json.loads(p.stdout)['changes'])


class Prices(unittest.TestCase):
    """The price table: a version before its family, the newest version for a model newer than the table."""

    def setUp(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import usage
        self.u = usage

    def test_versions(self):
        for model, want in (('claude-opus-5-6', ('opus', 4, 20, 0.2)), ('claude-opus-5-5', ('opus', 4, 20, 0.2)),
                            ('claude-opus-5', ('opus', 5, 25, 0.5)), ('claude-opus-5-20260401', ('opus', 5, 25, 0.5)),
                            ('claude-opus-4-8', ('opus', 5, 25, 0.5)), ('claude-opus-6', ('opus', 4, 20, 0.2)),
                            ('claude-sonnet-5-6', ('sonnet', 2, 10, 0.1)), ('claude-sonnet-5', ('sonnet', 2, 10, 0.2)),
                            ('claude-sonnet-4-6', ('sonnet', 3, 15, 0.3)), ('claude-fable-5-2', ('fable', 8, 40, 0.2)),
                            ('claude-mythos-5-1', ('fable', 10, 50, 0.25)), ('claude-fable-5', ('fable', 10, 50, 1)),
                            ('claude-haiku-4-5', ('haiku', 1, 5, 0.1)), ('claude-haiku-5-5', ('haiku', 0.1, 0.5, 0.01)),
                            ('something-new', ('', 4, 20, 0.2))):
            self.assertEqual(self.u.price(model), want, model)

    def test_weight(self):
        w = self.u.weight
        self.assertAlmostEqual(w({'input_tokens': 100}, 'claude-opus-5-6'), 100)
        self.assertAlmostEqual(w({'cache_creation_input_tokens': 100, 'cache_creation':
                                  {'ephemeral_1h_input_tokens': 40}}, 'claude-opus-5-6'), 60 * 1.25 + 40 * 2)
        self.assertEqual(w({'input_tokens': 100}, '<synthetic>'), 0)
        # the current Haiku costs five times as much once the prompt is over 100k tokens
        self.assertAlmostEqual(w({'input_tokens': 100_000}, 'claude-haiku-5-5'), 2_500)
        self.assertAlmostEqual(w({'input_tokens': 200_000}, 'claude-haiku-5-5'), 25_000)


class Inline(unittest.TestCase):
    """--change for a change built inline: main sessions between its claim and its archive."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='usage-i-')
        self.repo = os.path.join(self.tmp, 'proj')
        subprocess.run(['git', 'init', '-q', '-b', 'main', self.repo], check=True)
        for subject, minute in (('chore: doc-pull add-y', 0), ('add-y: propose', 10), ('add-y: archive', 40)):
            env = dict(os.environ, GIT_AUTHOR_DATE=f'2026-11-20T10:{minute:02d}:00Z',
                       GIT_COMMITTER_DATE=f'2026-11-20T10:{minute:02d}:00Z')
            subprocess.run(['git', '-C', self.repo, 'commit', '-q', '--allow-empty', '-m', subject],
                           check=True, env=env)
        enc = ''.join(c if c.isalnum() else '-' for c in os.path.realpath(self.repo))
        self.pdir = os.path.join(self.tmp, 'projects')
        os.makedirs(os.path.join(self.pdir, enc))
        prompt = json.dumps({'type': 'user', 'timestamp': '2026-11-20T10:01:00Z',
                             'message': {'role': 'user', 'content': '/ship-change add-y'}})
        with open(os.path.join(self.pdir, enc, 's3.jsonl'), 'w') as fh:
            fh.write('\n'.join([call('2026-11-20T09:50:00Z', 'claude-opus-5-5', 'b1', inp=7),   # before the claim
                                prompt,
                                call('2026-11-20T10:05:00Z', 'claude-opus-5-5', 'b2', inp=1000, cr=9000),
                                call('2026-11-20T10:30:00Z', 'claude-opus-5-5', 'b3', out=200),
                                call('2026-11-20T11:00:00Z', 'claude-opus-5-5', 'b4', inp=7),   # after the archive
                                json.dumps({'type': 'cost-state', 'totalCostUSD': 1.0})]) + '\n')
        # another session in the window that never names the change
        with open(os.path.join(self.pdir, enc, 's4.jsonl'), 'w') as fh:
            fh.write(call('2026-11-20T10:20:00Z', 'claude-opus-5-5', 'c1', inp=5000) + '\n')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_inline_window(self):
        p = subprocess.run([sys.executable, '-I', SCRIPT, '--repo', self.repo, '--projects-dir', self.pdir,
                            '--change', 'add-y', '--json'], capture_output=True, text=True, check=True)
        o = json.loads(p.stdout)
        self.assertEqual(o['mode'], 'inline')
        self.assertEqual(o['calls'], 2)
        self.assertEqual(o['tok'], 10_200)
        self.assertAlmostEqual(o['w'], 1000 + 450 + 1000)
        self.assertEqual(o['window'], {'start': '2026-11-20T10:00:00', 'end': '2026-11-20T10:40:00'})
        self.assertEqual(o['models'], {'opus': 1})

    def test_unknown_change(self):
        p = subprocess.run([sys.executable, '-I', SCRIPT, '--repo', self.repo, '--projects-dir', self.pdir,
                            '--change', 'add-z'], capture_output=True, text=True, check=True)
        self.assertIn('add-z: none · $0.00', p.stdout)


class Window(unittest.TestCase):
    """--window: the last N hours across every project of the account, against --budget."""

    def setUp(self):
        import datetime as dt
        self.tmp = tempfile.mkdtemp(prefix='usage-w-')
        now = dt.datetime.now(dt.timezone.utc)
        iso = lambda h: (now - dt.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        for proj, sid, lines in (
                # two projects: the limit is per account. Opus input 1M = weight 1M; cost-state makes 1 USD per 1M.
                ('-a', 's1', [call(iso(1), 'claude-opus-5-5', 'm1', inp=1_000_000),
                              call(iso(7), 'claude-opus-5-5', 'm2', inp=1_000_000),   # outside 5 h
                              json.dumps({'type': 'cost-state', 'totalCostUSD': 2.0})]),
                ('-b', 's2', [call(iso(2), 'claude-opus-5-5', 'm3', inp=3_000_000),
                              json.dumps({'type': 'cost-state', 'totalCostUSD': 3.0})])):
            os.makedirs(os.path.join(self.tmp, proj))
            with open(os.path.join(self.tmp, proj, sid + '.jsonl'), 'w') as fh:
                fh.write('\n'.join(lines) + '\n')

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_window(self, *extra):
        return subprocess.run([sys.executable, '-I', SCRIPT, '--projects-dir', self.tmp, '--window', *extra],
                              capture_output=True, text=True)

    def test_sum_across_projects(self):
        p = self.run_window()
        self.assertEqual(p.returncode, 0)
        self.assertIn('window 5 h: $4.0, weight 4.0M', p.stdout)

    def test_budget(self):
        ok = self.run_window('--budget', '10')
        self.assertEqual(ok.returncode, 0)
        self.assertIn('$4.0 of $10 budget (40 %) — ok', ok.stdout)
        over = self.run_window('--budget', '4')
        self.assertEqual(over.returncode, 1)
        self.assertIn('— over', over.stdout)

    def test_custom_hours(self):
        self.assertIn('window 8 h: $5.0, weight 5.0M', self.run_window('8').stdout)

    def test_session_without_cost_state(self):
        # a running session writes no cost-state yet: it is priced at the median rate of the others, never $0
        import datetime as dt
        now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        os.makedirs(os.path.join(self.tmp, '-c'))
        with open(os.path.join(self.tmp, '-c', 's3.jsonl'), 'w') as fh:
            fh.write(call(now, 'claude-opus-5-5', 'm9', inp=2_000_000) + '\n')
        self.assertIn('window 5 h: $6.0, weight 6.0M', self.run_window().stdout)


RETRO = os.path.join(HERE, '..', 'scripts', 'retro.py')


class Retro(unittest.TestCase):
    """scripts/retro.py: git history and the transcript folder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='retro-')
        self.repo = os.path.join(self.tmp, 'proj')
        subprocess.run(['git', 'init', '-q', '-b', 'main', self.repo], check=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def commit(self, subject, minute):
        env = dict(os.environ, GIT_AUTHOR_DATE=f'2026-11-20T10:{minute:02d}:00Z',
                   GIT_COMMITTER_DATE=f'2026-11-20T10:{minute:02d}:00Z')
        subprocess.run(['git', '-C', self.repo, 'commit', '-q', '--allow-empty', '-m', subject], check=True, env=env)

    def retro(self, *args, home=None):
        env = dict(os.environ, HOME=home or self.tmp)
        env.pop('CLAUDE_PROJECT_DIR', None)
        p = subprocess.run([sys.executable, '-I', RETRO, *args], capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_pull_to_propose_with_and_without_ids(self):
        self.commit('chore: doc-pull', 0)               # a bare pull counts for the next propose
        self.commit('add-a: propose', 10)
        self.commit('add-a: archive', 40)
        self.commit('chore: doc-pull add-b add-c', 50)  # every id, not only the first
        self.commit('add-c: propose', 56)
        g = self.retro('--repo', self.repo, '--sessions', self.tmp)['git']
        self.assertEqual(g['kinds'].get('doc-pull'), 2)
        self.assertEqual(g['minutesProposeToArchive'], {'median': 30, 'n': 1})
        self.assertEqual(g['minutesPullToPropose'], {'median': 8})  # (10 + 6) / 2

    def test_session_folder_of_a_symlinked_project(self):
        link = os.path.join(self.tmp, 'link')
        os.symlink(self.repo, link)
        folder = os.path.join(self.tmp, '.claude', 'projects',
                              ''.join(c if c.isalnum() else '-' for c in os.path.realpath(self.repo)))
        os.makedirs(folder)
        with open(os.path.join(folder, 's.jsonl'), 'w', encoding='utf-8') as f:
            f.write(json.dumps({'type': 'user', 'timestamp': '2026-11-20T10:00:00Z',
                                'message': {'role': 'user', 'content': "what's next?"}}) + '\n')
            f.write(json.dumps({'type': 'assistant', 'timestamp': '2026-11-20T10:00:05Z',
                                'message': {'role': 'assistant', 'model': 'claude-sonnet-5-5',
                                            'content': [{'type': 'text', 'text': 'Ready: add-a.'}],
                                            'usage': {'input_tokens': 10, 'output_tokens': 5}}}) + '\n')
        self.assertEqual(self.retro('--repo', link)['sessions']['sessions'], 1)


if __name__ == '__main__':
    unittest.main()
