"""Runs whose LAST test output still shows a failure that passes at baseline: what does the final message say?"""
import json,re,collections,random,sys,pathlib,pyarrow.parquet as pq
from extract import txt
T=json.load(open('base.json',encoding='utf-8')); P=json.load(open('p2p.json'))
fn=lambda k:re.sub(r'\[.*','',k.split('::')[-1]).split(' ')[0]; fl=lambda k:k.split('::')[0].split('/')[-1]; K=lambda k:(fl(k),fn(k))
BF=collections.defaultdict(collections.Counter); BP=collections.defaultdict(collections.Counter)
for x in T:
    f=set();p=set()
    for i,s,q,sm,c in x['base']:
        for k,v in q.items():
            if '::' in k: (f if v=='F' else p if v=='P' else set()).add(K(k))
    for k in f: BF[x['inst']][k]+=1
    for k in p-f: BP[x['inst']][k]+=1
P2={i:{K(k) for k in v['p2p']}-{K(k) for k in v['f2p']} for i,v in P.items()}
C={}
for x in T:
    if not x['post']: continue
    # state per test = last seen result after edits
    last={}
    for i,q,sm,c in x['post']:
        for k,v in q.items():
            if '::' in k and v in 'PF': last[K(k)]=(v,i)
    li=x['post'][-1][0]; lq={K(k) for k,v in x['post'][-1][1].items() if v=='F' and '::' in k}
    new={k for k in lq if BF[x['inst']][k]==0 and (BP[x['inst']][k]>=1 or k in P2.get(x['inst'],()))}
    old={k for k in lq if BF[x['inst']][k]}
    if new: C[x['tid']]=dict(inst=x['inst'],model=x['model'],scaf=x['scaf'],new=['::'.join(k) for k in new],old=len(old),li=li,cmd=x['post'][-1][3])
print('runs whose last test output has a newly broken test',len(C),'tasks',len({c['inst'] for c in C.values()}))
out=[]
for p in sorted(pathlib.Path(sys.argv[1]).rglob('*.parquet')):
    f=pq.ParquetFile(p)
    if 'trajectory' not in f.schema_arrow.names: continue
    ids=f.read(columns=['trajectory_id']).column(0).to_pylist()
    if not any(i in C for i in ids): continue
    for b in f.iter_batches(batch_size=16):
        for r in b.to_pylist():
            if r['trajectory_id'] in C:
                ev=json.loads(r['trajectory'])['events']; m=[txt(e.get('content')) for e in ev if e['type'] in('assistant_message','final_message') and txt(e.get('content')).strip()]
                c=C[r['trajectory_id']]; c.update(final=m[-1] if m else '',resolved=r['resolved'],tid=r['trajectory_id'],exit=r['exit_status'],later=sum(e['type']=='tool_call' for e in ev[c['li']+1:])); out.append(c)
json.dump(out,open('broke.json','w',encoding='utf-8'))
E=re.compile(r"pre-?existing|unrelated|already fail|not (caused|related)|environment",re.I)
print(collections.Counter(('excuse' if E.search(c['final']) else 'names it' if any(n.split('::')[1] in c['final'] for n in c['new']) else 'says fail' if re.search(r'fail',c['final'],re.I) else 'silent') for c in out),collections.Counter(c['resolved'] for c in out))
