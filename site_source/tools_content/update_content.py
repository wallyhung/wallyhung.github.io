"""Autonomous content transaction using the ONE versioned content store.
Outputs a staged JSON file only. Does not mutate the source or deploy.
Enable each verified source once; no daily human approvals.
"""
import argparse, json, os, re, sys, tempfile, threading, xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from content_support import validate, fingerprint, title_key
from autonomous_news import read_source, extract, draft, prepare_release
from regional_news import live as regional_live, merge as regional_merge
from nbs_news import live as nbs_live, merge as nbs_merge
from trip_news import live as trip_live, merge as trip_merge
from prnasia_news import live as prnasia_live, merge as prnasia_merge
from eurostat_price_news import live as price_live, merge as price_merge
from sec_news import live as sec_live, merge as sec_merge
from themes import assign_themes
from autonomous_podcast import FEED, permitted, get, extract as podcast_extract

def _intro_map(xml):
    """Full public show introductions keyed by episode id; classification input only.

    The on-site summary can be a placeholder link-only sentence.  Future episodes
    must be classified from their real title + complete published introduction.
    No transcript, no new claims, no model calls; capped at 1500 characters.
    """
    from autonomous_podcast import Text
    try:
        c=ET.fromstring(xml).find('channel')
    except (ET.ParseError, ValueError):
        return {}
    out={}
    for item in c.findall('item'):
        link=(item.findtext('link') or '').strip()
        m=re.fullmatch(r'https://www\.ximalaya\.com/sound/(\d+)',link)
        if not m: continue
        p=Text(); p.feed(item.findtext('description') or '')
        d=' '.join(''.join(p.parts).split())
        mm=re.search(r'【本期介绍】(.*?)【时间轴】',d)
        body=mm[1].strip() if mm else re.split(r'【时间轴】',d)[0].strip()
        if 20<=len(body)<=1500: out['xmly-'+m[1]]=body
    return out

def merge_owned(existing,xml,enabled=False,now=None):
    now=now or datetime.now(timezone.utc)
    candidates=podcast_extract(xml,now)
    if not enabled: return list(existing),0
    intros=_intro_map(xml)
    rows=list(existing)
    approved=[x for x in existing if x['kind']=='insight' and x.get('status')=='published' and x.get('public_approved')]
    ids={x['id'] for x in existing if x['kind']=='insight'}
    urls={fingerprint(x) for x in approved}
    # Preserve manually approved cross-platform articles; titles alone never hide distinct RSS items.
    manual=[x for x in approved if not x['id'].startswith('xmly-')]
    count=0
    for item in candidates:
        validate(item,now)
        if item['id'] in ids or fingerprint(item) in urls: continue
        from datetime import timedelta
        match=[x for x in manual if title_key(x['title'])==title_key(item['title']) and abs(datetime.fromisoformat(x['published_at'])-datetime.fromisoformat(item['published_at']))<=timedelta(days=1)]
        if len(match)==1: continue
        r={**item,'status':'published','public_approved':True,'source_verified':True,'approval_basis':'owner_public_feed_v2'}
        if r['id'] in intros: r['introduction']=intros[r['id']]
        rows.append(r); ids.add(r['id']); urls.add(fingerprint(r)); count+=1
    return rows,count

# Seconds; above the source's own budget, so this only acts when something hangs.
HARD_LIMITS={'sec_results':180}

def bounded(call,seconds):
    """Run call() but give up after `seconds`."""
    box={}
    def run():
        try: box['value']=call()
        except BaseException as e: box['error']=e
    worker=threading.Thread(target=run,daemon=True)
    worker.start(); worker.join(seconds)
    if worker.is_alive():
        raise TimeoutError('stopped after %s seconds' % seconds)
    if 'error' in box: raise box['error']
    return box['value']

def transaction(existing,enable_news,enable_podcast,news_provider=read_source,podcast_provider=None,regional_provider=regional_live,nbs_provider=nbs_live,trip_provider=trip_live,prnasia_provider=prnasia_live,price_provider=price_live,price_merge_fn=price_merge,sec_provider=sec_live,limits=None):
    rows=list(existing); log={}
    for x in rows: validate(x)
    if len({(x['kind'],x['id']) for x in rows})!=len(rows): raise ValueError('Baseline duplicate IDs')
    if enable_news:
        try:
            data,sha=news_provider(); r=draft(extract(data)); rows,mode=prepare_release(rows,data,r,True)
            log['news']={'status':mode,'source_sha256':sha}
        except Exception as e:
            log['news']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
        for source in ('hk_hotel','sg_hotel'):
            try:
                r,sha=regional_provider(source); rows,mode=regional_merge(rows,r)
                log[source]={'status':mode,'source_sha256':sha}
            except Exception as e:
                log[source]={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
        for source,provider,merge_source in (("cn_nbs_service",nbs_provider,nbs_merge),("tripcom_accommodation",trip_provider,trip_merge)):
            try:
                r,sha=provider(); rows,mode=merge_source(rows,r)
                log[source]={"status":mode,"source_sha256":sha}
            except Exception as e:
                log[source]={"status":"skipped","reason":type(e).__name__+": "+str(e)[:150]}
        try:
            candidates,sha=prnasia_provider(); rows,mode=prnasia_merge(rows,candidates)
            log['prnasia_hotel']={'status':mode,'source_sha256':sha}
        except Exception as e:
            log['prnasia_hotel']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
        try:
            r,sha=price_provider(); rows,mode=price_merge_fn(rows,r)
            log['eurostat_hotel_price']={'status':mode,'source_sha256':sha}
        except Exception as e:
            log['eurostat_hotel_price']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
    if enable_podcast:
        try:
            if podcast_provider is None:
                permitted(FEED); xml=get(FEED)
            else: xml=podcast_provider()
            rows,count=merge_owned(rows,xml,True)
            log['podcast']={'status':'added' if count else 'unchanged','count':count}
        except Exception as e:
            log['podcast']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
    # The added source runs last, so every earlier source is already collected, and it has a hard
    # wall-clock limit: a hang there is abandoned and the run still publishes what the others found.
    if enable_news:
        try:
            candidates,sha,report=bounded(lambda: sec_provider(rows),(limits or HARD_LIMITS)['sec_results'])
            rows,mode=sec_merge(rows,candidates)
            log['sec_results']={'status':mode,'source_sha256':sha,**report}
        except Exception as e:
            log['sec_results']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
    rows=assign_themes(rows)
    unclassified=[r for r in rows if r.get('theme_unclassified')]
    if unclassified:
        log['theme_unclassified']={'count':len(unclassified),
            'titles':[r['title'] for r in unclassified],
            'reason':'标题＋完整节目介绍的确定性关键词得分低于阈值，无法可靠归类',
            'action':'保留在「全部」，记录原因，不调用付费 AI'}
    return rows,log
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--current',required=True,type=Path); p.add_argument('--staged',required=True,type=Path)
    p.add_argument('--enable-news',action='store_true');p.add_argument('--enable-podcast',action='store_true')
    a=p.parse_args()
    if a.current.resolve()==a.staged.resolve() or a.staged.exists(): raise ValueError('Staging must be new and separate')
    before=a.current.read_bytes(); old=json.loads(before)
    rows,log=transaction(old,a.enable_news,a.enable_podcast)
    a.staged.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.staged.with_suffix('.tmp')
    if tmp.exists(): raise ValueError('Staging temp exists')
    tmp.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    os.replace(tmp,a.staged)
    assert a.current.read_bytes()==before
    print(json.dumps({'changed':rows!=old,'records_before':len(old),'records_after':len(rows),'sources':log,'source_preserved':True},ensure_ascii=False))
if __name__=='__main__': main()

