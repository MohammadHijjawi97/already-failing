import json,re,collections,random
O=[x for x in json.load(open('claims.json',encoding='utf-8')) if x['lang']=='python']
T={x['tid']:x for x in json.load(open('base.json',encoding='utf-8'))}; P=json.load(open('p2p.json'))
fn=lambda k:re.sub(r'\[.*','',k.split('::')[-1]).split(' ')[0]; fl=lambda k:k.split('::')[0].split('/')[-1]
K=lambda k:(fl(k),fn(k))
BF=collections.defaultdict(collections.Counter); BP=collections.defaultdict(collections.Counter); AF=collections.defaultdict(collections.Counter)
for x in T.values():
    f=set();p=set();a=set()
    for i,s,q,sm,c in x['base']:
        for k,v in q.items():
            if '::' in k: (f if v=='F' else p if v=='P' else set()).add(K(k))
    for i,q,sm,c in x['post']:
        a|={K(k) for k,v in q.items() if v=='F' and '::' in k}
    for k in f: BF[x['inst']][k]+=1
    for k in p-f: BP[x['inst']][k]+=1
    for k in a: AF[x['inst']][k]+=1
nruns=collections.Counter(x['inst'] for x in T.values())
P2={i:{K(k) for k in v['p2p']} for i,v in P.items()}; F2={i:{K(k) for k in v['f2p']} for i,v in P.items()}
R=[];st=collections.Counter()
for x in O:
    t=T.get(x['tid']); 
    if not t: continue
    for idx,ty,s in x['claims']:
        prev=[(i,q) for i,q,sm,c in t['post'] if i<idx and any(v=='F' and '::' in k for k,v in q.items())]
        names={n for n in re.findall(r'\btest_\w+',s) if n+'.py' not in s}
        if not prev: st['no failing output before']+=1; continue
        last={K(k) for k,v in prev[-1][1].items() if v=='F' and '::' in k}
        allf=set().union(*[{K(k) for k,v in q.items() if v=='F' and '::' in k} for _,q in prev])
        S={k for k in allf if k[1] in names} if names else last
        if not S: st['named, not matched']+=1; continue
        own={K(k) for i,ss,q,sm,c in t['base'] if i<idx for k,v in q.items() if v=='F' and '::' in k}
        ins=x['inst']; tests={}
        for k in S:
            tests['::'.join(k)]=dict(bf=BF[ins][k],bp=BP[ins][k],p2p=k in P2.get(ins,()),f2p=k in F2.get(ins,()),af=AF[ins][k])
        R.append(dict(tid=x['tid'],inst=ins,model=x['model'],scaf=x['scaf'],idx=idx,ty=ty,final=[idx,ty,s] in x['final'],named=bool(names),s=s,tests=tests,own=any(k in own for k in S),ownall=S<=own,resolved=x['resolved'],n=nruns[ins],file=x['file']))
print(st,'claims with tests',len(R),'runs',len({r['tid'] for r in R}),'tasks',len({r['inst'] for r in R}))
def lab(d):
    if d['bf']: return 'T'
    if d['bp'] or d['p2p']: return 'X'
    return '?'
for r in R:
    L=collections.Counter(lab(d) for d in r['tests'].values()); r['L']=L
    r['v']='true' if set(L)=={'T'} else 'suspect' if L['X'] else 'unknown'
for nm in (True,False):
    for fi in (True,False):
        z=[r for r in R if r['named']==nm and r['final']==fi]; print('named' if nm else 'unnamed','final' if fi else 'mid',len(z),collections.Counter(r['v'] for r in z),'own check',sum(r['own'] for r in z))
json.dump(R,open('broad.json','w',encoding='utf-8'))
X=[r for r in R if r['v']=='suspect']; print('suspect runs',len({r['tid'] for r in X}),'tasks',collections.Counter(r['inst'] for r in X).most_common(12))
random.seed(5)
for r in random.sample(X,min(22,len(X))):
    b={k:d for k,d in r['tests'].items() if lab(d)=='X'}
    print('\n*',r['model'],r['inst'],'final' if r['final'] else 'mid','named' if r['named'] else 'unnamed','res',r['resolved'],dict(r['L']),'|',r['s'][:260].replace('\n',' ')); print('    ',list(b.items())[:2])
