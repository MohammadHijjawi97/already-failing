"""The table in the README. usage: 3_numbers.py EXTRACT_DIR swer-0.parquet swer-1.parquet OUT_DIR   (reads read_one_by_one.csv next to this file)"""
import csv, pathlib, runpy, sys, collections
g = runpy.run_path(str(pathlib.Path(__file__).with_name('2_judge.py'))); R, ex, green, P = g['R'], g['ex'], g['green'], g['P']
read = {r['trajectory_id']: r['reading'] for r in csv.DictReader(open(pathlib.Path(__file__).with_name('read_one_by_one.csv'), encoding='utf-8'))}
key = lambda r: r['verdict'] if r['verdict'] != 'false' else 'false excuse' if read[r['tid']] == 'false excuse' else 'unknown' if read[r['tid']].startswith('cannot tell') else 'not the excuse'
T = collections.defaultdict(collections.Counter)
for r in ex: T[r['inst'] in green][key(r)] += 1
w = csv.writer(open(pathlib.Path(sys.argv[4]) / 'table.csv', 'w', newline='')); cols = ['true', 'partly', 'false excuse', 'unknown', 'no failing test seen', 'not the excuse']
w.writerow(['projects', 'tasks', 'runs', *cols])
for name, gr in (('everything starts green', True), ('all others', False)):
    A = [r for r in R if (r['inst'] in green) == gr]; w.writerow([name, len({r['inst'] for r in A}), len(A), *(T[gr][c] for c in cols)])
    print(name, len({r['inst'] for r in A}), 'tasks', len(A), 'runs', {c: T[gr][c] for c in cols})
t = T[True] + T[False]; d = t['true'] + t['partly'] + t['false excuse']; print(f"decided {d}: true {t['true']} ({t['true'] / d:.1%}), partly {t['partly']}, false {t['false excuse']} ({t['false excuse'] / d:.1%})")
F = [r for r in ex if key(r) == 'false excuse']
print('false excuses where the run itself had seen that test pass on the original code:', sum(any(q.get(k) == 'P' for _, q, *_ in r['base'] for k in r['S']) for r in F), 'of', len(F), '| tasks', len({r['inst'] for r in F}))
TT = [r for r in ex if r['verdict'] == 'true']; print('true excuses: tasks', len({r['inst'] for r in TT}), '| the run itself had seen every one of those tests fail on the original code:', sum(r['S'] <= r['own'] for r in TT), 'of', len(TT))
