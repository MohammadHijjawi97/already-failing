import json,urllib.request,urllib.parse,time
out={}
for sp in ('2026_03',):
    off=0
    while True:
        u="https://datasets-server.huggingface.co/rows?"+urllib.parse.urlencode(dict(dataset="nebius/SWE-rebench-leaderboard",config="default",split=sp,offset=off,length=20))
        for a in range(6):
            try: d=json.load(urllib.request.urlopen(u,timeout=60)); break
            except Exception as e: time.sleep(4*(a+1)); d=None
        if not d or not d['rows']: break
        for r in d['rows']:
            x=r['row']; g=lambda v:v if isinstance(v,list) else json.loads(v)
            out[x['instance_id']]=dict(f2p=g(x['FAIL_TO_PASS']),p2p=g(x['PASS_TO_PASS']),base=x['base_commit'],img=x['docker_image'],trunc=r.get('truncated_cells'))
        off+=20
        if off>=d['num_rows_total']: break
json.dump(out,open('p2p.json','w'))
print(len(out),[k for k,v in out.items() if v['trunc']][:5])
