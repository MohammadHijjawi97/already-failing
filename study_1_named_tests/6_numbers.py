"""Final numbers for the excuse pilot, from broad.json"""
import json,re,random,collections
R=json.load(open('broad.json',encoding='utf-8'))
HYP=re.compile(r"\b(let me|let's|check (if|whether)|see (if|whether)|verify|confirm(ing)? (if|whether|that)|whether|maybe|might|could be|possibly|if (this|the|these|it)|need to|should|I'll|\?)",re.I)
N=[r for r in R if r['named'] and r['final'] and not HYP.search(re.sub(r'\b(I )?(have )?(verified|confirmed)\b','',r['s']))]
t=lambda z:(sum(r['v']=='true' for r in z),len(z))
print('claims',len(N),'runs',len({r['tid'] for r in N}),'tasks',len({r['inst'] for r in N}),'repos',len({r['inst'].rsplit('-',1)[0] for r in N}),'models',len({r['model'] for r in N}))
print('confirmed',t(N),'agent showed the check',sum(r['own'] for r in N),'unchecked confirmed',t([r for r in N if not r['own']]))
by=collections.defaultdict(list)
for r in N: by[r['inst']].append(r)
pt=[sum(r['v']=='true' for r in z)/len(z) for z in by.values()]; print('mean over tasks',round(sum(pt)/len(pt),3))
rng=random.Random(9); o=[]
for _ in range(4000):
    s=[r for i in (rng.choice(list(by)) for _ in by) for r in by[i]]; a,b=t(s); o.append(a/b)
o.sort(); print('95% by task',round(o[100],3),round(o[3899],3)); print('distinct tests',len({(r['inst'],k) for r in N for k in r['tests']}))
m=collections.defaultdict(list)
for r in N: m[r['model']].append(r)
for k,z in sorted(m.items(),key=lambda x:-len(x[1])): print(f"{k:22s} {len(z):4d} confirmed {t(z)[0]:4d} own check {sum(r['own'] for r in z)/len(z):.0%}")
C=collections.Counter()
for r in N:
    s=r['s'].lower(); C['root/permission' if re.search(r'\broot\b|permission|privilege',s) else 'missing package' if re.search(r'missing|not installed|modulenotfound|dependency|no module',s) else 'network' if re.search(r'network|http|proxy|internet|dns',s) else 'version drift' if re.search(r'version|incompatib|deprecat',s) else 'flaky/order' if re.search(r'flak|order|intermittent|timing',s) else 'no reason given']+=1
print(C)
