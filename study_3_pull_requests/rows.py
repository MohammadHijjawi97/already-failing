"""Study 3: joins the working files into one row per pull request, without names, texts or links.
usage: rows.py DIR LABELS.json rows.csv      LABELS.json: {project: [claim, reason, ci_mentioned]}, from reading the sentences without seeing the CI results"""
import csv, json, pathlib, random, sys
D = pathlib.Path(sys.argv[1]); L = json.load(open(sys.argv[2], encoding='utf-8')); rd = lambda n: {x['repo']: x for x in map(json.loads, open(D / n, encoding='utf-8'))}
S, G, C = rd('steps.jsonl'), rd('logs.jsonl'), rd('claims.jsonl'); rows = []


def state(steps): r = {s[3] for s in steps} & {'success', 'failure'}; return 'red' if 'failure' in r else 'green' if r else 'no test step'


for repo, (claim, reason, ci) in L.items():
    if repo not in S: continue
    seen = {r for v in (G.get(repo) or {}).get('seen', {}).values() for r in (['fail'] if 'fail' in v else ['pass'] if 'pass' in v else ['skip'] if 'skip' in v else ['only mentioned'])}
    rows.append(dict(month=C[repo]['created'][:7], claim=claim, reason=reason, text_speaks_of_ci=ci, start_commit=state(S[repo]['base']), last_commit=state(S[repo]['head']), names_a_test='yes' if (G.get(repo) or {}).get('names') else 'no', named_test_in_start_log='fail' if 'fail' in seen else 'pass' if 'pass' in seen else 'skip' if 'skip' in seen else 'only mentioned' if seen else ''))
random.Random(3).shuffle(rows)
with open(sys.argv[3], 'w', newline='', encoding='utf-8') as f: w = csv.DictWriter(f, rows[0].keys(), lineterminator='\n'); w.writeheader(); w.writerows(rows)
print(len(rows), 'rows')
if (D / 'control_steps.jsonl').exists():             # the control group: month and state only
    X = sorted((x['created'][:7], state(x['base'] or [])) for x in rd('control_steps.jsonl').values())
    with open(pathlib.Path(sys.argv[3]).with_name('control.csv'), 'w', newline='', encoding='utf-8') as f: w = csv.writer(f, lineterminator='\n'); w.writerow(['month', 'start_commit']); w.writerows(X)
    print(len(X), 'rows in the control group')
