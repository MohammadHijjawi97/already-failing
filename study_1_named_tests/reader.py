"""Text of a tool result. The tools store it in different places: content, error, or (Cursor) nested in content.success / content.failure."""
import re,ast,json
from extract import txt
COLOUR=re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|(?<![\w\])])\[(?:\d{1,3}(?:;\d{1,3})*)?m")   # with or without the escape character
def body(q):
    c=q.get('content')
    if isinstance(c,dict):      # Cursor nests the result: content.success or content.failure
        for k in ('success','failure'):
            if isinstance(c.get(k),dict) and 'exitCode' in c[k]: return c[k].get('interleavedOutput') or (c[k].get('stdout') or '')+(c[k].get('stderr') or '')
    t=txt(c); e=q.get('error')
    if t.strip() or not e: return t
    try: d=ast.literal_eval(e) if isinstance(e,str) else e
    except Exception:
        try: d=json.loads(e)
        except Exception: return str(e)
    return txt(d.get('output') or d.get('stdout') or '')+txt(d.get('stderr') or '') if isinstance(d,dict) else str(d)
def text(q): return COLOUR.sub('',body(q or {}))
