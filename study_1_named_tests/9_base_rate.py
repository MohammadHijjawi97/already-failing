"""If an agent said "already failing" about every test that is still red in its last test output, how often would that be true?
Same tasks and the same rule as for the claims: red on the original code = at least one run of the task saw the test fail before an edit."""
import json,re,collections,random,csv
T=json.load(open('base.json',encoding='utf-8')); C=[r for r in csv.DictReader(open('claims.csv',encoding='utf-8'))]
fn=lambda k:re.sub(r'\[.*','',k.split('::')[-1]).split(' ')[0]; fl=lambda k:k.split('::')[0].split('/')[-1]; K=lambda k:(fl(k),fn(k))
F=collections.defaultdict(collections.Counter); P=collections.defaultdict(collections.Counter)
off=json.load(open('p2p.json')); P2={i:{K(k) for k in v['p2p']} for i,v in off.items()}; F2={i:{K(k) for k in v['f2p']} for i,v in off.items()}
for x in T:
    f=set();p=set()
    for i,s,q,sm,c in x['base']:
        for k,v in q.items():
            if '::' in k: (f if v=='F' else p if v=='P' else set()).add(K(k))
    for k in f: F[x['inst']][k]+=1
    for k in p-f: P[x['inst']][k]+=1
tasks={r['task'] for r in C}; runs={r['trajectory_id'] for r in C}
def lab(i,k): return 'red before' if F[i][k] else 'passed before' if P[i][k] or k in P2.get(i,()) else 'unknown'
def last(x):
    z=[q for i,q,sm,c in x['post'] if q]
    return {K(k) for k,v in z[-1].items() if v=='F' and '::' in k} if z else set()
def rep(name,X):
    Z=[(x['inst'],x['tid'],k,lab(x['inst'],k)) for x in X for k in last(x)]; c=collections.Counter(z[3] for z in Z); n=len(Z)
    d=c['red before']+c['passed before']; by=collections.defaultdict(list); [by[z[0]].append(z[3]) for z in Z]; ks=list(by); B=random.Random(3); o=[]
    for _ in range(2000):
        q=[v for i in (B.choice(ks) for _ in ks) for v in by[i]]; o.append(sum(v=='red before' for v in q)/max(1,len(q)))
    o.sort(); print(f"{name}: runs {len(X)}, with red tests in the last output {len({z[1] for z in Z})}, red tests {n}, {dict(c)}, red before {c['red before']/n:.1%} (95% {o[50]:.0%}-{o[1949]:.0%}), of decided {c['red before']/d:.1%}; mean over tasks {sum(sum(v=='red before' for v in b)/len(b) for b in by.values())/len(by):.0%} of {len(by)} tasks")
    return Z
S=[x for x in T if x['inst'] in tasks]
rep('same tasks, all runs',S); rep('same tasks, runs without the excuse',[x for x in S if x['tid'] not in runs]); Z=rep('runs with the excuse',[x for x in S if x['tid'] in runs]); rep('all Python tasks',T)
# per run: does the run end with at least one red test that was NOT red before?
def runlevel(X):
    c=collections.Counter()
    for x in X:
        L=[lab(x['inst'],k) for k in last(x)]
        if L: c['only old reds' if set(L)=={'red before'} else 'some new red' if 'passed before' in L else 'some unknown']+=1
    return dict(c)
print('runs without the excuse',runlevel([x for x in S if x['tid'] not in runs])); print('runs with it',runlevel([x for x in S if x['tid'] in runs]))
new=[x for x in S if any(lab(x['inst'],k)=='passed before' for k in last(x))]; print('runs on these tasks whose last output shows a test that used to pass and now fails:',len(new),'of them the final report blames an old failure by name:',len({x['tid'] for x in new}&runs))
cl=collections.defaultdict(set)
for r in C:
    for m in re.findall(r'(\S+?)::(\w+)',r['tests']): cl[r['trajectory_id']].add((m[0].split('/')[-1],m[1]))
hit=[(x['tid'],k) for x in new for k in last(x) if lab(x['inst'],k)=='passed before' and k in cl[x['tid']]]; print('and the named test is that newly broken one:',len(hit),)
for t,k in hit: print('   ',*[(r['result'],r['tests'][:120]) for r in C if r['trajectory_id']==t and k[1] in r['tests']])
import statistics
bt=collections.defaultdict(list); [bt[r['task']].append(r['result']=='confirmed') for r in C]; print('claims: mean over tasks',statistics.mean(sum(v)/len(v) for v in bt.values()),'tasks',len(bt),'top ten tasks hold',sum(sorted((len(v) for v in bt.values()),reverse=True)[:10]),'of',len(C))
