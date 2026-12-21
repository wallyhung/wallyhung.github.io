"""NBS monthly accommodation/catering output and catering sales; fail closed.
Public factual figures only; source attribution, no original article reproduction."""
import re,urllib.request,urllib.error,urllib.robotparser,html,json,hashlib,sys
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from themes import news_theme, strip_theme_fields
from datetime import datetime,timezone,timedelta,date
from urllib.parse import urljoin,urlsplit
from decimal import Decimal
ROOT='https://www.stats.gov.cn/sj/zxfbhjd/'
POLICY='https://www.stats.gov.cn/wzgl/202302/t20230217_1912857.html'
AGENT='OrientalHorizonPublicData/1.0 (+https://orientalhorizon.com.cn/)'
ARTICLE=re.compile(r'https://www\.stats\.gov\.cn/sj/zxfbhjd/(20\d{2}(?:0[1-9]|1[0-2]))/t(20\d{6})_\d+\.html')
class Links(HTMLParser):
 def __init__(self):super().__init__();self.link=None;self.parts=[];self.rows=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.link=dict(attrs).get('href');self.parts=[]
 def handle_data(self,s):
  if self.link:self.parts.append(s)
 def handle_endtag(self,tag):
  if tag=='a' and self.link:self.rows.append((self.link,''.join(self.parts).strip()));self.link=None
class Plain(HTMLParser):
 def __init__(self):super().__init__();self.parts=[];self.ignored=0
 def handle_starttag(self,t,a):
  if t in ('script','style'):self.ignored+=1
 def handle_endtag(self,t):
  if t in ('script','style') and self.ignored:self.ignored-=1
 def handle_data(self,s):
  if not self.ignored:self.parts.append(s)
def text_of(data):
 p=Plain();p.feed(data.decode('utf-8-sig'));return re.sub(r'\s+','', ''.join(p.parts))
def select(data,now):
 p=Links();p.feed(data.decode('utf-8-sig'))
 choices={}
 for link,title in p.rows:
  title=re.sub(r'\s+','',title)
  match=re.match(r'^(\d{1,2})月份经济运行',title)
  url=urljoin(ROOT,link);u=ARTICLE.fullmatch(url)
  if not match or not u:continue
  filed=datetime.strptime(u[2],'%Y%m%d').date()
  if u[1]!=filed.strftime('%Y%m') or filed>now.date() or (now.date()-filed).days>30:continue
  month=int(match[1]);prev=filed.replace(day=1)-timedelta(days=1)
  if month!=prev.month:continue
  choices[url]=(prev.strftime('%Y-%m'),filed.isoformat())
 if not choices:raise ValueError('No fresh matching official monthly release')
 newest=max(v[1] for v in choices.values())
 best=[(u,p,d) for u,(p,d) in choices.items() if d==newest]
 if len(best)!=1:raise ValueError('Ambiguous official release')
 return best[0]
def extract(data,period,filed):
 s=text_of(data);m=str(int(period[-2:]))
 # Require named metric and each value aligned with exact ordered sector list.
 pairs=set()
 for a,b in re.findall(r'分行业看，([^。；]{2,180})生产指数同比分别增长([^。；]{2,120})。',s):
  labels=a.split('，'); nums=re.findall(r'(-?\d+(?:\.\d+)?)%',b)
  if len(labels)==len(nums) and labels.count('住宿和餐饮业')==1 and re.fullmatch(r'-?\d+(?:\.\d+)?%(?:[、，]-?\d+(?:\.\d+)?%)*',b):
   pairs.add(nums[labels.index('住宿和餐饮业')])
 if len(pairs)!=1:raise ValueError('Missing or ambiguous accommodation/catering output index')
 sales=set(re.findall(m+r'月份，社会消费品零售总额[^。]{0,100}。[^。]{0,100}。按消费类型分，商品零售额[^；。]{0,80}；餐饮收入(\d+(?:\.\d+)?)亿元，(增长|下降)(\d+(?:\.\d+)?)%。',s))
 if len(sales)!=1:raise ValueError('Missing or ambiguous monthly catering sales')
 amount,direction,change=sales.pop(); rate=next(iter(pairs))
 if not Decimal(0)<Decimal(amount)<100000 or not -100<=Decimal(rate)<=100 or not 0<=Decimal(change)<=100:raise ValueError('Out of range')
 return {'period':period,'filed':filed,'accommodation_catering_index_yoy':rate,'catering_revenue_100m_cny':amount,'catering_revenue_yoy':('-' if direction=='下降' else '')+change}
def candidate(url,f):
 if not ARTICLE.fullmatch(url):raise ValueError('Unapproved source')
 period=f['period']; month=period[:4]+'年'+str(int(period[5:]))+'月'
 title=month+'全国住宿和餐饮业生产指数同比'+('增长' if Decimal(f['accommodation_catering_index_yoy'])>=0 else '下降')+str(abs(Decimal(f['accommodation_catering_index_yoy'])))+'%'
 summary='引自国家统计局网站（www.stats.gov.cn）：'+month+'全国住宿和餐饮业生产指数同比变化'+f['accommodation_catering_index_yoy']+'%；全国餐饮收入'+f['catering_revenue_100m_cny']+'亿元，同比变化'+f['catering_revenue_yoy']+'%。两项指标口径不同，均不等于酒店客房营业收入。'
 r=dict(id='cn-nbs-service-'+period,kind='news',title=title,summary=summary,impact='可用作住宿餐饮整体经营环境参照。酒店应结合所在城市、客房订单与餐饮收入分别分析，不能把全国行业指数直接当成酒店房价或入住率增长。',source_name='国家统计局',source_url=url,category='中国内地酒店经营环境',published_at=f['filed']+'T23:59:59+08:00',original_date_type='official_release_date',status='sample',public_approved=False,source_verified=True,source_id='cn_nbs_service',rights_url=POLICY,facts=f)
 r['theme']=news_theme(r)
 return r
class NR(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
def get(url,lim=4000000):
 if url not in (ROOT,'https://www.stats.gov.cn/robots.txt') and not ARTICLE.fullmatch(url):raise ValueError('Unapproved URL')
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NR())
 with op.open(urllib.request.Request(url,headers={'User-Agent':AGENT}),timeout=20) as r:
  raw=r.read(lim+1)
  if r.status!=200 or len(raw)>lim:raise ValueError('Response cap or status')
  return raw
def live(now=None):
 now=now or datetime.now(timezone(timedelta(hours=8)))
 rp=urllib.robotparser.RobotFileParser(); robots_ok=False
 try:rp.parse(get('https://www.stats.gov.cn/robots.txt',250000).decode().splitlines())
 except urllib.error.HTTPError as e:
  if e.code not in (404,410):raise
 else:
  robots_ok=True
  if not rp.can_fetch(AGENT,ROOT):raise ValueError('Robots deny index')
 raw=get(ROOT);url,period,filed=select(raw,now)
 if robots_ok and not rp.can_fetch(AGENT,url):raise ValueError('Robots deny article')
 article=get(url);f=extract(article,period,filed)
 r=candidate(url,f)
 if datetime.fromisoformat(r['published_at'])>now:raise ValueError('Current-day article waits until next scheduled check')
 return r,hashlib.sha256(raw+article).hexdigest()
def merge(existing,r):
 if r!=candidate(r['source_url'],r['facts']):raise ValueError('Candidate forgery')
 c={**r,'status':'published','public_approved':True,'approval_basis':'automatic_source_and_fact_nbs_v1'}
 for x in existing:
  if x['id']==c['id'] or x['source_url']==c['source_url']:
   if strip_theme_fields(x)==strip_theme_fields(c):return list(existing),'unchanged'
   raise ValueError('Conflict: refuse overwrite existing or revised item')
 return list(existing)+[c],'added'
if __name__=='__main__':
 r,sha=live();a,m=merge([],r); b,n=merge(a,r)
 assert m=='added' and n=='unchanged' and a==b
 print('NBS_CANDIDATE '+json.dumps({'record':a[0],'sha256':sha},ensure_ascii=False))

