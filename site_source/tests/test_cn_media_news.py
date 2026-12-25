"""Checks for the domestic and English-original sources. No network: every response is given here."""
import json, os, sys, time, urllib.error
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools_content'))
os.environ.pop('OH_FORCE_ENGLISH', None)  # the schedule itself is under test here
os.environ['OH_TEST_ALL_SOURCES'] = '1'  # reading is tested here; the permission gate in test_news_review_v3
import cn_media_news as m
import en_original_news as e
import source_health as health
import update_content as u

count = 0
def ok(value, label):
    global count
    assert value, label
    count += 1

def raises(call, kind, label):
    try:
        call()
    except kind:
        return ok(True, label)
    ok(False, label)

now = datetime(2026, 12, 23, 4, 0, tzinfo=timezone.utc)
quiet = lambda s: None

def meadin(*items):
    return ''.join('<div class="news-box fixed"><h3><a target="_blank" href="%s">%s</a></h3><span class="rf-news" data-ymd="">%s</span></div>' % i for i in items).encode()

def feed(*items):
    out = ''
    for item in items:
        title, link, date = item[:3]
        cats = ''.join('<category>%s</category>' % c for c in (item[3] if len(item) > 3 else ()))
        out += '<item><title>%s</title><link>%s</link><pubDate>%s</pubDate>%s</item>' % (title, link, date, cats)
    return ('<rss><channel>' + out + '</channel></rss>').encode()

# ---- P01: what may be listed
for title, reason in (('某酒店任命AI业务副总裁', '人事任命'), ('某酒店AI产品融资数亿元', '股权财务'),
                      ('张三：某酒店AI机器人全面上线，值得购买', '促销招商'), ('旅游职业学院大模型问世，“震感”明显', '院校教育'),
                      ('雅高任命三位副首席执行官', '人事任命'), ('锦江酒店为香港子公司贷款担保', '股权财务'),
                      ('烧钱百亿元折戟中国，OYO靠新故事上市了', '股权财务'), ('扬州云鹤金陵大饭店宣告破产', '股权财务'),
                      ('某酒店AI管家正式发布', '企业产品发布'), ('某酒店荣获年度优选酒店', '活动获奖'),
                      ('某品牌酒店焕新启幕', '开业签约宣传'), ('某五星酒店签约陕西榆林', '开业签约宣传'),
                      ('华住旗下酒店全面上线会员手机号码保护功能', '企业产品发布'), ('酒店行业AI峰会在上海举行', '活动获奖')):
    ok(m.level(title) == 0 and m.refused(title) == reason, 'refused (%s): %s -> %r' % (reason, title, m.refused(title)))
for title in ('DeepSeek驱动旅游业升级,带来四大机遇和挑战', '全景旅游推出金兰湾寒假春节新品', '春秋航空新开往返万象航线',
              '“同程好住”打造场景化住宿体系,优化特色住宿供给', '美团机票AI助手帮用户抢票', '某地发布乡村旅游案例', '泉州木棉花凯悦尚选酒店揭牌', '某景区酒店的冬日盛大启幕', '入境游为什么这么火？政策降门槛、文化留人心'):
    ok(m.level(title) == 0, 'not wanted: ' + title)
for title, rank in (('邢小天：酒店的人工智能应用——选对场景更重要', 1), ('通用服务机器人进场，酒旅智能化迎来“新变量”', 1),
                    ('黄磊：早餐单房成本从26元降到21元，酒店这样做', 2), ('老酒店翻新后怎么定价', 2), ('星程酒店经营的三个问题', 2),
                    ('富豪酒店预订系统遭未授权存取', 3), ('缤客中国合作住宿2027年起将仅向国际旅客展示', 3),
                    ('途家元旦民宿报告：00后订单占六成，连住三天订单增约三成', 3), ('文旅部发布酒店业监管新规', 3),
                    ('携程调整酒店商家佣金规则', 3),
                    # read in full by the model, which decides: these were thrown away unread before
                    ('越来越“智能”的酒店，为什么把客人越推越远？', 2), ('告别“空间红利”：2026，酒店业的“情绪资产”革命', 3),
                    ('外资降维本土突围 酒店业中高端赛道短兵相接', 3), ('南北两头热！元旦北京预订量位居国内城市前列', 3),
                    ('酒店如何打造直订渠道', 2), ('同程好住落地六大主题房型', 3), ('2026年酒店业数字化发展报告', 1 if m.AI.search('2026年酒店业数字化发展报告') else 3)):
    ok(m.level(title) == rank, 'level %d expected: %s -> %d' % (rank, title, m.level(title)))
ok(not m.acceptable('栗书河：别再拿数字文旅忽悠旅游专业了', 'meadin-zl'), 'column not about hotels')
ok(not m.acceptable('北京璞瑄酒店——皇城大隐', 'meadin-zl'), 'a hotel puff piece is not a column')
ok(not m.acceptable('入境游升温，某卫浴夯实酒店接待硬实力', 'meadin-gyl'), 'supplier channel keeps AI only')
ok(m.acceptable('越来越“智能”的酒店，为什么把客人越推越远？', 'meadin-gyl'), 'smart-hotel pieces count with the AI ones')
ok(m.acceptable('告别“空间红利”：2026，酒店业的“情绪资产”革命', 'meadin-zl'), 'an industry column without a name in front')
ok(m.acceptable('2026年11月中国酒店业发展报告', 'meadin-report') and not m.acceptable('2026年江苏省文旅景区发展报告', 'meadin-report'), 'hotel reports only')

# The article itself: advertising is refused whatever the headline says.
plain = '酒店收益经理在淡季复盘了三类订单的来源和取消原因，发现提前期变短之后，原来的房型库存分配办法需要调整。' * 8
ok(m.soft(plain) == '', 'ordinary article kept')
ok(m.soft(plain + '本文由某科技公司供稿。') == '标明是供稿或推广', 'disclosed sponsorship')
ok(m.soft(plain + '欢迎来电垂询，招商热线见下方。') == '带招揽联系方式', 'selling contact')
ok(m.soft(plain + '该公司表示。' * 8) == '以一家公司自述为主', 'self-statement')
ok(m.soft('我们以一站式全链路解决方案赋能酒店，打造行业领先的生态圈，引领深度融合。' * 8) == '宣传用语密集', 'puffery without figures')
figures = '该店出租率78%，平均房价2000元，客房营收4300万元，人房比降到0.6，GOP同比增长17%，入住率提升5个点。'
ok(m.soft((figures + '团队赋能一线，打造标杆，引领升级。') * 4) == '', 'a case study with operating figures is kept')
ok(m.soft('太短') == '正文读不到', 'unreadable article')

# ---- P02: the same story twice
for one, two in (('某OTA春节酒店预订同比增长20%', '某OTA元旦酒店预订同比增长30%'),
                 ('华住酒店入住率同比增长10%', '华住酒店房价同比增长20%'),
                 ('上海酒店房价上涨12%', '北京酒店房价上涨12%'),
                 ('元旦酒店预订增长20%', '元旦酒店预订下降20%'),
                 ('君亭酒店终止筹划公司控制权变更事项', '君亭酒店前三季度酒店营收增长'),
                 ('美团跨年异地酒店预订增17%', '美团民宿报告：特色民宿搜索增33%'),
                 ('张润钢：存量内卷与行业微光——2026年酒店行业综述（上）', '张润钢：存量内卷与行业微光——2026年酒店行业综述（下）')):
    ok(not m.same_story(one, two), 'different stories: %s / %s' % (one, two))
for one, two in (('某OTA春节酒店预订同比增长20%', '某OTA：春节酒店预订同比上涨20%'),
                 ('美团元旦酒店订单同比增长31%，年轻人占七成', '美团：元旦酒店订单同比上升31% 年轻人占七成'),
                 ('途家元旦民宿报告：00后订单占六成', '途家元旦民宿报告:00后订单占了六成')):
    ok(m.same_story(one, two), 'same story: %s / %s' % (one, two))

stamp = lambda hours: (now - timedelta(hours=hours)).isoformat()
first = m.candidate('jinlv', 'https://www.btiii.com/article/20001', '某OTA春节酒店预订同比增长20%', stamp(3))
again = m.candidate('jinlv', 'https://www.btiii.com/article/20002', '某OTA：春节酒店预订同比上涨20%', stamp(2))
other = m.candidate('pinchain', 'https://www.pinchain.com/article/20003', '某OTA元旦酒店预订同比增长30%', stamp(2))
rows, mode = m.merge([], [first, again, other], now)
ok([r['id'] for r in rows] == ['jinlv-20001', 'pinchain-20003'], 'near-copy from the same source dropped, the other period kept')
ok(m.merge(rows, [first, again, other], now) == (rows, 'unchanged'), 'second run adds nothing')

# ---- reading the sources
page = meadin(
    ('https://www.meadin.com/jd/300001.html', '富豪酒店预订系统遭未授权存取', '2026-12-23 08:35:04'),
    ('https://www.meadin.com/jd/300002.html', '某酒店荣获年度优选酒店', '2026-12-23 08:00:00'),
    ('https://www.meadin.com/jd/300005.html', '明天才发布的酒店消息不应收录', '2026-12-24 08:00:00'),
    ('https://www.meadin.com/jd/300006.html', '十天前的酒店房价消息不应收录', '2026-12-13 08:00:00'),
    ('https://evil.example.com/jd/300007.html', '外站链接的酒店房价消息不应收录', '2026-12-23 08:00:00'),
    ('https://www.meadin.com/jd/300008.html', '酒店经营带<b>标签</b>也只留文字，', '2026-12-23 07:00:00'),
)
got = m.extract('meadin', page, now)
ok([r['id'] for r in got] == ['meadin-300008', 'meadin-300001'], [r['id'] for r in got])
ok(got[0]['title'] == '酒店经营带标签也只留文字', got[0]['title'])
jin = feed(('途家元旦民宿订单增约三成', 'https://www.btiii.com/article/13952', 'Wed, 23 Dec 2026 02:00:00 GMT', ('酒店民宿',)),
           ('某景区经营案例解析与酒店联动', 'https://www.btiii.com/article/13989', 'Wed, 23 Dec 2026 02:00:00 GMT', ('景区目的地',)))
ok([r['id'] for r in m.extract('jinlv', jin, now)] == ['jinlv-13952'], 'only the hotel sections of 劲旅')
for bad in (b'<html></html>', b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', b'<rss><channel></channel></rss>'):
    raises(lambda: m.extract('pinchain', bad, now), (ValueError, m.ET.ParseError), 'bad feed rejected')
raises(lambda: m.extract('meadin', b'<html>verify you are human</html>', now), ValueError, 'changed page rejected')
blocked = next(iter(m.BLOCKED))
ok(m.extract('meadin', meadin((blocked, '撤下过的酒店房价消息不再收录', '2026-12-23 08:00:00')), now) == [], 'taken-down article stays off')
raises(lambda: m.merge([], [{**got[0], 'title': '篡改过的酒店房价标题内容'}], now), ValueError, 'tampered candidate rejected')
many = m.extract('meadin', meadin(*[('https://www.meadin.com/jd/31%04d.html' % i, '%d月酒店房价数据观察之%s' % (i % 12 + 1, '甲乙丙丁戊己庚辛壬癸子丑'[i]), '2026-12-23 07:%02d:00' % i) for i in range(12)]), now)
ok(len(m.merge([], many, now)[0]) == m.PER_DAY, 'daily cap %d' % len(m.merge([], many, now)[0]))

# ---- the same article under another headline is listed once
body = '12月20日，元旦假期火车票已全面开售，跨年出游的预订随之进入高峰。' * 6
ok(m.text_key(body) == m.text_key(body.replace('，', ',')) and m.text_key('太短') == '', 'opening text identifies an article')
twice = m.extract('meadin', meadin(('https://www.meadin.com/jd/320001.html', '元旦假期北京酒店预订量居前', '2026-12-23 07:00:00'),
                                   ('https://www.meadin.com/jd/320002.html', '南北两头热元旦北京酒店房价走高', '2026-12-23 07:10:00')), now)
keys = {r['id']: m.text_key(body) for r in twice}
first = m.merge([], twice, now, keys)[0]
ok(len(twice) == 2 and len(first) == 1, 'reprint in one run listed once')
ok(len(m.merge(first, twice, now, keys)[0]) == 1, 'and not added again later')

# ---- P04: robots rules apply to every address, and unreadable rules stop the source
def article(body, author='迈点网'):
    return ('<div class="author-time"><span>%s   ·   </span><span>2026-12-23 08:35:04</span></div>'
            '<div class="article js-article">%s</div>随时GET' % (author, body)).encode()

asked = []
older = meadin(('https://www.meadin.com/jd/290001.html', '很早以前的一条酒店房价数据观察', '2026-12-01 08:00:00'))
def site(rules=b'User-agent: *\nAllow: /', body=plain, author='迈点网'):
    def fetch(url):
        asked.append(url)
        if url.endswith('robots.txt'):
            return rules
        if url.startswith('https://www.pinchain.com/feed'):
            return feed(('酒店房价数据观察', 'https://www.pinchain.com/article/20100', 'Wed, 23 Dec 2026 02:00:00 GMT'))
        if url == m.SOURCES['meadin']['page']:
            return page
        if url in m.SOURCES['meadin']['more']:
            return older
        if url.startswith('https://www.pinchain.com/article/'):
            return ('<div class="article-content">%s</div>' % body).encode()
        return article(body, author)
    return fetch

web = m.Polite(site(), quiet)
ok([r['id'] for r in m.live('meadin', (), now, web)[0]] == ['meadin-300008', 'meadin-300001'], 'both read and kept')
del asked[:]
raises(lambda: m.live('meadin', (), now, m.Polite(site(b'User-agent: *\nDisallow: /'), quiet)), ValueError, 'list page denied')
ok(asked == [m.SOURCES['meadin']['robots']], 'nothing but the rules was requested')
del asked[:]
refusals = []
web = m.Polite(site(b'User-agent: *\nDisallow: /jd/300008.html'), quiet)
ok([r['id'] for r in m.live('meadin', (), now, web, refusals)[0]] == ['meadin-300001'], 'denied article left out')
ok('https://www.meadin.com/jd/300008.html' not in asked and 'robots' in refusals[-1][1].lower(), 'and never requested')
del asked[:]
web = m.Polite(site(b'User-agent: *\nDisallow: /feed?paged='), quiet)
problems = []
m.live('pinchain', (), now, web, [], problems)
ok(problems and problems[0].startswith('分页网站拒绝'), 'and the refusal is recorded')
ok(not any('paged=' in url for url in asked), 'denied feed pages never requested')
def no_rules(url):
    asked.append(url)
    raise OSError('rules unreachable')
del asked[:]
raises(lambda: m.live('meadin', (), now, m.Polite(no_rules, quiet)), OSError, 'unreadable rules stop the source')
ok(len(asked) == 1, 'and only the rules were tried')
raises(lambda: m.get('https://www.meadin.com/other'), ValueError, 'unapproved address refused')

# ---- the article gates in a live read
ok(m.live('meadin', (), now, m.Polite(site(body=plain + '本文由某公司供稿。'), quiet))[0] == [], 'sponsored article left out')
ok(m.live('meadin', (), now, m.Polite(site(author='某酒店集团'), quiet))[0] == [], 'company byline left out')
raises(lambda: m.live('meadin', (), now, m.Polite(lambda url: b'User-agent: *\nAllow: /' if url.endswith('robots.txt') else page if url.endswith('/jd/') else b'<html></html>', quiet)),
       ValueError, 'article pages that changed shape are reported')
opened = []
def counting(url):
    opened.append(url)
    return site()(url)
ok(m.live('meadin', {r['source_url'] for r in got}, now, m.Polite(counting, quiet))[0] == [] and len(opened) == 3, 'stored articles are not reopened')

# ---- numbered pages are read back a few days, then no further
turn = m.SOURCES['meadin']['more']
def paged(url):
    asked.append(url)
    if url == turn[0]:
        return meadin(('https://www.meadin.com/jd/300100.html', '两天前的一条酒店房价数据观察', '2026-12-22 09:00:00'))
    return site()(url)
del asked[:]
ids = [r['id'] for r in m.live('meadin', (), now, m.Polite(paged, quiet))[0]]
ok('meadin-300100' in ids, 'the second page is read')
ok(turn[1] in asked and turn[2] not in asked, 'and reading stops at the first page that is all old')

# ---- one slow or broken source never stops the others
clock = [0.0]
def slow(url):
    if 'meadin' in url and not url.endswith('robots.txt'):
        clock[0] += 200
    return site()(url)
found = m.collect((), now, m.Polite(slow, quiet, lambda: clock[0], 10000))
ok('records' in found['meadin'] or 'error' in found['meadin'], 'slow source recorded')
ok(set(found) == set(m.SOURCES), 'every source gets an answer')
def meadin_down(url):
    if 'meadin' in url:
        raise OSError('down')
    return site()(url)
found = m.collect((), now, m.Polite(meadin_down, quiet))
ok(all('error' in found[s] for s in m.SOURCES if s.startswith('meadin')) and 'records' in found['pinchain'], 'one site down')
raises(lambda: u.bounded(lambda: time.sleep(5), 0.2), TimeoutError, 'a hung source is abandoned')
ok(u.bounded(lambda: 7, 5) == 7, 'a quick one returns')

# ---- English originals
ok(e.refused('htn', 'Directful and Mosaic Hospitality Join Forces to Grow Hotel Direct Bookings', ('Announcement',)) == 'vendor announcement', 'vendor category')
for title in ('Hotel Group Names New Chief Revenue Officer', 'Hotel AI Startup Raises $20M', 'Acme Launches AI Agent for Hotels',
              'Hotel Chain Partners With Acme on Booking', 'Acme Wins Three Hotel Marketing Awards'):
    ok(e.refused('htn', title, ('Viewpoints',)), 'refused: ' + title)
ok(e.refused('htn', 'How Hotels Price Weekend Demand', ('Viewpoints',), 'Book a demo to see our platform.') == 'supplier article or sales pitch', 'sales pitch')
ok(e.refused('hnet', 'How Hotels Price Weekend Demand', (), 'Visit Author Profile Acme Supplier Acme builds software. Visit Website'), 'supplier author')
ok(not e.refused('htn', 'Is Your Hotel Booking Stack Ready for an AI Agent?', ('Viewpoints',)), 'editorial kept')
english = lambda title, path='2026/12/a-story': e.candidate('htn', 'https://hoteltechnologynews.com/%s/' % path, title, stamp(2))
item = english('Research: 43% of Hotel Operators Track Profit per Room')
ok(item['title'] == 'Research: 43% of Hotel Operators Track Profit per Room' and item['summary'] == e.SUMMARY, 'headline kept as published')
rows, mode = e.merge([], [item], now)
ok(mode == 'added' and e.merge(rows, [item], now) == (rows, 'unchanged'), 'english item added once')
raises(lambda: e.merge([], [{**item, 'title': '希尔顿下调房价10%'}], now), ValueError, 'a rewritten or translated headline is refused')
ok([e.due(datetime(2026, 12, d, tzinfo=timezone.utc)) for d in range(1, 10)].count(True) == 3, 'every third day')
raises(lambda: e.get('https://hoteltechnologynews.com/other/'), ValueError, 'unapproved english address')

# a second read adds nothing: items already listed keep their places
def htn_feed(*numbers):
    return feed(*[('How Hotels Price Weekend Demand, Part %d' % n, 'https://hoteltechnologynews.com/2026/12/part-%d/' % n,
                   'Wed, %02d Dec 2026 02:00:00 +0000' % (10 + n), ('Viewpoints',)) for n in numbers])
english_site = lambda url: b'User-agent: *\nDisallow:' if url.endswith('robots.txt') else htn_feed(1, 2, 3, 4, 5, 6)
once = e.collect((), now, m.Polite(english_site, quiet))['htn']['records']
ok(len(once) == e.PER_RUN, 'at most %d per publisher' % e.PER_RUN)
ok(e.collect({r['source_url'] for r in once}, now, m.Polite(english_site, quiet))['htn']['records'] == [], 'run again: nothing older is pulled in')
denied = lambda url: b'User-agent: *\nDisallow: /' if url.endswith('robots.txt') else htn_feed(1)
ok('Robots deny' in e.collect((), now, m.Polite(denied, quiet))['htn']['error'], 'english source obeys robots')

# ---- P04: the one door every module uses
import io, urllib.request
import robots_gate as g
def rules(body=None, code=None):
    def read(address):
        if code:
            raise urllib.error.HTTPError(address, code, 'x', {}, io.BytesIO())
        return body
    g._rules.clear()
    g._read = read
def refused_by_gate(address):
    try:
        g.require(address)
    except urllib.error.URLError as error:
        return str(error.reason)
    return ''
ok(urllib.request.OpenerDirector.open is g._checked_open, 'installed by the update script')
rules(b'User-agent: *\nDisallow: /private/')
ok('disallows' in refused_by_gate('https://example.org/private/a'), 'denied path is not requested')
ok(refused_by_gate('https://example.org/public/a') == '', 'allowed path passes')
try:
    urllib.request.build_opener().open('https://example.org/private/a')
    ok(False, 'the opener itself refuses')
except urllib.error.URLError as error:
    ok('disallows' in str(error.reason), 'the opener itself refuses')
rules(code=404)
ok(refused_by_gate('https://example.org/private/a') == '', 'no rules file, no rules')
rules(code=503)
ok('unreadable' in refused_by_gate('https://example.org/a'), 'server error: fail closed')

# ---- P08: alerts
state, alerts = {}, []
for day in ('d1', 'd2', 'd2'):
    state, alerts = health.update({'a': {'status': 'skipped', 'reason': 'OSError: down'}}, state, day)
ok(state['a']['failures'] == 2 and not alerts, 'two days, run twice on one of them: no alert')
state, alerts = health.update({'a': {'status': 'skipped', 'reason': 'OSError: down'}}, state, 'd3')
ok(len(alerts) == 1 and '连续 3 天' in alerts[0], 'third day alerts')
for day in range(4, 10):
    state, alerts = health.update({'a': {'status': 'skipped', 'reason': 'x'}}, state, 'd%d' % day)
    ok(not alerts, 'no daily repeat')
state, alerts = health.update({'a': {'status': 'skipped', 'reason': 'x'}}, state, 'd10')
ok(len(alerts) == 1, 'reminder after a week')
state, alerts = health.update({'a': {'status': 'unchanged'}, 'b': {'status': 'skipped', 'reason': 'ValueError: No filing or excess filings'},
                               'c': {'status': 'not_due'}}, state, 'd11')
ok(state['a']['failures'] == 0 and state['b']['failures'] == 0 and not alerts, 'recovery, nothing new and not due are not failures')

# ---- the daily transaction: failures isolated, old records untouched, repeat adds nothing
def boom(*a, **k):
    raise OSError('down')
others = dict(news_provider=boom, regional_provider=boom, nbs_provider=boom, trip_provider=boom,
              price_provider=boom, sec_provider=boom, podcast_provider=boom)
baseline = json.loads((ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))
fresh_stamp = (datetime.now(timezone.utc) - timedelta(hours=2)).astimezone(m.BEIJING).isoformat(timespec='seconds')
def provider(known):
    record = m.candidate('meadin', 'https://www.meadin.com/jd/399999.html', '测试用酒店入住率数据消息', fresh_stamp)
    return {'meadin': {'records': [] if record['source_url'] in known else [record], 'sha': 'x', 'rejected': []},
            'pinchain': {'error': 'OSError: down', 'rejected': []}}
new, log = u.transaction(baseline, True, False, cn_media_provider=provider, english_provider=boom, **others)
ok(len(new) == len(baseline) + 1 and new[:len(baseline)] == baseline, 'old records kept')
ok(log['cn_media_meadin']['status'] == 'added' and log['cn_media_pinchain']['status'] == 'skipped', str(log))
ok(u.transaction(new, True, False, cn_media_provider=provider, english_provider=boom, **others)[0] == new, 'repeat adds nothing')
kept, log = u.transaction(baseline, True, True, cn_media_provider=boom, english_provider=boom, **others)
ok(kept == baseline, 'every source down: content preserved')
ok(all(v['status'] in ('skipped', 'not_due') for k, v in log.items() if k != 'theme_unclassified'), str(log))
ok('prnasia_hotel' not in log, 'corporate releases are no longer collected')
def hang(*a, **k):
    time.sleep(30)
begin = time.time()
kept, log = u.transaction(baseline, True, False, cn_media_provider=hang, english_provider=boom, timeout=0.3, **others)
ok(kept == baseline and time.time() - begin < 10 and 'TimeoutError' in log['cn_media_meadin']['reason'], 'a hung source cannot hold the run')

# ---- P05: withdrawn items keep their record and address
withdrawn = [r for r in baseline if r.get('withdrawn')]
ok(len(withdrawn) >= 9 and sum(r.get('source_id') == 'prnasia_hotel' for r in withdrawn) == 5, 'withdrawn items stay on record, five of them releases')

print('PASS', count, 'checks')
