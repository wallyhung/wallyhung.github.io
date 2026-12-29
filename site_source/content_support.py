"""One content store; no network/model calls and no production publishing."""
import json, re, html, hashlib, unicodedata
import content_columns
from datetime import datetime, timezone
from pathlib import Path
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
    """News tuples carry the fixed theme as the last field ('' = 全部 only)."""
    from themes import news_theme
    return [(r['id'],r['published_at'][:10],r['title'],r['summary'],r['impact'],r['source_url'],r['source_name'],r['category'],news_theme(r) or '') for r in records if r['kind']=='news']

INSIGHT_STYLE='<style>.oh-insight-article h2{font-size:24px;line-height:1.45;margin:32px 0 12px}.oh-insight-article p{line-height:1.85}.oh-insight-cover{display:block;width:100%;max-width:360px;height:auto;margin:18px 0;border-radius:10px}.oh-pod-list .oh-pod-sum{color:#5b6b6a;font-size:14px}</style>'

# 主题分类按钮、精选区块、每次 10 条与「加载更多」。样式内联在页面头部，
# 不改动公共 CSS 资源，避免影响会员系统、AI 技能与课程页面。
THEME_STYLE='''<style>
.oh-cats{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 18px}
.oh-cat{display:inline-flex;align-items:center;gap:6px;font:inherit;font-size:14px;font-weight:700;line-height:1.4;color:#33413E;background:#fff;border:1px solid #DCE3DF;border-radius:18px;padding:6px 12px;cursor:pointer}
.oh-cat:hover{border-color:#0A6F6C;color:#0A6F6C}
.oh-cat.is-on{color:#fff;background:#0B3F40;border-color:#0B3F40}
.oh-cat-n{font-size:12px;font-weight:700;color:#0A6F6C;background:#E6F6F4;border-radius:9px;padding:1px 6px;min-width:18px;text-align:center}
.oh-cat.is-on .oh-cat-n{color:#0B3F40;background:#CBEDE9}
.oh-hide{display:none!important}
.oh-more-wrap{display:flex;justify-content:center;margin:22px 0 6px}
.oh-more{font:inherit;font-size:15px;font-weight:700;color:#0A6F6C;background:#fff;border:1px solid #0A6F6C;border-radius:22px;padding:9px 26px;cursor:pointer}
.oh-more:hover{background:#F0F8F7}
.oh-empty{text-align:center;color:#5B6B6A;font-size:15px;padding:28px 0;margin:0}
.oh-feat{margin:4px 0 10px}
.oh-feat-tag{display:inline-block;font-size:12px;font-weight:700;color:#0A6F6C;background:#F0F8F7;border:1px solid #C9D6EA;border-radius:3px;padding:1px 7px;margin-right:6px}
.oh-pod-meta{font-size:13px;color:#5B6B6A;margin:0 0 4px}
@media(max-width:700px){.oh-cats{gap:6px;margin:12px 0 14px}.oh-cat{font-size:13px;padding:5px 10px}}
</style>'''


def filter_js(list_id, cats_id, more_id, empty_id, head_id, head_text, feats=False,
             page_size=10, exclude_featured=False):
    """Client-side theme filter + paging; no navigation away from the page.

    ``exclude_featured`` keeps curated picks out of the plain list when their own
    theme is active: 3 picks + remaining list = theme total, no duplicate and no
    loss across "加载更多".  The theme is also mirrored into ``#theme=`` and
    sessionStorage so a visit to a detail page can restore the filter.
    """
    js = '''<script>
(function(){
  var PAGE=__PAGE__, EXCLUDE=__EXCLUDE__, UNIT='__UNIT__', HEAD='__HEAD__';
  var list=document.getElementById('__LIST__');
  if(!list) return;
  var cards=[].slice.call(list.children);
  var feats=[].slice.call(document.querySelectorAll('.oh-feat'));
  var btns=[].slice.call(document.querySelectorAll('#__CATS__ .oh-cat'));
  var more=document.getElementById('__MORE__');
  var empty=document.getElementById('__EMPTY__');
  var head=document.getElementById('__HEADID__');
  function valid(t){return t==='all'||btns.some(function(b){return b.getAttribute('data-theme')===t;});}
  function restore(){
    var m=/^#theme=(.*)$/.exec(location.hash||'');
    if(m){var t=decodeURIComponent(m[1]);if(valid(t))return t;}
    if(/^https?:\\/\\/[^/]+\\/(podcast|news)\\/[a-z0-9-]+\\//.test(document.referrer||'')){
      try{var s=sessionStorage.getItem('ohTheme');if(s&&valid(s))return s;}catch(e){}
    }
    return 'all';
  }
  var active=restore(),shown=PAGE;
  function render(){
    var n=0,total=0,listed=0,skipFeat=EXCLUDE&&active!=='all';
    var capacity=shown-(skipFeat?3:0);
    cards.forEach(function(c){
      var match=(active==='all'||c.getAttribute('data-theme')===active);
      var skip=skipFeat&&c.getAttribute('data-feat-of')===active;
      if(match)total++;
      if(match&&!skip)listed++;
      if(match&&!skip){
        if(n<capacity){c.classList.remove('oh-hide');n++;}else{c.classList.add('oh-hide');}
      }else{c.classList.add('oh-hide');}
    });
    feats.forEach(function(f){f.classList.toggle('oh-hide',f.getAttribute('data-feat')!==active);});
    if(listed>capacity){more.classList.remove('oh-hide');more.textContent='加载更多（还有 '+(listed-capacity)+' '+UNIT+'）';}
    else{more.classList.add('oh-hide');}
    empty.classList.toggle('oh-hide',total>0);
    head.textContent=(active==='all'?HEAD:'「'+active+'」'+HEAD)+'（'+total+' '+UNIT+(skipFeat?'，含上方精选 3 期':'')+'）';
  }
  function setActive(t,initial){
    active=t;shown=PAGE;
    btns.forEach(function(x){var on=x.getAttribute('data-theme')===t;x.classList.toggle('is-on',on);x.setAttribute('aria-pressed',on?'true':'false');});
    try{sessionStorage.setItem('ohTheme',t);}catch(e){}
    if(!initial&&location.hash!=='#theme='+encodeURIComponent(t))location.hash='theme='+encodeURIComponent(t);
    render();
  }
  btns.forEach(function(b){b.addEventListener('click',function(){setActive(b.getAttribute('data-theme'),false);});});
  more.addEventListener('click',function(){shown+=PAGE;render();});
  setActive(active,true);
})();
</script>'''
    return (js.replace('__PAGE__', str(int(page_size)))
              .replace('__EXCLUDE__', 'true' if exclude_featured else 'false')
              .replace('__UNIT__', '期' if feats else '条')
              .replace('__HEAD__', head_text)
              .replace('__LIST__', list_id).replace('__CATS__', cats_id)
              .replace('__MORE__', more_id).replace('__EMPTY__', empty_id)
              .replace('__HEADID__', head_id))


def theme_nav(records, kind, themes, art, nav_id):
    """Title-adjacent theme buttons with 全部 and per-theme counts."""
    from themes import theme_counts
    total, counts = theme_counts(records, kind, themes)
    out = ['<nav class="oh-cats" id="%s" aria-label="主题分类">' % nav_id]
    out.append('<button type="button" class="oh-cat is-on" data-theme="all" aria-pressed="true">全部<span class="oh-cat-n">%d</span></button>' % total)
    for t in themes:
        if not counts[t]:
            continue  # 还没有内容的分类不显示
        out.append('<button type="button" class="oh-cat" data-theme="%s" aria-pressed="false">%s<span class="oh-cat-n">%d</span></button>' % (art(t), art(t), counts[t]))
    out.append('</nav>')
    return ''.join(out), total


# On a detail page, send the "back to list" link back to the theme the reader
# came from (the list page stores it in sessionStorage).  Pure client state.
RESTORE_THEME_JS='''<script>
(function(){try{var t=sessionStorage.getItem('ohTheme');
var a=document.querySelector('a[data-back]')||document.querySelector('.oh-back a');
if(a&&t&&t!=='all')a.href=a.getAttribute('href')+'#theme='+encodeURIComponent(t);}catch(e){}})();
</script>'''

FEATURED_FILE=Path(__file__).resolve().parent/'content'/'featured_insights.json'


def load_featured():
    """Editorial picks: exactly 3 distinct episodes for each insight theme."""
    from themes import INSIGHT_THEMES
    data=json.loads(FEATURED_FILE.read_text(encoding='utf-8'))
    if set(data)!=set(INSIGHT_THEMES): raise ValueError('Featured themes mismatch')
    for theme,ids in data.items():
        if len(ids)!=3 or len(set(ids))!=3: raise ValueError('Featured must be 3 distinct episodes: '+theme)
    return data


def _first_line(text):
    """List pages show only the opening sentence; the full summary is on the detail page."""
    skip=('建议','本期建议','本期涉及','这期节目已公开发布')
    for line in re.findall(r'[^。？！?!]{5,}[。？！?!]+',text):
        if not line.strip().startswith(skip): return line.strip()
    return ''


def _pod_card(r,art,featured=False,feat_of=''):
    theme=r.get('theme') or ''
    meta=(art(theme)+' · ' if theme else '')+art(r['published_at'][:10])
    tag='<span class="oh-feat-tag">精选</span>' if featured else ''
    # Mark plain-list cards that are already shown as curated picks in their theme.
    mark=(' data-feat-of="'+art(feat_of)+'"') if feat_of else ''
    return ('<article class="oh-pod-card" data-theme="'+art(theme)+'"'+mark+'><div class="oh-pod-card-bd">'
            '<p class="oh-pod-meta">'+tag+meta+'</p>'
            '<h3><a href="/podcast/'+r['id']+'/">'+art(r['title'])+'</a></h3>'+
            ('<p class="oh-pod-sum">'+art(_first_line(r['summary']))+'</p>' if _first_line(r['summary']) else '')+'</div>'
            '<a class="oh-pod-go" href="/podcast/'+r['id']+'/">查看详情 →</a></article>')


def section_body(head,text,art):
    """时间轴一行一条；其他段落照原样。"""
    if '时间轴' in head:
        parts=re.split(r'(?<!\d)(\d{1,2}:\d{2}(?::\d{2})?)(?!\d)',text)
        if not parts[0].strip() and len(parts)>=7:
            return '<ul class="oh-times">'+''.join('<li><b>'+k+'</b><span>'+art(v.strip())+'</span></li>' for k,v in zip(parts[1::2],parts[2::2]))+'</ul>'
    return '<p>'+art(text)+'</p>'


def render_insights(records,page,art,show,apple):
    """Generate a detail page per approved insight and the 听播客 index:
    theme buttons with counts under the title, all episodes newest first,
    curated picks only inside their own theme, six episodes per page.
    """
    from themes import INSIGHT_THEMES
    indexed=[(i,r) for i,r in enumerate(records) if r['kind']=='insight']
    indexed.sort(key=lambda x:(x[1]['published_at'],x[0]),reverse=True)
    rows=[r for _,r in indexed]
    for r in rows:
        sections=''.join('<h2>'+art(h)+'</h2>'+section_body(h,t,art) for h,t in r.get('sections',[]))
        cover=r.get('cover','')
        cover_html=('<img class="oh-insight-cover" src="'+html.escape(cover,quote=True)+'" alt="'+art(r['title'])+'节目封面" loading="lazy">' if cover.startswith('https://') else '')
        meta=(art(r['theme'])+' · ' if r.get('theme') else '')+art(r['published_at'][:10])
        body='<main class="oh-page oh-insight-article"><div class="wrap"><p><a href="/podcast/" data-back>← 返回听播客</a></p><p>'+meta+'</p><h1>'+art(r['title'])+'</h1>'+cover_html+'<p class="oh-lead">'+art(r['summary'])+'</p>'+sections+'<h2>收听原节目</h2><p>本文依据已发布节目介绍整理，保留节目观点；完整讨论请收听原节目。</p><p><a href="'+html.escape(r['source_url'],quote=True)+'" target="_blank" rel="noopener noreferrer">收听或观看本期 →</a></p><p><a href="'+apple+'" target="_blank" rel="noopener noreferrer">Apple Podcasts 中国区 →</a></p></div></main>'+RESTORE_THEME_JS
        page('podcast/'+r['id']+'/index.html',r['title']+'｜听播客｜新视野酒店服务',
             r['summary'] if _first_line(r['summary']) else art(r['title'])+'。播客《张小姐看酒店生意》，讲酒店经营。',body,cur='insight',extra_head=INSIGHT_STYLE)
    if not rows: return
    cats,total=theme_nav(records,'insight',INSIGHT_THEMES,art,'podCats')
    featured=load_featured()
    by_id={r['id']:r for r in rows}
    feat_of={i:t for t,ids in featured.items() for i in ids}
    feats=''
    for t in INSIGHT_THEMES:
        for i in featured[t]:
            if i not in by_id or by_id[i].get('theme')!=t: raise ValueError('Featured episode not in theme: '+i)
        cards=''.join(_pod_card(by_id[i],art,True) for i in featured[t])
        feats+='<section class="oh-feat oh-hide" data-feat="%s"><h2 class="oh-shots-h">%s · 精选（3 期）</h2><div class="oh-pod-list">%s</div></section>' % (art(t),art(t),cards)
    cards=''.join(_pod_card(r,art,feat_of=feat_of.get(r['id'],'')) for r in rows)
    body='''
<main id="main" class="oh-page oh-content-podcast"><div class="wrap">
%s
<h1 class="oh-content-title">听播客</h1>
%s
%s
<h2 class="oh-shots-h" id="podListHead">全部节目（%d 期）</h2>
<div class="oh-pod-list" id="podList">%s</div>
<p class="oh-empty oh-hide" id="podEmpty">该主题暂无节目，先看看「全部」。</p>
<div class="oh-more-wrap"><button type="button" class="oh-more oh-hide" id="podMore">加载更多</button></div>
<div class="oh-pod">
<img class="oh-pod-cover" src="/assets/img/podcast-cover.jpg" alt="《张小姐看酒店生意》节目封面">
<div class="oh-pod-info">
<p class="oh-pod-name">《张小姐看酒店生意》</p>
<p class="oh-lead">聊酒店的定价、渠道、销售、成本和 AI。</p>
<div class="oh-pod-platforms">
<a class="oh-dl oh-dl-primary" href="%s" target="_blank" rel="noopener">小宇宙收听</a>
<a class="oh-dl oh-dl-secondary" href="%s" target="_blank" rel="noopener">Apple Podcasts 收听</a>
</div>
<p class="oh-pod-tip">微信内请选“在浏览器中打开”。</p>
</div>
</div>
</div></main>
%s''' % (content_columns.tabs('zh','podcast'),cats,feats,total,cards,show,apple,filter_js('podList','podCats','podMore','podEmpty','podListHead','全部节目',feats=True,page_size=6,exclude_featured=True))
    page('podcast/index.html','听播客｜《张小姐看酒店生意》｜新视野酒店服务',
         '酒店经营知识、专业观点与经营案例分享：《张小姐看酒店生意》围绕定价、渠道、销售、成本与 AI 应用，结合真实场景讲清楚酒店生意怎么做。',
         body,cur='insight',extra_head=INSIGHT_STYLE+THEME_STYLE+content_columns.STYLE)
