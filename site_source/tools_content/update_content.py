"""Autonomous content transaction using the ONE versioned content store.
Outputs a staged JSON file only. Does not mutate the source or deploy.
Enable each verified source once; no daily human approvals.
"""
import argparse, json, math, os, re, subprocess, sys, tempfile, threading, time, xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from content_support import validate, fingerprint, title_key
from autonomous_news import read_source, extract, draft, prepare_release
from regional_news import live as regional_live, merge as regional_merge
from nbs_news import live as nbs_live, merge as nbs_merge
from trip_news import live as trip_live, merge as trip_merge
from eurostat_price_news import live as price_live, merge as price_merge
from sec_news import merge as sec_merge
from cn_media_news import SOURCES as CN_MEDIA, merge as cn_media_merge
from news_judge import reviewed_collect as cn_media_collect  # nothing is listed unread
import en_original_news
import robots_gate
robots_gate.install()  # covers every source module here; the isolated SEC process checks in sec_news.py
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

# The whole workflow job is stopped at its limit (timeout-minutes in daily-content.yml). The added source
# only gets what is left after keeping time back for page generation, checks, commit and push.
JOB_SECONDS=60*60
CLOSING_SECONDS=5*60
SEC_SECONDS=180
SEC_MINIMUM=30  # with less than this left it is not started
SETUP_SECONDS=120  # assumed already used when the workflow did not record its start
LOADED=time.time()

def job_started(env=None):
    """When the job began, as recorded by its first step."""
    try: started=float((os.environ if env is None else env)['OH_JOB_STARTED'])
    except (KeyError,ValueError): return LOADED-SETUP_SECONDS
    return min(started,LOADED) if math.isfinite(started) else LOADED-SETUP_SECONDS

def sec_isolated(existing,seconds,command=None):
    """Collect in a separate process, which is killed when the time is up: nothing keeps running."""
    command=command or [sys.executable,str(Path(__file__).with_name('sec_news.py'))]
    request=json.dumps({'urls':[r.get('source_url') for r in existing],'seconds':seconds})
    try: done=subprocess.run(command,input=request,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=seconds)
    except subprocess.TimeoutExpired: raise TimeoutError('stopped after %d seconds' % seconds) from None
    if done.returncode: raise OSError(done.stderr.strip().splitlines()[-1][:150] if done.stderr.strip() else 'exit %d' % done.returncode)
    out=json.loads(done.stdout)
    return out['records'],out['sha'],out['report']

# Longest each source may take; a source still running after that is abandoned and the run goes on.
SOURCE_SECONDS=45
CN_SECONDS=2700  # fetching, then a free model reads each new article
ENGLISH_SECONDS=100
PODCAST_SECONDS=60
LINK_SECONDS=150
MINIMUM_SECONDS=10

def bounded(call,seconds):
    """Run one source in a background thread and give up after the given time. It only returns data."""
    box={}
    def run():
        try: box['value']=call()
        except BaseException as e: box['error']=e
    thread=threading.Thread(target=run,daemon=True); thread.start(); thread.join(seconds)
    if thread.is_alive(): raise TimeoutError('stopped after %d seconds' % seconds)
    if 'error' in box: raise box['error']
    return box['value']

def transaction(existing,enable_news,enable_podcast,news_provider=read_source,podcast_provider=None,regional_provider=regional_live,nbs_provider=nbs_live,trip_provider=trip_live,price_provider=price_live,price_merge_fn=price_merge,sec_provider=sec_isolated,started=None,clock=time.time,cn_media_provider=cn_media_collect,english_provider=None,timeout=None,link_provider=None):
    rows=list(existing); log={}
    def within(cap,call):
        left=(job_started() if started is None else started)+JOB_SECONDS-CLOSING_SECONDS-clock()
        return bounded(call,timeout or max(MINIMUM_SECONDS,min(cap,left)))
    for x in rows: validate(x)
    if len({(x['kind'],x['id']) for x in rows})!=len(rows): raise ValueError('Baseline duplicate IDs')
    if enable_news:
        try:
            data,sha=within(SOURCE_SECONDS,news_provider); r=draft(extract(data)); rows,mode=prepare_release(rows,data,r,True)
            log['news']={'status':mode,'source_sha256':sha}
        except Exception as e:
            log['news']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
        for source in ('hk_hotel','sg_hotel'):
            try:
                r,sha=within(SOURCE_SECONDS,lambda: regional_provider(source)); rows,mode=regional_merge(rows,r)
                log[source]={'status':mode,'source_sha256':sha}
            except Exception as e:
                log[source]={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
        for source,provider,merge_source in (("cn_nbs_service",nbs_provider,nbs_merge),("tripcom_accommodation",trip_provider,trip_merge)):
            try:
                r,sha=within(SOURCE_SECONDS,provider); rows,mode=merge_source(rows,r)
                log[source]={"status":mode,"source_sha256":sha}
            except Exception as e:
                log[source]={"status":"skipped","reason":type(e).__name__+": "+str(e)[:150]}
        # Chinese trade media. Each source reports on its own line, so a failing one is visible.
        try:
            known={r.get('source_url') for r in rows}
            found=within(CN_SECONDS,lambda: cn_media_provider(known))
        except Exception as e:
            found={source:{'error':type(e).__name__+': '+str(e)[:150]} for source in CN_MEDIA}
        for source,result in found.items():
            entry={'status':'skipped','reason':result.get('error','')}
            if 'paused' in result:
                entry={'status':'paused','reason':result['paused']}
            elif 'error' not in result:
                try:
                    rows,mode=cn_media_merge(rows,result['records'],keys=result.get('keys'))
                    entry={'status':mode,'source_sha256':result['sha'],'candidates':len(result['records'])}
                    if result.get('problems'): entry['degraded']='; '.join(dict.fromkeys(result['problems']))[:200]
                    for r in result.get('turned_down',[]):
                        if all(x['id']!=r['id'] and fingerprint(x)!=fingerprint(r) for x in rows): rows.append(r)
                    if result.get('turned_down'): entry['turned_down']=len(result['turned_down'])
                except Exception as e:
                    entry={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
            if result.get('rejected'): entry['refused']=[list(x) for x in result['rejected'][:15]]
            if result.get('tally'): entry['tally']=result['tally']
            log['cn_media_'+source]=entry
        # Nothing English is fetched here: the Chinese list takes its English items from the English site's
        # own list (content/en_ai_news.json), translated by the scheduled task. A provider is passed in tests only.
        if english_provider is None:
            pass
        elif not en_original_news.due(datetime.fromtimestamp(clock(),timezone.utc)):
            for source in en_original_news.SOURCES: log[source+'_original']={'status':'not_due'}
        else:
            try:
                known={r.get('source_url') for r in rows}
                found=within(ENGLISH_SECONDS,lambda: english_provider(known))
            except Exception as e:
                found={source:{'error':type(e).__name__+': '+str(e)[:150]} for source in en_original_news.SOURCES}
            for source,result in found.items():
                entry={'status':'skipped','reason':result.get('error','')}
                if 'paused' in result:
                    entry={'status':'paused','reason':result['paused']}
                elif 'error' not in result:
                    try:
                        rows,mode=en_original_news.merge(rows,result['records'])
                        entry={'status':mode,'source_sha256':result['sha'],'candidates':len(result['records'])}
                        if result.get('problems'): entry['degraded']='; '.join(dict.fromkeys(result['problems']))[:200]
                    except Exception as e:
                        entry={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
                if result.get('rejected'): entry['refused']=[list(x) for x in result['rejected'][:15]]
                if result.get('tally'): entry['tally']=result['tally']
                log[source+'_original']=entry
        try:
            r,sha=within(SOURCE_SECONDS,price_provider); rows,mode=price_merge_fn(rows,r)
            log['eurostat_hotel_price']={'status':mode,'source_sha256':sha}
        except Exception as e:
            log['eurostat_hotel_price']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
    if enable_podcast:
        try:
            def fetch_show():
                permitted(FEED); return get(FEED)
            xml=within(PODCAST_SECONDS,podcast_provider or fetch_show)
            rows,count=merge_owned(rows,xml,True)
            log['podcast']={'status':'added' if count else 'unchanged','count':count}
        except Exception as e:
            log['podcast']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
    # The added source runs last, so every earlier source is already collected, and gets only the time the
    # job can spare: a slow or hung source is stopped and the run still publishes what the others found.
    if enable_news:
        seconds=min(SEC_SECONDS,(job_started() if started is None else started)+JOB_SECONDS-CLOSING_SECONDS-clock())
        if seconds<SEC_MINIMUM:
            log['sec_results']={'status':'skipped','reason':'not enough time left in the job'}
        else:
            try:
                candidates,sha,report=sec_provider(rows,seconds)
                rows,mode=sec_merge(rows,candidates)
                log['sec_results']={'status':mode,'source_sha256':sha,**report}
            except Exception as e:
                log['sec_results']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
    # Every listed original is opened again; one that cannot be is taken off the list.
    if link_provider:
        left=(job_started() if started is None else started)+JOB_SECONDS-CLOSING_SECONDS-clock()
        try:
            rows,log['original_links']=within(LINK_SECONDS,lambda: link_provider(rows,max(5,min(LINK_SECONDS,left)-30)))
        except Exception as e:
            log['original_links']={'status':'skipped','reason':type(e).__name__+': '+str(e)[:150]}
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

