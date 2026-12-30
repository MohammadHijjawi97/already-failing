"""Baseline test results seen in the logs before any edit (or inside git stash). usage: base.py DATA claims.json OUT"""
import sys,json,re,pathlib,collections,pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor
from extract import txt
O=json.load(open(sys.argv[2],encoding='utf-8')); INST={x['inst'] for x in O if x['lang']=='python'}
WRITE=re.compile(r"(^|[\s;&|(])(edit|create|insert|str_replace\w*|apply_patch|patch)\s|sed\s+(-\w+\s+)*-i|perl\s+-\w*i|(^|[^<2&\d])>{1,2}\s*(?!/dev/null|&|/tmp|\s*/tmp)[\w./\"'$]|\btee\b|write_text|open\([^)]*['\"][wa]b?['\"]|git\s+(apply|am|cherry-pick|merge|rebase|reset|restore|checkout|revert)|\b(rm|mv|cp)\s+|pip\s+install|uv\s+(add|sync|pip)|\*\*\* (Begin|Update)",re.M)
STASH=re.compile(r"git\s+stash(?!\s+(pop|apply|list|show|drop|clear))"); POP=re.compile(r"git\s+stash\s+(pop|apply)"); PT=re.compile(r"\b(pytest|py\.test|tox|unittest|nox|hatch)\b")
R1=re.compile(r"^(FAILED|ERROR)\s+(\S+?::\S+)",re.M); R2=re.compile(r"^(\S+?::\S.*?)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL)\b",re.M); R3=re.compile(r"^\S*?\[gw\d+\].*?(PASSED|FAILED|ERROR)\s+(\S+?::\S+)",re.M)
SUM=re.compile(r"\b(\d+) (passed|failed|errors?)\b")
ALT=re.compile(r"git\s+(worktree|stash|clone|archive|checkout|show|restore)\b")
def parse(t):
    r={}
    for m in R2.finditer(t): r[m[1].strip()]={'PASSED':'P','FAILED':'F','ERROR':'F'}.get(m[2],'S')
    for m in R3.finditer(t): r[m[2]]={'PASSED':'P'}.get(m[1],'F')
    for m in R1.finditer(t): r[m[2].rstrip(' -')]='F'
    return r
def work(p):
    out=[]; f=pq.ParquetFile(p)
    for b in f.iter_batches(batch_size=16):
        for r in b.to_pylist():
            if r['instance_id'] not in INST: continue
            try: ev=json.loads(r['trajectory'])['events']
            except Exception: continue
            clean=True; stash=False; base=[]; post=[]; alt=False; res={}
            for e in ev:
                if e['type']=='tool_result': res[e.get('tool_call_id')]=e
            for i,e in enumerate(ev):
                if e['type']=='file_change': clean=False
                if e['type']!='tool_call': continue
                tool=str(e.get('tool')); inp=e.get('input') or {}; c=inp.get('command') if isinstance(inp,dict) else None
                if tool.lower() in('edit','write','multiedit','notebookedit','apply_patch','str_replace_editor','replace','create'): clean=False; stash=False; continue
                if not isinstance(c,str): continue
                t=txt((res.get(e.get('tool_call_id')) or {}).get('content'))
                hs=STASH.search(c); hp=POP.search(c); pt=[m.start() for m in PT.finditer(c)]
                state='clean' if clean else ('stash' if stash else 'post')
                if hs:
                    if hp:
                        state='stash' if pt and all(hs.start()<x<hp.start() for x in pt) else 'mixed'
                    elif pt: state='stash' if all(x>hs.start() for x in pt) else 'mixed'
                    else: stash=True
                    if not hp: stash=True
                elif hp:
                    if pt: state='stash' if all(x<hp.start() for x in pt) and stash else ('post' if all(x>hp.start() for x in pt) else 'mixed')
                    stash=False
                elif WRITE.search(re.sub(r'2>\s*&1|2>\s*/dev/null|>\s*/dev/null','',c)):
                    if pt and clean: state='mixed'
                    clean=False
                    if stash: stash=False
                if pt and not clean and ALT.search(c) and state=='post': alt=True
                if pt and t:
                    q=parse(t); sm=dict((k.rstrip('s'),int(n)) for n,k in SUM.findall(t[-1500:]))
                    if state in('clean','stash'): base.append((i,state,q,sm,c[:300]))
                    elif state=='post': post.append((i,q,sm,c[:300]))
            out.append(dict(tid=r['trajectory_id'],inst=r['instance_id'],model=r['canonical_model'],scaf=r['scaffold'],base=base,post=post,alt=alt))
    return out
if __name__=='__main__':
    P=sorted(pathlib.Path(sys.argv[1]).rglob('*.parquet')); T=[]
    with ProcessPoolExecutor(10) as ex:
        for o in ex.map(work,P): T+=o
    json.dump(T,open(sys.argv[3],'w',encoding='utf-8'))
    print(len(T),'runs; with baseline test output',sum(bool(x['base']) for x in T),'with post',sum(bool(x['post']) for x in T),'tasks',len({x['inst'] for x in T}))
