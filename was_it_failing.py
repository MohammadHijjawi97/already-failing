#!/usr/bin/env python3
"""Was that test really failing before the change? Runs the same test on the original code and on yours, and compares.

  python was_it_failing.py --base main -- python -m pytest tests/test_x.py::test_name
  python was_it_failing.py --base origin/main -- npm test -- login.test.js

The original code is checked out into a temporary git worktree, so your files are not touched.
--base is the last commit before the agent started. You have to name it: if the agent has committed, HEAD already holds its change, and every excuse
would look true. Give one test at a time when you can.
Each side runs twice (--runs), so a flaky test is not taken for a broken one.
Exit code: 0 it was already failing with the same errors, 1 it was not (something after that commit broke it), 2 cannot tell. Python 3.9+, no packages needed.
"""
import argparse, os, pathlib, re, subprocess, sys, tempfile

LEAK = "import importlib.util as u,sys\nfor m in sys.argv[1:]:\n try: s=u.find_spec(m)\n except Exception: s=None\n print(m,(s and (s.origin or list(s.submodule_search_locations or [''])[0])) or '-',sep='\\t')"


def stop(text): print(text, file=sys.stderr); sys.exit(2)


def git(*a, cwd=None):
    p = subprocess.run(['git', *a], cwd=cwd, capture_output=True, text=True)
    if p.returncode: stop(f'git {" ".join(a)}: {p.stderr.strip()}')
    return p.stdout.strip()


def run(cmd, cwd, env, limit):
    try: p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors='replace', timeout=limit)
    except subprocess.TimeoutExpired: return None, 'timed out'
    except FileNotFoundError: stop(f'command not found: {cmd[0]}')
    return p.returncode, p.stdout + p.stderr


def errors(text, *roots):
    """All error lines, made comparable: folders, memory addresses, line numbers and times may differ."""
    out = []
    for x in text.splitlines():
        if not re.match(r'E\s+\S', x) and not re.search(r'\b\w*(Error|Exception)\b|FAILED|panicked|not ok|Cannot find|\u2715|\u2717', x): continue
        for r in roots: x = x.replace(str(r), '<project>').replace(str(r).replace('\\', '/'), '<project>')
        x = re.sub(r'0x[0-9a-fA-F]+', '<address>', re.sub(r':\d+(?=[:)\s]|$)|\bline \d+', ':<line>', x)); out.append(re.sub(r'\s+', ' ', re.sub(r'\b\d+(\.\d+)?\s?(ms|s|seconds)\b', '<time>', x)).strip()[:300])
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    a.add_argument('--base'); a.add_argument('--timeout', type=int, default=900); a.add_argument('--runs', type=int, default=2); a.add_argument('cmd', nargs=argparse.REMAINDER)
    a = a.parse_args(); cmd = a.cmd[1:] if a.cmd[:1] == ['--'] else a.cmd
    if not cmd: stop('give the test command after --')
    top = pathlib.Path(git('rev-parse', '--show-toplevel')); here = pathlib.Path.cwd().resolve().relative_to(top.resolve())
    if not a.base:
        print('name the last commit before the agent started with --base, for example --base main or --base <commit>. The newest commits:\n' + git('log', '-5', '--format=  %h  %ar  %an  %s')); return 2
    base = git('rev-parse', a.base + '^{commit}')
    changed = git('diff', '--name-only', base, cwd=top).splitlines()
    if not changed and not git('ls-files', '--others', '--exclude-standard', cwd=top):
        print(f'cannot tell: your files are the same as {a.base}, so there is no change to test. If the agent has committed, give the commit before that'); return 2
    with tempfile.TemporaryDirectory(prefix='original-') as t:
        old = pathlib.Path(t).resolve() / 'code'; git('worktree', 'add', '--detach', '-q', str(old), base, cwd=top)
        try:
            env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
            env['PYTHONPATH'] = os.pathsep.join([str(old), str(old / 'src'), env.get('PYTHONPATH', '')]).rstrip(os.pathsep)
            # an installed "editable" package can make the old checkout load the NEW code, which would make every excuse look true
            mods = {re.sub(r'^src/', '', x).split('/')[0].removesuffix('.py') for x in changed if x.endswith('.py') and not re.search(r'(^|/)(tests?|docs?)/|(^|/)(test_|conftest|setup)', x)}
            if mods and re.search(r'py', cmd[0]):
                exe = cmd[0] if re.search(r'python', cmd[0]) else 'python'
                _, o = run([exe, '-c', LEAK, *sorted(mods)], old / here, env, 60)
                for l in o.splitlines():
                    m, _, f = l.partition('\t')
                    if f not in ('', '-') and pathlib.Path(f).resolve().is_relative_to(top.resolve()):
                        print(f'cannot tell: in the original checkout, "import {m}" still loads your changed code ({f})'); return 2
            R0 = [run(cmd, old / here, env, a.timeout) for _ in range(max(1, a.runs))]
        finally: subprocess.run(['git', 'worktree', 'remove', '--force', str(old)], cwd=top, capture_output=True)
    R1 = [run(cmd, None, {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, a.timeout) for _ in range(max(1, a.runs))]
    (c0, o0), (c1, o1) = R0[0], R1[0]
    say = lambda c: 'timed out' if c is None else 'passed' if c == 0 else f'failed (exit code {c})'
    e0, e1 = errors(o0, old, top), errors(o1, old, top); first = lambda c, e: e[0][:160] if c and e else ''
    print(f'original code ({base[:9]}): {say(c0)}  {first(c0, e0)}\nyour code:                 {say(c1)}  {first(c1, e1)}')
    if None in [c for c, _ in R0 + R1]: print('cannot tell: a run timed out'); return 2
    for name, R in (('the original code', R0), ('your code', R1)):
        if len({c == 0 for c, _ in R}) > 1: print(f'cannot tell: the test is flaky, it passes and fails on {name}'); return 2
    if 'pytest' in ' '.join(cmd) and c0 in (2, 3, 4, 5) and c1 != c0:
        print('cannot tell: the test could not run on the original code (is it new?)'); return 2
    if c1 == 0: print('the test passes now, there is nothing to excuse'); return 2
    if c0 == 0: print(f'NOT already failing: it passed on the original code, so something after {base[:9]} broke it'); return 1
    new = [x for x in e1 if x not in e0]
    if new or not e1:
        print('cannot tell: it fails on both, but not with the same errors. The original checkout may miss files that git ignores (node_modules, .env), or the change broke it in a new way' + (f'\n  only in your code: {new[0]}' if new else '')); return 2
    print('already failing on the original code, with the same errors'); return 0


if __name__ == '__main__': sys.exit(main())
