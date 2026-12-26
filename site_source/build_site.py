# -*- coding: utf-8 -*-
"""正式官网第六轮：7 项导航、统一字体规范、简洁首页、行业快讯图文卡片+详情页、
技能中文成果、关于我们合并（关于+联系）。所有页面统一由 page() 输出 HEAD/NAV/FOOT/弹窗。"""
import os, html
from pathlib import Path
import json
from content_support import load_records, news_tuples, render_insights, theme_nav, THEME_STYLE, filter_js, RESTORE_THEME_JS
from themes import NEWS_THEMES
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('OH_BUILD_OUT', ROOT)  # 第六轮起：生成结果直接写回源目录，避免 gh-deploy 副本与源目录不一致
FRAG = os.path.join(ROOT, 'frag')
GW = 'https://alternative-reptile-d5bvc935ec21-1551440739.ap-shanghai.app.tcloudbase.com/wxauth'

# 统一对外联系方式（已核实；不写入任何密钥）
WECHAT_ID = 'Oriental_Horizon'
WHATSAPP = '+65 8679 6635'
WHATSAPP_LINK = 'https://wa.me/6586796635'
EMAIL = 'ludanzhang54@gmail.com'
LINKEDIN = 'https://www.linkedin.com/in/ludan-zhang54/'
SHARE_IMG = '/assets/img/podcast-cover.jpg'

def zh_logo(head):
    """中文页左上角只写“新视野酒店服务”，英文页只写英文名。"""
    if '<html lang="zh' in head:
        head = head.replace('<b>新视野</b><span>ORIENTAL HORIZON</span>', '<b>新视野酒店服务</b>')
    else:
        head = head.replace('<b>新视野</b><span>ORIENTAL HORIZON</span>', '<b>Oriental Horizon</b>')
    return head


HEAD = '''<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<link rel="icon" href="/assets/ico/favicon.ico" type="image/x-icon">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{og_image}">
<link rel="stylesheet" href="/assets/css/oh.css"><link rel="stylesheet" href="/assets/css/public.css"><link rel="stylesheet" href="/assets/css/site.css"><link rel="stylesheet" href="/assets/css/theme.css?v=8">
{extra_head}</head><body>
<header class="public-header"><div class="wrap public-nav"><a class="public-logo" href="{home_href}" aria-label="{logo_aria}"><b>新视野</b><span>ORIENTAL HORIZON</span></a><div class="nav-top"><a class="lang-switch lang-switch-mobile" href="{lang_href}" lang="{lang_switch}">{lang_text}</a><button class="nav-burger" id="navBurger" type="button" aria-expanded="false" aria-controls="navPanel" aria-label="{burger_aria}"><span></span><span></span><span></span></button></div><div class="nav-panel" id="navPanel">{nav}<div class="nav-actions"><a class="lang-switch lang-switch-desktop" href="{lang_href}" lang="{lang_switch}">{lang_text}</a><a id="authLogin" class="text-link auth-login" href="{login_href}">{login_btn}</a><a id="authAccount" class="text-link auth-account" href="{gw}/account" hidden>{account_btn}</a><a class="primary-action" href="/claim/" data-join>{join_btn}</a></div></div></div>{quick_nav}<div class="nav-actions-mobile"><a id="authLoginM" class="text-link auth-login" href="{login_href}">{login_btn}</a><a id="authAccountM" class="text-link auth-account" href="{gw}/account" hidden>{account_btn}</a><a class="primary-action" href="/claim/" data-join>{join_btn}</a></div></header>
'''

JOIN_MODAL = '''<div class="oh-modal" id="joinModal" hidden>
<div class="oh-modal-card oh-join-card" role="dialog" aria-modal="true" aria-labelledby="joinTitle">
<button class="oh-modal-x" type="button" data-close aria-label="__CLOSE_ARIA__">×</button>
<h3 id="joinTitle">__TITLE__</h3>
<ul class="oh-join-list">__BENEFITS__</ul>
__WX__
</div>
</div>
<script>
(function(){
  var m=document.getElementById('joinModal');
  function open(){ if(!m) return; m.hidden=false; document.body.style.overflow='hidden'; }
  function close(){ if(!m) return; m.hidden=true; document.body.style.overflow=''; }
  window.OHJoin={open:open,close:close};
  document.addEventListener('click',function(e){
    var j=e.target.closest?e.target.closest('[data-join]'):null;
    if(j){ e.preventDefault(); open(); return; }
    if(!m||m.hidden) return;
    var x=e.target.closest?e.target.closest('[data-close]'):null;
    if(x||e.target===m) close();
  });
  document.addEventListener('keydown',function(e){ if(e.key==='Escape'&&m&&!m.hidden) close(); });
})();
</script>
'''


def wx_block(qr_alt, tip, login_link=False, note='', wx_label='微信号：', wx_copy='复制微信号',
             wx_login_label='已有账号？', wx_login_href='/login/', wx_login_text='直接登录'):
    """统一微信联系区块：二维码 + 已核实微信号 + 一键复制 + 手机提示；可选已有账号登录入口。"""
    login = ('<p class="oh-wx-alt">%s<a href="%s">%s</a></p>' % (art(wx_login_label), wx_login_href, art(wx_login_text))) if login_link else ''
    note_html = '<p class="oh-wx-note">%s</p>' % art(note) if note else ''
    return (
        '<img class="oh-qr" src="/assets/img/qr-wechat.png" alt="%s">'
        '<div class="oh-wx-id"><span>%s<b>%s</b></span>'
        '<button type="button" class="oh-wx-copy" data-copy-wx aria-label="%s">%s</button></div>'
        '<p class="oh-wx-hint">%s</p>%s%s'
    ) % (art(qr_alt), art(wx_label), art(WECHAT_ID), art(wx_copy), art(wx_copy), art(tip), note_html, login)


def email_block(tip, note='', login_href='/en/login/', login_label='Already have an account? ', login_text='Log in'):
    """English flow: free join with first name + email (no password, no invitation, no WeChat)."""
    note_html = '<p class="oh-wx-note">%s</p>' % art(note) if note else ''
    login = ('<p class="oh-wx-alt">%s<a href="%s">%s</a></p>' % (art(login_label), login_href, art(login_text))) if login_text else ''
    return ('<a class="primary-action" style="display:flex;justify-content:center;margin:8px 0" href="/en/register/">Subscribe</a>'
            '<p class="oh-wx-hint">%s</p>%s%s') % (art(tip), note_html, login)


FOOT = '''<footer class="public-footer"><div class="wrap footer-inner"><div class="footer-main"><div class="footer-join"><img src="/assets/img/brand/lockup-gold.svg" width="240" height="138" alt="Oriental Horizon Hospitality">{footer_name}</div><div class="footer-contacts">{wechat_div}<div><span>{whatsapp_label}</span><a href="{whatsapp_link}" target="_blank" rel="noopener">{whatsapp}</a></div><div><span>{email_label}</span><a href="mailto:{email}">{email}</a></div><div><span>{linkedin_label}</span><a href="{linkedin}" target="_blank" rel="noopener">linkedin.com/in/ludan-zhang54</a></div></div></div><div class="footer-legal"><span>© 2026 {footer_company} {copyright}</span><a href="/terms/">{terms}</a><a href="{privacy_href}">{privacy}</a><a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener">京ICP备2024055738号</a></div></div></footer>
<script src="/assets/js/oh-auth.js"></script>
</body></html>
'''

NAV_ITEMS = [('home', '/', '首页'), ('skills', '/skills/', 'AI工具'),
             ('training', '/training/', 'AI培训'), ('consult', '/consult/', '咨询服务'),
             ('news', '/news/', '快讯与洞察'), ('member', '/member/', '会员专区'),
             ('about', '/about/', '关于我们')]


NAV_ITEMS_EN = [('home', '/en/', 'Home'), ('consult', '/en/consulting/', 'Consulting'),
                ('skills', '/en/skills/', 'AI Tools'),
                ('training', '/en/training/', 'AI Training'), ('news', '/en/news/', 'News & Insights'),
                ('about', '/en/about/', 'About')]

# “AI工具”下面的子菜单；在线工具、报告定制各有开关，在 report_site.py
import report_site

TOOLS_CSS = '''<style>
.nav-sub{position:relative;display:flex;align-items:center}.nav-drop a{white-space:nowrap}
@media(min-width:1001px){.nav-sub>a::after{content:"";width:6px;height:6px;margin:-3px 0 0 6px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}
.nav-drop{position:absolute;top:100%;left:-16px;min-width:150px;padding:8px 0;background:#fff;border:1px solid #D8E6E5;border-radius:8px;box-shadow:0 10px 26px rgba(11,63,64,.14);visibility:hidden;opacity:0}
.nav-sub:hover .nav-drop,.nav-sub:focus-within .nav-drop{visibility:visible;opacity:1}
.public-links .nav-drop a{display:block;padding:10px 16px;border:0}.public-links .nav-drop a:hover{background:#F0F8F7}}
@media(min-width:1001px) and (max-width:1100px){html .public-header .public-links,html .public-header .nav-actions{gap:8px}html .public-header .public-links a,html .public-header .nav-actions a{font-size:13px}}
@media(max-width:1000px){.nav-sub{display:block}.public-links .nav-sub>a{display:flex}.public-links .nav-drop a{display:flex;padding-left:20px;font-weight:400}.public-links .nav-drop a:last-child{border-bottom:1px solid #D8E6E5}}
</style>'''

NAV_EN = {'home': 'Home', 'skills': 'AI Skills', 'training': 'AI Training',
          'consult': 'Consulting', 'insight': 'Insights', 'member': 'Member Area',
          'news': 'Industry News', 'about': 'About Us'}


def nav(cur='', lang='zh'):
    if cur == 'insight':
        cur = 'news'  # 菜单里合成一项，两个页面用页内标签切换
    cur, _, sub = cur.partition(':')
    sub = sub or 'download'
    items = []
    for key, href, label in (NAV_ITEMS_EN if lang == 'en' else NAV_ITEMS):
        attr = ' aria-current="page"' if key == cur else ''
        name = label
        items.append('<a href="%s"%s>%s</a>' % (href, attr, name))
        subs = report_site.menu(lang) if key == 'skills' else []
        if subs:
            # 大屏触屏没有悬停：点第一下展开，再点一下才进去
            items[-1] = items[-1].replace('<a ', '<a onclick="if(!this.dataset.o&&matchMedia(\'(min-width:1001px) and (hover:none)\').matches){this.dataset.o=1;this.focus();return false}" ', 1)
            items[-1] = '<div class="nav-sub">%s<div class="nav-drop">%s</div></div>' % (items[-1], ''.join(
                '<a href="%s"%s>%s</a>' % (u, ' aria-current="page"' if k == sub else '', n) for k, u, n in subs))
    aria = 'Main navigation' if lang == 'en' else '主导航'
    return '<nav class="public-links" aria-label="%s">' % aria + ''.join(items) + '</nav>'


def quick_nav(lang='zh'):
    """手机端顶部直接可见的紧凑栏目入口（不展开汉堡菜单即可进入各栏目）。"""
    items = []
    for key, href, label in (NAV_ITEMS_EN if lang == 'en' else NAV_ITEMS):
        if key == 'home':
            continue
        name = label
        items.append('<a href="%s">%s</a>' % (href, name))
    aria = 'Quick navigation' if lang == 'en' else '栏目导航'
    return '<nav class="quick-nav" aria-label="%s">' % aria + ''.join(items) + '</nav>'


def i18n(lang):
    """返回页面公共文案（中/英）。仅用于全站共享的头部、页脚与免费会员弹窗。"""
    if lang == 'en':
        return dict(
            logo_aria='Oriental Horizon home', home_href='/en/', lang_href='/', lang_switch='zh',
            lang_text='中文（Chinese）', join_btn='Subscribe',
            login_btn='Log in', account_btn='My Account', login_href='/en/login/', burger_aria='Menu',
            footer_company='Oriental Horizon Hospitality',
            footer_join='Subscribe', wechat='WeChat', whatsapp=WHATSAPP, whatsapp_label='WhatsApp',
            email=EMAIL, linkedin=LINKEDIN, copyright='All rights reserved',
            close_aria='Close',
            join_title='Get our newsletter',
            benefits='<li>Hotel business news and insights</li><li>New AI skills and lessons as they are released</li>',
            qr_alt='Oriental Horizon WeChat QR code',
            join_tip='Enter your email on the next page, then confirm it from your inbox. No account, no password.',
            join_note='News, the podcast and lessons 1 and 2 are open to everyone, with or without subscribing. Unsubscribe any time.',
            wx_label='WeChat: ', wx_copy='Copy ID',
            wx_login_label='Already have an account? ', wx_login_href='/en/login/', wx_login_text='Log in',
            terms='Terms (Chinese)', privacy='Privacy Policy', privacy_href='/en/privacy/',
        )
    return dict(
        logo_aria='新视野首页', home_href='/', lang_href='/en/', lang_switch='en',
        lang_text='English（英文）', join_btn='免费加入',
        login_btn='登录', account_btn='我的账户', login_href='/login/', burger_aria='菜单',
        footer_company='北京新视野酒店服务有限责任公司',
        footer_join='免费加入', wechat='微信', whatsapp=WHATSAPP, whatsapp_label='WhatsApp（通讯软件）',
        email=EMAIL, linkedin=LINKEDIN, copyright='版权所有',
        close_aria='关闭',
        join_title='免费加入会员',
        benefits='<li>已开放的酒店 AI 工具下载</li><li>后续会员课程观看</li>',
        qr_alt='新视野酒店服务 微信二维码',
        join_tip='手机用户可长按保存二维码，或复制微信号到微信搜索添加；添加微信后，我们会发送专属注册链接。',
        join_note='行业快讯、经营洞察与第一课公开可看，无需会员。',
        wx_label='微信号：', wx_copy='复制微信号',
        wx_login_label='已有账号？', wx_login_href='/login/', wx_login_text='直接登录',
        terms='用户协议', privacy='隐私政策', privacy_href='/privacy/',
    )


ZH_TO_EN = {'index.html': ('/', '/en/'), 'consult/index.html': ('/consult/', '/en/consulting/'),
            'skills/index.html': ('/skills/', '/en/skills/'), 'training/index.html': ('/training/', '/en/training/'),
            'news/index.html': ('/news/', '/en/news/'), 'about/index.html': ('/about/', '/en/about/'),
            'training/lesson-01/index.html': ('/training/lesson-01/', '/en/training/lesson-01/'),
            'training/lesson-02/index.html': ('/training/lesson-02/', '/en/training/lesson-02/')}


import seo


def page(path, title, desc, body, cur='', extra_head='', lang='zh', alt_href=None, alt_text=None):
    extra_head += seo.head(path, lang, LINKEDIN, extra_head)
    t = i18n(lang)
    if lang == 'zh' and path in ZH_TO_EN:
        zh_url, en_url = ZH_TO_EN[path]
        alt_href = alt_href or en_url
        extra_head += ('<link rel="alternate" hreflang="zh-Hans" href="%s%s"><link rel="alternate" hreflang="en" href="%s%s">'
                       % (SITE_BASE, zh_url, SITE_BASE, en_url))
    if report_site.menu(lang):  # 菜单多了一项：子菜单样式；窄一点的电脑窗口里收紧间距，不压到公司名
        extra_head += TOOLS_CSS
    if alt_href:
        t = dict(t, lang_href=alt_href)
    if alt_text:
        t = dict(t, lang_text=alt_text)
    head = HEAD.format(title=title, desc=desc, nav=nav(cur, lang), quick_nav=quick_nav(lang), extra_head=extra_head,
                       lang=lang, gw=GW, login_href=t['login_href'], og_image=(SITE_BASE + '/assets/img/share-en.png' if lang == 'en' else SHARE_IMG),
                       **{k: t[k] for k in ('logo_aria', 'home_href', 'lang_href', 'lang_switch', 'lang_text', 'join_btn', 'login_btn', 'account_btn', 'burger_aria')})
    if lang == 'en':
        wx = email_block(t['join_tip'], note=t['join_note'], login_text='')
        wechat_div = ''
    else:
        wx = wx_block(t['qr_alt'], t['join_tip'], login_link=True, note=t['join_note'], wx_label=t['wx_label'], wx_copy=t['wx_copy'], wx_login_label=t['wx_login_label'], wx_login_href=t['wx_login_href'], wx_login_text=t['wx_login_text'])
        wechat_div = '<div><span>%s</span><b>%s</b><button type="button" class="oh-wx-copy footer-wx-copy" data-copy-wx aria-label="%s">%s</button></div>' % (t['wechat'], WECHAT_ID, t['wx_copy'], t['wx_copy'])
    footer = FOOT.format(
        footer_company=t['footer_company'], footer_join=t['footer_join'],
        footer_name='' if t['footer_company'].startswith('Oriental') else '<b>%s</b>' % t['footer_company'],
        wechat_div=wechat_div, whatsapp=t['whatsapp'], whatsapp_label=t['whatsapp_label'], whatsapp_link=WHATSAPP_LINK,
        email=t['email'], linkedin=t['linkedin'], copyright=t['copyright'],
        terms=t['terms'], privacy=t['privacy'], privacy_href=t['privacy_href'], wx_copy=t['wx_copy'],
        email_label='Email' if lang == 'en' else '邮箱', linkedin_label='LinkedIn' if lang == 'en' else 'LinkedIn（领英）') + JOIN_MODAL.replace('__CLOSE_ARIA__', t['close_aria']).replace('__TITLE__', t['join_title']).replace('__BENEFITS__', t['benefits']).replace('__WX__', wx)
    full = zh_logo(head) + body + footer
    p = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(full)
    print('wrote', path, len(full))


AUTH_HEAD = '''<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<link rel="icon" href="/assets/ico/favicon.ico" type="image/x-icon">
<link rel="stylesheet" href="/assets/css/oh.css"><link rel="stylesheet" href="/assets/css/public.css"><link rel="stylesheet" href="/assets/css/site.css">
{extra_head}</head><body>
<header class="auth-header"><div class="wrap auth-header-inner"><a class="public-logo" href="{home_href}" aria-label="{logo_aria}"><b>新视野</b><span>ORIENTAL HORIZON</span></a><a class="auth-lang" href="{lang_href}" lang="{lang_switch}">{lang_text}</a></div></header>
'''

AUTH_FOOT = '''<footer class="auth-footer"><div class="wrap"><a href="/terms/">{terms}</a><a href="{privacy_href}">{privacy}</a><span>© 2026 {footer_company} {copyright}</span></div></footer>
<script src="/assets/js/oh-auth.js"></script>
</body></html>'''


def auth_page(path, title, desc, body, lang='zh', extra_head=''):
    t = i18n(lang)
    head = AUTH_HEAD.format(title=title, desc=desc, extra_head=extra_head, lang=lang,
                            home_href='/en/' if lang == 'en' else '/',
                            **{k: t[k] for k in ('logo_aria', 'lang_href', 'lang_switch', 'lang_text')})
    foot = AUTH_FOOT.format(terms=t['terms'], privacy=t['privacy'], privacy_href=t['privacy_href'],
                             footer_company=t['footer_company'], copyright=t['copyright'])
    p = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(head + body + foot)
    print('wrote', path, len(head + body + foot))


def art(s):
    return html.escape(s)


# ---------------- 内容数据（与云函数 CONTENT 一致） ----------------
# 真实酒店 AI 资讯：标题、日期、摘要、与酒店经营的关系、原文链接
RECORDS = load_records(Path(ROOT)/'content/articles.json', preview=os.environ.get('OH_PREVIEW')=='1')
NEWS = news_tuples(RECORDS)
# 撤下的快讯：记录和原网址保留（旧链接不失效），但不进列表、计数、推荐和 sitemap
WITHDRAWN = {r['id'] for r in RECORDS if r['kind']=='news' and (r.get('withdrawn') or r.get('unreadable'))}
LISTED = [r for r in RECORDS if not (r['kind']=='news' and (r.get('withdrawn') or r.get('unreadable')))]
# 中文页面只列有中文标题的；英文原题的稿子留在记录里，翻好标题才上（英文站照常列）。
CN_LISTED = [r for r in LISTED if r['kind']!='news' or re.search('[\u4e00-\u9fff]', r['title'])]
CN_NEWS_IDS = {r['id'] for r in CN_LISTED if r['kind']=='news'}

# 技能目录：名称 + 一句简介（详情页另存）
SKILLS = [
    ('skill-01', '竞对价格调查',
     '你的房价排第几、对手变了多少，一张价格板看清。'),
    ('skill-02', '酒店点评分析',
     '多个平台的点评合成一份报告，告诉你先改什么。'),
    ('skill-06', '酒店销售获客（国际版）',
     '输入酒店名称，找出周边的公司客户。适用于中国内地以外的酒店。'),
    ('skill-07', '小红书图文生成',
     '酒店资料变成小红书笔记和封面图，由你自己发布。'),
]

# 技能详情：解决什么问题 / 需要什么资料 / 产出什么 / 示例
SKILL_DETAIL = {
    'skill-01': {
        'problem': ['不知道自己的价格在竞争酒店里排第几。', '说不清对手什么时候变的价、变了多少。', '人工截图记价格，记几天就断。'],
        'input': ['要对比的酒店名单，同名酒店注明城市。', '一台电脑；价格用内置的携程采集，或你自己整理的 CSV 表。', '本店入住率表格（可选）。'],
        'output': ['价格板：每天的最低价、中位数和你的差距。', '排名、趋势图、日历和每日明细，可导出 PDF。', '只有数据，不写自动结论。'],
        'note': '同一天的价格才互相比较，售罄和无报价分开记。',
        'free_survey': True,
    },
    'skill-02': {
        'problem': ['点评散在各个平台，分值口径不一样。', '只有一个总分，不知道客人夸什么、抱怨什么。', '差评要一条条翻。'],
        'input': ['酒店名称和城市，有各平台链接更好。', '一台能运行 Python 和浏览器的电脑。', '美团、飞猪需要你本人登录，技能不碰密码和验证码。'],
        'output': ['网页报告，可存为 PDF：结论和优先动作在最前。', '客人夸什么、抱怨什么，低分点评逐条列出。', '一份 Excel 明细。'],
        'note': '多平台评分按各平台公开的点评数加权合并。',
        'free_survey': False,
    },
    'skill-06': {
        'problem': ['不知道酒店周边有哪些公司。', '名单过时，联系方式靠猜。', '不知道先拜访谁。'],
        'input': ['酒店名称。默认查直线 1 公里内，也可以指定范围和客户类型。', '能运行 Python 并联网的 AI 工具，不需要另外付费的接口。'],
        'output': ['英文 Excel 名单：按 A、B、C 分级，附来源。', '英文 Word 拜访指南：先见谁、问什么。'],
        'note': '适用于中国内地以外的酒店（含香港、澳门、台湾）；只用公开的企业联系方式，不会自动联系对方。',
        'free_survey': False,
        'no_report': True,
    },
    'skill-07': {
        'problem': ['不知道标题和正文怎么写。', '怕踩违禁词。', '有照片，做不出像样的封面。'],
        'input': ['酒店资料：位置、房型、亮点、价格、真实评价。', '自己的酒店照片，4 张就够。', '能写文件、运行 Python 的 AI 工具。'],
        'output': ['一篇笔记：标题、正文、6 个标签，违禁词已自查。', '一张 1080×1440 封面图。'],
        'note': '不会替你发布，也不编造房型和评价。',
        'free_survey': False,
        'no_report': True,
    },
}

LESSON_01 = {
    'id': 'course-01', 'title': '什么是 AI 技能', 'dur': '4 分 32 秒',
    'slug': 'lesson-01', 'public': True, 'access': '免费公开',
    'desc': 'AI 技能是什么，能替酒店做哪些重复的工作。',
    'cover': '/assets/img/cover-course-01.jpg',
}

VIDEO = {
    'id': 'course-02', 'title': 'AI 技能安装', 'dur': '4 分 34 秒',
    'slug': 'lesson-02', 'public': True, 'access': '免费公开',
    # 公开课放在官网仓库里直接播放（会员服务器上的 course-02 仍需登录）
    'src': '/training/lesson-02/lesson-02.mp4',
    'desc': '从零装好一个 AI 技能，在自己电脑上用起来。',
    'cover': '/assets/img/cover-course-02.jpg',
}

COURSES = [LESSON_01, VIDEO]

# 课程体系分层（展示结构；尚未全部完成，不写课程数量、上线时间、价格或永久更新承诺）
CURRICULUM = [
    ('免费入门课程', '认识 AI 技能'),
    ('酒店经营场景实操课程', '定价、渠道、点评、获客'),
    ('完整系列课程', '从入门到实操，陆续完善'),
    ('企业定制培训', '按你的团队和需求安排'),
]

PAIN = ['品牌有标准也有系统，为什么自己投资的酒店利润还是不理想？',
        '没有大团队，房价、客源和成本都得自己盯，先管哪一件？',
        '每天做报表、回点评、跟销售进度，怎样少花时间又把工作做好？',
        '课本里的酒店经营知识，到了真实酒店到底怎么用？']

# ---------------- 首页（公司定位） ----------------
HOME_CSS = '<link rel="stylesheet" href="/assets/css/home.css?v=20261225d">'
HOME_JS = '''<script>
(function(){var h=document.getElementById('film'),v=h.querySelector('.hm-video'),b=h.querySelector('.hm-play'),l=h.querySelector('.hm-loop');
if(matchMedia('(prefers-reduced-motion: reduce)').matches){l.removeAttribute('autoplay');l.pause();}
b.addEventListener('click',function(e){e.preventDefault();h.classList.add('on');l.pause();v.controls=true;v.removeAttribute('tabindex');v.play();v.focus();});
v.addEventListener('ended',function(){if(document.fullscreenElement&&document.exitFullscreen){document.exitFullscreen();}h.classList.remove('on');v.controls=false;v.setAttribute('tabindex','-1');v.load();if(!matchMedia('(prefers-reduced-motion: reduce)').matches)l.play();});
})();
(function(){var z=document.querySelector('.hz');if(!z||!('IntersectionObserver' in window)||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
z.classList.add('wait');new IntersectionObserver(function(e,o){if(e[0].isIntersecting){z.classList.remove('wait');o.disconnect();}},{threshold:.6}).observe(z);})();
</script>'''


def home_case():
    """首页案例块直接取咨询页那一块，数字只维护一处。"""
    import re as _re
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frag', 'consult.html'), encoding='utf-8').read().replace('\r\n', '\n')
    block = _re.search(r'<section id="case".*?</section>', src, _re.S)[0].replace('id="case"', 'id="story"')
    return '<div class="cs">' + _re.sub(r'<dl>.*?</dl>', '<a class="hm-more" href="/consult/#case">看怎么做到的</a>', block, flags=_re.S) + '</div>'


def home():
    # 一句话＋宣传片 → 三个事实 → 缺哪个团队用什么补 → 培训和陪跑 → 地平线案例 → 联系。课程、播客、快讯不放这里
    body = '''
<main id="main" class="hm">
<section class="hm-hero"><div class="wrap hm-grid">
<div class="hm-say"><h1><span class="nb">没有商业团队，</span><br><span class="nb">也能做好酒店生意</span></h1>
<p class="hm-sub">收益、销售、营销，我们帮你补上<br>AI 工具、培训、陪跑和经营咨询</p>
<div class="hm-btns"><a class="hm-b1" href="#talk">加微信聊聊你的酒店</a><a class="hm-b2" href="/skills/">看 AI 工具</a></div></div>
<div class="hm-film" id="film">
<video class="hm-loop" src="/film/loop.mp4?v=2" poster="/film/cover.jpg" autoplay muted loop playsinline tabindex="-1" aria-hidden="true"></video>
<video class="hm-video" playsinline preload="none" tabindex="-1" controlslist="nodownload" poster="/film/cover.jpg" src="/film/xinshiye.mp4" aria-label="新视野酒店服务宣传片，1 分 06 秒，有中文字幕"></video>
<a class="hm-play" href="/film/xinshiye.mp4" aria-label="播放视频：我们能帮酒店做什么，1 分 06 秒"><i aria-hidden="true"></i><span class="hm-cap">1:06</span></a>
</div>
</div></section>
<section class="hm-facts"><div class="wrap"><dl><div><dt>14 年</dt><dd>酒店经验，来自希尔顿、洲际、雅高、凯悦</dd></div><div><dt>30+ 家</dt><dd>服务过的酒店，国内和东南亚都有</dd></div><div><dt>约 380 万元</dt><dd>一家四星酒店一年的利润改善<a href="#story">看怎么从亏到赚</a></dd></div></dl></div></section>
<section class="hm-gap"><div class="wrap"><h2>缺的商业团队，我们来补</h2><div class="hm-gap-in"><div><ul><li><b>缺收益经理</b><div><p><a href="/consult/">收益管理陪跑</a>定价、渠道和活动，和你的团队一起做</p></div></li><li><b>缺营销团队</b><div><p><a href="/skills/skill-02/">酒店点评分析</a>客人反复抱怨什么，先改什么</p><p><a href="/skills/skill-07/">小红书图文生成</a>酒店资料变成能发的笔记</p></div></li><li><b>缺销售团队</b><div><p><a href="/consult/">销售陪跑</a>把没人维护的公司和会议客户逐个争取回来</p></div></li></ul><a class="hm-all" href="/skills/">看全部 AI 工具</a></div>
<figure><img src="/assets/img/home/review-cn.jpg" loading="lazy" alt="酒店点评分析报告示例"><figcaption>酒店点评分析的示例</figcaption></figure></div></div></section>
<section class="hm-duo"><div class="wrap"><a href="/training/"><img src="/assets/img/home/training-open.jpg" loading="lazy" alt="张露丹给酒店团队做培训（宣传片画面）"><h2>想让团队自己会用 AI</h2><p>AI 培训，用酒店的真实问题来练。</p></a><a href="/consult/"><img src="/assets/img/home/consult-open.jpg" loading="lazy" alt="张露丹与酒店管理者交流（宣传片画面）"><h2>想有人带着一起做</h2><p>经营咨询和陪跑，先找出问题再改。</p></a></div></section>
''' + home_case() + '''
<div class="cs"><section id="talk"><div class="wrap cs-contact"><div><h2>加微信聊聊你的酒店</h2><p class="cs-lead" style="margin-top:12px">第一次免费聊 30 分钟。现在最头疼哪件事，直接告诉我们。<span class="nb">微信号：<b>Oriental_Horizon</b></span></p><div class="btns"><button type="button" class="primary-action oh-wx-copy" data-copy-wx aria-label="复制微信号">复制微信号</button></div></div><img src="/assets/img/qr-wechat.png" loading="lazy" width="150" height="150" alt="新视野酒店服务 微信二维码"></div></section></div>
</main>''' + HOME_JS
    page('index.html', '新视野酒店服务｜酒店收益管理、AI 工具、培训与陪跑',
         '新视野酒店服务（Oriental Horizon Hospitality）帮没有收益、销售和营销团队的酒店做好生意：收益管理、酒店陪跑、AI 工具（点评分析、竞对价格调查）、AI 培训和经营咨询。面向单体酒店、民宿和酒店集团。',
         body, cur='home', extra_head=HOME_CSS)


# ---------------- 行业快讯 ----------------
CAT_COLORS = {'酒店 AI': 'a', '营销获客': 'b', '酒店分销': 'c', '智能定价': 'd', '经营效率': 'e'}


def news_page():
    items = ''
    for rank, (i, d, t, desc, rel, u, s, cat, theme) in enumerate(news_order()):
        # 摘要取人工提炼的完整短句，不再从原文截断
        intro = NEWS_SUMMARY.get(i, desc.split('。')[0] + '。')
        src = s.split('（')[0].strip()
        import re as _re
        src = _re.sub(r'\s*20\d\d-\d\d-\d\d', '', src)  # 日期已在卡片单独显示，来源里不再重复
        label = theme or cat
        # 「来自X，点开查看原文链接」这类套话不在列表里重复
        note = ''
        if intro in ('英文报道，中文标题为本站翻译。', '英文原文报道。'):
            intro, note = '', ' · 英文原文'
        elif _re.fullmatch(r'来自.{1,12}，点开查看原文链接。', intro):
            intro = ''
        summary = '<p class="oh-nrow-sum">%s</p>' % art(intro) if intro else ''
        items += '''
<a class="oh-nrow" data-theme="%s" href="/news/%s/">
<span class="oh-nrow-date">%s<small>%s</small></span>
<div class="oh-nrow-main">
<span class="oh-ncard-cat">%s</span>
<h2 class="oh-nrow-t">%s</h2>
%s<p class="oh-nrow-meta">%s%s</p>
</div>
%s</a>''' % (art(theme), i, d[5:], d[:4], art(label), art(t), summary, art(src), note,
       # older entries than there are pictures go without one rather than repeat one
       '<img class="oh-nrow-img" src="/assets/img/news/photos/%s.webp" alt="" loading="lazy">\n' % NEWS_PHOTO[i]
       if rank < len(PHOTO_ALT) else '')
    cats, total = theme_nav(CN_LISTED, 'news', NEWS_THEMES, art, 'newsCats')
    body = '''
<main id="main" class="oh-page"><div class="wrap">
<nav class="oh-tabs" aria-label="快讯与洞察"><a href="/news/" aria-current="page">行业快讯</a><a href="/podcast/">经营洞察</a></nav>
<h1>行业快讯</h1>
%s
<p class="oh-lead">按主题查看酒店经营相关的市场数据、品牌供给、定价、渠道、营销、AI 技术与经营效率动态；每条附来源与原文链接。</p>
<h2 class="oh-shots-h" id="newsListHead">全部快讯（%d 条）</h2>
<div class="oh-nlist" id="newsList">%s</div>
<p class="oh-empty oh-hide" id="newsEmpty">该主题暂无快讯，先看看「全部」。</p>
<div class="oh-more-wrap"><button type="button" class="oh-more oh-hide" id="newsMore">加载更多</button></div>
</div></main>
%s''' % (cats, total, items, filter_js('newsList', 'newsCats', 'newsMore', 'newsEmpty', 'newsListHead', '全部快讯', page_size=100000))
    page('news/index.html', '行业快讯｜新视野酒店服务',
         '酒店经营相关行业快讯：市场数据、品牌供给、定价收益、渠道分销、营销、AI 技术与经营效率。',
         body, cur='news', extra_head=THEME_STYLE + NEWS_LIST_STYLE)


# 卡片摘要：每条重新提炼成一句完整短句（不截断原文，不堆砌）
NEWS_SUMMARY = {r['id']: r.get('card_summary', r['summary']) for r in RECORDS if r['kind']=='news'}

# 配图用本站已有的实拍照片；按主题挑，最近几条用过的不再用
PHOTO_ALT = {
    'door': '刷卡打开客房门', 'sign': '酒店招牌与休息区', 'pool': '度假酒店泳池', 'balcony': '海景露台',
    'breakfast': '酒店早餐', 
    'hamburg': '傍晚的运河街区', 'sunrise': '清晨湖面小船',
    'map': '地图、护照与相机', 'trip': '带着行李看地图的旅客', 
    'backpack': '背包徒步的旅客', 'summit': '坐在山顶远眺',
    'atrium': '亮灯的酒店中庭',
    'lounge': '酒店大堂休息区',
    'tiers': '层层回廊的酒店中庭',
    'hotelsign': '老建筑上的酒店招牌',
    'lobby': '带壁炉的酒店大堂',
    'dining': '挂吊灯的酒店餐厅',
    'suite': '暖光客房',
    'curved': '带大窗的客房',
    'kingroom': '大床客房',
    'twin': '明亮的双床房',
    'palms': '黄昏的棕榈与泳池',
    'dusk': '傍晚亮灯的度假酒店泳池',
    'island': '海岛沙滩',
    'villa': '海边房子的泳池',
    'settable': '摆好餐具的长桌',
    'terrace': '海边露台的餐桌',
    'kitchen': '餐厅后厨',
    'plating': '厨师摆盘',
    'cafe': '咖啡馆吧台',
    'report': '平板和打印出来的报表',
    'dashboard': '平板上的数据看板',
    'laptop': '电脑上的经营数据',
    'desk': '办公桌上的电脑和咖啡',
    'boardroom': '明亮的会议室',
    'skyline': '新加坡夜景',
    'tokyo': '黄昏的东京',
    'dubai': '夜晚的迪拜',
    'luggage': '一排行李箱',
    'waiting': '机场座椅旁的行李',
    'platform': '站台上的旅客',
    'bell': '按响前台铃',
    'towels': '叠好的毛巾',
}
# A word in the headline decides the picture; the theme is only used when no such picture is left.
TITLE_PHOTOS = [
    ('早餐', ['breakfast']),
    ('歇业|停业|关店|拍卖', ['hotelsign', 'door', 'lobby', 'curved']),
    ('前台|到店|办理入住', ['bell']),
    ('人才|招聘|员工|零工|培训', ['boardroom']),
    ('GCC|中东|迪拜|海湾', ['dubai']),
    ('新加坡', ['skyline']),
    ('欧盟|欧洲', ['hamburg', 'platform']),
    ('香港', ['waiting', 'luggage']),
    ('携程|缤客|Booking|OTA|直订|渠道', ['map', 'trip', 'luggage', 'backpack', 'desk']),
    ('PMS|系统|AI|人工智能|数字化|技术', ['laptop', 'desk', 'dashboard', 'atrium']),
    ('收益|利润|涨价|房价|定价', ['report', 'dashboard', 'kingroom', 'twin']),
    ('餐饮|餐厅', ['settable', 'kitchen', 'plating']),
    ('服务', ['towels', 'plating', 'kitchen']),
    ('民宿', ['villa', 'pool']),
    ('全球|国际', ['map', 'platform']),
    ('元旦|跨年|春节|假期', ['suite', 'twin', 'waiting', 'platform']),
    ('外资|中高端|品牌', ['lobby', 'hotelsign', 'lounge', 'atrium']),
    ('报告|数据|统计', ['report', 'skyline', 'dashboard']),
]
THEME_PHOTOS = {
    'AI与酒店技术': ['door', 'laptop', 'desk', 'dashboard', 'sign', 'atrium', 'lounge'],
    '定价与收益管理': ['report', 'dashboard', 'kingroom', 'twin', 'skyline', 'sign'],
    'OTA与渠道分销': ['map', 'trip', 'backpack', 'luggage', 'waiting', 'platform', 'desk'],
    '销售与营销': ['summit', 'sunrise', 'balcony', 'island', 'palms', 'terrace', 'cafe', 'dining'],
    '市场需求与经营数据': ['sunrise', 'summit', 'tokyo', 'luggage', 'waiting', 'platform', 'hamburg'],
    '酒店品牌与供给': ['hotelsign', 'lobby', 'atrium', 'tiers', 'pool', 'dusk', 'villa', 'suite'],
    '成本与经营效率': ['towels', 'kitchen', 'door', 'curved', 'boardroom', 'settable'],
}


# Plain hotel pictures, for an entry whose own theme has none left.
HOTEL_PHOTOS = ['curved', 'dining', 'dusk']


def news_order():
    """The Chinese list, newest first: the order it is shown in."""
    return sorted((n for n in NEWS if n[0] in CN_NEWS_IDS), key=lambda x: x[1], reverse=True)


def assign_photos():
    # Only the newest len(PHOTO_ALT) entries show a picture in the list, and no two of them share one.
    # Newest first: the top of the page gets the best match, older entries take what is left.
    def by_title(row):
        return [k for words, keys in TITLE_PHOTOS if re.search(words, row[2]) for k in keys]

    ordered = news_order()
    shown = ordered[:len(PHOTO_ALT)]
    out = {}
    for wanted in (by_title, lambda row: THEME_PHOTOS.get(row[8], []) + HOTEL_PHOTOS + list(PHOTO_ALT)):
        for row in shown:
            free = [k for k in wanted(row) if k not in out.values()]
            if row[0] not in out and free:
                out[row[0]] = free[0]
    # entries without a list picture still have one on their own page
    for row in ordered[len(PHOTO_ALT):] + [n for n in NEWS if n[0] not in CN_NEWS_IDS]:
        out[row[0]] = (by_title(row) + THEME_PHOTOS.get(row[8], []) + list(PHOTO_ALT))[0]
    return out


NEWS_PHOTO = assign_photos()


def news_visual(item_id):
    key = NEWS_PHOTO[item_id]
    return '<img class="ncover-img" src="/assets/img/news/photos/%s.webp" alt="%s" loading="lazy">' % (key, art(PHOTO_ALT[key]))


# 快讯列表：一行一条、按日期从新到旧，不会出现半行空格
NEWS_LIST_STYLE = '''<style>
.oh-nlist{display:flex;flex-direction:column;border-top:1px solid var(--line)}
.oh-nrow{display:flex;gap:22px;padding:18px 4px;border-bottom:1px solid var(--line);text-decoration:none;color:inherit}
.oh-nrow:hover .oh-nrow-t{color:#0A6F6C}
.oh-nrow-date{flex:0 0 72px;font-size:19px;font-weight:700;color:#0B3F40;line-height:1.3}
.oh-nrow-date small{display:block;font-size:12px;font-weight:400;color:#5B6B7F}
.oh-nrow-main{flex:1;min-width:0}
.oh-nrow-img{flex:0 0 160px;width:160px;height:96px;object-fit:cover;border-radius:6px;align-self:center}
.oh-nrow-t{font-size:18px;line-height:1.5;margin:6px 0 0}
.oh-nrow-sum{font-size:14px;line-height:1.7;color:var(--muted);margin:5px 0 0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.oh-nrow-meta{font-size:12px;color:#5B6B7F;margin:6px 0 0}
@media(max-width:600px){.oh-nrow{gap:12px;padding:14px 0}.oh-nrow-date{flex-basis:46px;font-size:15px}.oh-nrow-t{font-size:16px}.oh-nrow-img{flex-basis:84px;width:84px;height:64px}}
</style>'''


def article_notes(desc, rel):
    """只放有内容的段落；「本站只列标题、未做解读」这类套话不逐页重复。"""
    import re as _re
    out = ''
    original = _re.search(r'原题：(.+?)。中文标题为本站翻译', desc)
    if original:
        out += '<section class="oh-article-sec"><p>英文原题：%s（中文标题为本站翻译）</p></section>\n' % art(original.group(1))
    elif desc == '英文原文报道。':
        out += '<section class="oh-article-sec"><p>本条为英文原文，标题照原样列出。</p></section>\n'
    elif '本站只列标题与原文链接' not in desc:
        out += '<section class="oh-article-sec"><h2>内容摘要</h2><p>%s</p></section>\n' % art(desc)
    if '未做解读' not in rel:
        out += '<section class="oh-article-sec oh-article-impact"><h2>对酒店经营的影响</h2><p>%s</p></section>\n' % art(rel)
    return out


def news_detail_pages():
    import re as _re
    for i, d, t, desc, rel, u, s, cat, theme in NEWS:
        src = _re.sub(r'\s*20\d\d-\d\d-\d\d', '', s.split('（')[0].strip())
        label = theme or cat
        body = '''
<main id="main" class="oh-page oh-article"><div class="wrap">
<p class="oh-back"><a href="/news/" data-back>← 返回行业快讯</a></p>
<div class="oh-article-head">
<span class="oh-ncard-cat">%s</span>
<h1>%s</h1>
<p class="oh-article-date">%s · 来源：%s</p>
</div>
%s
%s<section class="oh-article-sec"><h2>原文来源</h2><p>%s　<a href="%s" target="_blank" rel="noopener">阅读原文 →</a></p></section>
</div></main>''' % (art(label), art(t), d, art(src), news_visual(i), article_notes(desc, rel), art(src), u)
        body += RESTORE_THEME_JS
        extra = {}
        if i in WITHDRAWN:
            body = body.replace('<div class="oh-article-head">', '<p class="oh-article-date">本条已从行业快讯列表撤下。</p>\n<div class="oh-article-head">')
            extra['extra_head'] = '<meta name="robots" content="noindex">'
        page('news/%s/index.html' % i, t + '｜行业快讯｜新视野酒店服务',
             desc[:110], body, cur='news', **extra)


# ---------------- AI技能：目录 ----------------
SKILL_ICON = {
    'skill-01': '<svg class="oh-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19V5M4 19h16M7.5 15l4-5 3 3 5-7"/></svg>',
    'skill-02': '<svg class="oh-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H11l-4 4v-4H4zM12 7.6l1 2 2.200.300-1.600 1.500.400 2.200-2-1-2 1 .400-2.200L8.800 9.900l2.200-.300z"/></svg>',
    'skill-06': '<svg class="oh-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20V6l8-3v17M12 9h8v11M3 20h18M7 9h2M7 13h2M15 13h2M15 17h2"/></svg>',
    'skill-07': '<svg class="oh-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h16v16H4zM4 16l5-5 4 4 3-3 4 4M15.500 8.500h.010"/></svg>',
}


def skills_page():
    items = ''
    for i, t, d in SKILLS:
        items += '''
<article class="oh-skill">%s
<div class="oh-skill-head"><h2 class="oh-skill-t"><a href="/skills/%s/">%s</a></h2></div>
<p class="oh-skill-desc">%s</p>
<p class="oh-skill-more"><a href="/skills/%s/">看详情 →</a></p>
</article>''' % (SKILL_ICON[i], i, art(t), art(d), i)
    body = '''
<main id="main" class="oh-page"><div class="wrap">
<h1>AI工具</h1>
<p class="oh-lead">免费会员可以下载。</p>
<div class="oh-skills">''' + items + '''</div>
''' + ('<p class="oh-lead"><a href="/reports/">不想自己运行？看看我们能做的酒店报告 →</a></p>' if report_site.LIVE else '') + '''</div></main>'''
    page('skills/index.html', '酒店 AI 工具：点评分析、竞对价格调查｜新视野酒店服务',
         '竞对价格调查、酒店点评分析、酒店销售获客、小红书图文生成：酒店经营用的 AI 工具，介绍公开浏览，会员可以下载。', body, cur='skills')


# 技能成果展示（基于技能包内附样例项目的真实输出，制作中文展示副本；数字与结论未改写）
SHOTS = {
    'skill-01': {
        'items': [
            ('价格日历', 'competitor-price-calendar.jpg', '整月价格高低，标出活动日'),
            ('价格对比表', 'competitor-price-table.jpg', '逐日对比 5 家酒店'),
            ('价格趋势图', 'competitor-price-trend.jpg', '谁先抬价'),
        ],
        'sample': ('查看中文示例价格板', '/skills/skill-01/sample/rate-board.html'),
        'note': '酒店和价格均为虚构。',
    },
    'skill-02': {
        'items': [
            ('报告首页', 'review-report.jpg', '结论和四个关键数字'),
            ('平台评分与分项', 'review-rating-chart.jpg?v=2', '各平台评分和分项'),
            ('经营改善建议', 'review-actions.jpg', '先做哪几件事'),
        ],
        'sample': ('查看中文示例报告', '/skills/skill-02/sample/report.html'),
        'note': '酒店和点评均为虚构。',
    },
    'skill-06': {
        'heading': '示例（英文）',
        'lead': '',
        'items': [('示例预览', 'sales-prospecting-sample.png', '左：Excel 名单，右：拜访指南')],
        'note': '酒店和公司均为虚构。',
    },
}


# ---------------- AI技能：详情页 ----------------
SKILL_JS = '''<script>
(function(){
  var GW=%(gw)s, ID=%(id)s;
  document.addEventListener('click',function(e){
    var b=e.target.closest?e.target.closest('[data-download]'):null;
    if(!b) return;
    var note=document.getElementById('dlNote');
    function tip(msg){ if(note){ note.hidden=false; note.textContent=msg; } }
    var old=b.textContent; b.disabled=true; b.textContent='正在确认…';
    fetch(GW+'/api/me',{credentials:'include',cache:'no-store'}).then(function(r){return r.json()}).then(function(j){
      if(j&&j.ok){ window.location.href=GW+'/download?id='+ID; return; }
      if(window.OHJoin) OHJoin.open(); tip('登录会员后即可下载这个工具。');
      b.disabled=false; b.textContent=old;
    }).catch(function(){ b.disabled=false; b.textContent=old; if(window.OHJoin) OHJoin.open(); tip('登录会员后即可下载这个工具。'); });
  });
})();
</script>'''


def shot(item, cls=''):
    name, f, cap = item
    return ('<figure class="sk-shot%s"><a href="/assets/img/skills/%s" target="_blank" rel="noopener" aria-label="查看大图：%s">'
            '<img src="/assets/img/skills/%s" alt="%s"></a><figcaption><b>%s</b>%s</figcaption></figure>'
            % (cls, f, art(name), f, art(name), art(name), art(cap)))


def skill_pages():
    """四个技能详情页同一结构：说明＋主图，三栏要点，其余示例图并排，最后一行代做服务。"""
    for sid, name, short in SKILLS:
        d = SKILL_DETAIL[sid]
        sh = SHOTS.get(sid) or {'items': []}
        sample = sh.get('sample')
        main, rest = sh['items'][:1], sh['items'][1:]
        ul = lambda xs: '<ul>' + ''.join('<li>%s</li>' % art(x) for x in xs) + '</ul>'
        free_btn = '<button class="outline-action" type="button" data-join>申请免费价格调查</button>' if d.get('free_survey') else ''
        body = '''
<main id="main" class="oh-page sk"><div class="wrap">
<div class="sk-top''' + ('' if main else ' sk-noimg') + '''">
<div class="sk-say">
<p class="oh-back"><a href="/skills/">← 返回 AI工具</a></p>
<h1>''' + art(name) + '''</h1>
<p class="oh-lead">''' + art(short) + '''</p>
<div class="sk-btns">
<button class="primary-action" type="button" data-download="''' + sid + '''">下载工具</button>
''' + ('<a class="outline-action" href="%s" target="_blank" rel="noopener">查看示例报告</a>' % sample[1] if sample else '') + '''
</div>
<p class="sk-note" id="dlNote" hidden></p>
</div>
''' + ''.join(shot(x) for x in main) + '''
</div>
<div class="sk-cols">
<section><h2>解决什么问题</h2>''' + ul(d['problem']) + '''</section>
<section><h2>你会拿到</h2>''' + ul(d['output']) + '''</section>
<section><h2>要准备什么</h2>''' + ul(d['input']) + '''</section>
</div>
<p class="sk-note">''' + art(d['note']) + '''安装方法看<a href="/training/lesson-02/">《AI 技能安装》</a>。''' + (art('示例里的' + sh['note']) if sh.get('note') else '') + '''</p>
''' + ('<div class="sk-more">' + ''.join(shot(x) for x in rest) + '</div>\n' if rest else '') + ('' if d.get('no_report') else '''<div class="sk-serve">
<div><h2>不想自己动手？</h2><p>你提供资料，我们核对结果并交付报告。''' + ('免费调查的酒店数量和天数，沟通后确认。' if d.get('free_survey') else '只使用你授权的资料，请不要提交后台密码。') + '''</p></div>
<div class="sk-btns"><button class="primary-action" type="button" data-join>申请报告服务</button>''' + free_btn + '''</div>
</div>
''') + '''</div></main>
''' + SKILL_JS % {'gw': repr(GW), 'id': repr(sid)}
        path = 'skills/%s/index.html' % sid
        desc = short + ''.join(d['output'])
        seo.tool(path, name, desc)
        page(path, name + '｜AI工具｜新视野酒店服务',
             desc, body, cur='skills')


# ---------------- AI培训 ---------------
def training_page():
    track_cards = ''.join(
        '<article class="oh-track-card"><h3>%s</h3><p>%s</p></article>' % (art(t), art(d))
        for t, d in CURRICULUM)
    rows = ''
    for c in COURSES:
        badge = '<span class="oh-course-k">%s</span>' % art(c['access'])
        rows += '''
<article class="oh-course">
<a class="oh-course-thumb" href="/training/%(slug)s/" tabindex="-1" aria-hidden="true"><img src="%(cover)s" alt=""></a>
<div class="oh-course-t"><h2><a href="/training/%(slug)s/">%(title)s</a></h2><p class="oh-course-desc">%(desc)s</p></div>
<div class="oh-course-meta">%(badge)s<span class="oh-course-d">%(dur)s</span><a class="oh-course-go" href="/training/%(slug)s/">观看 →</a></div>
</article>''' % dict(c, badge=badge)
    body = '''
<main id="main" class="oh-page"><div class="wrap">
<h1>AI培训课程</h1>
<p class="oh-lead">用酒店的真实问题来练。</p>
<div class="oh-svc oh-track-grid">''' + track_cards + '''</div>
<div class="oh-course-list">''' + rows + '''
</div>
</div></main>'''
    page('training/index.html', '酒店 AI 培训课程与企业内训｜新视野酒店服务',
         '酒店 AI 培训课程：免费入门、经营场景实操、完整系列与企业定制；第一、二课免费公开观看，会员可观看后续会员内容。',
         body, cur='training')


# ---------------- 课程播放页 ----------------
PLAYER_JS = '''
<script>
(function(){
  var GW=%(gw)s, CARD='%(id)s';
  var lock=document.getElementById('lock'), vid=document.getElementById('vid'), bar=document.getElementById('bar');
  var modal=document.getElementById('modal');
  function openModal(){ modal.hidden=false; document.body.style.overflow='hidden'; }
  function closeModal(){ modal.hidden=true; document.body.style.overflow=''; }
  document.getElementById('playBtn').addEventListener('click', openModal);
  document.getElementById('modalClose').addEventListener('click', closeModal);
  modal.addEventListener('click', function(e){ if(e.target===modal) closeModal(); });
  document.addEventListener('keydown', function(e){ if(e.key==='Escape'&&!modal.hidden) closeModal(); });
  document.getElementById('switchAcc').addEventListener('click', function(e){ e.preventDefault(); location.reload(); });
  fetch(GW+'/api/me',{credentials:'include',cache:'no-store'}).then(function(r){return r.json()}).then(function(j){
    if(!j||!j.ok) return;
    vid.src=GW+'/stream?id='+encodeURIComponent(CARD); vid.hidden=false; lock.hidden=true;
    bar.hidden=false; document.getElementById('who').textContent=j.nickname||j.username||'会员';
  }).catch(function(){});
})();
</script>'''


def lesson_page():
    for c in COURSES:
        mins, secs = re.findall(r'\d+', c['dur'])
        seo.video('training/%s/index.html' % c['slug'], c['title'], c['desc'], c['cover'], int(mins) * 60 + int(secs), 'zh', c.get('src', ''))
        if c['public']:
            # 第一课：匿名访客可完整播放、暂停、拖动进度；不弹会员弹窗、不要求登录
            body = ('''
<main id="main" class="oh-page"><div class="wrap">
<p class="oh-back"><a href="/training/">← 返回 AI培训</a></p>
<h1>''' + art(c['title']) + '''</h1>
<p class="oh-lead" style="margin-bottom:18px">''' + c['dur'] + '''　''' + art(c['desc']) + '''</p>

<div class="oh-player">
<video id="vid" controls playsinline preload="metadata" poster="''' + c['cover'] + '''" controlslist="nodownload" src="''' + (c.get('src') or GW + '/stream?id=' + c['id']) + '''"></video>
</div>
<p class="oh-memberbar">免费公开，无需登录。</p>
<div class="oh-report-box">
<p>想下载 AI 工具？</p>
<div class="oh-dl-bar">
<a class="oh-dl oh-dl-primary" href="/claim/" data-join>免费加入会员</a>
<a class="oh-dl oh-dl-secondary" href="/login/">已有账号？直接登录</a>
</div>
</div>
</div></main>
''')
            desc = '酒店 AI 实操课《%s》：免费公开，访客无需注册登录即可在线播放、暂停与拖动进度；下载 AI 工具需开通免费会员。' % c['title']
        else:
            body = ('''
<main id="main" class="oh-page"><div class="wrap">
<p class="oh-back"><a href="/training/">← 返回 AI培训</a></p>
<h1>''' + art(c['title']) + '''</h1>
<p class="oh-lead" style="margin-bottom:18px">''' + c['dur'] + '''　''' + art(c['desc']) + '''</p>

<div class="oh-player">
<video id="vid" controls playsinline preload="metadata" poster="''' + c['cover'] + '''" controlslist="nodownload" src="" hidden></video>
<div class="oh-lock" id="lock">
<img src="''' + c['cover'] + '''" alt="''' + art(c['title']) + ''' 课程画面">
<div class="oh-lockmask"><button class="oh-play-big" id="playBtn" type="button" aria-label="播放">▶</button><p>开通会员后可以观看</p></div>
</div>
</div>
<p class="oh-memberbar" id="bar" hidden>已开通会员：<b id="who">会员</b><a href="#" id="switchAcc">不是本人？切换账号</a></p>
</div></main>

<div class="oh-modal" id="modal" hidden>
<div class="oh-modal-card" role="dialog" aria-modal="true" aria-labelledby="modalTitle">
<button class="oh-modal-x" id="modalClose" type="button" aria-label="关闭">×</button>
<h3 id="modalTitle">免费加入会员，即可观看</h3>
<img class="oh-qr" src="/assets/img/qr-wechat.png" alt="新视野酒店服务 微信二维码">
<p class="oh-tip">扫码添加微信，开通会员</p>
<p class="oh-wx-alt">已有账号？<a href="/login/">直接登录</a></p>
</div>
</div>
''' + PLAYER_JS % {'gw': repr(GW), 'id': c['id']})
            desc = '酒店 AI 实操课《%s》：开通免费会员后可在线播放、暂停与拖动进度。' % c['title']
        page('training/%s/index.html' % c['slug'], c['title'] + '｜AI培训｜新视野酒店服务',
             desc, body, cur='training')


# ---------------- 会员专区 ----------------
def member_page():
    t = i18n('zh')
    wx = wx_block(t['qr_alt'], t['join_tip'], login_link=True, note=t['join_note'], wx_label=t['wx_label'], wx_copy=t['wx_copy'], wx_login_label=t['wx_login_label'], wx_login_href=t['wx_login_href'], wx_login_text=t['wx_login_text'])
    body = '''
<main id="main" class="oh-page"><div class="wrap">
<h1>会员专区</h1>
<p class="oh-lead">免费会员可下载已开放的酒店 AI 工具、观看会员课程；行业快讯、经营洞察与第一课公开可看，无需会员。</p>
<div class="oh-member">
<div class="oh-camp">
<article class="oh-camp-card"><h3>AI 工具：菜单改版（测试版）</h3><p>上传现有菜单，在线重新整理，下载 PDF 和手机版，登录后使用。</p><p class="oh-skill-more"><a href="https://alternative-reptile-d5bvc935ec21-1551440739.ap-shanghai.app.tcloudbase.com/wxauth/tools/menu-design/">打开菜单改版 →</a></p></article>
<article class="oh-camp-card"><h3>AI 工具下载</h3><p>已开放四款工具：竞对价格调查、酒店点评分析、酒店销售获客（国际版）、小红书图文生成，登录后下载使用。</p><p class="oh-skill-more"><a href="/skills/">浏览 AI 工具 →</a></p></article>
<article class="oh-camp-card"><h3>会员课程</h3><p>后续会员内容登录后观看；第一、二课免费公开，无需会员。</p><p class="oh-skill-more"><a href="/training/">浏览课程 →</a></p></article>
</div>
<aside class="oh-join-card-aside">
<h2>开通会员 / 登录</h2>
__WX__
</aside>
</div>
</div></main>'''
    body = body.replace('__WX__', wx)
    page('member/index.html', '会员专区｜新视野酒店服务',
         '免费会员专区：下载已开放 AI 工具、观看会员课程；行业快讯、经营洞察与第一课公开可看。',
         body, cur='member')


# ---------------- /claim/ 兼容页 ----------------
def claim_page():
    t = i18n('zh')
    wx = wx_block(t['qr_alt'], t['join_tip'], login_link=True, note=t['join_note'], wx_label=t['wx_label'], wx_copy=t['wx_copy'], wx_login_label=t['wx_login_label'], wx_login_href=t['wx_login_href'], wx_login_text=t['wx_login_text'])
    body = '''
<main id="main" class="oh-page"><div class="wrap">
<h1>免费加入会员</h1>
<p class="oh-lead">开通免费会员后，可下载已开放的酒店 AI 工具、观看会员课程；行业快讯、经营洞察与第一课公开可看。</p>
<div class="oh-open">
<h2>加入方式</h2>
__WX__
<p class="oh-note">添加微信后，我们会发送专属注册链接（一次性邀请），凭链接完成注册；已有账号可直接登录。</p>
</div>
<div class="oh-svc" style="margin-top:26px">
<a href="/training/"><h3>AI培训课程</h3><p>第一、二课免费公开。</p></a>
<a href="/skills/"><h3>AI工具</h3><p>看详情，会员可以下载。</p></a>
<a href="/news/"><h3>行业快讯</h3><p>与酒店经营有关的 AI 新动态。</p></a>
</div>
</div></main>'''
    body = body.replace('__WX__', wx)
    page('claim/index.html', '免费会员｜新视野酒店服务',
         '免费加入会员：下载已开放 AI 工具、观看会员课程；添加微信获取专属注册链接，已有账号直接登录。', body)


def frag_page(name, title, desc, cur='', lang='zh'):
    p = os.path.join(FRAG, name + '.html')
    body = open(p, encoding='utf-8').read().replace('{{faq}}', seo.faq_html(lang))
    page(name + '/index.html', title, desc, body, cur=cur, lang=lang)


# ---------------- 注册 / 登录 / 协议 / 隐私（公开站静态页，跨域提交到后端） ----------------
AUTH_CSS = '''<style>
.auth-header{background:var(--nav);color:#fff;border-bottom:1px solid #3B4B4C}
.auth-header-inner{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:60px;padding:10px 16px}
.auth-header .public-logo b{font-size:20px}
.auth-lang{color:#D6DEDC;font-size:13px;white-space:nowrap}
.auth-main{padding:36px 16px 44px;min-height:55vh}
.auth-wrap{max-width:430px;margin:0 auto}
.auth-card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:28px}
.auth-card h1{font-size:22px;margin:0 0 6px}
.auth-card .lead{color:var(--muted);font-size:14px;margin:0 0 14px}
.auth-row{margin:12px 0}
.auth-row label{display:block;font-size:13px;color:var(--muted);margin-bottom:4px}
.auth-row input{width:100%;border:1px solid var(--line);border-radius:6px;padding:10px 12px;font-size:15px}
.auth-err{color:#A32626;font-size:14px;margin:10px 0;min-height:20px}
.auth-alt{margin-top:14px;font-size:14px;color:var(--muted)}
.auth-alt a{color:var(--gold-dark)}
.auth-tip{font-size:12px;color:var(--muted);margin-top:12px}
.auth-card img{max-width:100%;height:auto}
.auth-success{text-align:center}
.auth-success .lead{margin:0 0 10px}
.auth-footer{border-top:1px solid var(--line);padding:18px 16px}
.auth-footer .wrap{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;font-size:12px;color:var(--muted);max-width:430px;margin:0 auto}
.auth-footer a{color:var(--gold-dark)}
@media(max-width:375px){.auth-card{padding:22px}.auth-main{padding:28px 14px 36px}}
</style>'''

REGISTER_BODY = '''
<main id="main" class="oh-page"><div class="wrap">
<div class="auth-wrap">
<div class="auth-card" id="regGate" hidden>
<h1>会员注册</h1>
<p class="lead" id="gateMsg"></p>
__WX_GATE__
<p class="auth-alt">已有账号？<a href="/login/">直接登录</a></p>
</div>
<div class="auth-card" id="regCard" hidden>
<h1>注册免费会员</h1>
<p class="lead">凭专属邀请链接填写资料并设置用户名、密码，自动成为免费会员。不需要手机号、邮箱或验证码。</p>
<form id="regForm" novalidate>
  <input type="hidden" name="invite" id="inviteField">
  <div class="auth-row"><label for="fCompany">酒店或公司名称（必填）</label><input id="fCompany" name="company" maxlength="50" autocomplete="organization" required placeholder="如：XX 酒店 / XX 公司；非酒店从业者请填写实际单位"></div>
  <div class="auth-row"><label for="fPosition">岗位（必填）</label><input id="fPosition" name="position" maxlength="30" autocomplete="organization-title" required placeholder="如：总经理 / 收益经理 / 创始人；请填写实际岗位"></div>
  <div class="auth-row"><label for="fUsername">用户名（必填，3–24 位字母/数字/下划线）</label><input id="fUsername" name="username" maxlength="24" autocomplete="username" required></div>
  <div class="auth-row"><label for="fPassword">密码（必填，8–32 位，含大小写字母、数字、特殊字符中至少 3 类）</label><input id="fPassword" name="password" type="password" maxlength="32" autocomplete="new-password" required></div>
  <div class="auth-row"><label for="fPassword2">确认密码（必填）</label><input id="fPassword2" name="password2" type="password" maxlength="32" autocomplete="new-password" required></div>
  <p class="auth-err" id="regErr" hidden></p>
  <button class="primary-action" type="submit" style="width:100%">注册并进入</button>
  <p class="auth-tip">注册即表示同意 <a href="/terms/">用户协议</a> 与 <a href="/privacy/">隐私政策</a>；会员内容仅供本人学习使用。</p>
</form>
<p class="auth-alt">已有账号？<a href="/login/">直接登录</a></p>
</div>
<div class="auth-card auth-success" id="regOk" hidden>
<h1>注册成功</h1>
<p class="lead">恭喜您成为新视野免费会员！</p>
<p class="lead">您现在可以观看已开放的会员课程及下载会员专属 AI 技能。</p>
<a class="primary-action" id="okHome" href="/" style="display:inline-flex;width:100%;margin-top:8px">进入官方网站</a>
</div>
</div>
</main>'''

REGISTER_BODY_EN = '''
<main id="main" class="oh-page"><div class="wrap">
<div class="auth-wrap">
<div class="auth-card" id="regGate" hidden>
<h1>Member Registration</h1>
<p class="lead" id="gateMsg"></p>
__WX_GATE__
<p class="auth-alt">Already have an account? <a href="/en/login/">Log in</a></p>
</div>
<div class="auth-card" id="regCard" hidden>
<h1>Join Free</h1>
<p class="lead">Use your personal invitation link to fill in your details and set a username and password; you will be signed in automatically. No phone number, email, or code required.</p>
<form id="regForm" novalidate>
  <input type="hidden" name="invite" id="inviteField">
  <div class="auth-row"><label for="fCompany">Hotel or company (required)</label><input id="fCompany" name="company" maxlength="50" autocomplete="organization" required placeholder="e.g. Hotel X / Company X; non-hotel professionals, enter your actual organization"></div>
  <div class="auth-row"><label for="fPosition">Position (required)</label><input id="fPosition" name="position" maxlength="30" autocomplete="organization-title" required placeholder="e.g. GM / Revenue Manager / Founder; enter your actual role"></div>
  <div class="auth-row"><label for="fUsername">Username (required, 3–24 letters, digits, or underscore)</label><input id="fUsername" name="username" maxlength="24" autocomplete="username" required></div>
  <div class="auth-row"><label for="fPassword">Password (required, 8–32 chars, at least 3 of uppercase, lowercase, digit, symbol)</label><input id="fPassword" name="password" type="password" maxlength="32" autocomplete="new-password" required></div>
  <div class="auth-row"><label for="fPassword2">Confirm password (required)</label><input id="fPassword2" name="password2" type="password" maxlength="32" autocomplete="new-password" required></div>
  <p class="auth-err" id="regErr" hidden></p>
  <button class="primary-action" type="submit" style="width:100%">Create and enter</button>
  <p class="auth-tip">By registering you agree to the <a href="/terms/">Terms</a> and <a href="/privacy/">Privacy Policy</a>. Member content is for personal study only.</p>
</form>
<p class="auth-alt">Already have an account? <a href="/en/login/">Log in</a></p>
</div>
<div class="auth-card auth-success" id="regOk" hidden>
<h1>Registration Successful</h1>
<p class="lead">Congratulations, you are now a free member of Oriental Horizon!</p>
<p class="lead">You can now watch available member courses and download member-only AI skills.</p>
<a class="primary-action" id="okHome" href="/en/" style="display:inline-flex;width:100%;margin-top:8px">Enter official website</a>
</div>
</div>
</main>'''

REGISTER_JS = '''<script>
(function(){
  var GW=%(gw)s, L=%(lang)s;
  var params=new URLSearchParams(location.search);
  var invite=params.get('invite')||'';
  // 读取凭证后立即从地址栏抹除查询串，避免凭证留在历史记录/Referer/截图中。
  if (window.history && history.replaceState) { try{ history.replaceState(null, '', location.pathname); }catch(e){} }
  var card=document.getElementById('regCard'), gate=document.getElementById('regGate'), gateMsg=document.getElementById('gateMsg');
  var form=document.getElementById('regForm'), err=document.getElementById('regErr');
  var msgs={
    zh:{invalid:'开通会员需要专属邀请链接。请扫码添加微信 Oriental_Horizon，获取你的专属邀请链接后再注册。',used:'这个邀请链接已经使用过，请联系微信 Oriental_Horizon 获取新的邀请链接。',expired:'这个邀请链接已过期，请联系微信 Oriental_Horizon 获取新的邀请链接。',revoked:'这个邀请链接已失效，请联系微信 Oriental_Horizon 获取新的邀请链接。',retry:'网络繁忙，请稍后刷新页面重试；如仍有问题请联系微信 Oriental_Horizon。'},
    en:{invalid:'Membership requires a personal invitation link. Email us to request yours.',used:'This invitation link has already been used. Please email us for a new one.',expired:'This invitation link has expired. Please email us for a new one.',revoked:'This invitation link is no longer valid. Please email us for a new one.',retry:'Network busy. Please refresh and try again later, or email us.'}
  }[L];
  function showGate(state){ gate.hidden=false; card.hidden=true; gateMsg.textContent=msgs[state]||msgs.invalid; }
  function showCard(){ card.hidden=false; gate.hidden=true; document.getElementById('inviteField').value=invite; }
  if(!invite){ showGate('invalid'); }
  else{
    fetch(GW+'/register/validate?invite='+encodeURIComponent(invite),{credentials:'include',cache:'no-store'})
      .then(function(r){ if(r.status===429){ throw {retry:true}; } return r.json().then(function(j){return {s:r.status,j:j};}); })
      .then(function(res){ if(res.j&&res.j.state==='valid'){showCard();}else{showGate((res.j&&res.j.state)||'invalid');} })
      .catch(function(){showGate('retry');});
  }
  form.addEventListener('submit',function(e){
    e.preventDefault();
    var company=form.company.value.trim();
    var position=form.position.value.trim();
    var username=form.username.value.trim();
    var password=form.password.value;
    var password2=form.password2.value;
    if(!company||!position||!username){
      err.hidden=false;
      err.textContent=(L==='en'?'Please fill in your company, position and username.':'请填写酒店或公司名称、岗位和用户名');
      return;
    }
    if(!password||!password2){
      err.hidden=false;
      err.textContent=(L==='en'?'Please enter and confirm your password.':'请填写密码并确认密码');
      return;
    }
    if(password!==password2){
      err.hidden=false;
      err.textContent=(L==='en'?'Passwords do not match.':'两次输入的密码不一致');
      return;
    }
    var body={username:username,company:company,position:position,password:password,password2:password2,invite:invite};
    fetch(GW+'/register',{method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
      .then(function(r){return r.json().then(function(j){return {status:r.status,j:j};});})
      .then(function(res){
        if(res.status===200){
          card.hidden=true; gate.hidden=true;
          document.getElementById('regOk').hidden=false;
          return;
        }
        var zh={COMPANY_REQUIRED:'请填写酒店或公司名称',POSITION_REQUIRED:'请填写岗位',USERNAME_INVALID:'用户名需为 3–24 位字母/数字/下划线',PASSWORD_WEAK:'密码强度不足：需 8–32 位，含大小写字母、数字、特殊字符中至少 3 类',PASSWORD_MISMATCH:'两次输入的密码不一致',USERNAME_TAKEN:'该用户名已被使用',RATE_LIMIT:'尝试次数过多，请稍后再试',INVITE_REQUIRED:'请联系微信 Oriental_Horizon 获取专属邀请链接',INVITE_INVALID:'邀请链接无效，请联系微信 Oriental_Horizon',INVITE_USED:'这个邀请链接已经使用过，请联系微信获取新链接',INVITE_EXPIRED:'这个邀请链接已过期，请联系微信获取新链接',INVITE_REVOKED:'这个邀请链接已失效，请联系微信获取新链接',REGISTER_SAVE_RETRY:'注册暂未完成，请稍后刷新重试，不要重复提交'};
        var en={COMPANY_REQUIRED:'Please enter your hotel or company',POSITION_REQUIRED:'Please enter your position',USERNAME_INVALID:'Username must be 3–24 letters, digits, or underscore',PASSWORD_WEAK:'Password too weak: 8–32 chars with at least 3 of upper, lower, digit, symbol',PASSWORD_MISMATCH:'Passwords do not match',USERNAME_TAKEN:'This username is taken',RATE_LIMIT:'Too many attempts, please try again later',INVITE_REQUIRED:'Please email us to request an invitation link',INVITE_INVALID:'Invalid invitation link. Please email us',INVITE_USED:'This invitation link has already been used',INVITE_EXPIRED:'This invitation link has expired',INVITE_REVOKED:'This invitation link is no longer valid',REGISTER_SAVE_RETRY:'Registration did not finish. Please refresh and try again; do not resubmit repeatedly.'};
        var map=(L==='en')?en:zh;
        err.hidden=false; err.textContent=map[res.j.error]||(L==='en'?'Registration failed, please try again.':'注册失败，请稍后再试');
      }).catch(function(){ err.hidden=false; err.textContent=(L==='en'?'Network error, please try again.':'网络异常，请稍后再试'); });
  });
})();
</script>''' % {'gw': repr(GW), 'lang': repr('zh')}

LOGIN_BODY = '''
<main id="main" class="oh-page"><div class="wrap">
<div class="auth-wrap"><div class="auth-card">
<h1>会员登录</h1>
<p class="lead">用注册时设置的用户名和密码登录。</p>
<form id="loginForm">
  <div class="auth-row"><label>用户名</label><input name="username" maxlength="24" autocomplete="username" required></div>
  <div class="auth-row"><label>密码</label><input name="password" type="password" maxlength="32" autocomplete="current-password" required></div>
  <p class="auth-err" id="loginErr" hidden></p>
  <button class="primary-action" type="submit" style="width:100%">登录</button>
  <p class="auth-tip">登录后即可观看课程、下载技能包。忘记密码请联系微信 Oriental_Horizon 重置。</p>
</form>
<p class="auth-alt">还没有账号？<a href="/claim/">免费加入会员</a></p>
</div></div>
</main>'''

LOGIN_BODY_EN = '''
<main id="main" class="oh-page"><div class="wrap">
<div class="auth-wrap"><div class="auth-card">
<h1>Member Login</h1>
<p class="lead">Sign in with the username and password you set when registering.</p>
<form id="loginForm">
  <div class="auth-row"><label>Username</label><input name="username" maxlength="24" autocomplete="username" required></div>
  <div class="auth-row"><label>Password</label><input name="password" type="password" maxlength="32" autocomplete="current-password" required></div>
  <p class="auth-err" id="loginErr" hidden></p>
  <button class="primary-action" type="submit" style="width:100%">Log in</button>
  <p class="auth-tip">After signing in you can watch courses and download skill packages. To reset a password, email us.</p>
</form>
<p class="auth-alt">No account yet? <a href="/claim/">Join Free</a></p>
</div></div>
</main>'''

LOGIN_JS = '''<script>
(function(){
  var GW=%(gw)s, L=%(lang)s;
  var form=document.getElementById('loginForm'), err=document.getElementById('loginErr');
  form.addEventListener('submit',function(e){
    e.preventDefault();
    var body={username:form.username.value.trim(),password:form.password.value};
    fetch(GW+'/login',{method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
      .then(function(r){return r.json().then(function(j){return {status:r.status,j:j};});})
      .then(function(res){
        if(res.status===200){
          // 标准 URL 解析：校验目标 origin 与本站完全一致；拒绝反斜杠、控制字符、外部跳转与协议相对地址，防止开放重定向。
          function safeNext(n){
            if(!n) return null;
            for(var i=0;i<n.length;i++){
              var c=n.charCodeAt(i);
              if(c===92 || c<32 || c===127) return null;
            }
            try{
              var u=new URL(n, location.origin);
              if(u.origin!==location.origin || u.username || u.password) return null;
              if(n.slice(0,2)==='//') return null;
              var p=u.pathname;
              for(var depth=0;depth<8;depth++){
                if(/%%2f|%%5c|%%0[0-9a-f]|%%1[0-9a-f]|%%7f/i.test(p)) return null;
                var decoded=decodeURIComponent(p);
                if(decoded===p) break;
                p=decoded;
              }
              if(/%%[0-9a-f]{2}/i.test(p)) return null;
              return u.href;
            }catch(e){ return null; }
          }
          var n=safeNext(new URLSearchParams(location.search).get('next')||'');
          location.href=n||(L==='en'?'/en/':'/'); return;
        }
        err.hidden=false; err.textContent=(L==='en'?'Incorrect username or password.':'用户名或密码不正确');
      }).catch(function(){ err.hidden=false; err.textContent=(L==='en'?'Network error, please try again.':'网络异常，请稍后再试'); });
  });
})();
</script>''' % {'gw': repr(GW), 'lang': repr('zh')}


REGISTER_HEAD = '<meta name="referrer" content="no-referrer"><meta name="robots" content="noindex,nofollow">'

def auth_pages():
    tz = i18n('zh'); te = i18n('en')
    wxz = wx_block(tz['qr_alt'], tz['join_tip'], login_link=False, wx_label=tz['wx_label'], wx_copy=tz['wx_copy'], wx_login_label=tz['wx_login_label'], wx_login_href=tz['wx_login_href'], wx_login_text=tz['wx_login_text'])
    wxe = email_block(te['join_tip'], login_label='', login_text='')
    reg = REGISTER_BODY.replace('__WX_GATE__', wxz)
    reg_en = REGISTER_BODY_EN.replace('__WX_GATE__', wxe)
    # 中文站（独立简洁页：不套完整官网导航与长页脚）
    auth_page('register/index.html', '会员注册｜新视野酒店服务',
         '需凭管理员发放的专属邀请链接注册；凭邀请链接填写资料并设置用户名和密码即可开通免费会员并自动登录，不需要手机号、邮箱或验证码。',
         reg + AUTH_CSS + REGISTER_JS.replace("'zh'", "'zh'"), extra_head=REGISTER_HEAD)
    auth_page('login/index.html', '会员登录｜新视野酒店服务',
         '用注册时设置的用户名和密码登录会员账户。',
         LOGIN_BODY + AUTH_CSS + LOGIN_JS.replace("'zh'", "'zh'"))
    # 英文站镜像
    auth_page('en/register/index.html', 'Member Registration | Oriental Horizon',
         'Requires a personal invitation link issued by the administrator. With the link, fill in your details and set a username and password to open a free membership and sign in automatically. No phone number or email code required.',
         reg_en + AUTH_CSS + REGISTER_JS.replace("'zh'", "'en'"), extra_head=REGISTER_HEAD, lang='en')
    auth_page('en/login/index.html', 'Member Login | Oriental Horizon',
         'Sign in with the username and password you set when registering.',
         LOGIN_BODY_EN + AUTH_CSS + LOGIN_JS.replace("'zh'", "'en'"), lang='en')


def legal_pages():
    privacy = '''
<main id="main" class="oh-page"><div class="wrap article-wrap">
<h1>隐私政策</h1>
<p class="oh-article-date">最后更新：2026 年 12 月</p>
<section class="oh-article-sec"><h2>我们收集的信息</h2>
<p>注册时由你填写酒店或公司名称、岗位，并自行设置用户名与密码（密码经不可逆哈希存储）；展示名称沿用用户名。注册时不要求填写手机号、邮箱，也不发送短信或邮件验证码。</p></section>
<section class="oh-article-sec"><h2>信息的使用</h2>
<p>仅用于识别你的会员身份、提供课程观看与技能包下载、在你忘记密码时由管理员协助重置。除下面“申请报告”写明的情况外，我们不会将会员个人信息对外分享或用于其他用途。</p></section>
<section class="oh-article-sec"><h2>申请报告</h2>
<p>申请报告时，我们会收到你填写的内容和上传的文件（例如酒店名称、经营报表），以及你选择的联系方式（微信号、微信绑定的手机号，或邮箱）。这些只用来做你申请的这份报告、通知你进展、让你领取，不用来发广告。</p>
<p>我们的工作人员会用 ChatGPT、Claude 等 AI 工具处理这些资料，这些工具的服务器可能在境外。上传前，请删除客人的姓名、电话和证件号。</p>
<p>领取期限到了，或者申请取消后，上传的文件和报告再留 90 天，之后由工作人员删除。一直没做完、90 天没有进展的申请会取消，文件也会删除。申请编号、你填写的内容、联系方式和操作记录会一直留存，你可以要求查看、更正或删除。</p></section>
<section class="oh-article-sec"><h2>信息的存储与保护</h2>
<p>密码使用 PBKDF2-HMAC-SHA256 加盐哈希存储，不落明文；登录状态使用 HttpOnly、Secure、SameSite=None 的签名 Cookie；私有课程与技能包每次访问都在服务端校验会员身份与等级。</p></section>
<section class="oh-article-sec"><h2>访问统计</h2>
<p>中文公开页面使用百度统计，了解有多少人访问、从哪里来、看了哪些页面、是否点了“复制微信号”。百度统计会使用 Cookie，并收集 IP 地址、浏览器和设备信息。我们只用这些数据改进网站。不想被统计，可以在浏览器里停用 Cookie，不影响浏览公开内容。登录页、注册页、会员页和英文页面不使用百度统计。</p></section>
<section class="oh-article-sec"><h2>你的权利</h2>
<p>你可以在「我的账户」修改密码；如需注销账号或删除个人信息，可通过微信 Oriental_Horizon 联系我们处理。</p></section>
</div></main>'''
    terms = '''
<main id="main" class="oh-page"><div class="wrap article-wrap">
<h1>用户协议</h1>
<p class="oh-article-date">最后更新：2026 年 12 月</p>
<section class="oh-article-sec"><h2>会员内容使用</h2>
<p>本站课程、AI 技能包及资料仅供本人学习使用，播放地址与下载权限绑定当前会员账号，请勿转发、共享或二次分发。</p></section>
<section class="oh-article-sec"><h2>账号安全</h2>
<p>请自行保管用户名与密码；如发现账号异常，应及时通过微信 Oriental_Horizon 联系管理员处理。</p></section>
<section class="oh-article-sec"><h2>内容更新</h2>
<p>我们可能根据业务需要更新课程、技能包与本协议；更新后将在本页公示。继续使用即视为接受更新后的条款。</p></section>
</div></main>'''
    page('privacy/index.html', '隐私政策｜新视野酒店服务', '本站会员信息收集、使用、存储与保护说明。', privacy)
    page('terms/index.html', '用户协议｜新视野酒店服务', '会员内容使用、账号安全与内容更新约定。', terms)


def frag_page(name, title, desc, cur='', lang='zh'):
    p = os.path.join(FRAG, name + '.html')
    body = open(p, encoding='utf-8').read().replace('{{faq}}', seo.faq_html(lang))
    page(name + '/index.html', title, desc, body, cur=cur, lang=lang)


# ---------------- /contact/ 兼容跳转页 ----------------
def contact_redirect():
    body = '''
<main id="main" class="oh-page"><div class="wrap">
<h1>联系我们</h1>
<p class="oh-lead" style="margin:0 auto">联系方式已合并到「关于我们」页面，正在为你跳转…</p>
<p><a href="/about/#contact" style="color:var(--gold-dark);font-weight:700">没跳转？点这里查看联系方式 →</a></p>
</div></main>
<script>location.replace('/about/#contact')</script>'''
    page('contact/index.html', '联系我们｜新视野酒店服务',
         '联系方式已合并到关于我们页面。', body, cur='about')


# ---------------- 经营洞察（酒店经营知识、观点与案例分享） ----------------
XYZ_SHOW = 'https://www.xiaoyuzhoufm.com/podcast/6a0849ff905fc3f5eea83d08'
APPLE_CN = 'https://podcasts.apple.com/cn/podcast/id6819124585'

def podcast_page():
    """经营洞察 index and detail pages are generated by render_insights()."""
    seo.show(XYZ_SHOW, APPLE_CN)
    for r in RECORDS:
        if r['kind'] == 'insight':
            seo.episode(r)
    render_insights(RECORDS, page, art, XYZ_SHOW, APPLE_CN)


# ---------------- 404 / robots / sitemap / 结构化数据 ----------------
SITE_BASE = 'https://orientalhorizon.com.cn'
SITEMAP_URLS = [
    '/', '/skills/', '/skills/skill-01/', '/skills/skill-02/', '/skills/skill-06/', '/skills/skill-07/',
    '/training/', '/training/lesson-01/', '/training/lesson-02/',
    '/claim/', '/consult/', '/about/', '/news/', '/podcast/',
    '/privacy/', '/terms/', '/en/privacy/',
    '/en/', '/en/consulting/', '/en/skills/', '/en/tools/', '/en/training/', '/en/training/lesson-01/', '/en/training/lesson-02/', '/en/news/', '/en/about/',
]

def not_found_page():
    body = '''
<main id="main" class="oh-page"><div class="wrap">
<h1>页面找不到了</h1>
<p class="oh-lead">你访问的页面可能已被移动或删除。可以从下面入口继续浏览。</p>
<div class="oh-dl-bar">
<a class="oh-dl oh-dl-primary" href="/">返回首页</a>
<a class="oh-dl oh-dl-secondary" href="/skills/">浏览 AI 工具</a>
<a class="oh-dl oh-dl-secondary" href="/claim/">免费加入</a>
</div>
</div></main>'''
    page('404.html', '页面找不到｜新视野酒店服务', '404 页面：你访问的页面不存在或已移动。', body)


SITEMAP_URLS = list(dict.fromkeys(
    SITEMAP_URLS
    + ['/news/'+r['id']+'/' for r in CN_LISTED if r['kind']=='news' and not r['id'].startswith('news-0')]
    + ['/podcast/'+r['id']+'/' for r in RECORDS if r['kind']=='insight']
    + report_site.urls()  # 报告申请：开放前不进站点地图
))


def static_files():
    robots = ('User-agent: *\nAllow: /\n'
              'Disallow: /login/\nDisallow: /register/\nDisallow: /member/\n'
              'Disallow: /en/login/\nDisallow: /en/register/\n'
              'Sitemap: ' + SITE_BASE + '/sitemap.xml\n')
    with open(os.path.join(OUT, 'robots.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(robots)
    # a date only where the record has one: a made-up date teaches crawlers to ignore all of them
    dates = {'/%s/%s/' % ('news' if r['kind'] == 'news' else 'podcast', r['id']): r['published_at'][:10] for r in RECORDS}
    urls = ''.join('<url><loc>%s%s</loc>%s</url>' % (
        SITE_BASE, u, '<lastmod>%s</lastmod>' % dates[u] if u in dates else '') for u in SITEMAP_URLS)
    seo.write_llms(OUT, WECHAT_ID)
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '\n</urlset>\n')
    with open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(sitemap)
    print('wrote robots.txt, sitemap.xml, llms.txt')


# ---------------- 生成 ----------------
home(); news_page(); news_detail_pages(); skills_page(); skill_pages(); training_page(); lesson_page(); podcast_page(); member_page(); claim_page()
auth_pages(); legal_pages(); not_found_page(); static_files()

frag_page('about', '关于我们｜新视野酒店服务',
          '新视野酒店服务（Oriental Horizon Hospitality）用 AI 帮酒店做好生意：AI 工具、AI 培训、陪跑、经营咨询。创始团队、案例与联系方式。', cur='about')
frag_page('consult', '酒店经营咨询、收益管理陪跑、生意诊断｜新视野酒店服务',
          '酒店经营诊断、AI 赋能培训、长期陪跑与 AI 经营报告服务；附我们接手的四星酒店一年扭亏为盈的案例。', cur='consult')
contact_redirect()
import en_site
en_site.build(page, dict(home_css=HOME_CSS, home_js=HOME_JS, auth_page=auth_page, auth_css=AUTH_CSS, login_js=LOGIN_JS, gw=GW, register_head=REGISTER_HEAD,
                         site_base=SITE_BASE, out_dir=OUT, frag_dir=FRAG, email=EMAIL, whatsapp=WHATSAPP,
                         whatsapp_link=WHATSAPP_LINK, linkedin=LINKEDIN, wechat_id=WECHAT_ID, records=LISTED))
report_site.build(page, GW, SITE_BASE, OUT)  # 放在 en_site 后面：开放后的英文“工具”页要盖掉“开发中”那页

print('done')
