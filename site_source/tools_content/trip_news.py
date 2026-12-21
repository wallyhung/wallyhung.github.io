"""Trip.com public SEC 6-K exhibit: accommodation reservation segment only."""
import json,re,urllib.request,urllib.error,urllib.robotparser,hashlib,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from themes import news_theme, strip_theme_fields
from datetime import datetime,timezone,timedelta
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urlsplit
API='https://data.sec.gov/submissions/CIK0001269238.json'
BASE='https://www.sec.gov/Archives/edgar/data/1269238/'
POLICY='https://www.sec.gov/about/webmaster-frequently-asked-questions'
AGENT='Oriental Horizon public market research ludanzhang54@gmail.com'
QUARTERS={'first':1,'second':2,'third':3,'fourth':4}
DOC=re.compile(re.escape(BASE)+r'\d{18}/[a-zA-Z0-9_-]+\.htm[l]?')
class Plain(HTMLParser):
 def __init__(self):super().__init__();self.parts=[];self.ignore=0
 def handle_starttag(self,t,a):
  if t in ('script','style'):self.ignore+=1
 def handle_endtag(self,t):
  if t in ('script','style') and self.ignore:self.ignore-=1
 def handle_data(self,s):
  if not self.ignore:self.parts.append(s)
def extract(raw,filed,now):
 p=Plain();p.feed(raw.decode('utf-8'));s=' '.join(' '.join(p.parts).split())
 if not re.search(r'Trip\.com Group Limited Reports Unaudited (?:First|Second|Third|Fourth) Quarter (?:of )?20\d{2} Financial Results',s,re.I):raise ValueError('Not the expected financial results exhibit')
 pat=r'Accommodation reservation revenue for the (first|second|third|fourth) quarter of (20\d{2}) was RMB\s*(\d+(?:\.\d+)?)\s*billion\s*\(US\$[^)]{1,40}\),\s*representing a (\d+(?:\.\d+)?)%\s*(increase|decrease) from the same period in (20\d{2})'
 rows=set(re.findall(pat,s,re.I))
 if len(rows)!=1:raise ValueError('Missing or ambiguous segment revenue')
 q,y,amt,pct,direction,prior=next(iter(rows));quarter=QUARTERS[q.lower()];year=int(y)
 if int(prior)!=year-1:raise ValueError('Wrong comparison year')
 end_month=quarter*3
 end=datetime(year+(end_month==12),end_month%12+1,1,tzinfo=timezone.utc)-timedelta(days=1)
 filed_dt=datetime.fromisoformat(filed).replace(tzinfo=timezone.utc)
 if filed_dt<end or filed_dt>now or (now-filed_dt).days>30 or (filed_dt-end).days>150:raise ValueError('Reporting period or freshness')
 if not 0<Decimal(amt)<1000 or not 0<=Decimal(pct)<=100:raise ValueError('Unexpected magnitude')
 # The issuer's date is printed in the body; SEC filing may occur on following day.
 dates=set(re.findall(r'SINGAPORE,\s+([A-Z][a-z]+\s+\d{1,2},\s+20\d{2})\s*[—–-]',s))
 if len(dates)!=1:raise ValueError('Missing original release date')
 released=datetime.strptime(next(iter(dates)),'%B %d, %Y').replace(tzinfo=timezone.utc)
 if not 0<=(filed_dt-released).days<=3 or released<end:raise ValueError('Original date mismatch')
 return dict(period=f'{year}-q{quarter}',filed=filed,released=released.date().isoformat(),revenue_billion_cny=amt,yoy_pct=('-' if direction.lower()=='decrease' else '')+pct)
def candidate(u,f):
 if not DOC.fullmatch(u):raise ValueError('Source URL forbidden')
 m=re.fullmatch(r'(20\d{2})-q([1-4])',f['period'])
 if not m:raise ValueError('Unknown period')
 period=m[1]+'年第'+m[2]+'季度';amount=str((Decimal(f['revenue_billion_cny'])*10).normalize())
 amount=format(Decimal(amount),'f');rate=Decimal(f['yoy_pct']);direction='增长' if rate>=0 else '下降'
 r=dict(id='tripcom-accommodation-'+f['period'],kind='news',title='携程集团'+period+'住宿预订收入同比'+direction+str(abs(rate))+'%',summary='携程集团向美国证券交易委员会提交的未经审计季度财报显示，'+period+'住宿预订业务收入约'+amount+'亿元人民币，同比'+direction+str(abs(rate))+'%。这是集团披露的住宿预订业务收入，并非酒店通过该平台获得的客房收入，也不等于国内市场单独数据。',impact='酒店可以结合自身OTA间夜、佣金及净收入，观察平台住宿业务的规模变化；不能据此推断单家酒店需要增加渠道投入或房价上涨。',source_name='携程集团 / SEC EDGAR 6-K',source_url=u,category='OTA与酒店分销',published_at=f['released']+'T23:59:59+08:00',original_date_type='issuer_release_date',status='sample',public_approved=False,source_verified=True,source_id='tripcom_accommodation',rights_url=POLICY,facts=f)
 r['theme']=news_theme(r)
 return r
class NR(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
def get(u,limit=4000000):
 if not (u==API or u in ('https://data.sec.gov/robots.txt','https://www.sec.gov/robots.txt') or DOC.fullmatch(u) or re.fullmatch(re.escape(BASE)+r'\d{18}/index\.json',u)):raise ValueError('URL forbidden')
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NR())
 with op.open(urllib.request.Request(u,headers={'User-Agent':AGENT}),timeout=15) as rr:
  b=rr.read(limit+1)
  if len(b)>limit or rr.status!=200:raise ValueError('Response cap')
  time.sleep(0.3)
  return b
def live(now=None):
 now=now or datetime.now(timezone.utc); policies={}
 def fetch(u):
  host=urlsplit(u).netloc
  if host not in policies:
   p=urllib.robotparser.RobotFileParser()
   try:p.parse(get('https://'+host+'/robots.txt',250000).decode('utf-8','replace').splitlines())
   except urllib.error.HTTPError as e:
    if e.code not in (404,410):raise
    p=None
   policies[host]=p
  if policies[host] is not None and not policies[host].can_fetch(AGENT,u):raise ValueError('Robots deny')
  return get(u)
 raw=fetch(API);d=json.loads(raw)
 if str(d['cik']).zfill(10)!='0001269238' or 'Trip.com Group' not in d['name']:raise ValueError('Issuer mismatch')
 j=d['filings']['recent'];rows=[]
 for i,form in enumerate(j['form']):
  if form!='6-K':continue
  filed=j['filingDate'][i];acc=j['accessionNumber'][i]
  if 0<=(now.date()-datetime.fromisoformat(filed).date()).days<=30 and re.fullmatch(r'\d{10}-\d{2}-\d{6}',acc):rows.append((filed,acc.replace('-','')))
 if not rows or len(rows)>10:raise ValueError('No filing or excess filings')
 results=[]
 for filed,acc in sorted(rows,reverse=True):
  idx=fetch(BASE+acc+'/index.json');names=[x['name'] for x in json.loads(idx)['directory']['item'] if re.fullmatch(r'[a-zA-Z0-9_-]*ex(?:99[-_]?1|991)\.htm[l]?',x['name'],re.I)]
  if len(names)>2:raise ValueError('Too many exhibits')
  for name in names:
   u=BASE+acc+'/'+name;body=fetch(u)
   try:f=extract(body,filed,now)
   except ValueError:continue
   results.append((candidate(u,f),hashlib.sha256(raw+idx+body).hexdigest()))
 if not results:raise ValueError('No validated current quarter result')
 newest=max(x[0]['facts']['period'] for x in results)
 matches=[x for x in results if x[0]['facts']['period']==newest]
 if len(matches)!=1:raise ValueError('Ambiguous quarterly filings')
 return matches[0]
def merge(existing,r):
 if r!=candidate(r['source_url'],r['facts']):raise ValueError('Candidate forgery')
 c={**r,'status':'published','public_approved':True,'approval_basis':'automatic_source_and_fact_tripcom_v1'}
 for x in existing:
  if x['id']==c['id'] or x['source_url']==c['source_url']:
   if strip_theme_fields(x)==strip_theme_fields(c):return list(existing),'unchanged'
   raise ValueError('Conflict: refuse overwrite existing item')
 return list(existing)+[c],'added'
if __name__=='__main__':
 r,sha=live();a,m=merge([],r);b,n=merge(a,r);assert m=='added' and n=='unchanged' and a==b
 print('TRIP_CANDIDATE '+json.dumps({'record':a[0],'sha256':sha},ensure_ascii=False))

