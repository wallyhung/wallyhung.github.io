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
        # Baidu Search Resource Platform ownership; it must stay or the verification lapses.
        out = '<meta name="baidu-site-verification" content="codeva-AWBu2yTby2">' + out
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
- [经营洞察（播客）](%(b)s/podcast/)
- [行业快讯](%(b)s/news/)
- [关于我们](%(b)s/about/)

## English pages
- [Home](%(b)s/en/)
- [Consulting](%(b)s/en/consulting/)
- [AI tools](%(b)s/en/skills/)
- [Training](%(b)s/en/training/)
- [News](%(b)s/en/news/)
- [About](%(b)s/en/about/)
'''


def write_llms(out, wechat):
    with open(os.path.join(out, 'llms.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(LLMS % {'b': BASE, 'wechat': wechat, 'email': EMAIL, 'phone': PHONE, 'booking': BOOKING})
