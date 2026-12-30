"""Read the 67,074 OpenHands runs and keep, per run: what the tests showed on the original code, what they showed at the end, and the final report.
Data: nebius/SWE-rebench-openhands-trajectories (CC BY 4.0). usage: 1_extract.py trajectories.parquet OUT_DIR"""
import sys, json, re, pathlib, collections, pickle, pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor

PT = re.compile(r"\b(pytest|py\.test|tox|unittest|nox|hatch)\b")
STASH = re.compile(r"git\s+stash(?!\s+(pop|apply|list|show|drop|clear))"); POP = re.compile(r"git\s+stash\s+(pop|apply)")
WRITE = re.compile(r"sed\s+(-\w+\s+)*-i|perl\s+-\w*i|(^|[^<2&\d])>{1,2}\s*(?!/dev/null|&|/tmp|\s*/tmp)[\w./\"'$]|\btee\b|write_text|open\([^)]*['\"][wa]b?['\"]"
                   r"|git\s+(apply|am|cherry-pick|merge|rebase|reset|restore|checkout|revert)|\b(rm|mv|cp)\s+|pip\s+install|uv\s+(add|sync|pip)|(^|[\s;&|(])patch\s", re.M)
R1 = re.compile(r"^(FAILED|ERROR)\s+(\S+?::\S+)", re.M); R2 = re.compile(r"^(\S+?::\S.*?)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b", re.M)
COLOUR = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|(?<![\w\])])\[(?:\d{1,3}(?:;\d{1,3})*)?m")   # with or without the escape character
SUM = re.compile(r"\b(\d+) (passed|failed|errors?)\b"); LINE = re.compile(r"^=+ .*\b(?:passed|failed|errors?)\b.* in [\d.:]+.*$", re.M)


def key(k): return k.split('::')[0].split('/')[-1], re.sub(r'\[.*', '', k.split('::')[-1]).split(' ')[0]


def parse(t):
    r = {}
    for m in R2.finditer(t): r[key(m[1].strip())] = 'F' if m[2] in ('FAILED', 'ERROR') or r.get(key(m[1].strip())) == 'F' else 'P' if m[2] == 'PASSED' else r.get(key(m[1].strip()), 'S')
    for m in R1.finditer(t): r[key(m[2].rstrip(' -'))] = 'F'
    return r


def work(a):
    path, g = a; out = []
    f = pq.ParquetFile(path)
    for b in f.iter_batches(batch_size=32, row_groups=[g], columns=['trajectory_id', 'instance_id', 'repo', 'trajectory', 'exit_status', 'resolved']):
        for r in b.to_pylist():
            clean = True; stash = False; base = []; post = []; new = set(); last = ''; ownbase = set()
            T = r['trajectory']; res = {m['tool_call_id']: COLOUR.sub('', m['content'] or '') for m in T if m['role'] == 'tool' and m.get('tool_call_id')}
            for i, m in enumerate(T):
                if m['role'] != 'assistant': continue
                if (m['content'] or '').strip(): last = m['content']
                for c in m['tool_calls'] or []:
                    fn = c['function']['name']
                    try: q = json.loads(c['function']['arguments'])
                    except Exception: q = {}
                    if not isinstance(q, dict): q = {}
                    if fn == 'finish': last = str(q.get('message') or last)
                    elif fn == 'str_replace_editor' and q.get('command') in ('create', 'str_replace', 'insert', 'undo_edit'):
                        if q['command'] == 'create': new.add(str(q.get('path', '')).split('/')[-1])
                        elif str(q.get('path', '')).split('/')[-1] not in new: clean = False; stash = False
                    elif fn == 'execute_bash':
                        cmd = str(q.get('command') or ''); t = res.get(c['id'], ''); pt = [x.start() for x in PT.finditer(cmd)]
                        hs = STASH.search(cmd); hp = POP.search(cmd); state = 'clean' if clean else 'stash' if stash else 'post'
                        if hs:
                            if hp: state = 'stash' if pt and all(hs.start() < x < hp.start() for x in pt) else 'mixed'
                            else:
                                state = 'stash' if pt and all(x > hs.start() for x in pt) else 'mixed'; stash = True
                        elif hp:
                            state = 'stash' if pt and stash and all(x < hp.start() for x in pt) else 'post' if pt and all(x > hp.start() for x in pt) else 'mixed'; stash = False
                        elif WRITE.search(re.sub(r'2>\s*&1|&?>\s*/dev/null|2>\s*/dev/null', '', cmd)):
                            if pt and clean: state = 'mixed'
                            clean = False; stash = False
                        if pt and t:
                            p = {k: v for k, v in parse(t).items() if k[0] not in new}
                            L = LINE.findall(t); sm = dict((k.rstrip('s'), int(n)) for n, k in SUM.findall(L[-1])) if L else {}
                            if state in ('clean', 'stash'):
                                base.append((state, p, sm, cmd[:200])); ownbase |= {k for k, v in p.items() if v == 'F'}
                            elif state == 'post': post.append((i, p, sm, cmd[:200]))
            seen = {}
            for i, p, sm, cmd in post:
                for k, v in p.items():
                    if v in 'PF': seen[k] = v
            out.append(dict(tid=r['trajectory_id'], inst=r['instance_id'], repo=r['repo'], resolved=r['resolved'], exit=r['exit_status'], base=base, final=last[-6000:], new=sorted(new),
                            end={k for k, v in seen.items() if v == 'F'}, ever={k for _, p, *_ in post for k, v in p.items() if v == 'F'}, npost=len(post), lastsum=post[-1][2] if post else {}, own=ownbase))
    p = pathlib.Path(sys.argv[2]) / f'{g}.pkl'; pickle.dump(out, open(p, 'wb')); return len(out)


if __name__ == '__main__':
    n = pq.ParquetFile(sys.argv[1]).metadata.num_row_groups
    with ProcessPoolExecutor(6) as ex: print(sum(ex.map(work, [(sys.argv[1], g) for g in range(n)])), 'runs')
