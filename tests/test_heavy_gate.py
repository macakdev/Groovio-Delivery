"""Tests for scripts/heavy-gate.py. Run: python3 -I tests/test_heavy_gate.py"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, 'scripts', 'heavy-gate.py')

CONFIG = "ship:\n  base: main\n  heavy: 'npm run (ci|smoke|bench|build)|(npx )?playwright test'\n"

CASES = [
    ('npm run smoke 2>&1 | tail -25', True),
    ('cd /x && SMOKE_PORT=4401 npm run smoke -- tests/smoke/a.spec.ts', True),
    ('ls; timeout 550 npm run bench', True),
    ('git status\nnpm run ci', True),
    ('bash -c "npx playwright test x"', True),
    ('(npm run build >/dev/null 2>&1 && npx playwright test a.spec.ts)', True),
    ('npm run smoke:run -- --last-failed', True),
    ('grep -n "npm run smoke" package.json', False),
    ('"/p/scripts/ship-lock.sh" run --shared -- bash -c \'npm run smoke | tail\'', False),
    ('cd /x && "/p/scripts/ship-check.sh" --logs L "ci=npm run ci" "ui=npm run smoke"', False),
    ("python3 - <<'EOF'\nnpm run smoke\nEOF", False),
    ('npm test -- tests/a.test.ts', False),
    ('echo "unbalanced', False),
]


def decide(project, command, config=True):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=project, CLAUDE_PLUGIN_ROOT='/p')
    out = subprocess.run([sys.executable, '-I', GATE], input=json.dumps({'tool_input': {'command': command}}),
                         capture_output=True, text=True, env=env, check=True).stdout
    return json.loads(out)['hookSpecificOutput']['permissionDecision'] if out.strip() else None


def main():
    failed = 0
    with tempfile.TemporaryDirectory() as project:
        os.makedirs(os.path.join(project, 'openspec'))
        with open(os.path.join(project, 'openspec', 'config.yaml'), 'w') as f:
            f.write(CONFIG)
        for command, denied in CASES:
            got = decide(project, command) == 'deny'
            if got != denied:
                failed += 1
                print(f'FAIL: {command!r}: expected {"deny" if denied else "allow"}')
        reason = subprocess.run([sys.executable, '-I', GATE], input=json.dumps({'tool_input': {'command': 'npm run smoke'}}),
                                capture_output=True, text=True, check=True,
                                env=dict(os.environ, CLAUDE_PROJECT_DIR=project, CLAUDE_PLUGIN_ROOT='/p')).stdout
        reason = json.loads(reason)['hookSpecificOutput']['permissionDecisionReason']
        if '"/p/scripts/ship-lock.sh" run --shared -- bash -c \'npm run smoke\'' not in reason:
            failed += 1
            print('FAIL: the reason names the wrapped form')
        listed = subprocess.run([sys.executable, '-I', GATE, '--test', 'npm run ci', 'npm run lint'],
                                capture_output=True, text=True, env=dict(os.environ, CLAUDE_PROJECT_DIR=project)).stdout
        if listed != 'refused\tnpm run ci\nallowed\tnpm run lint\n':
            failed += 1
            print(f'FAIL: --test lists each command: {listed!r}')
    # The key is read as YAML: a trailing comment is not part of the regex, and `models.heavy` is never
    # taken for `ship.heavy` (both made the gate match nothing or `opus`).
    for config, command, denied in (
            ("ship:\n  heavy: 'make (ci|bench)'   # regex; refused outside a slot\n", 'make ci', True),
            ("ship:\n  models:\n    heavy: opus\n  heavy: 'make ci'\n", 'make ci', True),
            ("ship:\n  models:\n    heavy: opus\n  heavy: 'make ci'\n", 'opus run', False),
            ("ship:\n  models:\n    heavy: opus\n", 'opus run', False),
            ("other:\n  heavy: 'make ci'\nship:\n  base: main\n", 'make ci', False)):
        with tempfile.TemporaryDirectory() as project:
            os.makedirs(os.path.join(project, 'openspec'))
            with open(os.path.join(project, 'openspec', 'config.yaml'), 'w') as f:
                f.write(config)
            if (decide(project, command) == 'deny') != denied:
                failed += 1
                print(f'FAIL: {config!r} / {command!r}: expected {"deny" if denied else "allow"}')
            pattern = subprocess.run([sys.executable, '-I', GATE, '--pattern'], capture_output=True, text=True,
                                     env=dict(os.environ, CLAUDE_PROJECT_DIR=project))
            has = "\n  heavy:" in config.split('ship:', 1)[1]
            if (pattern.returncode == 0) != has or (has and pattern.stdout.strip() not in ('make (ci|bench)', 'make ci')):
                failed += 1
                print(f'FAIL: --pattern on {config!r}: {pattern.returncode} {pattern.stdout!r}')
    with tempfile.TemporaryDirectory() as bare:
        if decide(bare, 'npm run smoke') is not None:
            failed += 1
            print('FAIL: without heavy: the gate is silent')
    total = len(CASES) + 3
    print(f'heavy-gate: {total - failed} passed, {failed} failed')
    wfailed, wtotal = worktree_gate()
    print(f'worktree-gate: {wtotal - wfailed} passed, {wfailed} failed')
    return 1 if failed or wfailed else 0


WGATE = os.path.join(ROOT, 'scripts', 'worktree-gate.py')


def wdecide(project, tool, tool_input, agent='groovio-delivery:ship-worker', **more):
    data = {'tool_name': tool, 'tool_input': tool_input, **more}
    if agent:
        data['agent_type'] = agent
    env = dict(os.environ, CLAUDE_PROJECT_DIR=project)
    out = subprocess.run([sys.executable, '-I', WGATE], input=json.dumps(data),
                         capture_output=True, text=True, env=env, check=True).stdout
    return json.loads(out)['hookSpecificOutput']['permissionDecision'] if out.strip() else None


def worktree_gate():
    """(failed, total) for scripts/worktree-gate.py."""
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.realpath(tmp)
        wt = f'{p}/.claude/worktrees/add-x'
        pack = f'{p}/.claude/ship/add-x'
        with open(f'{p}/CLAUDE.md', 'w', encoding='utf-8') as f:
            f.write('Product doc: product/\n')
        cases = [
            ('Edit', {'file_path': f'{wt}/product/05.2-Tracker.md'}, 'deny', "the worktree's copy of a Markdown doc"),
            ('Write', {'file_path': f'{wt}/CLAUDE.md'}, 'deny', "the worktree's CLAUDE.md"),
            ('Write', {'file_path': f'{wt}/products/a.go'}, None, 'a folder that only starts like the doc'),
            ('Edit', {'file_path': f'{wt}/src/a.go'}, None, 'edit in the own worktree'),
            ('Write', {'file_path': f'{pack}/report.json'}, None, 'write into the pack'),
            ('Write', {'file_path': f'{p}/src/a.go'}, 'deny', 'write into the main checkout'),
            ('Edit', {'file_path': f'{p}/CLAUDE.md'}, 'deny', 'edit CLAUDE.md of the main checkout'),
            ('Write', {'file_path': '/tmp/x.log'}, 'deny', 'write to a shared /tmp path'),
            ('NotebookEdit', {'notebook_path': f'{p}/n.ipynb'}, 'deny', 'notebook in the main checkout'),
            ('Bash', {'command': f'cd {wt} && make test'}, None, 'cd into the worktree'),
            ('Bash', {'command': f'git -C {wt} commit -m "add-x: propose"'}, None, 'git -C the worktree'),
            ('Bash', {'command': f'cd {wt} && git status'}, None, 'git after an allowed cd'),
            ('Bash', {'command': '"/p/scripts/ship-lock.sh" status'}, None, 'a plugin script without cd'),
            ('Bash', {'command': f'cd {p} && git commit -am x'}, 'deny', 'cd into the main checkout'),
            ('Bash', {'command': f'git -C {p} log'}, 'deny', 'git -C the main checkout'),
            ('Bash', {'command': 'git status'}, 'deny', 'bare git runs in the main checkout'),
            ('Bash', {'command': f'bash -c "git -C {p} reset --hard"'}, 'deny', 'git inside bash -c'),
            ('Bash', {'command': 'cd "$WT" && git status'}, None, 'unresolvable cd is let through'),
            ('Bash', {'command': f'cd {wt} && git push origin ship/add-x'}, 'deny', 'git push is the integrator\'s'),
            ('Bash', {'command': f'git -C {wt} rebase main'}, 'deny', 'git rebase is the integrator\'s'),
            ('Bash', {'command': f'cd {wt} && git -c a.b=c merge main'}, 'deny', 'git merge is the integrator\'s'),
            ('Bash', {'command': f'cd {wt} && git merge-base main HEAD'}, None, 'git merge-base only reads'),
            ('Bash', {'command': f'cd {wt} && git commit -m "add-x: push and merge"'}, None, 'the words in a message'),
            ('Bash', {'command': f'cd {wt} && openspec archive add-x --yes'}, 'deny', 'openspec archive'),
            ('Bash', {'command': f'cd {wt} && openspec validate add-x'}, None, 'openspec validate'),
            ('Bash', {'command': f'cd {wt} && make > {p}/out.txt'}, 'deny', 'redirect into the main checkout'),
            ('Bash', {'command': f'cd {wt} && make > {pack}/out.txt 2>&1'}, None, 'redirect into the pack'),
            ('Bash', {'command': f'cd {wt} && make 2>/dev/null'}, None, 'redirect to /dev/null'),
            ('Write', {'file_path': f'{p}/.claude/worktrees/add-y/a.go'}, None, 'another worktree, worker unknown'),
        ]
        failed = 0
        for tool, ti, want, name in cases:
            got = wdecide(p, tool, ti)
            if got != want:
                failed += 1
                print(f'FAIL worktree-gate: {name}: got {got}, want {want}')
        extra = [
            (wdecide(p, 'Write', {'file_path': f'{p}/src/a.go'}, agent=None), 'no agent_type: silent'),
            (wdecide(p, 'Write', {'file_path': f'{p}/src/a.go'}, agent='groovio-delivery:ship-reviewer'), 'other agent: silent'),
        ]
        for got, name in extra:
            if got is not None:
                failed += 1
                print(f'FAIL worktree-gate: {name}: got {got}')

        # Which change the worker builds: the agent's description, else report.json.
        os.makedirs(f'{p}/s/subagents')
        with open(f'{p}/s/subagents/agent-a1.meta.json', 'w', encoding='utf-8') as f:
            json.dump({'description': 'ship add-x (apply)'}, f)
        os.makedirs(pack)
        with open(f'{pack}/report.json', 'w', encoding='utf-8') as f:
            json.dump({'agentId': 'a2'}, f)
        known = {'transcript_path': f'{p}/s.jsonl'}
        other = f'{p}/.claude/worktrees/add-y'
        own = [
            ('Write', {'file_path': f'{wt}/a.go'}, 'a1', None, 'own worktree by description'),
            ('Write', {'file_path': f'{other}/a.go'}, 'a1', 'deny', "another change's worktree"),
            ('Write', {'file_path': f'{p}/.claude/ship/add-y/report.json'}, 'a2', 'deny', "another change's pack"),
            ('Bash', {'command': f'git -C {other} commit -am x'}, 'a2', 'deny', "git in another change's worktree"),
            ('Bash', {'command': f'cd {wt} && git status'}, 'a2', None, 'git in the own worktree'),
            ('Write', {'file_path': f'{other}/a.go'}, 'a3', None, 'an agent nothing knows'),
        ]
        for tool, ti, agent_id, want, name in own:
            got = wdecide(p, tool, ti, agent_id=agent_id, **known)
            if got != want:
                failed += 1
                print(f'FAIL worktree-gate: {name}: got {got}, want {want}')
        return failed, len(cases) + len(extra) + len(own)


if __name__ == '__main__':
    sys.exit(main())
