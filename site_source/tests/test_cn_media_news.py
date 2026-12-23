import json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools_content'))
import cn_media_news as m
from update_content import transaction

count = 0
def ok(value, label):
    global count
    assert value, label
    count += 1

now = datetime(2026, 12, 23, 4, 0, tzinfo=timezone.utc)

def meadin(*items):
    return ''.join('<div class="news-box fixed"><h3><a target="_blank" href="%s">%s</a></h3><span class="rf-news" data-ymd="">%s</span></div>' % i for i in items).encode()

def feed(*items):
    return ('<rss><channel>' + ''.join('<item><title>%s</title><link>%s</link><pubDate>%s</pubDate></item>' % i for i in items) + '</channel></rss>').encode()

page = meadin(
    ('https://www.meadin.com/jd/300001.html', '富豪酒店预订系统遭未授权存取', '2026-12-23 08:35:04'),
    ('https://www.meadin.com/jd/300002.html', '某酒店荣获年度优选酒店', '2026-12-23 08:00:00'),
    ('https://www.meadin.com/jd/300003.html', '某品牌酒店焕新启幕', '2026-12-23 08:00:00'),
    ('https://www.meadin.com/jd/300004.html', '某地发布乡村旅游案例', '2026-12-23 08:00:00'),
    ('https://www.meadin.com/jd/300005.html', '明天才发布的酒店消息不应收录', '2026-12-24 08:00:00'),
    ('https://www.meadin.com/jd/300006.html', '十天前的酒店消息不应收录', '2026-12-13 08:00:00'),
    ('https://evil.example.com/jd/300007.html', '外站链接的酒店消息不应收录', '2026-12-23 08:00:00'),
    ('https://www.meadin.com/jd/300008.html', '酒店经营带<b>标签</b>也只留文字，', '2026-12-23 07:00:00'),
)
got = m.extract('meadin', page, now)
ok([r['id'] for r in got] == ['meadin-300001', 'meadin-300008'], [r['id'] for r in got])
ok(got[1]['title'] == '酒店经营带标签也只留文字', got[1]['title'])
ok(got[0]['theme'] in ('AI与酒店技术', 'OTA与渠道分销'), got[0].get('theme'))
ok('原文链接' in got[0]['summary'] and got[0]['source_name'] == '迈点网', 'link-only wording')

pc = m.extract('pinchain', feed(
    ('华住旗下酒店全面上线会员手机号码保护功能', 'https://www.pinchain.com/article/353690', 'Wed, 23 Dec 2026 02:00:00 +0000'),
    ('春秋航空新开往返万象航线', 'https://www.pinchain.com/article/354385', 'Wed, 23 Dec 2026 02:00:00 +0000')), now)
ok([r['id'] for r in pc] == ['pinchain-353690'], 'only the hotel item')

for bad in (b'<html></html>', b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', b'<rss><channel></channel></rss>'):
    try: m.extract('pinchain', bad, now); ok(False, 'bad feed accepted')
    except Exception as e: ok(not isinstance(e, AssertionError), 'bad feed rejected')
try: m.extract('meadin', b'<html>verify you are human</html>', now); ok(False, 'bad page accepted')
except ValueError: ok(True, 'changed page rejected')

rows, mode = m.merge([], got, now)
ok(mode == 'added' and len(rows) == 2 and all(r['status'] == 'published' and r['public_approved'] for r in rows), 'published')
ok(m.merge(rows, got, now) == (rows, 'unchanged'), 'second run adds nothing')
try: m.merge([], [{**got[0], 'title': '篡改过的酒店标题内容'}], now); ok(False, 'tampered accepted')
except ValueError: ok(True, 'tampered candidate rejected')
many = m.extract('meadin', meadin(*[('https://www.meadin.com/jd/31%04d.html' % i, '酒店行业数据第%d条内容' % i, '2026-12-23 07:%02d:00' % i) for i in range(20)]), now)
ok(len(m.merge([], many, now)[0]) == m.PER_DAY, 'daily cap')

asked = []
def fetch(url):
    asked.append(url)
    return b'User-agent: *\nDisallow: /' if url.endswith('robots.txt') else page
try: m.live('meadin', (), now, fetch); ok(False, 'robots ignored')
except ValueError: ok(asked == [m.SOURCES['meadin']['robots']], 'robots deny stops the read')
try: m.get('https://www.meadin.com/other'); ok(False, 'unapproved url')
except ValueError: ok(True, 'unapproved url refused')

blocked = next(iter(m.BLOCKED))
ok(m.extract('meadin', meadin((blocked, '撤下过的酒店消息不再收录', '2026-12-23 08:00:00')), now) == [], 'taken-down article stays off')

# A company's own release carries the company's name and is left out.
def article(author, writer=''):
    return ('<div class="author-time">\n <span>%s   ·   </span><span>%s</span><span>2026-12-23 08:35:04</span>' % (author, writer)).encode()
ok([m.byline(article('迈点网', w)) for w in ('', '小点   ·   ', '王丹丹   ·   ')] == ['迈点网', '迈点网·小点', '迈点网·王丹丹'], 'publisher and writer read')
ok(m.byline(article('迈点网', '王丹丹   ·   ')) not in m.SOURCES['meadin']['editorial'], 'a feature writer is not the newsdesk')
ok(not any(m.acceptable(t) for t in ('岳阳某温德姆酒店开业', '某五星酒店签约陕西榆林')), 'single openings and signings left out')
authors = {'300001': '迈点网', '300008': '某酒店集团'}
def site(url):
    if url.endswith('robots.txt'): return b'User-agent: *\nAllow: /'
    if url == m.SOURCES['meadin']['page']: return page
    return article(authors[url.split('/')[-1][:-5]])
quiet = lambda s: None
waits = []
ok([r['id'] for r in m.live('meadin', (), now, site, waits.append)[0]] == ['meadin-300001'], 'only the editorial byline')
ok(waits == [m.BYLINE_PAUSE] * 2, 'pauses before the list and between article reads')
opened = []
def count_site(url):
    opened.append(url); return site(url)
ok(m.live('meadin', {'https://www.meadin.com/jd/300001.html'}, now, count_site, quiet)[0] == [] and not any('300001' in u for u in opened), 'stored article not reopened')
try: m.live('meadin', (), now, lambda u: site(u) if u.endswith(('robots.txt', '/jd/')) else b'<html></html>', quiet); ok(False, 'no byline accepted')
except ValueError: ok(True, 'missing byline everywhere is reported')
def flaky(url):
    if url.endswith('300001.html'): raise OSError('down')
    return site(url)
ok(m.live('meadin', (), now, flaky, quiet)[0] == [], 'unread or company article left out')

# In the daily transaction one source failing leaves the other and the existing records untouched.
def boom(*a, **k): raise OSError('down')
others = dict(news_provider=boom, regional_provider=boom, nbs_provider=boom, trip_provider=boom,
              prnasia_provider=boom, price_provider=boom, sec_provider=boom)
baseline = json.loads((ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))
def provider(source, known):
    if source == 'pinchain': raise OSError('down')
    stamp = (datetime.now(timezone.utc) - timedelta(hours=2)).astimezone(m.BEIJING)
    return [m.candidate('meadin', 'https://www.meadin.com/jd/399999.html', '测试用酒店入住率数据消息', stamp.isoformat(timespec='seconds'))], 'x'
new, log = transaction(baseline, True, False, cn_media_provider=provider, **others)
ok(len(new) == len(baseline) + 1 and new[:len(baseline)] == baseline, 'old records kept')
ok(log['cn_media_meadin']['status'] == 'added' and log['cn_media_pinchain']['status'] == 'skipped', str(log))
ok(transaction(new, True, False, cn_media_provider=provider, **others)[0] == new, 'repeat adds nothing')
feed = ('<?xml version="1.0"?><rss><channel><item><title>途家元旦民宿订单增约三成</title>'
        '<link>https://www.btiii.com/article/13952</link><pubDate>%s</pubDate></item></channel></rss>'
        % (now - timedelta(hours=2)).strftime('%a, %d %b %Y %H:%M:%S GMT')).encode()
ok([r['id'] for r in m.extract('jinlv', feed, now)] == ['jinlv-13952'], 'Jinlv feed item read')
ok(not m.acceptable('酒店名人堂新增3位功勋'), 'industry event notices left out')

ok(not m.acceptable('君亭酒店旗下三亚朗廷上半年净利润157万'), 'subsidiary figures left out')
ok(not m.acceptable('泉州木棉花凯悦尚选酒店揭牌'), 'ribbon-cutting notices left out')
ok(not m.acceptable('芝麻分800以上用户在飞猪购票:1小时内免费改'), 'ticket news from a platform left out')
ok(m.acceptable('美团跨年异地酒店预订增17%'), 'platform hotel news kept')
for one, two in (('“同程好住”打造场景化住宿体系,优化特色住宿供给', '同程好住落地六大主题房型，存量客房轻改造切入细分赛道'),
                 ('途家：元旦民宿预订“00后”占六成', '途家元旦民宿报告：00后订单占六成，连住三天订单增约三成')):
    ok(m.same_story(one, two), 'same story: ' + one)
for one, two in (('君亭酒店终止筹划公司控制权变更事项', '君亭酒店前三季度酒店营收增长'),
                 ('美团跨年异地酒店预订增17%', '美团民宿报告：特色民宿搜索增33%'),
                 ('途家：元旦民宿预订“00后”占六成', '跨年民宿提前半年被抢订，途家：元旦假期独栋别墅预订火热')):
    ok(not m.same_story(one, two), 'different stories: ' + one)
first = m.candidate('jinlv', 'https://www.btiii.com/article/20001', '同程好住落地六大主题房型', (now - timedelta(hours=3)).isoformat())
second = m.candidate('pinchain', 'https://www.pinchain.com/article/20002', '“同程好住”打造场景化住宿体系', (now - timedelta(hours=2)).isoformat())
rows, _ = m.merge([], [first], now)
ok(len(m.merge(rows, [second], now)[0]) == 1, 'second source of one story not added')

# Only what helps run a hotel: AI, then know-how, then trends and channels.
ok([m.level(t) for t in ('酒店AI应用选对场景更重要', '跨年酒店预订增长17%', '缤客中国合作住宿仅向国际旅客展示')] == [1, 3, 3], 'useful items ranked')
for t in ('雅高任命三位副首席执行官', '锦江酒店为香港子公司贷款担保', '烧钱百亿元折戟中国，OYO靠新故事上市了',
          '君亭酒店终止筹划公司控制权变更事项', '扬州云鹤金陵大饭店宣告破产', '同程旅行联合10家机场上线目的地权益卡，民航客流加速'):
    ok(m.level(t) == 0, 'not useful: ' + t)
for t in ('全景旅游推出金兰湾寒假春节新品', '北京推出一站式文旅服务平台', '2026年三季度酒店集团财务分析报告'):
    ok(m.level(t) == 0, 'general travel or finance: ' + t)
ok(not m.acceptable('栗书河：别再拿数字文旅忽悠旅游专业了', 'meadin-zl'), 'column not about hotels')
ok(m.acceptable('邢小天：酒店的人工智能应用——选对场景更重要', 'meadin-zl'), 'column on hotel AI')
ok(m.acceptable('黄磊：早餐单房成本从26元降到21元，酒店这样做', 'meadin-zl'), 'column on operations')
ok(not m.acceptable('北京璞瑄酒店——皇城大隐', 'meadin-zl'), 'a hotel puff piece is not a column')
ok(not m.acceptable('入境游升温，某卫浴夯实酒店接待硬实力', 'meadin-gyl'), 'supplier channel keeps AI only')
ok(m.acceptable('2026年11月中国酒店业发展报告', 'meadin-report') and not m.acceptable('2026年江苏省文旅景区发展报告', 'meadin-report'), 'hotel reports only')
column = m.candidate('meadin-zl', 'https://www.meadin.com/zl/305884.html', '殷彤：“AI 原生酒店”先把品类定义清楚', (now - timedelta(days=20)).isoformat())
ok(column['theme'] == 'AI与酒店技术' and len(m.merge([], [column], now)[0]) == 1, 'columns stay useful for 30 days')
mixed = m.extract('meadin', meadin(('https://www.meadin.com/jd/320001.html', '酒店房价数据观察内容', '2026-12-23 09:00:00'),
                                   ('https://www.meadin.com/jd/320002.html', '酒店机器人进场的新变量', '2026-12-22 09:00:00')), now)
ok([r['id'] for r in mixed] == ['meadin-320002', 'meadin-320001'], 'AI first')

print('PASS', count, 'checks')
