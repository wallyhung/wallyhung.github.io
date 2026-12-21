"""PR Newswire APAC Chinese hotel/travel RSS. Corporate releases, not reporting.
Only short factual extracts and separately labelled operational prompts; free public feed.
No AI, free text generation, images, tracking links, or full-body publication.
"""
import hashlib, re, json, urllib.request, urllib.robotparser, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit
from content_support import validate, fingerprint, title_key

FEEDS=('https://www.prnasia.com/story/industry-group/14-1.rss',
       'https://www.prnasia.com/story/industry-group/18-1.rss',
       'https://www.prnasia.com/story/industry-group/17-1.rss')
FEED=FEEDS[0]
ROBOTS='https://www.prnasia.com/robots.txt'
RIGHTS='https://www.prnasia.com/products/FAQ/'
AGENT='OrientalHorizonPublicData/1.0 (+https://orientalhorizon.com.cn/)'
URL=re.compile(r'https://www\.prnasia\.com/story/(\d{5,9})-1\.shtml')
HOTEL=re.compile(r'酒店|旅馆|住宿|度假村|宾馆|OTA|携程|华住|亚朵|洲际|希尔顿|万豪|雅高|Accor|Booking|酒店业',re.I)
REJECT=re.compile(r'颁奖|获奖|荣获|荣登|金榜|大赏|榜单|评选|下午茶|礼遇|优惠|折扣|特惠|套餐|限时|短片|盛典|跨年|庆典|周年|广告|任命|节日|焕新推出|发布会圆满|文学|联名|客房礼|礼包|信用卡|抽奖|招募|人才奖')
RULES=[
 ('分销与技术',re.compile(r'分销|渠道|收益管理|动态定价|预订系统|直订|直销|人工智能|AI\b|数字化|支付系统|PMS\b|RMS\b',re.I),re.compile(r'上线|推出|合作|整合|接入|签约|应用|达成|启用|部署|发布|升级'), '涉及渠道、技术或系统变化；酒店可先比较渠道净收入、集成成本和数据安全，再决定是否试用。'),
 ('品牌与供给',re.compile(r'开业|启幕|首入|开门迎客|投入运营|开张|新增|签约|布局|扩张|收购|并购|开设|落地|新开|管理协议|特许经营'),re.compile(r'开业|启幕|首入|开门迎客|投入运营|开张|新增|签约|布局|扩张|收购|并购|开设|落地|新开|管理协议|特许经营'), '关注新增供给所在商圈、房型与目标客群；可能影响同类酒店的竞争组合，但不能仅凭公告判断入住率或房价。'),
 ('经营效率',re.compile(r'运营成本|能耗|节能|人力效率|用工成本|自动化|客房清洁|经营效率'),re.compile(r'推出|应用|签约|部署|发布|上线|改造|合作|启用'), '若考虑同类方案，建议以实际单位成本、服务质量和投资回收期验证，不直接套用企业宣传中的效果。'),
 ('需求与市场',re.compile(r'预订需求|住宿需求|酒店预订|商旅需求|旅客需求|入住率|客房收入|RevPAR|旅游需求',re.I),re.compile(r'发布|预测|报告|调查|显示|公布|研究'), '这类信息可作为市场观察线索；请结合本地商圈、提前期及自身订单验证，不能直接推导本酒店收入。'),
]
class Plain(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.ignored=0
 def handle_starttag(self,t,a):
  if t in ('script','style'):self.ignored+=1
  if t in ('p','br','li','div'):self.parts.append('\n')
 def handle_endtag(self,t):
  if t in ('script','style') and self.ignored:self.ignored-=1
  if t in ('p','li','div'):self.parts.append('\n')
 def handle_data(self,s):
  if not self.ignored:self.parts.append(s)
def plain(s):
 p=Plain();p.feed(s);return ''.join(p.parts)
def clean(s):
 return re.sub(r'\s+',' ',s).strip()
def candidate(url, title, date, category, fact):
 m=URL.fullmatch(url)
 if not m:raise ValueError('Unapproved article URL')
 if not any(c==category for c,*_ in RULES):raise ValueError('Unapproved category')
 impact=next(v for c,_,__,v in RULES if c==category)
 return dict(id='prnasia-'+m[1], kind='news',title=title,summary='企业新闻稿（来源：美通社）。公告要点：'+fact+'。以上为企业披露，非独立调查结果；详情以原文为准。',impact=impact,source_name='美通社（企业新闻稿）',source_url=url,category=category,published_at=date,original_date_type='rss_publication_datetime',status='sample',public_approved=False,source_verified=True,source_id='prnasia_hotel',rights_url=RIGHTS,facts={'headline':title,'publication':date,'category':category,'short_fact':fact})
def extract(raw,now):
 if len(raw)>4_000_000 or re.search(br'<!DOCTYPE|<!ENTITY',raw,re.I):raise ValueError('XML declaration or size')
 root=ET.fromstring(raw); items=root.findall('./channel/item')
 if not items:raise ValueError('No feed items or RSS format changed')
 out=[]
 for x in items[:60]:
  try:
   # Source publisher headline is preserved; drop ambiguous or promotional topics.
   title=clean(x.findtext('title') or '')
   url=(x.findtext('link') or '').strip()
   if not URL.fullmatch(url) or not 8<=len(title)<=100 or not HOTEL.search(title) or REJECT.search(title) or re.search(r'[<>]|[\x00-\x1f]',title):continue
   dt=parsedate_to_datetime(x.findtext('pubDate') or '')
   if dt.tzinfo is None or dt>now or now-dt>timedelta(days=7):continue
   desc=plain(x.findtext('description') or '')
   parts=re.split(r'/美通社/\s*--\s*',desc,maxsplit=1)
   if len(parts)!=2:continue
   # Only datelined lead. Do not use marketing subhead, media attachments or quotes.
   lead=clean(parts[1].split('\n',1)[0])
   if len(lead)<12 or not HOTEL.search(lead):continue
   if not re.search(r'20\d{2}年\d{1,2}月\d{1,2}日',parts[0]):continue
   cat=next((c for c,t,a,_ in RULES if t.search(title) and a.search(title) and a.search(lead)),None)
   if cat is None:continue
   # Reject old dated openings in recently distributed press releases.
   if cat=='品牌与供给':
    dates=re.findall(r'(20\d{2})年(\d{1,2})月(\d{1,2})日[^。；]{0,15}(?:正式)?(?:开业|启幕|投入运营)',lead)
    if any((dt.date()-datetime(int(y),int(m),int(d)).date()).days>30 for y,m,d in dates):continue
   # Facts derive from a short datelined lead, not an invented paraphrase.
   # Use first independent sentence or comma clause only when it confirms the action.
   first=re.split(r'[。；！？]',lead,maxsplit=1)[0].strip()
   clauses=first.split('，')
   fact=first
   if len(clauses)>1:
    # Find shortest prefix that still confirms the same category/action.
    action=next(a for c,_,a,_ in RULES if c==cat)
    for n in range(1,len(clauses)+1):
     p='，'.join(clauses[:n])
     if action.search(p) and HOTEL.search(p) and len(p)>=12 and not p.endswith(('宣布','发布','表示','指出','推出')):fact=p;break
   if not 12<=len(fact)<=105 or re.search(r'[<>]|https?://|[\x00-\x1f]',fact):continue
   r=candidate(url,title,dt.isoformat(),cat,fact)
   validate(r,now);out.append(r)
  except (ValueError,TypeError,OverflowError,AttributeError):continue
 return sorted(out,key=lambda x:x['published_at'],reverse=True)
class NR(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
def get(url,lim):
 if url not in FEEDS+(ROBOTS,):raise ValueError('Unapproved fetch URL')
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NR())
 with op.open(urllib.request.Request(url,headers={'User-Agent':AGENT}),timeout=20) as resp:
  raw=resp.read(lim+1)
  if resp.status!=200 or len(raw)>lim:raise ValueError('Response cap or status')
  return raw
def live(now=None):
 now=now or datetime.now(timezone.utc)
 rp=urllib.robotparser.RobotFileParser();rp.parse(get(ROBOTS,250000).decode('utf-8').splitlines())
 if not all(rp.can_fetch(AGENT,u) for u in FEEDS):raise ValueError('Robots deny')
 raws=[get(u,4_000_000) for u in FEEDS]
 by_id={}
 for raw in raws:
  for r in extract(raw,now):by_id.setdefault(r['id'],r)
 out=sorted(by_id.values(),key=lambda x:x['published_at'],reverse=True)
 return out,hashlib.sha256(b''.join(raws)).hexdigest()
def merge(existing,incoming,now=None):
 now=now or datetime.now(timezone.utc)
 rows=list(existing); ids={r['id'] for r in rows}; urls={fingerprint(r) for r in rows}; titles={title_key(r['title']) for r in rows if r['kind']=='news'}
 added=0
 for r in incoming[:5]:
  f=r['facts']
  if r!=candidate(r['source_url'],f['headline'],f['publication'],f['category'],f['short_fact']):raise ValueError('Candidate mismatch')
  validate(r,now)
  dt=datetime.fromisoformat(r['published_at'])
  if now-dt>timedelta(days=7):continue
  if r['id'] in ids or fingerprint(r) in urls or title_key(r['title']) in titles:continue
  # Bound volume; this source does not crowd out existing and independent sources.
  if added>=5:break
  c={**r,'status':'published','public_approved':True,'approval_basis':'automatic_prnasia_corporate_release_v1'}
  rows.append(c);ids.add(c['id']);urls.add(fingerprint(c));titles.add(title_key(c['title']));added+=1
 return rows,'added' if added else 'unchanged'
