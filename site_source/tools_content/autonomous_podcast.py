"""Read only the author's publicly released Chinese podcast metadata; never audio."""
import json, re, sys, urllib.request, urllib.error, urllib.robotparser, xml.etree.ElementTree as ET
from urllib.parse import urlsplit
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from html.parser import HTMLParser
FEED='https://www.ximalaya.com/album/121727130.xml'
ALBUM='https://www.ximalaya.com/album/121727130'
APPLE='https://itunes.apple.com/lookup?id=6819124585&country=cn&entity=podcast'
SHOW='\u5f20\u5c0f\u59d0\u770b\u9152\u5e97\u751f\u610f'
AGENT='OrientalHorizonPodcastSync/1.0 (+https://orientalhorizon.com.cn/)'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None
def get(url,limit=2000000):
    o=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with o.open(urllib.request.Request(url,headers={'User-Agent':AGENT,'Accept':'*/*'}),timeout=20) as s:
        b=s.read(limit+1)
        if s.status!=200 or len(b)>limit: raise ValueError('Response invalid or oversized')
        return b
def permitted(url):
    u=urlsplit(url); rp=urllib.robotparser.RobotFileParser()
    try: rp.parse(get(u.scheme+'://'+u.netloc+'/robots.txt',256000).decode('utf-8',errors='replace').splitlines())
    except urllib.error.HTTPError as e:
        if e.code not in (404,410): raise
    else:
        if not rp.can_fetch(AGENT,url): raise ValueError('Robots deny')
class Text(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.parts=[]; self.block=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'): self.block+=1
        if tag in ('p','br','div','li','h2','h3'): self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style') and self.block: self.block-=1
        if tag in ('p','div','li','h2','h3'): self.parts.append('\n')
    def handle_data(self,data):
        if not self.block: self.parts.append(data)
def extract(xml,now=None):
    now=now or datetime.now(timezone.utc)
    if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper(): raise ValueError('XML entity forbidden')
    c=ET.fromstring(xml).find('channel')
    if c is None or (c.findtext('title') or '').strip()!=SHOW or (c.findtext('link') or '').strip().rstrip('/')!=ALBUM: raise ValueError('Wrong program')
    records=[]; seen=set()
    for item in c.findall('item'):
        title=(item.findtext('title') or '').strip()
        link=(item.findtext('link') or '').strip()
        m=re.fullmatch(r'https://www\.ximalaya\.com/sound/(\d+)',link)
        if not m or (item.findtext('guid') or '').strip()!='xmly_track_'+m[1] or m[1] in seen: continue
        try: date=parsedate_to_datetime(item.findtext('pubDate'))
        except (ValueError,TypeError): continue
        if not date.tzinfo or date>now or not title or len(title)>120: continue
        parser=Text(); parser.feed(item.findtext('description') or '')
        desc=' '.join(''.join(parser.parts).split())
        m_intro=re.search(r'\u3010\u672c\u671f\u4ecb\u7ecd\u3011\s*(.*?)\s*\u3010\u65f6\u95f4\u8f74\u3011',desc)
        intro=m_intro[1].strip() if m_intro else ''
        axis=re.search(r'\u3010\u65f6\u95f4\u8f74\u3011\s*(.*?)(?:\u3010|\Z)',desc)
        topics=axis[1].strip() if axis else ''
        formatted=20<=len(intro)<=650 and bool(topics) and len(topics)<=1500
        if not formatted:
            intro='\u8fd9\u671f\u8282\u76ee\u5df2\u516c\u5f00\u53d1\u5e03\uff0c\u8bf7\u70b9\u51fb\u539f\u8282\u76ee\u6536\u542c\u5b8c\u6574\u5185\u5bb9\u3002'
            topics=''
        seen.add(m[1])
        im=item.find('{http://www.itunes.com/dtds/podcast-1.0.dtd}image')
        cover=im.get('href','') if im is not None else ''
        if not cover.startswith('https://'): cover=''
        # No new claims or transcript: website shows the public episode introduction, capped.
        # No public release if source identity or metadata is incomplete.
        records.append(dict(id='xmly-'+m[1],kind='insight',title=title,published_at=date.isoformat(),source_url=link,source_name=SHOW,summary=intro,sections=[('\u539f\u8282\u76ee\u65f6\u95f4\u8f74',topics)] if topics else [],cover=cover,archive_format='full' if formatted else 'link_only',impact='\u539f\u8282\u76ee\u5185\u5bb9\u4ee5\u6536\u542c\u4e3a\u51c6\uff0c\u672c\u7ad9\u4e0d\u91cd\u65b0\u63a8\u65ad\u672a\u516c\u5f00\u89c2\u70b9\u3002',category='\u9152\u5e97\u7ecf\u8425',status='sample',public_approved=False))
    if not records: raise ValueError('No valid released episodes')
    return sorted(records,key=lambda r:r['published_at'],reverse=True)
def inventory(xml):
    import hashlib
    rows=extract(xml)
    root=ET.fromstring(xml).find('channel')
    raw_count=len(root.findall('item'))
    return {'feed_items':raw_count,'valid_unique_episodes':len(rows),
            'full':sum(r['archive_format']=='full' for r in rows),
            'link_only':sum(r['archive_format']=='link_only' for r in rows),
            'first':rows[-1]['published_at'],'last':rows[0]['published_at'],
            'records_sha256':hashlib.sha256(json.dumps(rows,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),
            'ids':[r['id'] for r in rows]}
def run():
    apple={'status':'not_verified'}
    try:
        permitted(APPLE); d=json.loads(get(APPLE,256000))
        matching=[x for x in d.get('results',[]) if x.get('collectionId')==6819124585 or x.get('trackId')==6819124585]
        apple={'status':'matched' if any(x.get('feedUrl')==FEED for x in matching) else 'not_matched','matching_id':bool(matching)}
    except Exception as e: apple={'status':'failed','reason':type(e).__name__+': '+str(e)[:150]}
    try:
        permitted(FEED); xml=get(FEED); rs=extract(xml)
        # Preview only; no copy of full show notes goes into public logs or repo.
        print(json.dumps({'apple_cn':apple,'xmly':{'status':'success','valid_episodes':len(rs),'latest':{k:rs[0][k] for k in ['title','source_url','published_at']},'description_available':bool(rs[0]['summary']),'inventory':inventory(xml)},'no_audio':True,'no_production':True},ensure_ascii=False))
    except Exception as e:
        print(json.dumps({'apple_cn':apple,'xmly':{'status':'failed','reason':type(e).__name__+': '+str(e)[:150]},'previous_content_preserved':True,'no_production':True},ensure_ascii=False))
if __name__=='__main__': run()

