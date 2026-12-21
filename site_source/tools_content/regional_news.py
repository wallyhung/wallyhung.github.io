"""Two licensed public tourism datasets. Exact sources and bounded deterministic calculations."""
import csv,io,json,re,hashlib,urllib.request,urllib.error,urllib.robotparser
from datetime import datetime,timezone,timedelta
from decimal import Decimal,ROUND_HALF_UP
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

HK='https://www.tourism.gov.hk/datagovhk/hotelroomoccupancy/hotel_room_occupancy_rate_monthly_en.csv'
HK_POLICY='https://data.gov.hk/en/terms-and-conditions'
SG='https://data.gov.sg/api/action/datastore_search?resource_id=d_8e62605f0c1c948702b6ea0fe45242d3&limit=20'
SG_META='https://tablebuilder.singstat.gov.sg/api/table/tabledata/M550081'
SG_POLICY='https://data.gov.sg/open-data-licence'
AGENT='OrientalHorizonPublicDataValidation/1.0 (+https://orientalhorizon.com.cn/)'
MONTHS='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
class NR(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw): return None
def get(url,lim=2000000):
 if url not in (HK,SG,SG_META) and url not in {f'https://{urlsplit(x).netloc}/robots.txt' for x in (HK,SG,SG_META)}: raise ValueError('Source URL not allowlisted')
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NR())
 with op.open(urllib.request.Request(url,headers={'User-Agent':AGENT,'Accept':'*/*'}),timeout=25) as r:
  b=r.read(lim+1)
  if r.status!=200 or len(b)>lim: raise ValueError('Bad response')
  return b,r.headers.get('Last-Modified')
def fetch(url):
 u=urlsplit(url); rp=urllib.robotparser.RobotFileParser()
 try: rp.parse(get(u.scheme+'://'+u.netloc+'/robots.txt',250000)[0].decode(errors='replace').splitlines())
 except urllib.error.HTTPError as e:
  if e.code not in (404,410): raise
 else:
  if not rp.can_fetch(AGENT,url): raise ValueError('Robots deny')
 return get(url)
def num(v,lo=0,hi=100):
 if not re.fullmatch(r'\d+(?:\.\d+)?',str(v)): raise ValueError('Invalid numeric value')
 n=Decimal(str(v))
 if not Decimal(lo)<=n<=Decimal(hi): raise ValueError('Range')
 return n
def dt(s): return datetime.fromisoformat(s)
def check_period(period,updated,now):
 p=dt(period+'-01T00:00:00+00:00')
 if not updated.tzinfo or updated>now or (now-updated).days>60 or p>now or (now-p).days>150: raise ValueError('Stale or future data')
 if datetime(p.year+(p.month==12),p.month%12+1,1,tzinfo=timezone.utc)>updated.astimezone(timezone.utc): raise ValueError('Reporting period incomplete')
def pct(a,b): return (a-b).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)
def fmt(x): return format(x.normalize(),'f')
def cn(p): return p[:4]+'\u5e74'+str(int(p[5:]))+'\u6708'
def pp(diff): return ('\u4e0a\u5347'+fmt(diff) if diff>0 else '\u4e0b\u964d'+fmt(-diff) if diff<0 else '\u6301\u5e73\uff0c\u53d8\u53160')+'\u4e2a\u767e\u5206\u70b9'
def source_period(month):
 return str(int(month[:4])-1)+month[4:]
def hk_values(raw,modified,now=None):
 now=now or datetime.now(timezone.utc)
 rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
 if not rows or rows[0]!=['Year-Month','Hotel_room_occupancy_rate(%)']: raise ValueError('Unexpected HK schema')
 vals={}
 for row in rows[1:]:
  if len(row)!=2 or not re.fullmatch(r'20\d{2}(0[1-9]|1[0-2])',row[0]): raise ValueError('Unexpected HK period')
  k=row[0][:4]+'-'+row[0][4:]
  if k in vals: raise ValueError('Duplicate HK month')
  vals[k]=num(row[1])
 p=max(vals); prior=source_period(p)
 if prior not in vals: raise ValueError('No same-month comparison')
 upd=parsedate_to_datetime(modified); check_period(p,upd,now)
 return dict(period=p,prior=prior,current=fmt(vals[p]),previous=fmt(vals[prior]),pp=fmt(pct(vals[p],vals[prior])),updated=upd.isoformat())
def sg_values(raw,meta,now=None):
 now=now or datetime.now(timezone.utc)
 doc=json.loads(raw); d=doc['result']; m=json.loads(meta)['Data']
 if doc.get('success') is not True or d['resource_id']!='d_8e62605f0c1c948702b6ea0fe45242d3' or m['id']!='M550081' or m['datasource']!='SINGAPORE TOURISM BOARD' or m['frequency']!='Monthly' or 'gazetted hotels' not in m['footnote'].lower(): raise ValueError('SG scope mismatch')
 if len(d['records'])!=d['total']: raise ValueError('Incomplete SG dataset')
 rows={r['DataSeries'].strip():r for r in d['records']}
 if len(rows)!=len(d['records']): raise ValueError('Duplicate SG series')
 keys=('Average Hotel Occupancy Rate','Average Room Rate')
 occ,adr=(rows[k] for k in keys)
 periods=[k for k in occ if re.fullmatch(r'20\d{2}(?:'+ '|'.join(MONTHS)+r')',k) and occ[k] not in (None,'','na','-')]
 if not periods: raise ValueError('No SG data')
 key=max(periods,key=lambda x:(int(x[:4]),MONTHS.index(x[4:])))
 p=key[:4]+'-'+str(MONTHS.index(key[4:])+1).zfill(2); prior=source_period(p); old=prior[:4]+key[4:]
 vals=[num(occ[key]),num(occ[old]),num(adr[key],1,10000),num(adr[old],1,10000)]
 # Cross-check both periods and both measures against the official original table.
 tab={x['rowText']:x for x in m['row']}
 for name,series in zip(keys,(occ,adr)):
  t=tab[name]; columns={x['key']:x['value'] for x in t['columns']}
  if len(columns)!=len(t['columns']): raise ValueError('Duplicate SG period')
  for k in (key,old):
   if Decimal(columns[k[:4]+' '+k[4:]])!=Decimal(series[k]): raise ValueError('SG source disagreement')
 # Confirm declared units (see actual cloud probe log).
 units=[str(tab[k]['uoM']).lower() for k in keys]
 if units[0] not in ('percentage','percent','%','per cent') or units[1] not in ('dollars','singapore dollars','s$','dollar'): raise ValueError('SG unit mismatch: '+str(units))
 upd=datetime.strptime(m['dataLastUpdated'],'%d/%m/%Y').replace(tzinfo=timezone(timedelta(hours=8)))
 check_period(p,upd,now)
 return dict(period=p,prior=prior,current=fmt(vals[0]),previous=fmt(vals[1]),pp=fmt(pct(vals[0],vals[1])),adr=fmt(vals[2]),adr_prior=fmt(vals[3]),updated=upd.isoformat(),units=units)
def candidate(source,f):
 if source=='hk_hotel':
  title='\u9999\u6e2f'+cn(f['period'])+'\u9152\u5e97\u5ba2\u623f\u5165\u4f4f\u7387\u4e3a'+f['current']+'%'
  summary='\u636e\u9999\u6e2f\u7279\u533a\u653f\u5e9c\u6587\u5316\u4f53\u80b2\u53ca\u65c5\u6e38\u5c40\u53ca\u9999\u6e2f\u65c5\u6e38\u53d1\u5c55\u5c40\uff0c'+cn(f['period'])+'\u9152\u5e97\u5ba2\u623f\u5165\u4f4f\u7387\u4e3a'+f['current']+'%\uff0c'+cn(f['prior'])+'\u4e3a'+f['previous']+'%\uff0c\u540c\u6bd4'+pp(Decimal(f['pp']))+'\u3002\u6570\u636e\u6765\u6e90\uff1a\u9999\u6e2f\u7279\u533a\u653f\u5e9c\u53ca\u9999\u6e2f\u65c5\u6e38\u53d1\u5c55\u5c40\uff08DATA.GOV.HK\uff09\uff0c\u6570\u636e\u6743\u5229\u5f52\u539f\u6743\u5229\u4eba\uff1b\u672c\u7ad9\u636e\u539f\u6570\u5b57\u8ba1\u7b97\u3002'
  url=HK; name='Hong Kong CSTB / HKTB / DATA.GOV.HK';policy=HK_POLICY
 elif source=='sg_hotel':
  title='\u65b0\u52a0\u5761'+cn(f['period'])+'\u9152\u5e97\u5e73\u5747\u623f\u4ef7'+f['adr']+'\u65b0\u5143\uff0c\u5165\u4f4f\u7387'+f['current']+'%'
  summary='\u636e\u65b0\u52a0\u5761\u65c5\u6e38\u5c40\u3001\u7edf\u8ba1\u5c40\u516c\u5f00\u6570\u636e\uff0c'+cn(f['period'])+'\u7eb3\u5165\u516c\u544a\u7684\u6301\u724c\u9152\u5e97\u5e73\u5747\u623f\u4ef7\u4e3a'+f['adr']+'\u65b0\u5143\uff08\u4e0a\u5e74\u540c\u671f'+f['adr_prior']+'\u65b0\u5143\uff09\uff1b\u5e73\u5747\u5165\u4f4f\u7387'+f['current']+'%\uff08\u4e0a\u5e74\u540c\u671f'+f['previous']+'%\uff0c\u540c\u6bd4'+pp(Decimal(f['pp']))+'\uff09\u3002\u4f9d\u636eSingStat\u6570\u636e\u53e3\u5f84\uff0c\u5386\u53f2\u6570\u636e\u4e8e2026\u5e7411\u6708\u4fee\u8ba2\uff1b\u6570\u636e\u7531\u672c\u7ad9\u6574\u7406\u3002'
  url=SG; name='Singapore Tourism Board / SingStat / data.gov.sg';policy=SG_POLICY
 else: raise ValueError('Unapproved source')
 impact='\u7ecf\u8425\u89c2\u5bdf\uff1a\u53ef\u5c06\u5f53\u5730\u9152\u5e97\u5165\u4f4f\u7387\u4f5c\u4e3a\u9700\u6c42\u53c2\u7167\uff0c\u540c\u81ea\u8eab\u5ba2\u6e90\u3001\u4f9b\u7ed9\u548c\u4ef7\u683c\u5bf9\u7167\uff0c\u4e0d\u76f4\u63a5\u63a8\u8bba\u5176\u4ed6\u5730\u533a\u9700\u6c42\u6216\u5177\u4f53\u9152\u5e97\u5e94\u5356\u7684\u4ef7\u683c\u3002'
 return dict(id=source.replace('_','-')+'-'+f['period'],kind='news',title=title,summary=summary,impact=impact,source_name=name,source_url=url,category='\u9152\u5e97\u7ecf\u8425\u6570\u636e',published_at=f['updated'],original_date_type='dataset_updated',status='sample',public_approved=False,source_verified=True,source_id=source,rights_url=policy,facts=f)
def live(source):
 if source=='hk_hotel':
  raw,modified=fetch(HK); f=hk_values(raw,modified); sha=hashlib.sha256(raw).hexdigest()
 elif source=='sg_hotel':
  raw,_=fetch(SG); meta,_=fetch(SG_META); f=sg_values(raw,meta); sha=hashlib.sha256(raw+meta).hexdigest()
 else: raise ValueError('Unknown source')
 return candidate(source,f),sha
def merge(existing,r):
 if r!=candidate(r['source_id'],r['facts']): raise ValueError('Candidate forgery')
 c={**r,'status':'published','public_approved':True,'approval_basis':'automatic_source_and_fact_gate_v2'}
 for i,x in enumerate(existing):
  if (x['kind'],x['id'])!=(r['kind'],r['id']): continue
  if x.get('approval_basis')!='automatic_source_and_fact_gate_v2' or x.get('source_id')!=r['source_id'] or x['source_url']!=r['source_url']: raise ValueError('Refuse overwrite manual record')
  old=x['facts']; new=r['facts']
  if {k:v for k,v in old.items() if k!='updated'}=={k:v for k,v in new.items() if k!='updated'}: return list(existing),'unchanged'
  if dt(new['updated'])<=dt(old['updated']): raise ValueError('Stale revision')
  c['revision_history']=x.get('revision_history',[])+[old]; c['first_published_at']=x.get('first_published_at',x['published_at'])
  out=list(existing);out[i]=c;return out,'revised'
 c['first_published_at']=r['published_at']
 return list(existing)+[c],'added'
def run():
 for source in ('hk_hotel','sg_hotel'):
  try:
   r,sha=live(source); a,m=merge([],r);b,n=merge(a,r)
   assert m=='added' and n=='unchanged' and a==b
   print(json.dumps({'source':source,'status':'qualified','sha256':sha,'release_candidate':a[0]},ensure_ascii=False))
  except Exception as e: print(json.dumps({'source':source,'status':'failed','reason':str(e)[:200]},ensure_ascii=False))
if __name__=='__main__': run()

