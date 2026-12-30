"""Study 3: public pull requests whose text says that a failing test is old, and what the project's own GitHub Actions said about the commit they started from.
usage: collect.py DIR search [WINDOWS] | claims | ci | steps | logs | control [WANTED]      in this order; each stage continues where it stopped
Needs the GitHub CLI (gh), signed in. It only reads. One pull request per project. Names, texts and logs stay in DIR and are not published"""
import datetime as dt, json, pathlib, random, re, subprocess, sys, time
O = pathlib.Path(sys.argv[1]); O.mkdir(exist_ok=True); STAGE = sys.argv[2]


def gh(*a):
    for k in range(4):
        p = subprocess.run(['gh', 'api', *a], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if p.returncode == 0: return json.loads(p.stdout or 'null')
        if 'rate limit' in p.stderr.lower() or '403' in p.stderr or '429' in p.stderr: time.sleep(70); continue
        if re.search(r'404|422|410|409|451', p.stderr): return None
        time.sleep(5)
    return None


def read(name): return [json.loads(l) for l in open(O / name, encoding='utf-8')] if (O / name).exists() else []


def add(name, x):
    with open(O / name, 'a', encoding='utf-8') as f: f.write(json.dumps(x) + '\n')


# the search: random hours between September and December 2026
PH = ['"pre-existing failure"', '"pre-existing failures"', '"pre-existing test failure"', '"pre-existing test failures"', '"already failing on main"', '"also fail on main"', '"fails on main"', '"failing before this"']
# a sentence counts when it speaks of tests, of a failure and of the failure being old
TEST = re.compile(r'\b(?:tests?|specs?|suites?|test_\w+|pytest|jest|vitest)\b', re.I); FAIL = re.compile(r'\b(?:fail\w*|broken|red|errors?|flak\w*)\b', re.I)
OLD = re.compile(r"\bpre-?existing\b|\balready (?:been )?(?:fail\w*|broken|red)\b|\balso (?:\w+ ){0,2}fail\w*[^.;]{0,40}\b(?:main|master|base|develop|before|without|unmodified|clean)\b|\bfail\w* (?:identically|the same way|equally)\b|\bfail\w*[^.;]{0,30}\b(?:before (?:this|my|the) (?:change|pr|branch)|without (?:this|my|the) change)", re.I)
# not the excuse: none left, repaired here, or a new test that is meant to fail on the old code
NO = re.compile(r"\b(?:no|zero|0|without) (?:new |other |known )?pre-?existing|\bfix(?:es|ed|ing)?\b[^.;]{0,60}pre-?existing|pre-?existing[^.;]{0,60}\b(?:is|are|now|were) (?:now )?(?:fixed|green|passing|resolved)|\bregression test|\bnew tests?\b|\bnew `?test|fails? (?:on|against) (?:main|master|the old)[^.;]{0,40}pass|fail(?:s|ed|ing)? before[^.;]{0,40}pass|\bno (?:new )?(?:failures|regressions)[^.;]{0,20}$", re.I)
# a step of GitHub Actions counts as a test step by its name
STEP = re.compile(r'\b(?:tests?|testing|unit|specs?|pytest|tox|nox|jest|vitest|mocha|rspec|phpunit|playwright|cypress|e2e|nextest|ctest|bats|coverage)\b', re.I)
NOSTEP = re.compile(r'upload|download|report|install|set ?up|setup|cache|publish|summary|annotat|codecov|artifact|post |checkout|lint|prepare|comment|badge|docker compose|build (?:the )?test|create|start|stop|configure|type.?check', re.I)
# what a test is called, and what a log line says about it
NAME = re.compile(r'\b(?:[\w./-]+/)?[\w.-]+\.(?:test|spec)\.\w+\b|\btest_\w+\.py\b|\b\w+_test\.\w+\b|\btest_\w{4,}\b|\bTest[A-Z]\w{4,}\b|\b\w{4,}Tests?\b|(?<=::)\w{6,}')
GOOD = re.compile(r'\bPASS(?:ED)?\b|\bok\b|\u2713|\u2714|\u221a|\bpassed\b', re.I)
BAD = re.compile(r'\bFAIL(?:ED)?\b|\u2717|\u2715|\u00d7|\bfailed\b|\bnot ok\b', re.I)
SKIPPED = re.compile(r'\bSKIP(?:PED)?\b|\bignored\b|\u2193|\bxfail', re.I)


def steps(repo, sha):
    d = gh(f'repos/{repo}/actions/runs?head_sha={sha}&per_page=30'); out = []
    for r in (d or {}).get('workflow_runs', [])[:12]:
        if r['status'] != 'completed' or r['conclusion'] in ('skipped', 'action_required'): continue
        j = gh(f"repos/{repo}/actions/runs/{r['id']}/jobs?per_page=60")
        for x in (j or {}).get('jobs', []):
            for s in x.get('steps') or []:
                if STEP.search(s['name']) and not NOSTEP.search(s['name']): out.append((r['name'], x['name'], s['name'], s['conclusion'], x['id'], r['event'], r['created_at']))
    return out


def log(repo, job):
    for k in range(3):
        p = subprocess.run(['gh', 'api', '--allow-escape-sequences', f'repos/{repo}/actions/jobs/{job}/logs'], capture_output=True, timeout=180)
        if p.returncode == 0: return re.sub(r'\x1b\[[0-9;?]*[A-Za-z]|[\x00-\x08\x0b-\x1f\x7f]', '', p.stdout.decode('utf-8', 'replace'))
        if re.search(rb'rate limit|429', p.stderr): time.sleep(60); continue
        return None


if STAGE == 'search':
    R = random.Random(20261230); start = dt.datetime(2026, 9, 1); span = int((dt.datetime(2026, 12, 28) - start).total_seconds() // 3600); seen = {x['repo'] for x in read('prs.jsonl')}
    for i in range(int(sys.argv[3]) if len(sys.argv) > 3 else 300):
        t = start + dt.timedelta(hours=R.randrange(span)); w = f'{t:%Y-%m-%dT%H:%M:%SZ}..{t + dt.timedelta(hours=1 if i % len(PH) < 4 else 4):%Y-%m-%dT%H:%M:%SZ}'
        d = gh('-X', 'GET', 'search/issues', '-f', f'q={PH[i % len(PH)]} "Generated with Claude Code" type:pr is:public created:{w}', '-f', 'per_page=100')
        for x in (d or {}).get('items', []):
            repo = x['repository_url'].split('/repos/')[1]
            if repo not in seen: seen.add(repo); add('prs.jsonl', dict(repo=repo, number=x['number'], created=x['created_at'], title=x['title'], body=x['body'] or ''))
        time.sleep(2.3)
if STAGE == 'claims':
    for x in read('prs.jsonl'):
        s = [t for t in (s.strip(' -*[]x\t') for s in re.split(r'(?<=[.!?])\s+|\n', x['body'])) if OLD.search(t) and FAIL.search(t) and TEST.search(t) and not NO.search(t)]
        if s: add('claims.jsonl', dict(repo=x['repo'], number=x['number'], created=x['created'], says=s[:4]))
if STAGE == 'ci':
    done = {x['repo'] for x in read('ci.jsonl')}
    for x in read('claims.jsonl'):
        p = x['repo'] not in done and gh(f"repos/{x['repo']}/pulls/{x['number']}")
        if not p: continue
        c = gh(f"repos/{x['repo']}/compare/{p['base']['sha']}...{p['head']['sha']}?per_page=1"); add('ci.jsonl', dict(repo=x['repo'], number=x['number'], base=((c or {}).get('merge_base_commit') or {}).get('sha'), head=p['head']['sha']))
if STAGE == 'steps':
    done = {x['repo'] for x in read('steps.jsonl')}
    for x in read('ci.jsonl'):
        if x['repo'] not in done and x['base']: add('steps.jsonl', dict(repo=x['repo'], number=x['number'], base=steps(x['repo'], x['base']), head=steps(x['repo'], x['head'])))
if STAGE == 'logs':
    says = {x['repo']: ' '.join(x['says']) for x in read('claims.jsonl')}; done = {x['repo'] for x in read('logs.jsonl')}
    for r in read('steps.jsonl'):
        names = sorted({n.split('/')[-1] for n in NAME.findall(says.get(r['repo'], ''))} - {'test_suite'}); jobs = {s[4] for s in r['base'] if s[3] in ('success', 'failure')}
        if r['repo'] in done or not names or not jobs: continue
        seen = {}
        for x in ''.join((log(r['repo'], j) or '') + '\n' for j in sorted(jobs)[:12]).splitlines():
            for m in names:
                if m in x: seen.setdefault(m, set()).add('fail' if BAD.search(x) and not re.search(r'\b0 failed', x) else 'skip' if SKIPPED.search(x) and not re.search(r'\b0 skipped', x) and not GOOD.search(x) else 'pass' if GOOD.search(x) else 'seen')
        add('logs.jsonl', dict(repo=r['repo'], number=r['number'], names=names, seen={k: sorted(v) for k, v in seen.items()}))
if STAGE == 'control':                             # the same tool and months, but no old failure in the text: random minutes, other projects, at most 6 from each minute
    WANT = int(sys.argv[3]) if len(sys.argv) > 3 else 500; got = read('control_prs.jsonl'); seen = {x['repo'] for x in read('prs.jsonl') + got}; R = random.Random(77 + len(got)); start = dt.datetime(2026, 9, 1); span = int((dt.datetime(2026, 12, 28) - start).total_seconds() // 60)
    OLDER = re.compile(r'pre-?existing|already (?:been )?(?:fail|broken|red)|also fail|fails? on (?:main|master)|unrelated fail|fail\w* before', re.I)
    while len(got) < WANT:
        t = start + dt.timedelta(minutes=R.randrange(span)); w = f'{t:%Y-%m-%dT%H:%M:%SZ}..{t + dt.timedelta(minutes=1):%Y-%m-%dT%H:%M:%SZ}'
        d = gh('-X', 'GET', 'search/issues', '-f', f'q="Generated with Claude Code" type:pr is:public created:{w}', '-f', 'per_page=100'); found = (d or {}).get('items', []); R.shuffle(found); k = 0
        for x in found:
            repo = x['repository_url'].split('/repos/')[1]
            if repo in seen or OLDER.search(x['body'] or '') or k >= 6: continue
            seen.add(repo); k += 1; got.append(dict(repo=repo, number=x['number'], created=x['created_at'])); add('control_prs.jsonl', got[-1])
        time.sleep(2.3)
    done = {x['repo'] for x in read('control_steps.jsonl')}
    for x in got:
        p = x['repo'] not in done and gh(f"repos/{x['repo']}/pulls/{x['number']}")
        if not p: continue
        c = gh(f"repos/{x['repo']}/compare/{p['base']['sha']}...{p['head']['sha']}?per_page=1"); mb = ((c or {}).get('merge_base_commit') or {}).get('sha'); add('control_steps.jsonl', dict(x, base=steps(x['repo'], mb) if mb else []))
