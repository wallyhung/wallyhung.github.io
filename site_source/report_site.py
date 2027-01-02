# -*- coding: utf-8 -*-
"""官网在线工具页、报告定制页和报告介绍页（中英文）。

菜单“AI工具”下面的子菜单。工具下载一直有；另外两个各是一页、各有开关，互不影响：
  在线工具 /tools/：客户登录后自己用，当场出结果。ONLINE_LIVE 管显示，清单是下面的 ONLINE。
  报告定制 /reports/：客户交资料，我们做好再交给他。LIVE 管显示，介绍页在 /reports/h05/ 这些地址。
两块都没开时，没有子菜单，“AI工具”和原来一样。

工具资料来自 report_tools.json：在会员后台“工具设置”下载介绍文件，再用 report-orders/export-site.js 写进来，这里不手改文字。
加新工具：放好样例图片，写进新的 JSON，重新生成即可，不用改这个文件。撤下的工具，页面会一起删掉。
/reports/versions.json 是给后台核对“官网是不是最新”用的。
没开放的：不进站点地图，不让搜索引擎收录，官网别处也没有入口。正式开放时再改成 True。
想先看开放后的样子：生成时加环境变量 OH_PREVIEW=reports 或 OH_PREVIEW=reports,online，并把 OH_BUILD_OUT 指到别的文件夹。
"""
import html
import json
import os
import re
import shutil
from pathlib import Path

import en_site
from home_entry import SAMPLE_PATHS

PREVIEW = os.environ.get('OH_PREVIEW', '').split(',')
LIVE = True or 'reports' in PREVIEW
ONLINE_LIVE = True or 'online' in PREVIEW
# 在线工具：path 接在会员系统网址后面，没登录的人会先看到登录提示。langs 是工具本身有哪几种语言，没有英文的不放进英文页。
ONLINE = [
    {'path': {'zh': '/tools/menu-design/', 'en': '/tools/menu-design-en/'}, 'langs': ['zh', 'en'], 'name': {'zh': '菜单改版', 'en': 'Menu redesign'},
     'summary': {'zh': '上传现有菜单，重新排版，能分细的分类会分细，客人更容易点单。菜名和价格不改。',
                 'en': 'Upload your current menu. We lay it out again and split mixed sections where the dish names make it clear, so guests can order more easily. Dish names and prices stay the same.'}},
]
def online(lang):
    return [t for t in ONLINE if lang in t['langs']] if ONLINE_LIVE else []


PAGES = {
    'zh': dict(tools='AI工具', download=('/skills/', '工具下载'), online=('/tools/', '在线工具', '登录后直接使用，当场看到结果。'), use='开始使用',
               reports=('/reports/', '报告定制', '提交你的酒店资料，我们做好报告后通知你来领取。')),
    'en': dict(tools='AI Tools', download=('/en/skills/', 'Downloads'), online=('/en/tools/', 'Online tools', 'Log in and see the result right away.'), use='Start',
               reports=('/en/reports/', 'Reports made for you', 'Send us your hotel information. We prepare the report and tell you when it is ready.')),
}


def menu(lang):
    """“AI工具”的子菜单：[(键, 网址, 名字)]。在线工具、报告定制都没开时是空的。"""
    subs = [(k,) + PAGES[lang][k][:2] for k, on in (('online', online(lang)), ('reports', LIVE)) if on]
    return subs and [('download',) + PAGES[lang]['download']] + subs


TOOLS = json.loads((Path(__file__).parent / 'report_tools.json').read_text(encoding='utf-8'))
IMG = '/assets/img/reports/'
# 列表页按客人想办的事分组。新工具没写进来也会显示，排在最后的“其他报告”里。
GROUPS = [
    ({'zh': '看自己的生意', 'en': 'Understand your business'}, ['H02', 'H08', 'H03']),
    ({'zh': '看竞争对手', 'en': 'Watch your competitors'}, ['H10', 'H01']),
    ({'zh': '找新客户', 'en': 'Find new clients'}, ['H06', 'H11', 'H12']),
    ({'zh': '看客人怎么看到你', 'en': 'See what guests see'}, ['H04', 'H05', 'H09']),
]
UPLOAD = {'H02', 'H08', 'H10'}  # 要客人上传资料的，其他的只要填几项


# 资料走微信收的工具（配置里 sendBy）：网页上只填几项，提交后把资料发给我们。
SEND = {
    'zh': dict(tag='提交后发资料给我们', steps=['登录会员，填酒店名称，提交。', '页面会显示我们的微信，加我们把报表或截图发来，备注申请编号。', '我们看过资料后受理，做好会通知你。', '登录后打开“我的报告”，下载报告。']),
    'en': dict(tag='Send files after applying', steps=['Log in as a member, enter your hotel name and submit.', 'The page shows how to send us your files. Quote your request number.', 'We check the material, accept the request, and tell you when the report is ready.', 'Log in, open "My reports" and download.']),
}


def groups():
    by, used = {t['code']: t for t in TOOLS}, {c for _, codes in GROUPS for c in codes}
    out = [(name, [by[c] for c in codes if c in by]) for name, codes in GROUPS]
    out.append(({'zh': '其他报告', 'en': 'Other reports'}, [t for t in TOOLS if t['code'] not in used]))
    return [(name, tools) for name, tools in out if tools]
T = {
    'zh': dict(root='/reports/', view='看介绍', upload='要上传资料', fill='不用上传资料', apply='申请报告', sample='看报告样例',
               slow='人工处理，不是马上出结果。', mine='查看我的申请', back='← 返回报告定制', problems='解决什么问题', outputs='你会拿到', needs='要准备什么', how='怎么申请',
               steps=['填写资料，验证邮箱，提交。', '拿到申请编号，网页可以关掉。', '我们看过资料后受理，做好会发通知。', '打开领取页，验证是你本人，下载报告。'],
               member_steps=['登录会员，填写资料，提交。', '拿到申请编号，网页可以关掉。', '我们看过资料后受理，做好会通知你。', '登录后打开“我的报告”，下载报告。'],
               free='现在免费。', member='只对付费会员开放。', eta='预计交付时间：', noeta='没有固定的完成时间。', lang='报告语言：', format='文件格式：', back2='← 返回介绍', page='第 %d 页', of='第 %d 页，共 %d 页，点开放大',
               prev='上一页', next='下一页', big='放大', small='缩小', close='关闭', version='样例对应的工具版本：', sample_title='报告样例'),
    'en': dict(root='/en/reports/', view='Learn more', upload='Files needed', fill='No files needed', apply='Request a report', sample='View a sample',
               slow='A person handles this, so it is not instant.', mine='View my requests', back='← Back to reports', problems='What it helps with', outputs='What you get', needs='What we need', how='How it works',
               steps=['Fill in the form, verify your email and submit.', 'Keep the request number. You can close the page.', 'We check the material, accept the request, and write to you when the report is ready.', 'Open the collection page, verify it is you, and download.'],
               member_steps=['Log in as a member, fill in the form and submit.', 'Keep the request number. You can close the page.', 'We check the material, accept the request, and tell you when the report is ready.', 'Log in, open "My reports" and download.'],
               free='Free for now.', member='For paid members only.', eta='Estimated delivery: ', noeta='There is no fixed completion time.', lang='Report language: ', format='File format: ', back2='← Back to details', page='Page %d', of='Page %d of %d, open larger view',
               prev='Previous', next='Next', big='Zoom in', small='Zoom out', close='Close', version='Sample made for tool version: ', sample_title='sample report'),
}
CSS = '''<style>
.rp h1{margin:0 0 10px}.rp-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(420px,100%),1fr));gap:20px;margin:28px 0}
.rp-group{margin:40px 0 0}.rp .rp-group h2{font-size:24px;margin:0}.rp-group .rp-list{margin:16px 0 0}.rp-item h3{font-size:21px;margin:0 0 8px}.rp .rp-item h3 a{color:inherit;text-decoration:none}.rp .rp-item h3 a:hover{text-decoration:underline}.rp .rp-item p.rp-need{color:#0A6F6C;font-size:15px;margin:0 0 8px}
.rp-item{border:1px solid #D8E6E5;border-radius:10px;padding:24px;display:flex;flex-direction:column}.rp .rp-item h2 a{color:inherit;text-decoration:none}.rp .rp-item h2 a:hover{text-decoration:underline}.rp-more{align-self:center;color:#0A6F6C;text-decoration:underline!important}.rp-item h2{font-size:21px;margin:0 0 8px}.rp-item p{margin:0 0 16px}
.rp-btns{display:flex;gap:12px;flex-wrap:wrap;margin-top:auto}.rp-btns a{text-decoration:none}
.rp-cols{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;margin:32px 0;border-top:1px solid #D8E6E5;padding-top:26px}.rp-cols h2,.rp-how h2{font-size:18px;margin:0 0 10px}.rp-cols ul,.rp-how ol{padding-left:20px;margin:0}.rp-cols li,.rp-how li{margin:0 0 8px;list-style:disc}.rp-how li{list-style:decimal}
.rp .rp-how{background:#F0F8F7;border-radius:10px;padding:24px;margin:28px 0}.rp-small{color:#4A6061;font-size:15px}.rp-small a{color:#0A6F6C;text-decoration:underline}
.rp-pages{display:grid;gap:22px;margin:24px 0;padding:0;list-style:none}.rp-pages figure{margin:0}.rp-pages button{display:block;width:100%;padding:0;border:1px solid #D8E6E5;background:#fff;cursor:zoom-in}.rp-pages img{display:block;width:100%;height:auto}.rp-pages figcaption{color:#4A6061;font-size:14px;margin-top:6px}
.rp-tag{display:inline-block;border:1px solid #7A4B00;color:#7A4B00;border-radius:4px;padding:1px 8px;font-size:14px;margin-bottom:8px}
.rp-box{width:100vw;height:100vh;height:100dvh;max-width:none;max-height:none;border:0;padding:0;margin:0;background:#0B3F40}.rp-box[open]{display:flex;flex-direction:column}
.rp-bar{display:flex;gap:8px;align-items:center;justify-content:center;flex-wrap:wrap;padding:10px;color:#fff}.rp-bar button{min-height:44px;padding:8px 14px;border:1px solid #fff;border-radius:6px;background:transparent;color:#fff;font:inherit;font-size:15px;cursor:pointer}.rp-bar button:disabled{opacity:.45}.rp-bar span{min-width:58px;text-align:center}
.rp-scroll{flex:1;overflow:auto;-webkit-overflow-scrolling:touch}.rp-scroll img{display:block;margin:0 auto;max-width:1200px;width:100%;height:auto}.rp-scroll.big img{width:150%;max-width:none}
.rp :focus-visible,.rp-box :focus-visible{outline:3px solid #5FB3AF;outline-offset:2px}
@media(max-width:760px){.rp-scroll.big img{width:230%}.rp-cols{grid-template-columns:1fr;gap:22px}.rp-bar button{padding:8px 10px}}
</style>'''
JS = '''<script>
(function(){
  var box=document.getElementById('rpBox'); if(!box||!box.showModal) return;
  var pages=[].slice.call(document.querySelectorAll('[data-page]')),img=box.querySelector('img'),count=box.querySelector('span'),area=box.querySelector('.rp-scroll'),b=box.querySelectorAll('button'),now=0,from=null;
  function show(i){now=Math.max(0,Math.min(pages.length-1,i));var s=pages[now].querySelector('img');img.src=s.src;img.alt=s.alt;count.textContent=(now+1)+' / '+pages.length;b[0].disabled=now===0;b[1].disabled=now===pages.length-1;area.scrollTop=0;}
  function zoom(on){area.classList.toggle('big',on);b[2].textContent=b[2].getAttribute(on?'data-small':'data-big');area.scrollLeft=on?(area.scrollWidth-area.clientWidth)/2:0;}
  pages.forEach(function(p,i){p.addEventListener('click',function(){from=p;zoom(false);show(i);box.showModal();document.documentElement.style.overflow='hidden';});});
  b[0].onclick=function(){show(now-1)};b[1].onclick=function(){show(now+1)};b[2].onclick=function(){zoom(!area.classList.contains('big'))};b[3].onclick=function(){box.close()};
  box.addEventListener('close',function(){document.documentElement.style.overflow='';if(from)from.focus();});
  box.addEventListener('keydown',function(e){if(e.key==='ArrowLeft'&&!area.classList.contains('big'))show(now-1);if(e.key==='ArrowRight'&&!area.classList.contains('big'))show(now+1);});
})();
</script>'''
e = html.escape


def urls():
    out = [url for lang in T for _, url, _ in menu(lang)[1:]]
    for lang in T if LIVE else ():
        root = T[lang]['root']
        out += [root + t['code'].lower() + '/' + x for t in TOOLS for x in ('', 'sample/') if t['sample'] or not x]
    return out


def build(page, gw, site_base, out):
    codes = {t['code'].lower() for t in TOOLS}
    for w in T.values():
        for old in (Path(out) / w['root'].strip('/')).glob('h*'):
            if re.fullmatch(r'h\d{2,3}', old.name) and old.name not in codes:
                shutil.rmtree(old)
    for lang, w in T.items():
        root, h = w['root'], PAGES[lang]
        ul = lambda xs: '<ul>' + ''.join('<li>%s</li>' % e(x) for x in xs) + '</ul>'

        def put(tail, title, desc, body, key='reports', live=LIVE):
            zh, en = PAGES['zh'][key][0] + tail, PAGES['en'][key][0] + tail
            here, there = (zh, en) if lang == 'zh' else (en, zh)
            title += '｜新视野酒店服务' if lang == 'zh' else ' | Oriental Horizon Hospitality'
            head = CSS + '<link rel="alternate" hreflang="zh-Hans" href="%s%s">' % (site_base, zh)
            head += en_site._head(site_base, en, e(title), e(desc)) if lang == 'en' else '<link rel="alternate" hreflang="en" href="%s%s">' % (site_base, en)
            head += '' if live else '<meta name="robots" content="noindex">'
            page(here.lstrip('/') + 'index.html', e(title), e(desc), '\n<main id="main" class="oh-page rp"><div class="wrap">' + body + '</div></main>\n',
                 cur='skills:' + key, extra_head=head, lang=lang, alt_href=there)
            if lang == 'en':  # 和其他英文页一样，“加入”去英文注册页
                f = Path(out) / here.strip('/') / 'index.html'
                f.write_text(f.read_text(encoding='utf-8').replace('href="/claim/"', 'href="/en/register/"'), encoding='utf-8', newline='\n')

        def apply(t):
            return '<a class="primary-action" href="%s/reports/apply?tool=%s&amp;lang=%s">%s</a>' % (gw, t['code'], lang, w['apply'])

        def sample_link(t, css):
            code = t['code']
            if t['sample']:
                return '<a class="%s" href="%s%s/sample/">%s</a>' % (css, root, code.lower(), w['sample'])
            if code in SAMPLE_PATHS:
                label = w['sample'] if lang == 'zh' else 'View sample (Chinese)'
                return '<a class="%s" href="%s" hreflang="zh-Hans" target="_blank" rel="noopener">%s <span aria-hidden="true">↗</span></a>' % (
                    css, SAMPLE_PATHS[code], label)
            return ''

        def top(key):  # 两块都开放时，标题下面有标签，点一下就换
            _, name, lead = h[key]
            tabs = menu(lang)[1:] if len(menu(lang)) > 2 else []
            return '<h1>%s</h1><p class="oh-lead">%s</p>' % (name, lead) + ('<nav class="oh-tabs" aria-label="%s">%s</nav>' % (h['tools'], ''.join(
                '<a href="%s"%s>%s</a>' % (u, ' aria-current="page"' if k == key else '', n) for k, u, n in tabs)) if tabs else '')

        card = lambda t, href, btns: '<article class="rp-item"><h2>%s</h2><p>%s</p><div class="rp-btns">%s</div></article>' % (
            '<a href="%s">%s</a>' % (href, e(t['name'][lang])), e(t['summary'][lang]), btns)
        # 卡片上直接就能申请，想细看的再点名字或样例。
        order = lambda t: card(t, root + t['code'].lower() + '/', apply(t) + '<a class="outline-action" href="%s%s/">%s</a>' % (root, t['code'].lower(), w['view'])
                             + sample_link(t, 'rp-more')).replace('h2>', 'h3>').replace('<div class="rp-btns">', '<p class="rp-need">%s</p><div class="rp-btns">' % (SEND[lang]['tag'] if t.get('sendBy') else w['upload' if t['code'] in UPLOAD else 'fill']), 1)
        cards = ''.join('<section class="rp-group"><h2>%s</h2><div class="rp-list">%s</div></section>' % (name[lang], ''.join(map(order, tools))) for name, tools in groups())
        put('', h['reports'][1], h['reports'][2], top('reports') + '%s<p class="rp-small" style="margin-top:28px">%s <a href="%s/reports?lang=%s">%s</a></p>' % (cards, w['slow'] + (('' if lang == 'zh' else ' ') + w['member'] if all(t['who'] != 'anyone' for t in TOOLS) else ''), gw, lang, w['mine']))
        if online(lang):  # 没开放时，英文 /en/tools/ 仍是原来的“开发中”，中文没有这一页
            put('', h['online'][1], h['online'][2], top('online') + '<div class="rp-list">%s</div>' % ''.join(
                card(t, gw + t['path'][lang], '<a class="primary-action" href="%s%s">%s</a>' % (gw, t['path'][lang], h['use'])) for t in online(lang)), 'online', True)

        for t in TOOLS:
            tail, s = t['code'].lower() + '/', t['sample']
            facts = [w['slow'], w['eta'] + t['eta'][lang] + ('。' if lang == 'zh' else '.') if t['eta'] else w['noeta']]
            facts += [w['free']] if t['price'] == 'free' and t['who'] != 'premium' else []
            facts += [w['member']] if t['who'] != 'anyone' else []
            kind = {'docx': 'Word', 'pdf': 'PDF', 'xlsx': 'Excel'}
            more = w['format'] + ('、' if lang == 'zh' else ', ').join(kind.get(x, x.upper()) for x in t['formats']) + ('。' if lang == 'zh' else '. ') + w['lang'] + t['language'][lang] + ('。' if lang == 'zh' else '.')
            put(tail, t['name'][lang], t['summary'][lang], '''
<p class="oh-back"><a href="%s">%s</a></p><h1>%s</h1><p class="oh-lead">%s</p>
<div class="rp-btns">%s%s</div><p class="rp-small">%s</p>
<div class="rp-cols"><section><h2>%s</h2>%s</section><section><h2>%s</h2>%s<p class="rp-small">%s</p></section><section><h2>%s</h2>%s</section></div>
<section class="rp-how"><h2>%s</h2><ol>%s</ol></section>''' % (
                root, w['back'], e(t['name'][lang]), e(t['summary'][lang]), apply(t),
                sample_link(t, 'outline-action'), e((' ' if lang == 'en' else '').join(facts)),
                w['problems'], ul(t['problems'][lang]), w['outputs'], ul(t['outputs'][lang]), e(more), w['needs'], ul(t['needs'][lang]),
                w['how'], ''.join('<li>%s</li>' % e(x) for x in (SEND[lang]['steps'] if t.get('sendBy') else w['steps' if t['who'] == 'anyone' else 'member_steps']))))
            if not s:
                continue
            n = len(s['pages'])
            pages = ''.join('<li><figure><button type="button" data-page aria-label="%s"><img src="%s%s" alt="%s"%s></button><figcaption>%s</figcaption></figure></li>' % (
                e(w['of'] % (i + 1, n)), IMG, x, e(t['name'][lang] + ' ' + w['page'] % (i + 1)), '' if i == 0 else ' loading="lazy"', w['page'] % (i + 1)) for i, x in enumerate(s['pages']))
            put(tail + 'sample/', t['name'][lang] + (' ' if lang == 'en' else '') + w['sample_title'], s['note'][lang], '''
<p class="oh-back"><a href="%s%s">%s</a></p><span class="rp-tag">%s</span><h1>%s</h1><p class="oh-lead">%s</p><div class="rp-btns">%s</div>
<ul class="rp-pages">%s</ul><p class="rp-small">%s%s</p><div class="rp-btns">%s</div>
<dialog class="rp-box" id="rpBox" aria-label="%s"><div class="rp-bar"><button type="button">%s</button><button type="button">%s</button><span></span><button type="button" data-big="%s" data-small="%s">%s</button><button type="button">%s</button></div><div class="rp-scroll" tabindex="0"><img src="data:," alt=""></div></dialog>
%s''' % (root, tail, w['back2'], '虚构示例' if lang == 'zh' else 'Fictional example', e(t['name'][lang] + (' ' if lang == 'en' else '') + w['sample_title']), e(s['note'][lang]), apply(t),
                 pages, w['version'], e(t['code'] + ' ' + s['toolVersion']), apply(t), w['sample_title'], w['prev'], w['next'], w['big'], w['small'], w['big'], w['close'], JS))
    (Path(out) / 'reports' / 'versions.json').write_text(json.dumps({t['code']: t['mark'] for t in TOOLS}) + '\n', encoding='utf-8')
