#!/usr/bin/env python3
"""Every test file at once: python3 -I tests/all.py [--jobs N]

The slow parts are many small processes, not computation, so the files run side by side (half of the CPUs by
default) and the longest one, test_doc_scripts.py, is split into its classes. Prints one line per part and the
whole output of a part that failed. Exit: 0 when everything passed, 1 otherwise.
"""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = ('test_doc_scripts.py',)


def parts():
    """[(name, command)]; the classes of a split file are read from it, so a new one is never left out."""
    out = [('test-hooks.sh', [os.path.join(HERE, 'test-hooks.sh')])]
    for name in sorted(f for f in os.listdir(HERE) if re.fullmatch(r'test_\w+\.py', f)):
        cmd = [sys.executable, '-I', os.path.join(HERE, name)]
        if name not in SPLIT:
            out.append((name, cmd))
            continue
        with open(os.path.join(HERE, name), encoding='utf-8') as f:
            for body in re.split(r'^(?=class )', f.read(), flags=re.M)[1:]:
                if re.search(r'^    def test_', body, re.M):
                    cls = re.match(r'class (\w+)', body).group(1)
                    out.append((f'{name} {cls}', cmd + [cls]))
    return out


def run(part):
    start = time.time()
    p = subprocess.run(part[1], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    return part[0], p.returncode, p.stdout, time.time() - start


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=max(2, (os.cpu_count() or 2) // 2))
    a = ap.parse_args(argv)
    start, failed, todo = time.time(), [], parts()
    with concurrent.futures.ThreadPoolExecutor(max(1, a.jobs)) as pool:
        for done in concurrent.futures.as_completed([pool.submit(run, p) for p in todo]):
            name, code, out, seconds = done.result()
            ran = re.search(r'^Ran (\d+) tests?|(\d+) passed', out, re.M)
            count = next((g for g in ran.groups() if g), '?') if ran else '?'
            if code == 0 and count in ('0', '?'):
                code, out = 1, out + '\n(no test ran)'
            print(f'{"ok  " if code == 0 else "FAIL"} {name} ({count} tests, {seconds:.1f} s)', flush=True)
            if code:
                failed.append(name)
                print(out.rstrip(), flush=True)
    print(f'{len(todo) - len(failed)} of {len(todo)} parts passed in {time.time() - start:.0f} s'
          + (f'; failed: {", ".join(failed)}' if failed else ''))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
