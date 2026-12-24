"""Prepare a guarded, content-only release patch. No Git push or deployment."""
from pathlib import Path
import json,shutil,tempfile,sys,hashlib
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parent))
from update_content import transaction
from build_preview import build

def digest(b): return hashlib.sha256(b).hexdigest() if b is not None else None
def files(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*') if p.is_file()}
def allowed(k):
    import re
    # en/news/index.html lists the same open-data records, so it changes together with the Chinese pages.
    return k in ('sitemap.xml','en/news/index.html') or bool(re.fullmatch(r'(news|podcast)/(?:[a-z0-9][a-z0-9-]{0,79}/)?index\.html',k))
def stage(source,current,out,enable_news=True,enable_podcast=True,providers=None):
    source,current,out=map(lambda x:Path(x).resolve(),(source,current,out))
    if out.exists() or out==source or out==current or source in out.parents or current in out.parents: raise ValueError('Output must be isolated and absent')
    original=(source/'content/articles.json').read_bytes()
    existing=json.loads(original)
    kwargs=providers or {}
    next_records,logs=transaction(existing,enable_news,enable_podcast,**kwargs)
    if existing==next_records:
        return {'changed':False,'sources':logs,'reason':'No qualified new content; preserve published files'}
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t); src=tmp/'src'; shutil.copytree(source,src,ignore=shutil.ignore_patterns('__pycache__'))
        # The English skills page reads the size of each download file, kept next to the source folder.
        downloads=source.parent/'en/skills/download'
        if downloads.is_dir(): shutil.copytree(downloads,tmp/'en/skills/download')
        a=build(src,tmp/'old',False)
        (src/'content/articles.json').write_text(json.dumps(next_records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        b=build(src,tmp/'new',False)
        old,new=files(a),files(b)
        if old.keys()-new.keys(): raise ValueError('Deletion forbidden')
        delta=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
        # Articles that were read and turned down are recorded and change no page.
        listed=lambda records: [r for r in records if r.get('status')!='rejected']
        if not delta and listed(existing)!=listed(next_records) or any(not allowed(k) for k in delta): raise ValueError('Unexpected changed page')
        # Compare every affected current page to same-version generated baseline.
        # An operator's manual edit or new file makes the complete transaction fail closed.
        for rel in delta:
            p=current/rel
            current_data=p.read_bytes() if p.is_file() else None
            if current_data!=old.get(rel): raise ValueError('Live page differs from canonical build: '+rel)
        if (source/'content/articles.json').read_bytes()!=original: raise ValueError('Source changed concurrently')
        out.mkdir(parents=True)
        for rel in delta:
            p=out/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(new[rel])
        record=out/'content/articles.json';record.parent.mkdir();record.write_bytes((src/'content/articles.json').read_bytes())
        manifest={'changed':True,'sources':logs,'records_before':len(existing),'records_after':len(next_records),'source_before_sha256':digest(original),'source_after_sha256':digest(record.read_bytes()),'pages':[{'path':k,'before':digest(old.get(k)),'after':digest(new[k])} for k in delta],'actual_deploy':False}
        (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        return manifest
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--current',required=True);p.add_argument('--output',required=True);p.add_argument('--enable-news',action='store_true');p.add_argument('--enable-podcast',action='store_true');a=p.parse_args()
    import link_check
    print(json.dumps(stage(a.source,a.current,a.output,a.enable_news,a.enable_podcast,providers={'link_provider':link_check.check}),ensure_ascii=False))

