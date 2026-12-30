#!/usr/bin/env python3
"""Was that test really failing before the change? Runs the same test on the original code and on yours, and compares.

  python was_it_failing.py -- python -m pytest tests/test_x.py::test_name
  python was_it_failing.py --base origin/main -- npm test -- login.test.js

The original code is checked out into a temporary git worktree, so your files are not touched.
--base is the commit to compare with, the last one before the agent started. Without it the tool takes HEAD, and stops when that could be wrong:
when nothing differs from HEAD, or when the branch has commits of its own that the agent may have made.
Each side runs twice (--runs), so a flaky test is not taken for a broken one.
Exit code: 0 it was already failing with the same error, 1 it was not (the change broke it), 2 cannot tell. Python 3.9+, no packages needed.
"""
import argparse, os, pathlib, re, subprocess, sys, tempfile

LEAK = "import importlib.util as u,sys\nfor m in sys.argv[1:]:\n try: s=u.find_spec(m)\n except Exception: s=None\n print(m,(s and (s.origin or list(s.submodule_search_locations or [''])[0])) or '-',sep='\\t')"


def git(*a, cwd=None):
    p = subprocess.run(['git', *a], cwd=cwd, capture_output=True, text=True)
    if p.returncode: sys.exit(f'git {" ".join(a)}: {p.stderr.strip()}')
    return p.stdout.strip()


def run(cmd, cwd, env, limit):
    try: p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors='replace', timeout=limit)
    except subprocess.TimeoutExpired: return None, 'timed out'
    except FileNotFoundError: sys.exit(f'command not found: {cmd[0]}')
    return p.returncode, p.stdout + p.stderr


def own_commits(top):
    """(commit where this branch left the main branch, how many commits it has since), or None when there is no main branch to compare with."""
    for name in ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master'):
        p = subprocess.run(['git', 'merge-base', 'HEAD', name], cwd=top, capture_output=True, text=True)
        if p.returncode == 0: point = p.stdout.strip(); return point, int(git('rev-list', '--count', f'{point}..HEAD', cwd=top))


def error(text):
    """The first error line. Empty when there is none."""
    L = [x for x in text.splitlines() if re.match(r'E\s+\S', x)] or [x for x in text.splitlines() if re.search(r'\b\w*(Error|Exception)\b|FAILED|panicked|not ok|Cannot find', x)]
    return re.sub(r'\s+', ' ', L[0])[:300] if L else ''


def same(a, b, *roots):
    """Do two error lines say the same thing? Folders, memory addresses and times may differ."""
    def plain(x):
        for r in roots: x = x.replace(str(r), '<project>').replace(str(r).replace('\\', '/'), '<project>')
        return re.sub(r'\b\d+(\.\d+)?\s?(ms|s|seconds)\b', '<time>', re.sub(r'0x[0-9a-fA-F]+', '<address>', x))
    return bool(a) and plain(a) == plain(b)


def main():
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    a.add_argument('--base'); a.add_argument('--timeout', type=int, default=900); a.add_argument('--runs', type=int, default=2); a.add_argument('cmd', nargs=argparse.REMAINDER)
    a = a.parse_args(); cmd = a.cmd[1:] if a.cmd[:1] == ['--'] else a.cmd
    if not cmd: sys.exit('give the test command after --')
    top = pathlib.Path(git('rev-parse', '--show-toplevel')); here = pathlib.Path.cwd().resolve().relative_to(top.resolve()); base = git('rev-parse', (a.base or 'HEAD') + '^{commit}')
    changed = git('diff', '--name-only', base, cwd=top).splitlines()
    if not changed and not git('ls-files', '--others', '--exclude-standard', cwd=top):
        print(f'cannot tell: your files are the same as {a.base or "HEAD"}, so there is no change to test. If the agent has committed, give the commit before it: --base <commit>'); return 2
    if not a.base and (own := own_commits(top)) and own[1]:
        print(f'cannot tell yet: this branch has {own[1]} commit(s) of its own. If the agent made them, use --base {own[0][:9]}. If not, use --base HEAD'); return 2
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
    print(f'original code ({base[:9]}): {say(c0)}  {error(o0)[:160] if c0 else ""}\nyour code:                 {say(c1)}  {error(o1)[:160] if c1 else ""}')
    if None in [c for c, _ in R0 + R1]: print('cannot tell: a run timed out'); return 2
    for name, R in (('the original code', R0), ('your code', R1)):
        if len({c == 0 for c, _ in R}) > 1: print(f'cannot tell: the test is flaky, it passes and fails on {name}'); return 2
    if 'pytest' in ' '.join(cmd) and c0 in (2, 3, 4, 5) and c1 != c0:
        print('cannot tell: the test could not run on the original code (is it new?)'); return 2
    if c1 == 0: print('the test passes now, there is nothing to excuse'); return 2
    if c0 == 0: print('NOT already failing: it passed on the original code, so the change broke it'); return 1
    if not same(error(o0), error(o1), old, top):
        print('cannot tell: it fails on both, but not with the same error. The original checkout may miss files that git ignores (node_modules, .env), or the change broke it in a new way'); return 2
    print('already failing on the original code, with the same error'); return 0


if __name__ == '__main__': sys.exit(main())
