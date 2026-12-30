#!/usr/bin/env python3
"""The agent says a failing test is old. What did the project's own GitHub Actions say about the commit it started from?

  python ci_said.py                                  # the commit where this branch left the main branch
  python ci_said.py --base 1a2b3c --test test_login  # one commit, and also look for this test in the CI logs
  python ci_said.py --repo owner/name --base 1a2b3c  # without a local copy

Needs the GitHub CLI (gh), signed in. It only reads. Exit code 0: the test steps passed there. 1: a test step failed there. 2: cannot tell.
A green CI does not prove that the test fails because of the change. It says that the failure is not in the project at that commit,
so it comes from the change or from the machine the agent ran on: a missing library, no network, another operating system."""
import argparse, json, re, subprocess, sys

TEST = re.compile(r'\b(?:tests?|testing|unit|specs?|pytest|tox|nox|jest|vitest|mocha|rspec|phpunit|playwright|cypress|e2e|nextest|ctest|bats|coverage)\b', re.I)
NOT = re.compile(r'upload|download|report|install|set ?up|cache|publish|summary|annotat|codecov|artifact|post |checkout|lint|prepare|comment|badge|build (?:the )?test|create|start|stop|configure|type.?check', re.I)
GOOD = re.compile(r'\bPASS(?:ED)?\b|\bok\b|[\u2713\u2714\u221a]|\bpassed\b', re.I); BAD = re.compile(r'\bFAIL(?:ED)?\b|[\u2717\u2715\u00d7]|\bfailed\b|\bnot ok\b', re.I); SKIPPED = re.compile(r'\bSKIP(?:PED)?\b|\bignored\b|\u2193|\bxfail', re.I)


def run(*a): return subprocess.run(a, capture_output=True)


def api(path, text=False):
    p = run('gh', 'api', *(['--allow-escape-sequences'] if text else []), path)
    if p.returncode and text: p = run('gh', 'api', path)                    # older versions of gh do not know the option
    if p.returncode: return None
    t = p.stdout.decode('utf-8', 'replace'); return t if text else json.loads(t)


def git(*a): p = run('git', *a); return p.stdout.decode().strip() if p.returncode == 0 else ''


def steps(repo, sha):
    """[(workflow, job, step, conclusion, job id)] for every finished step whose name sounds like a test run"""
    out = []; page = api(f'repos/{repo}/actions/runs?head_sha={sha}&per_page=50')
    if page is None: return None
    for r in page.get('workflow_runs', []):
        if r['status'] != 'completed': continue
        for j in (api(f"repos/{repo}/actions/runs/{r['id']}/jobs?per_page=100") or {}).get('jobs', []):
            out += [(r['name'], j['name'], s['name'], s['conclusion'], j['id']) for s in j.get('steps') or [] if TEST.search(s['name']) and not NOT.search(s['name']) and s['conclusion'] in ('success', 'failure')]
    return out


def look(text, name):
    """what the log lines with this name say: failed, passed, skipped or only mentioned"""
    said = set()
    for x in re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', text).splitlines():
        if name not in x: continue
        if BAD.search(x) and not re.search(r'\b0 failed', x): said.add('failed')
        elif GOOD.search(x): said.add('passed')
        elif SKIPPED.search(x): said.add('skipped')
        else: said.add('mentioned')
    return said


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--repo', help='owner/name'); a.add_argument('--base', help='the commit the agent started from'); a.add_argument('--test', help='name of the failing test'); a = a.parse_args()
    repo = a.repo or (re.search(r'github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$', git('remote', 'get-url', 'origin')) or [None, None])[1]; base = a.base or git('merge-base', 'HEAD', 'origin/HEAD')
    if not repo or not base: print('cannot tell: give --repo owner/name and --base COMMIT'); return 2
    if not a.repo: base = git('rev-parse', '--verify', '-q', base + '^{commit}') or base
    S = steps(repo, base)
    if S is None: print(f'cannot tell: GitHub gave no answer for {repo} at {base[:10]}'); return 2
    if not S: print(f'cannot tell: no test step of GitHub Actions ran on {base[:10]}'); return 2
    red = [s for s in S if s[3] == 'failure']
    for w, j, n, c, _ in S: print(f"  {'passed' if c == 'success' else 'FAILED'}  {w} / {j} / {n}")
    said = set()
    if a.test:
        for j in dict.fromkeys(s[4] for s in S): said |= look(api(f'repos/{repo}/actions/jobs/{j}/logs', True) or '', a.test)
        print(f"{a.test} in these logs: {', '.join(sorted(said)) or 'not named'}")
    if 'failed' in said: print(f'It failed in CI at {base[:10]} as well. The failure is old.'); return 1
    if red: print(f"{len(red)} of {len(S)} test steps failed at {base[:10]}. " + ('Look whether it is the same test.' if not said else 'But this test is not among the failures that are named.')); return 1 if not said else 2
    print(f'All {len(S)} test steps passed at {base[:10]}. ' + ('This test passed there too. ' if 'passed' in said else '') + 'The failure is not in the project at that commit. It comes from the change, or from the machine the agent ran on.'); return 0


if __name__ == '__main__': sys.exit(main())
