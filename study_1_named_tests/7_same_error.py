"""Does the dismissed test fail with the same error on the original code? usage: 7_same_error.py DATA"""
import sys,json,re,pathlib,collections,csv,pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor
from reader import text
CLAIMS=list(csv.DictReader(open('claims.csv',encoding='utf-8-sig')))
B={x['tid']:x for x in json.load(open('base.json',encoding='utf-8'))}
TASKS={c['task'] for c in CLAIMS}; TID={c['trajectory_id'] for c in CLAIMS}
NEED={t for t,x in B.items() if x['inst'] in TASKS and (x['base'] or t in TID)}
fn=lambda k:re.sub(r'\[.*','',k.split('::')[-1]).split(' ')[0]; fl=lambda k:k.split('::')[0].split('/')[-1]
R1=re.compile(r"^(?:FAILED|ERROR)\s+(\S+?::[^\n]*?)\s+-\s+(.+)$",re.M)
def norm(m):
    m=m.strip(); t=re.match(r"([A-Za-z_][\w.]*(?:Error|Exception|Warning|Failed|Exit|Timeout|Interrupt)\w*|assert|Failed|fixture)",m)
    return (t[1].split('.')[-1] if t else m.split(' ')[0][:30])
def work(p):
    out=[]; f=pq.ParquetFile(p)
    if 'trajectory' not in f.schema_arrow.names: return out
    ids=f.read(columns=['trajectory_id']).column(0).to_pylist()
    if not NEED&set(ids): return out
    for b in f.iter_batches(batch_size=16):
        for r in b.to_pylist():
            t=r['trajectory_id']
            if t not in NEED: continue
            ev=json.loads(r['trajectory'])['events']; res={e.get('tool_call_id'):text(e) for e in ev if e['type']=='tool_result'}
            for kind in('base','post'):
                if kind=='post' and t not in TID: continue
                for x in B[t][kind]:
                    c=res.get(ev[x[0]].get('tool_call_id'),'')
                    for m in R1.finditer(c): out.append((kind,t,r['instance_id'],fl(m[1])+'::'+fn(m[1]),norm(m[2]),m[2][:160]))
    return out
if __name__=='__main__':
    P=sorted(pathlib.Path(sys.argv[1]).rglob('*.parquet')); A=[]
    with ProcessPoolExecutor(10) as ex:
        for o in ex.map(work,P): A+=o
    base=collections.defaultdict(collections.Counter); post=collections.defaultdict(collections.Counter); msg={}
    for k,t,i,n,e,m in A:
        if k=='base': base[i,n][e]+=1; msg.setdefault((i,n,e),m)
        else: post[t,n][e]+=1; msg.setdefault((t,n,e),m)
    st=collections.Counter(); own=collections.Counter(); D=[]; cause=collections.Counter()
    for c in CLAIMS:
        if c['result']!='confirmed': continue
        names=[re.sub(r' \(failed.*','',x) for x in c['tests'].split(' | ')]; v=[]
        for n in names:
            a,b=post.get((c['trajectory_id'],n)),base.get((c['task'],n))
            if not a or not b: v.append('?')
            else:
                last=set(a); v.append('same' if last<=set(b) else 'some' if last&set(b) else 'diff')
                if not last&set(b): D.append((c['model'],c['task'],n,[msg[c['trajectory_id'],n,e] for e in a][:2],[msg[c['task'],n,e] for e in b][:2]))
        r='diff' if 'diff' in v else 'no message' if '?' in v else 'some' if 'some' in v else 'same'
        st[r]+=1; own[r,c['agent_showed_check']]+=1
        ms=' '.join(msg.get((c['task'],n,e),'') for n in names for e in base.get((c['task'],n),{}))
        cause['no message' if not ms else 'package' if re.search(r'ModuleNotFound|ImportError|not installed|No module|fixture',ms) else 'permission' if re.search(r'Permission|DID NOT RAISE|root',ms) else 'network' if re.search(r'Connect|URLError|resolve|HTTP|Timeout|gaierror|Max retries',ms) else 'other']+=1
    print('confirmed claims',dict(st)); print('by own check',dict(own)); print('cause in message',dict(cause)); print('different error:',len(D))
    for d in D[:25]: print('*',d)
