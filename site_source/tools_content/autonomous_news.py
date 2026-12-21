"""Autonomous news: narrow, source-authorized data template; no deployment."""
import hashlib, json, math, re, sys, time, urllib.request, urllib.error, urllib.robotparser
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlencode, urlsplit
from pathlib import Path

BASE='https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/tour_occ_nim'
POLICY='https://ec.europa.eu/eurostat/help/copyright-notice'
SERIES={'freq':'M','unit':'NR','nace_r2':'I551','c_resid':'TOTAL','geo':'EU27_2020'}
AGENT='OrientalHorizonPublicDataValidation/1.0 (+https://orientalhorizon.com.cn/)'
def query(params): return BASE+'?'+urlencode([('lang','EN'),*SERIES.items(),*params])
URL=query([('lastTimePeriod','18')])
def rights(source, url):
    # No self-approval by the model. Exact host/path + permitted EU-owned series only.
    u=urlsplit(url)
    if source!='eurostat_tour_occ_nim' or u.scheme!='https' or u.hostname!='ec.europa.eu' or u.path!=urlsplit(BASE).path or u.username or u.password or u.port not in (None,443):
        return False
    from urllib.parse import parse_qs
    q=parse_qs(u.query)
    return all(q.get(k)==[v] for k,v in SERIES.items()) and set(q)<=set(SERIES)|{'lang','lastTimePeriod','time'} and q.get('lang')==['EN']
def fetch(url):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kw): return None
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request(url,headers={'User-Agent':AGENT,'Accept':'application/json, text/plain;q=0.8'})
    for attempt in range(3):
        try:
            with op.open(req,timeout=25) as res:
                b=res.read(2000001)
                if res.status!=200 or len(b)>2000000: raise ValueError('Invalid response size/status')
                return b
        except (urllib.error.URLError,TimeoutError) as e:
            if isinstance(e,urllib.error.HTTPError) and e.code not in (429,500,502,503,504): raise
            if attempt==2: raise
            time.sleep(2**attempt)
def read_source():
    robot=urllib.robotparser.RobotFileParser()
    try: robot.parse(fetch('https://ec.europa.eu/robots.txt').decode('utf-8').splitlines())
    except urllib.error.HTTPError as e:
        if e.code not in (404,410): raise
    else:
        if not robot.can_fetch(AGENT,URL): raise ValueError('Robots deny')
    if not rights('eurostat_tour_occ_nim',URL): raise ValueError('Rights gate')
    raw=fetch(URL); return json.loads(raw),hashlib.sha256(raw).hexdigest()
def parse_time(x):
    d=datetime.fromisoformat(x.replace('Z','+00:00'))
    if d.tzinfo is None: raise ValueError('Unknown data update timezone')
    return d.astimezone(timezone.utc)
def category(d,k):
    c=d['dimension'][k]['category']['index']
    if isinstance(c,list): c={v:i for i,v in enumerate(c)}
    if not isinstance(c,dict) or set(c.values())!=set(range(len(c))): raise ValueError('Bad dimension index')
    return c
def integer(x):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or x<0 or int(x)!=x: raise ValueError('Invalid nights')
    return int(x)
def extract(d,now=None):
    now=now or datetime.now(timezone.utc)
    if d.get('class')!='dataset' or not isinstance(d.get('id'),list) or set(d['id'])!=set(SERIES)|{'time'}: raise ValueError('Wrong dataset dimensions')
    if str(d.get('source','')).lower() not in ('eurostat','estat'): raise ValueError('Wrong or unidentified source')
    for k,v in SERIES.items():
        if category(d,k)!={v:0}: raise ValueError('Scope mismatch '+k)
    times=category(d,'time')
    if not times or len(times)>24: raise ValueError('Unexpected time dimension')
    if d['size']!=[len(category(d,k)) for k in d['id']]: raise ValueError('Bad dimension sizes')
    updated=parse_time(d['updated'])
    if updated>now or (now-updated).days>60: raise ValueError('Bad or stale source update')
    values=d['value']; statuses=d.get('status',{})
    def cell(i):
        if isinstance(values,list): return values[i] if i<len(values) else None
        return values.get(str(i))
    def status(i):
        if isinstance(statuses,list): return statuses[i] if i<len(statuses) else ''
        return statuses.get(str(i),'')
    good={}
    for period,i in times.items():
        if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',period): raise ValueError('Bad month')
        if datetime.fromisoformat(period+'-01T00:00:00+00:00')>now: continue
        v=cell(i)
        if v is None: continue
        good[period]=(integer(v),str(status(i) or '').strip())
    if not good: raise ValueError('No data')
    current=max(good)
    prior=str(int(current[:4])-1)+current[4:]
    if prior not in good or not good[prior][0]: raise ValueError('Missing comparison')
    # Only final, provisional, or estimated; unknown/confidential/break flags reject.
    a,af=good[current]; b,bf=good[prior]
    if any(x not in ('','p','e','ep','pe') for x in (af,bf)): raise ValueError('Unsupported quality status')
    if (now-datetime.fromisoformat(current+'-01T00:00:00+00:00')).days>150: raise ValueError('Stale reference month')
    pct=((Decimal(a)-Decimal(b))*100/Decimal(b)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)
    return dict(period=current,prior=prior,nights=a,prior_nights=b,pct=str(pct),flags=[af,bf],updated=updated.isoformat(),updated_original=datetime.fromisoformat(d['updated'].replace('Z','+00:00')).isoformat())
def draft(f):
    p=f['period']; prior=f['prior']; a=f['nights']; b=f['prior_nights']; pct=Decimal(f['pct'])
    cn=lambda x: x[:4]+'\u5e74'+str(int(x[5:]))+'\u6708'
    change=('\u540c\u6bd4\u589e\u957f'+str(pct)+'%' if pct>0 else '\u540c\u6bd4\u4e0b\u964d'+str(-pct)+'%' if pct<0 else '\u540c\u6bd4\u57fa\u672c\u6301\u5e73')
    note=('\u6570\u636e\u542b\u521d\u6b65\u6216\u4f30\u7b97\u503c\uff0c\u540e\u7eed\u53ef\u80fd\u4fee\u8ba2\u3002' if any(f['flags']) else '')
    title=cn(p)+'\u6b27\u76df\u9152\u5e97\u53ca\u7c7b\u4f3c\u4f4f\u5bbf\u670d\u52a1\u4f4f\u5ba2\u591c\u6570'+change
    summary='\u636e\u6b27\u76df\u7edf\u8ba1\u5c40\uff0c'+cn(p)+'\u6b27\u76df27\u56fd\u9152\u5e97\u53ca\u7c7b\u4f3c\u4f4f\u5bbf\u673a\u6784\u4f4f\u5ba2\u591c\u6570\u4e3a'+f'{a:,}'+'\u591c\uff0c'+cn(prior)+'\u4e3a'+f'{b:,}'+'\u591c\uff0c'+change+'\u3002'+note+'\u6570\u636e\u66f4\u65b0\u65e5\u671f\uff1a'+f['updated_original'][:10]+'\u3002\u672c\u7ad9\u636e\u539f\u6570\u636e\u8ba1\u7b97\u6574\u7406\uff0c\u6b27\u76df\u7edf\u8ba1\u5c40\u4e0d\u5bf9\u6b64\u6574\u7406\u8d1f\u8d23\u3002'
    # No demand projection or automatic pricing claims. Strictly separate commentary.
    impact='\u7ecf\u8425\u89c2\u5bdf\uff1a\u9152\u5e97\u53ef\u5c06\u4f4f\u5ba2\u591c\u6570\u4f5c\u4e3a\u6b27\u6d32\u4f4f\u5bbf\u9700\u6c42\u7684\u4e00\u4e2a\u89c2\u5bdf\u6307\u6807\uff0c\u7ed3\u5408\u81ea\u8eab\u5ba2\u6e90\u7ed3\u6784\u3001\u9884\u8ba2\u8fdb\u5ea6\u548c\u5f53\u5730\u9700\u6c42\u9a8c\u8bc1\uff1b\u4e0d\u76f4\u63a5\u63a8\u5bfc\u623f\u4ef7\u3001\u5165\u4f4f\u7387\u6216\u4e2d\u56fd\u9152\u5e97\u9700\u6c42\u3002'
    url=query([('time',p),('time',prior)])
    assert rights('eurostat_tour_occ_nim',url)
    return dict(id='eurostat-hotel-nights-'+p,kind='news',published_at=f['updated_original'],title=title,summary=summary,impact=impact,source_name='Eurostat (\u6b27\u76df\u7edf\u8ba1\u5c40)',source_url=url,category='\u65c5\u6e38\u9700\u6c42',status='sample',public_approved=False,source_verified=True,original_date_type='dataset_updated',license='Eurostat EU-owned statistical data; source acknowledged; adapted in Chinese',rights_url=POLICY,source_id='eurostat_tour_occ_nim',facts=f)
def qualify(d,r):
    # Independent recomputation from response; no caller-controlled approval flags.
    expected=draft(extract(d))
    if r!=expected or not rights(expected['source_id'],expected['source_url']): raise ValueError('Candidate changed or rights denied')
    return {'quality_passed':True,'source_rights_passed':True,'production_approved':False}

def prepare_release(existing,d,r,enabled=False):
    """Pure content transaction. No real publication; caller must explicitly enable test or deploy."""
    qualify(d,r)
    if not enabled: return list(existing),'disabled'
    ids=[(x.get('kind'),x.get('id')) for x in existing]
    if len(ids)!=len(set(ids)): raise ValueError('Existing duplicate IDs')
    candidate={**r,'status':'published','public_approved':True,'approval_basis':'automatic_source_and_fact_gate_v1'}
    result=list(existing)
    for i,x in enumerate(existing):
        if (x.get('kind'),x.get('id'))==('news',r['id']):
            if x.get('source_id')!=r['source_id'] or x.get('source_url')!=r['source_url'] or x.get('approval_basis')!='automatic_source_and_fact_gate_v1' or x.get('status')!='published' or not x.get('public_approved'):
                raise ValueError('Refuse overwrite of non-automatic record')
            old=x['facts']; new=r['facts']
            comparison=lambda f:{k:v for k,v in f.items() if k not in ('updated','updated_original')}
            if comparison(old)==comparison(new): return result,'unchanged'
            if parse_time(new['updated'])<=parse_time(old['updated']): raise ValueError('Non-newer revision')
            candidate['first_published_at']=x.get('first_published_at',x['published_at'])
            candidate['revision_history']=list(x.get('revision_history',[]))+[old]
            result[i]=candidate
            return result,'revised'
        if x.get('kind')=='news' and x.get('source_url')==r['source_url']: raise ValueError('Refuse duplicate source')
    candidate['first_published_at']=r['published_at']
    return result+[candidate],'added'

def release_checks(d,r):
    unchanged=[{'kind':'news','id':'existing-manual','source_url':'https://example.com/old','status':'published','public_approved':True}]
    off,st=prepare_release(unchanged,d,r); assert off==unchanged and st=='disabled'
    one,st=prepare_release(unchanged,d,r,enabled=True); assert st=='added' and one[:-1]==unchanged and one[-1]['public_approved']
    again,st=prepare_release(one,d,r,enabled=True); assert st=='unchanged' and again==one
    # A corrupted result can never enter the transaction.
    try: prepare_release(one,d,{**r,'summary':r['summary']+' 999%'},True)
    except ValueError: pass
    else: raise AssertionError('Bad draft entered publish transaction')
    # Existing manual record with same ID must not be overwritten.
    try: prepare_release([{'kind':'news','id':r['id'],'source_url':r['source_url']}],d,r,True)
    except ValueError: pass
    else: raise AssertionError('Manual content overwritten')
    return one[-1]

def run(out):
    d,sha=read_source(); f=extract(d); r=draft(f); gate=qualify(d,r); eligible=release_checks(d,r)
    Path(out).mkdir(parents=True,exist_ok=True)
    (Path(out)/'source.json').write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')
    (Path(out)/'draft.json').write_text(json.dumps(r,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'status':'qualified_preview','source_sha256':sha,'fact_gate':gate,'draft':r,'isolated_release_candidate':eligible,'release_transaction_tests':5,'hospitalitynet_auto_publish':rights('hospitalitynet','https://www.hospitalitynet.org/rss/news.xml')},ensure_ascii=False))

def self_test():
    import copy
    now=datetime.now(timezone.utc)
    latest=now.strftime('%Y-%m')
    prev=str(now.year-1)+latest[4:]
    dim={k:{'category':{'index':{v:0}}} for k,v in SERIES.items()}
    dim['time']={'category':{'index':{prev:0,latest:1}}}
    sample={'class':'dataset','source':'ESTAT','id':list(SERIES)+['time'],'size':[1]*len(SERIES)+[2],'dimension':dim,'updated':now.isoformat(),'value':{'0':100,'1':110},'status':{'1':'p'}}
    f=extract(sample,now); assert f['pct']=='10.0' and f['flags']==['p','']
    r=draft(f); assert qualify(sample,r)['quality_passed']
    for changes in ({'source':'Unknown'},{'size':[2,1,1,1,1,2]},{'value':{'1':110}},{'value':{'0':0,'1':110}},{'value':{'0':100,'1':-110}},{'status':{'1':'c'}},{'updated':'2020-01-01T00:00:00+00:00'}):
        s={**sample,**changes}
        try: extract(s,now)
        except ValueError: pass
        else: raise AssertionError('Accepted invalid response')
    s=copy.deepcopy(sample); s['dimension']['geo']['category']['index']={'CN':0}
    try: extract(s,now)
    except ValueError: pass
    else: raise AssertionError('Accepted wrong geography')
    for changes in ({'summary':r['summary']+' 999%'},{'public_approved':True},{'source_url':'https://evil.example/'},{'facts':{**f,'nights':999}}):
        try: qualify(sample,{**r,**changes})
        except ValueError: pass
        else: raise AssertionError('Accepted forged draft')
    assert not rights('hospitalitynet','https://www.hospitalitynet.org/rss/news.xml')
    assert not rights('eurostat_tour_occ_nim',URL.replace('EU27_2020','CN'))
    assert not rights('eurostat_tour_occ_nim',URL.replace('ec.europa.eu','evil.example'))
    assert not rights('eurostat_tour_occ_nim',URL+'&geo=CN')
    release_checks(sample,r)
    # A newer official revision stays on the same article URL and keeps its old facts.
    earlier={**sample,'updated':(now.replace(microsecond=0)-__import__('datetime').timedelta(seconds=2)).isoformat()}
    prev_r=draft(extract(earlier,now))
    one,_=prepare_release([],earlier,prev_r,True)
    revised={**sample,'value':{'0':100,'1':120}}
    new_r=draft(extract(revised,now))
    result,mode=prepare_release(one,revised,new_r,True)
    assert mode=='revised' and len(result)==1 and result[0]['revision_history'][0]['nights']==110
    assert result[0]['facts']['nights']==120 and result[0]['first_published_at']==prev_r['published_at']
    print('Autonomous gate tests: 24 passed')

if __name__=='__main__':
    self_test()
    if len(sys.argv)>1: run(sys.argv[1])


