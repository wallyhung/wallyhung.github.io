"""Apply a verified content patch to an isolated Git checkout before committing.
No deployment or Git command is executed here.
"""
import json,sys,hashlib
from pathlib import Path
from stage_release import allowed,digest

def apply(source,current,patch):
    source,current,patch=[Path(p).resolve() for p in (source,current,patch)]
    if patch in (source,current) or source in patch.parents or current in patch.parents: raise ValueError('Patch must be separate')
    if not (patch/'manifest.json').exists(): return []
    m=json.loads((patch/'manifest.json').read_text(encoding='utf-8'))
    if m.get('changed') is not True or m.get('actual_deploy') is not False: raise ValueError('Bad manifest')
    target=source/'content/articles.json'
    if digest(target.read_bytes())!=m['source_before_sha256']: raise ValueError('Canonical content changed')
    output=[]
    for row in m['pages']:
        rel=row['path']
        if not allowed(rel): raise ValueError('Unexpected page')
        dst=current/rel
        if current not in dst.resolve().parents: raise ValueError('Unsafe target')
        src=patch/rel
        if not src.is_file() or digest(src.read_bytes())!=row['after']: raise ValueError('Bad patch bytes')
        if digest(dst.read_bytes() if dst.is_file() else None)!=row['before']: raise ValueError('Current page changed')
        output.append((dst,src.read_bytes()))
    if len({str(x[0]) for x in output})!=len(output): raise ValueError('Duplicate paths')
    # All hashes have been checked before any write. Caller must use disposable checkout.
    after=(patch/'content/articles.json').read_bytes()
    if digest(after)!=m['source_after_sha256']: raise ValueError('Bad candidate source bytes')
    if len(json.loads(after))!=m['records_after']: raise ValueError('Bad candidate record count')
    output.append((target,after))
    for dst,b in output:
        dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(b)
    return [str(x[0]) for x in output]
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--current',required=True);p.add_argument('--patch',required=True);a=p.parse_args()
    print(json.dumps(apply(a.source,a.current,a.patch)))


