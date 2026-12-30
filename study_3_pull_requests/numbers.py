"""Study 3: every number, from rows.csv. usage: numbers.py [rows.csv]"""
import collections, csv, math, pathlib, sys
R = list(csv.DictReader(open(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).with_name('rows.csv'), encoding='utf-8'))); n = len(R); print(n, 'pull requests, one per project, with GitHub Actions on the commit the agent started from')


def share(k, n):                                   # Wilson range, 95%
    p = k / n; z = 1.96; d = 1 + z * z / n; m = p + z * z / 2 / n; h = z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n); return f'{k} of {n} = {p:.0%} (95% {(m - h) / d:.0%} to {(m + h) / d:.0%})'


C = [r for r in R if r['claim'] == 'yes']; print(len(C), 'say that a test fails and that this is old or unrelated')
B = [r for r in C if r['start_commit'] != 'no test step']; G = [r for r in B if r['start_commit'] == 'green']; X = [r for r in B if r['start_commit'] == 'red']
print('a test step ran on the start commit:', len(B)); print('  all test steps passed there:', share(len(G), len(B)))
E = [r for r in G if r['last_commit'] != 'no test step']; print('  passed there, and test steps ran on the last commit too:', len(E), '- all passed:', share(sum(r['last_commit'] == 'green' for r in E), len(E)))
print('reason in the text, start commit green:', dict(collections.Counter(r['reason'] for r in G).most_common()), '- red:', dict(collections.Counter(r['reason'] for r in X).most_common()))
print('  the machine or its setup:', share(sum(r['reason'] == 'machine' for r in G), len(G))); print('  the text says anything about CI:', share(sum(r['text_speaks_of_ci'] == 'yes' for r in G), len(G)))
N = [r for r in G if r['names_a_test'] == 'yes']; print('start commit green and the test is named:', len(N), '- in the CI log of that commit:', dict(collections.Counter(r['named_test_in_start_log'] or 'not named there' for r in N).most_common()))
print('by month:', {m: f"{sum(r['start_commit'] == 'green' for r in B if r['month'] == m)} of {sum(r['month'] == m for r in B)}" for m in sorted({r['month'] for r in B})})
F = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else __file__).with_name('control.csv')
if F.exists():                                     # pull requests of the same tool and months whose text does not blame an old failure
    X = list(csv.DictReader(open(F, encoding='utf-8'))); T = [r for r in X if r['start_commit'] != 'no test step']; g = sum(r['start_commit'] == 'green' for r in T); K = len(G) + g
    P = lambda x: math.comb(len(B), x) * math.comb(len(T), K - x) / math.comb(len(B) + len(T), K); p0 = P(len(G))
    print('control:', len(X), 'pull requests without the excuse. A test step ran on the start commit:', len(T), '- all passed:', share(g, len(T)))
    print('  difference between the two groups, Fisher test, two-sided: p =', f'{sum(P(x) for x in range(max(0, K - len(T)), min(len(B), K) + 1) if P(x) <= p0 * (1 + 1e-9)):.2g}')
