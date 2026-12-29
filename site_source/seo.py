# -*- coding: utf-8 -*-
"""What search engines and AI assistants read: canonical URLs, schema.org data and llms.txt.

Only facts that are already visible on the site. When a fact changes on a page, change it here too.
"""
import json
import os

BASE = 'https://orientalhorizon.com.cn'
ORG, PERSON = BASE + '/#org', BASE + '/about/#ludan'
PROFILES = ['https://www.linkedin.com/company/oriental-horizon-hospitality/']
BOOKING = 'https://cal.com/orientalhorizon/30min'
EMAIL, PHONE = 'ludanzhang54@gmail.com', '+65 8679 6635'

# Baidu Tongji, Chinese public pages only: the English privacy page promises no analytics.
# Counts nothing outside the live domain, so local previews and tests stay out of the numbers.
BAIDU = ('<script>if(location.hostname==="orientalhorizon.com.cn"){var _hmt=_hmt||[];(function(){'
         'var hm=document.createElement("script");hm.src="https://hm.baidu.com/hm.js?51a6f7f2bcc387d48a9d4f8d26e945f5";'
         'var s=document.getElementsByTagName("script")[0];s.parentNode.insertBefore(hm,s);'
         'document.addEventListener("click",function(e){if(e.target.closest&&e.target.closest("[data-copy-wx]"))'
         '_hmt.push(["_trackEvent","contact","copy_wechat",location.pathname])},true)})()}</script>')

_SERVICES = {
    'zh': [('AI 赋能培训', '学完当天能上手，线上线下都可以。'), ('长期陪跑', '和你的团队一起做，定期复盘。'),
           ('生意诊断', '一份报告，附行动清单。'), ('AI 经营报告与定制', '你给资料，我们出报告；也可以专门搭建。')],
    'en': [('AI training for your team', 'Hands-on, online or on site'),
           ('Ongoing support', 'Alongside your team, with regular reviews'),
           ('Business diagnostic', 'A clear report with an action list'),
           ('AI reports and custom builds', 'You send the data, we deliver the report. Or we build a tool for your hotel')],
}


# Questions hotel owners ask. Shown on the consulting pages and repeated there as FAQPage data, so the two cannot differ.
# Every answer restates something the site already says elsewhere.
FAQ = {
    'zh': [
        ('酒店没有收益经理，房价怎么管？',
         '我们可以陪跑：定价、渠道和活动，和你的团队一起做，定期复盘。想先自己看，可以用竞对价格调查工具，看清你的房价排第几、对手改了多少。'),
        ('你们适合什么样的酒店？',
         '单体酒店、民宿和酒店集团都可以，尤其是没有收益、销售和营销团队的酒店。我们服务过 30+ 家酒店，国内一线到三线城市和东南亚都有。'),
        ('生意诊断和长期陪跑有什么区别？',
         '生意诊断给你一份报告，附行动清单。长期陪跑是和你的团队一起做，定期复盘。可以单独选，也可以组合。'),
        ('酒店 AI 培训怎么上？',
         '用酒店的真实问题来练，线上线下都可以，学完当天能上手。前两课免费公开，可以先看；企业培训按你的团队和需求安排。'),
        ('AI 工具要付费吗？',
         '免费会员就可以下载。不想自己动手，也可以由你提供资料，我们核对结果并交付报告。'),
        ('要把后台密码给你们吗？',
         '不用，请不要提交后台密码。我们只使用你授权的资料。'),
        ('怎么开始？',
         '先加微信，第一次免费聊 30 分钟。了解酒店的情况后，再确认范围和方案。'),
    ],
    'en': [
        ('We have no revenue manager. Who can look after our rates?',
         'We can work alongside your team on pricing, channels and promotions, with regular reviews. To take a first look yourself, use our free rate tool to see where you stand against your competitors.'),
        ('What kind of hotels do you work with?',
         'Independent hotels, guesthouses and hotel groups, especially those without revenue, sales and marketing teams. We have worked with 30+ hotels in China and Southeast Asia.'),
        ('What is the difference between a diagnostic and ongoing support?',
         'A diagnostic gives you a clear report with an action list. With ongoing support we work alongside your team and review progress regularly. Choose one or combine them.'),
        ('How does the AI training work?',
         'Your team practises on real hotel problems, online or on site. The first two lessons are free to watch, so you can start there.'),
        ('Do we have to pay for the AI tools?',
         'No. The tools on our AI tools page are free and open source. If you would rather not run them yourself, send us the data and we will deliver the report.'),
        ('Do you need our OTA passwords?',
         'No, please do not send passwords. We only use the data you choose to share.'),
        ('How do we start?',
         'Book a free 30-minute call. Once we understand your hotel, we agree the scope, the plan and the fee.'),
    ],
}

FAQ_CSS = ('<style>.cs-faq{display:grid;grid-template-columns:minmax(0,4fr) minmax(0,8fr);gap:20px 56px;align-items:start}'
           '.cs-faq details{border-top:1px solid var(--line)}.cs-faq details:last-child{border-bottom:1px solid var(--line)}'
           '.cs-faq summary{display:flex;justify-content:space-between;align-items:center;gap:20px;min-height:60px;padding:14px 0;font-size:18px;line-height:1.5;font-weight:700;cursor:pointer;list-style:none}'
           '.cs-faq summary::-webkit-details-marker{display:none}'
           '.cs-faq summary::after{content:"";flex:none;width:9px;height:9px;margin-right:4px;border:solid var(--blue);border-width:0 2px 2px 0;transform:rotate(45deg)}'
           '.cs-faq details[open] summary::after{transform:rotate(-135deg)}'
           '.cs-faq details p{padding:0 40px 20px 0;font-size:16px;line-height:1.75;color:var(--muted)}'
           '@media(max-width:900px){.cs-faq{grid-template-columns:minmax(0,1fr)}.cs-faq summary{font-size:17px}.cs-faq details p{padding-right:0}}</style>')


def faq_html(lang):
    rows = ''.join('<details><summary>%s</summary><p>%s</p></details>' % qa for qa in FAQ[lang])
    return FAQ_CSS + '<section id="faq"><div class="wrap cs-faq"><h2>%s</h2><div>%s</div></div></section>' % (
        '常见问题' if lang == 'zh' else 'Common questions', rows)


# Extra schema.org items that a page builder registers for its own page before calling page().
ITEMS = {}


def add(path, item):
    ITEMS.setdefault(path, []).append(item)


def video(path, name, desc, poster, seconds, lang, src='', uploaded=''):
    """A lesson. `uploaded` only when the date is on record."""
    item = {'@type': 'VideoObject', 'name': name, 'description': desc, 'thumbnailUrl': BASE + poster,
            'duration': 'PT%dM%dS' % divmod(seconds, 60), 'inLanguage': 'zh-CN' if lang == 'zh' else 'en',
            'isAccessibleForFree': True, 'publisher': {'@id': ORG}}
    if src:
        item['contentUrl'] = src if src.startswith('http') else BASE + src
    if uploaded:
        item['uploadDate'] = uploaded
    add(path, item)


SHOW = {'@type': 'PodcastSeries', '@id': BASE + '/podcast/#show', 'name': '张小姐看酒店生意', 'url': BASE + '/podcast/'}


def episode(r):
    item = {'@type': 'PodcastEpisode', 'name': r['title'], 'url': BASE + '/podcast/%s/' % r['id'],
            'datePublished': r['published_at'][:10], 'inLanguage': 'zh-CN', 'sameAs': r['source_url'],
            'partOfSeries': SHOW, 'author': {'@id': PERSON}}
    if len(r['summary']) > 30:
        item['description'] = r['summary']
    add('podcast/%s/index.html' % r['id'], item)


def show(xyz, apple):
    add('podcast/index.html', dict(SHOW, description='聊酒店的定价、渠道、销售、成本和 AI。', inLanguage='zh-CN',
                                   image=BASE + '/assets/img/podcast-cover.jpg', author={'@id': PERSON}, sameAs=[xyz, apple]))


def tool(path, name, desc):
    add(path, {'@type': 'SoftwareApplication', 'name': name, 'description': desc, 'url': BASE + '/' + path[:-len('index.html')],
               'applicationCategory': 'BusinessApplication', 'publisher': {'@id': ORG},
               'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'CNY'}})


def _org(lang):
    zh = lang == 'zh'
    return {
        '@type': 'ProfessionalService', '@id': ORG,
        'name': '新视野酒店服务' if zh else 'Oriental Horizon Hospitality',
        'legalName': '北京新视野酒店服务有限责任公司',
        'alternateName': ['Oriental Horizon Hospitality', 'Oriental Horizon'] if zh else ['Oriental Horizon', '新视野酒店服务'],
        'url': BASE + ('/' if zh else '/en/'),
        'image': BASE + '/assets/img/share-en.png',
        'description': ('帮没有收益、销售和营销团队的酒店做好生意：AI 工具、AI 培训、收益管理陪跑和经营咨询。面向单体酒店、民宿和酒店集团。' if zh else
                        'Revenue, sales and marketing help for independent hotels, guesthouses and hotel groups through AI tools, training, coaching and consulting.'),
        'areaServed': ['中国', '东南亚'] if zh else ['China', 'Southeast Asia'],
        'email': EMAIL, 'telephone': PHONE, 'founder': {'@id': PERSON}, 'sameAs': PROFILES,
    }


def _person(lang, linkedin):
    zh = lang == 'zh'
    return {
        '@type': 'Person', '@id': PERSON, 'name': '张露丹' if zh else 'Ludan Zhang',
        'alternateName': 'Ludan Zhang' if zh else '张露丹',
        'jobTitle': '创始人、CEO' if zh else 'Founder and CEO', 'worksFor': {'@id': ORG},
        'alumniOf': ['荷兰斯坦德大学', '新加坡国立大学'] if zh else ['Stenden University', 'NUS Business School'],
        'knowsAbout': ['酒店收益管理', '酒店 AI 应用'] if zh else ['Hotel revenue management', 'AI for hotels'],
        'sameAs': [linkedin],
    }


def head(path, lang, linkedin, extra=''):
    """Tags for one page. English pages already carry their own canonical in `extra`."""
    if path in ('404.html', 'member/index.html'):
        return ''
    url = BASE + '/' + (path[:-len('index.html')] if path.endswith('index.html') else path)
    out = BAIDU if lang == 'zh' else ''
    if path == 'index.html':
        # Baidu and Toutiao (ByteDance) search ownership; both must stay or the verification lapses.
        out = '<meta name="baidu-site-verification" content="codeva-AWBu2yTby2"><meta name="bytedance-verification-code" content="eXqMEpwnot9rvQZiVMq3">' + out
    if 'rel="canonical"' not in extra:
        out += '<link rel="canonical" href="%s"><meta property="og:url" content="%s">' % (url, url)
    graph = []
    if path in ('index.html', 'en/index.html'):
        graph = [_org(lang), _person(lang, linkedin),
                 {'@type': 'WebSite', '@id': url + '#site', 'url': url, 'publisher': {'@id': ORG},
                  'name': '新视野酒店服务' if lang == 'zh' else 'Oriental Horizon Hospitality',
                  'inLanguage': 'zh-CN' if lang == 'zh' else 'en'}]
    elif path in ('about/index.html', 'en/about/index.html'):
        graph = [_org(lang), _person(lang, linkedin)]
    elif path in ('consult/index.html', 'en/consulting/index.html'):
        graph = [_org(lang)] + [{'@type': 'Service', 'name': n, 'description': d, 'url': url, 'provider': {'@id': ORG}}
                                for n, d in _SERVICES[lang]]
        graph.append({'@type': 'FAQPage', '@id': url + '#faq', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in FAQ[lang]]})
    graph = graph + ITEMS.get(path, [])
    if graph:
        data = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':'))
        out += '<script type="application/ld+json">%s</script>' % data.replace('</', '<\\/')
    return out


LLMS = '''# 新视野酒店服务 Oriental Horizon Hospitality

> 帮没有收益、销售和营销团队的酒店做好生意，提供 AI 工具、AI 培训、收益管理陪跑和经营咨询。面向单体酒店、民宿和酒店集团。公司全称：北京新视野酒店服务有限责任公司。
> Revenue, sales and marketing help for independent hotels, guesthouses and hotel groups, through AI tools, training, coaching and consulting.

## 服务
- AI 赋能培训：线上线下都可以
- 长期陪跑：定价、渠道和活动，和酒店团队一起做，定期复盘
- 生意诊断：一份报告，附行动清单
- AI 经营报告与定制
- 第一次免费聊 30 分钟

## Services
- AI training for hotel teams, online or on site
- Ongoing support: pricing, channels and promotions, with regular reviews
- Business diagnostic: a report with an action list
- AI reports and custom builds
- The first 30-minute call is free

## 创始人 Founder
张露丹（Ludan Zhang），14 年酒店行业经验，来自希尔顿、洲际、雅高、凯悦，曾任新加坡五星酒店收益总监。新加坡国立大学 MBA。服务过 30+ 家酒店，国内和东南亚都有。
Ludan Zhang, 14 years in hotels with Hilton, IHG, Accor and Hyatt. MBA, NUS Business School. Has worked with 30+ hotels in China and Southeast Asia.

## 案例 Case
一家三线城市的四星酒店，公司接手经营，从 2024 年亏损约 180 万元到 2025 年盈利约 200 万元，利润改善约 380 万元。这不是 AI 工具的效果；酒店名称保密。
A four-star hotel in a tier-3 Chinese city, run by us, went from a loss of about RMB 1.8 million in 2024 to a profit of about RMB 2 million in 2025. The result did not come from our AI tools. The hotel is not named, for confidentiality.

## 常见问题
%(faq_zh)s

## Common questions
%(faq_en)s

## 联系方式 Contact
- 微信 WeChat: %(wechat)s
- Email: %(email)s
- WhatsApp: %(phone)s
- Book a free call (English): %(booking)s

## 中文页面
- [首页](%(b)s/)
- [咨询服务](%(b)s/consult/)
- [AI 工具](%(b)s/skills/)
- [AI 培训](%(b)s/training/)
- [听播客](%(b)s/podcast/)
- [看文章](%(b)s/newsletter/)
- [关于我们](%(b)s/about/)

## English pages
- [Home](%(b)s/en/)
- [Consulting](%(b)s/en/consulting/)
- [AI tools](%(b)s/en/skills/)
- [Training](%(b)s/en/training/)
- [Podcast](%(b)s/en/podcast/)
- [Articles](%(b)s/en/newsletter/)
- [About](%(b)s/en/about/)
'''


# IndexNow: proves to Bing and others that we may announce changed pages. Public by design, not a secret.
INDEXNOW = 'b7c41f0e9a2d4d5c8e6f13a7520d9b64'


def write_llms(out, wechat):
    with open(os.path.join(out, INDEXNOW + '.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(INDEXNOW)
    with open(os.path.join(out, 'llms.txt'), 'w', encoding='utf-8', newline='\n') as f:
        faq = {'faq_' + k: '\n'.join('- %s %s' % qa for qa in v) for k, v in FAQ.items()}
        f.write(LLMS % {**faq, 'b': BASE, 'wechat': wechat, 'email': EMAIL, 'phone': PHONE, 'booking': BOOKING})
