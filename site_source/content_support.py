"""One content store; no network/model calls and no production publishing."""
import json, re, html, hashlib, unicodedata
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

def canonical_url(url):
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password:
        raise ValueError('Only public HTTPS source links without credentials are accepted')
    if u.port not in (None,443): raise ValueError('Unexpected port')
    q=[(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]
    return urlunsplit(('https',u.hostname.lower(),u.path.rstrip('/') or '/',urlencode(sorted(q)),''))

def fingerprint(r):
    base=canonical_url(r['source_url'])
    source=r.get('source_id')
    period=r.get('facts',{}).get('period')
    if source in ('hk_hotel','sg_hotel') and re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',str(period)) and r.get('approval_basis')=='automatic_source_and_fact_gate_v2':
        if r['id']!=source.replace('_','-')+'-'+period: raise ValueError('Invalid monthly source identity')
        base+='|'+source+'|'+period
    return hashlib.sha256(base.encode()).hexdigest()

def title_key(title):
    return re.sub(r'[^\w]','',unicodedata.normalize('NFKC',title).casefold())

def validate(r, now=None):
    required=('id','kind','published_at','title','summary','impact','source_name','source_url','category','status','public_approved')
    if any(k not in r for k in required): raise ValueError('Missing required content field')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}',r['id']): raise ValueError('Unsafe slug')
    if r['kind'] not in ('news','insight','episode'): raise ValueError('Unknown column')
    for k in ('title','summary','impact','source_name','category'):
        if not isinstance(r[k],str) or not r[k].strip(): raise ValueError('Empty text: '+k)
    if not isinstance(r['public_approved'],bool): raise ValueError('Approval must be boolean')
    date=datetime.fromisoformat(r['published_at'])
    if date.tzinfo is None: date=date.replace(tzinfo=timezone.utc)
    if date>(now or datetime.now(timezone.utc)): raise ValueError('Future publication date')
    canonical_url(r['source_url'])
    return r

def load_records(path,preview=False):
    records=json.loads(path.read_text(encoding='utf-8'))
    ids=set(); urls=set(); output=[]
    for r in records:
        validate(r)
        ident=(r['kind'],r['id'])
        if ident in ids: raise ValueError('Duplicate slug')
        ids.add(ident)
        key=(r['kind'],fingerprint(r))
        if key in urls: raise ValueError('Duplicate source URL')
        urls.add(key)
        if r['status']=='published' and r['public_approved'] is True:
            output.append(r)
        elif preview and r['status']=='sample': output.append(r)
    return output

def merge_candidates(existing,incoming,now=None,max_age_days=30):
    """Never delete old records; invalid, stale and event-duplicate items are quarantined."""
    result=list(existing); seen={fingerprint(r) for r in existing}; titles={title_key(r['title']) for r in existing}
    events={r.get('event_key') for r in existing if r.get('event_key')}; rejected=[]
    now=now or datetime.now(timezone.utc)
    for r in incoming:
        try:
            validate(r,now)
            dt=datetime.fromisoformat(r['published_at'])
            if not dt.tzinfo: dt=dt.replace(tzinfo=timezone.utc)
            if r['kind']=='news' and (now-dt).days>max_age_days: raise ValueError('Stale news')
            key=fingerprint(r); tk=title_key(r['title']); event=r.get('event_key')
            if key in seen or tk in titles or (event and event in events): raise ValueError('Duplicate')
            r=dict(r,status='draft',public_approved=False)
            result.append(r); seen.add(key); titles.add(tk)
            if event: events.add(event)
        except (ValueError,TypeError,KeyError) as exc:
            rejected.append({'id':r.get('id'),'reason':str(exc)})
    return result,rejected

def news_tuples(records):
    return [(r['id'],r['published_at'][:10],r['title'],r['summary'],r['impact'],r['source_url'],r['source_name'],r['category']) for r in records if r['kind']=='news']

INSIGHT_STYLE='<style>.oh-insight-article .wrap{max-width:860px}.oh-insight-article h1{font-size:36px;line-height:1.35}.oh-insight-article h2{font-size:24px;line-height:1.45;margin:32px 0 12px}.oh-insight-article p{line-height:1.85}.oh-insight-cover{display:block;width:100%;max-width:360px;height:auto;margin:18px 0;border-radius:10px}.oh-pod-list .oh-pod-sum{color:#5b6b6a;font-size:14px}@media(max-width:600px){.oh-insight-article h1{font-size:28px}.oh-insight-article h2{font-size:22px}}</style>'

_EPISODES=[
    ('6b200a2b8b841ef58e64e892','酒店明晚空房就该降价？','14 分钟','明晚还有不少空房，今天降不降价？本期聊临期需求判断、降价能否带来新生意，以及怎样设计早订优惠。'),
    ('6b1b7f1a1cf81347ed8cab1f','从黄仁勋被质疑看酒店业的困局','6 分钟','从 AI 行业的速度与风险争论切入，看酒店寒冬里的价格战、成本压力与转让困局。'),
    ('6b196da51cf81347ed8a530e','花钱让AI推荐酒店值吗？','14 分钟','每月花 2 万元做 AI 搜索优化，订单有多少是新增的？聊聊 AI 推荐为什么不等于新增生意。'),
    ('6b16cdab8b841ef58e59b36c','AI还能诊断OTA生意？','3 分钟','用 AI 逐个平台检查 OTA 后台数据，看转化差距、价格、点评分与曝光线索，整理成诊断报告。'),
    ('6b142b3a1cf81347ed8359f1','一句话就能安装AI技能？','4 分钟','拿到 AI 技能压缩包怎么装、怎么用？从零演示安装、首次调用酒店比价并设置定时任务。'),
    ('6b0ec4ec1cf81347ed7ccaa9','怎么防闲鱼上的低价早餐？','17 分钟','从冒名早餐券到内部免费权益失控，聊聊如何堵住早餐核验、客诉补偿与权益管理漏洞。'),
]

def render_insights(records,page,art,show,apple):
    """Generate a detail page per approved insight and append a full-list section
    to the existing 经营洞察 index. With no insights, output is byte-identical to baseline.
    """
    rows=sorted((r for r in records if r['kind']=='insight'),key=lambda r:r['published_at'],reverse=True)
    for r in rows:
        sections=''.join('<h2>'+art(h)+'</h2><p>'+art(t)+'</p>' for h,t in r.get('sections',[]))
        cover=r.get('cover','')
        cover_html=('<img class="oh-insight-cover" src="'+html.escape(cover,quote=True)+'" alt="'+art(r['title'])+'节目封面" loading="lazy">' if cover.startswith('https://') else '')
        body='<main class="oh-page oh-insight-article"><div class="wrap"><p><a href="/podcast/">← 返回经营洞察</a></p><p>'+art(r['category'])+' · '+art(r['published_at'][:10])+'</p><h1>'+art(r['title'])+'</h1>'+cover_html+'<p class="oh-lead">'+art(r['summary'])+'</p>'+sections+'<h2>收听原节目</h2><p>本文依据已发布节目介绍整理，保留节目观点；完整讨论请收听原节目。</p><p><a href="'+html.escape(r['source_url'],quote=True)+'" target="_blank" rel="noopener noreferrer">收听或观看本期 →</a></p><p><a href="'+apple+'" target="_blank" rel="noopener noreferrer">Apple Podcasts 中国区 →</a></p></div></main>'
        page('podcast/'+r['id']+'/index.html',r['title']+'｜经营洞察｜新视野酒店服务',r['summary'],body,cur='insight',extra_head=INSIGHT_STYLE)
    if not rows: return
    cards0=''
    for slug,title,dur,intro in _EPISODES:
        ep='https://www.xiaoyuzhoufm.com/episode/'+slug
        cards0+='''
<article class="oh-pod-card">
<div class="oh-pod-card-bd">
<h3><a href="%s" target="_blank" rel="noopener">%s</a></h3>
<p class="oh-pod-dur">%s</p>
<p class="oh-pod-sum">%s</p>
</div>
<a class="oh-pod-go" href="%s" target="_blank" rel="noopener">收听 →</a>
</article>''' % (ep,art(title),dur,art(intro),ep)
    cards=''.join('<article class="oh-pod-card"><div class="oh-pod-card-bd"><p>'+art(r['category'])+' · '+art(r['published_at'][:10])+'</p><h3><a href="/podcast/'+r['id']+'/">'+art(r['title'])+'</a></h3><p class="oh-pod-sum">'+art(r['summary'])+'</p></div><a class="oh-pod-go" href="/podcast/'+r['id']+'/">查看详情 →</a></article>' for r in rows)
    body='''
<main id="main" class="oh-page"><div class="wrap">
<h1>经营洞察</h1>
<div class="oh-pod">
<img class="oh-pod-cover" src="/assets/img/podcast-cover.jpg" alt="《张小姐看酒店生意》节目封面">
<div class="oh-pod-info">
<p class="oh-pod-name">《张小姐看酒店生意》</p>
<p class="oh-lead">这里分享公司原创的酒店经营知识、专业观点与经营案例，围绕定价、渠道、销售、成本与 AI 应用，结合真实场景讲清楚酒店生意怎么做。收听将跳转外部平台，无需登录会员。</p>
<div class="oh-pod-platforms">
<a class="oh-dl oh-dl-primary" href="%s" target="_blank" rel="noopener">小宇宙收听</a>
<a class="oh-dl oh-dl-secondary" href="%s" target="_blank" rel="noopener">Apple Podcasts 收听</a>
</div>
<p class="oh-pod-tip">在微信内打开时，请选择“在浏览器中打开”后再跳转收听。</p>
</div>
</div>
<h2 class="oh-shots-h">精选内容</h2>
<div class="oh-pod-list">%s</div>
<h2 class="oh-shots-h">全部节目（%d 期）</h2>
<div class="oh-pod-list">%s</div>
<p class="oh-sample"><a href="%s" target="_blank" rel="noopener">查看全部节目 →</a></p>
</div></main>''' % (show,apple,cards0,len(rows),cards,show)
    page('podcast/index.html','经营洞察｜《张小姐看酒店生意》｜新视野酒店服务',
         '酒店经营知识、专业观点与经营案例分享：《张小姐看酒店生意》围绕定价、渠道、销售、成本与 AI 应用，精选节目跳转小宇宙与 Apple Podcasts 收听。',
         body,cur='insight',extra_head=INSIGHT_STYLE)
