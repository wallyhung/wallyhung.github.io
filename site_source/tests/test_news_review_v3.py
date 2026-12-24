"""Regressions for the four findings of the v3 review (R01-R04). Run: python3 tests/test_news_review_v3.py"""
import json, re, sys, urllib.error
from datetime import datetime, timedelta, timezone
from email.message import Message
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools_content'), str(ROOT)]
import os
os.environ.pop('OH_TEST_ALL_SOURCES', None)
import cn_media_news as m
import en_original_news as e
import robots_gate as gate
import source_health as health
import source_rights as rights
import update_content as u

count = 0
def ok(value, label):
    global count
    count += 1
    assert value, label
    print('ok  ', label)
def raises(call, kind, label):
    try:
        call()
    except kind as error:
        ok(True, label)
        return error
    raise AssertionError(label)

now = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
quiet = lambda seconds: None

# ---- R01: praise of one property is not know-how, whatever the body sounds like
neutral = 'The hotel is in the city centre. ' * 30
for title in ('Fairmont Vier Jahreszeiten Embodies the Best of Urban Luxury to Raise a Whole City',
              'Fairmont Hamburg Welcomes Guests Back to the Waterfront',
              'An Iconic Riverside Hotel and Its Timeless Service'):
    ok(e.refused('hnet', title, (), neutral), 'refused: ' + title)
praising = ('Our city hotel offers exquisite, refined and elegant rooms of legendary charm. ' * 6)
ok(e.refused('hnet', 'A Week on the Waterfront', (), praising), 'praise-dense text refused')
case = 'The group moved pricing to one team. Direct revenue rose 12% and ADR 8% across 40 hotels. ' * 6
ok(not e.refused('htn', 'How Hyatt Rebuilt Its Pricing Desk', ('Viewpoints',), case), 'a company case with figures is kept')
ok(not e.refused('htn', 'How Hotels Price Weekend Demand', ('Viewpoints',), neutral), 'a general piece needs no figures')
ok(m.acceptable('黄磊：早餐单房成本从26元降到21元，满意度反而做到100%', 'meadin-zl'), 'hotel operating cost without the word hotel')

# ---- R02: different facts are two stories, however alike the headlines
for one, two in (('华住武汉酒店入住率同比增长10%', '华住长沙酒店入住率同比增长10%'),
                 ('华住酒店客房收入同比增长10%', '华住酒店餐饮收入同比增长10%'),
                 ('Hotel occupancy rose 10% in London', 'Hotel occupancy rose 10% in Berlin'),
                 ('Hotel occupancy rose 10% in March', 'Hotel occupancy rose 10% in April'),
                 ('London hotel rates rose over Paris', 'Paris hotel rates rose over London'),
                 ('某酒店集团将上调房价', '某酒店集团已上调房价'),
                 ('华住酒店RevPAR同比增长10%', '华住酒店RevPAR环比增长10%')):
    ok(not m.same_story(one, two), 'two stories: %s / %s' % (one, two))
for one, two in (('华住三季度酒店RevPAR同比增长10%', '华住Q3酒店RevPAR同比上升10%'),
                 ('元旦酒店预订下滑约20%', '元旦酒店预订下降约20%'),
                 ('Hotel occupancy rose 10% in London', 'Hotel Occupancy Rises 10 Percent in London')):
    ok(m.same_story(one, two), 'one story: %s / %s' % (one, two))
stamp = lambda days: (now - timedelta(days=days)).isoformat()
cn = lambda n, title, days=0: m.candidate('jinlv', 'https://www.btiii.com/article/%d' % n, title, stamp(days))
rows, _ = m.merge([], [cn(30001, '华住武汉酒店入住率同比增长10%'), cn(30002, '华住长沙酒店入住率同比增长10%'),
                       cn(30003, '华住酒店客房收入同比增长10%'), cn(30004, '华住酒店餐饮收入同比增长10%')], now)
ok(len(rows) == 4, 'merge keeps all four different records')
rows, _ = m.merge([], [cn(30005, '华住三季度酒店RevPAR同比增长10%'), cn(30006, '华住Q3酒店RevPAR同比上升10%')], now)
ok(len(rows) == 1, 'merge drops a true copy')
weekly = '全国酒店房价周度数据观察'
rows, _ = m.merge([], [cn(30007, weekly, 6), cn(30008, weekly, 0)], now)
ok(len(rows) == 2, 'a weekly column with the same headline is listed again')
en = lambda n, title: e.candidate('htn', 'https://hoteltechnologynews.com/2026/12/story-%d/' % n, title, stamp(0))
rows, _ = e.merge([], [en(1, 'Hotel occupancy rose 10% in London'), en(2, 'Hotel occupancy rose 10% in Berlin'),
                       en(3, 'Hotel Occupancy Rises 10 Percent in London')], now)
ok([r['id'] for r in rows] == ['htn-2026-12-23-story-1', 'htn-2026-12-23-story-2'], 'English places kept apart, copy dropped')

# v4 review, R02-1: comparisons, hedges, currencies and status are facts
pairs_cn = (('全国酒店入住率超过90%', '全国酒店入住率约90%'), ('酒店房价上涨100美元', '酒店房价上涨100欧元'),
            ('酒店房价上涨超过100元', '酒店房价上涨近100元'), ('某酒店预订增长20%', '某酒店预订已增长20%'))
pairs_en = (('Hotel occupancy rose over 90%', 'Hotel occupancy rose nearly 90%'), ('Hotel ADR rose $100', 'Hotel ADR rose €100'),
            ('Hotel ADR rose £100', 'Hotel ADR rose ¥100'), ('Hotel RevPAR moved -5% in May', 'Hotel RevPAR moved 5% in May'))
for one, two in pairs_cn + pairs_en:
    ok(not m.same_story(one, two), 'two stories: %s / %s' % (one, two))
for one, two in (('全国酒店入住率超过90%', '全国酒店入住率超过90％'), ('Hotel ADR rose $100', 'Hotel ADR increased $100'),
                 ('快讯：酒店房价上涨超过100元', '酒店房价增长超过100元')):
    ok(m.same_story(one, two), 'one story: %s / %s' % (one, two))
for n, (one, two) in enumerate(pairs_cn):
    batch = [cn(31000 + 2 * n, one), cn(31001 + 2 * n, two)]
    rows, _ = m.merge([], batch, now)
    ok(len(rows) == 2 and m.merge(rows, batch, now) == (rows, 'unchanged'), 'merge keeps both, adds nothing again: ' + one)
for n, (one, two) in enumerate(pairs_en):
    batch = [en(100 + 2 * n, one), en(101 + 2 * n, two)]
    rows, _ = e.merge([], batch, now)
    ok(len(rows) == 2 and e.merge(rows, batch, now) == (rows, 'unchanged'), 'merge keeps both, adds nothing again: ' + one)

# a deal reported with 'buys', and the publisher's daily round-up, are not listed
ok(e.refused('hnet', 'IHG Buys Homestay Platform Plum Guide', (), 'hotel ' * 10, full=False), 'a purchase is a deal')
ok(not e.refused('hnet', 'Guests Often Arrive Already Upset', (), 'hotel ' * 10, full=False), 'an ordinary headline passes')
ok(e.DIGEST.search(b'<title>HN Brief: Three stories - Hospitality Net</title>'), 'round-up page recognised')
ok(not e.DIGEST.search(b'<title>Guests Often Arrive Already Upset - Hospitality Net</title>'), 'article page is not a round-up')

# vendor pieces and untranslated headlines do not reach the Chinese page
filler = '酒店客房服务流程与预订效率的说明。' * 30
ok(m.soft('某公司发布新一代通用服务机器人。' + filler) == '企业产品发布', 'a product launch with a harmless headline')
ok(m.soft('研究院发布《酒店数字化报告》。' + filler) == '', 'publishing a report is not a launch')
ok(e.vendor_written('Opinion Article Sales December 4 By Jane Doe , Founder & CEO , Acme Hotels keep guest data.'), 'vendor byline')
ok(e.vendor_written('x' * 700 + ' Jane Doe is Chief Executive Officer of Acme AI. ' + e.GUEST_PIECE), 'guest piece by a vendor chief')
ok(not e.vendor_written('x' * 700 + ' Jane Doe is a Senior Manager at a hotel group. ' + e.GUEST_PIECE), 'guest piece by a hotel manager')
ok(e.SUPPLIER_CARD.search(b'<div class="section-name section-name--article"><a href="/supplier/1/acme">Acme</a>'), 'supplier card')
page = (ROOT.parent / 'news' / 'index.html').read_text(encoding='utf-8')
heads = re.findall(r'class="oh-nrow-t">(.*?)</h2>', page, re.S)
ok(len(heads) == page.count('<a class="oh-nrow"') > 0 and all(re.search('[\u4e00-\u9fff]', t) for t in heads), 'every listed headline is in Chinese')

# an original that cannot be opened takes its item off the list, and only that
import io, link_check
def opening(error):
    def go(*a, **k):
        if error: raise error
        return io.BytesIO(b'')
    return go
def http(code): return urllib.error.HTTPError('u', code, '', Message(), None)
ok([link_check.closed('https://a/1', opening(x)) for x in (None, http(404), http(403), http(502))] == [None, 404, 403, ''], 'gone and refused are closed, a server error is not')
ok(link_check.closed('https://a/1', opening(urllib.error.URLError('robots.txt refused: HTTP 403'))) == 'robots', 'a site that refuses robots is closed')
ok(link_check.closed('https://a/1', opening(urllib.error.URLError('timed out'))) == '', 'a timeout says nothing')
def item(i, host, **extra): return dict(kind='news', id=i, source_url='https://%s/%s' % (host, i), **extra)
def run(rows, answers): return link_check.check(rows, 60, probe=lambda u: answers.get(u.rsplit('/', 1)[1]), sleep=lambda s: None)
got, report = run([item('a', 'x'), item('b', 'x'), item('c', 'x', unreadable='404')], {'a': 'robots', 'b': '', 'c': None})
ok(got[0]['unreadable'] == 'robots' and 'unreadable' not in got[1] and 'unreadable' not in got[2], 'hidden, left alone, and back again')
ok(report['hidden'] == ['a'] and report['back'] == ['c'], 'the run says what it changed')
got, report = run([item(str(n), 'y') for n in range(6)], {str(n): 403 for n in range(6)})
ok(not any('unreadable' in r for r in got) and 'degraded' in report, 'a site refusing the checker empties nothing')

# a page the new rules turn away counts as read: a day of only such pages is not a failed source
link = 'https://www.hospitalitynet.org/opinion/4000001/a-hotel-story'
feed = ('<rss><channel><item><title>A hotel story</title><link>%s</link><pubDate>Wed, 23 Dec 2026 08:00:00 +0000</pubDate>'
        '</item></channel></rss>' % link).encode()
for page in (b'<title>HN Brief: stories</title>', b'<div class="section-name section-name--article"><a href="/supplier/1/a">A</a></div>'):
    turned = []
    got, sha = e.live_one('hnet', set(), now, lambda u, page=page: feed if u.endswith('.xml') else page, turned)
    ok(got == [] and len(turned) == 1, 'turned away, and the source did not fail')

# ---- R03: a list that answers while its articles do not is not "nothing new"
listing = b'<?xml version="1.0"?><rss><channel>' + b''.join(
    ('<item><title>%s</title><link>https://www.pinchain.com/article/%d</link><pubDate>Wed, 23 Dec 2026 02:00:00 GMT</pubDate></item>'
     % (title, n)).encode() for n, title in ((40001, '酒店房价数据观察'), (40002, '酒店入住率趋势报告'))) + b'</channel></rss>'
good = '<div class="article-content"><p>%s</p></div>' % ('酒店经营复盘：出租率78%，平均房价420元，复购提升5个点。' * 12)

def http(code, headers=None):
    message = Message()
    for key, value in (headers or {}).items():
        message[key] = value
    return urllib.error.HTTPError('https://x/', code, 'no', message, None)

def web_for(answer, pages=None):
    def fetch(url):
        if url.endswith('robots.txt'):
            return b'User-agent: *\nAllow: /'
        if url.startswith('https://www.pinchain.com/feed'):
            if pages and 'paged' in url:
                raise pages
            return listing
        value = answer(url)
        if isinstance(value, BaseException):
            raise value
        return value
    return m.Polite(fetch, quiet)

body_of = m.body_text
m.body_text = lambda url, raw: raw.decode('utf-8')  # the fake article is its own text
fine = good.encode()
def run(answer, pages=None):
    problems, tally = [], {}
    try:
        records, _ = m.live('pinchain', (), now, web_for(answer, pages), [], problems, tally)
    except ValueError as error:
        return None, [str(error)], tally
    return records, problems, tally

records, problems, tally = run(lambda url: http(403))
ok(records is None and '网站拒绝' in problems[0] and tally['failed'] == 2, 'every article refused: a failure')
records, problems, tally = run(lambda url: TimeoutError('slow'))
ok(records is None and '时间用完' in problems[0], 'time budget cut is named as such')
records, problems, tally = run(lambda url: b'x')
ok(records is None and '正文读不到' in problems[0], 'unparseable articles: a failure')
records, problems, tally = run(lambda url: b'x' if url.endswith('40001') else fine)
ok(len(records) == 1 and problems == ['正文读不到'] and tally['judged'] == 1, 'one of two unreadable: partial')
records, problems, tally = run(lambda url: http(403) if url.endswith('40001') else fine)
ok(len(records) == 1 and problems and '网站拒绝' in problems[0], 'one refused, one added: partial')
records, problems, tally = run(lambda url: fine, pages=OSError('reset'))
ok(len(records) == 2 and problems == ['分页读取故障：reset'], 'a failed second page is recorded')
records, problems, tally = run(lambda url: http(404) if url.endswith('40001') else fine)
ok(len(records) == 1 and not problems, 'an article the publisher withdrew is not our fault')
records, problems, tally = run(lambda url: fine)
ok(len(records) == 2 and not problems, 'healthy read: no problems')
records, problems, tally = run(lambda url: ('<p>%s</p>' % ('本文为供稿推广。' * 40)).encode())
ok(records == [] and not problems and tally['judged'] == 2, 'refusing advertising is normal, not a fault')
m.body_text = body_of

# through the daily transaction and the counter, with the state written to disk between days (the cache)
def boom(*a, **k):
    raise OSError('down')
others = dict(news_provider=boom, regional_provider=boom, nbs_provider=boom, trip_provider=boom,
              price_provider=boom, sec_provider=boom, podcast_provider=boom, english_provider=boom)
record = m.candidate('pinchain', 'https://www.pinchain.com/article/499999', '测试用酒店入住率数据消息',
                     (datetime.now(timezone.utc) - timedelta(hours=2)).astimezone(m.BEIJING).isoformat(timespec='seconds'))
def provider(known):
    return {'meadin': {'error': 'ValueError: No article could be checked: 网站拒绝：403', 'rejected': []},
            'pinchain': {'records': [record], 'sha': 'x', 'rejected': [], 'problems': ['分页读取故障：reset'],
                         'tally': {'candidates': 2, 'judged': 1, 'failed': 1, 'unread': 0}},
            'jinlv': rights.paused('jinlv')}
baseline = json.loads((ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))
new, log = u.transaction(baseline, True, False, cn_media_provider=provider, **others)
ok(len(new) == len(baseline) + 1 and log['cn_media_pinchain']['status'] == 'added', 'verified item published')
ok(health.outcome(log['cn_media_pinchain']) == 'failed' and health.word(log['cn_media_pinchain']) == '有新增，部分失败',
   'but the fault still counts')
ok(health.outcome(log['cn_media_meadin']) == 'failed', 'nothing could be checked: failed')
ok(log['cn_media_jinlv']['status'] == 'paused' and health.outcome(log['cn_media_jinlv']) == 'not_due', 'paused is neither')
state, alerts = {}, []
for day in ('d1', 'd2', 'd3'):
    state, alerts = health.update(log, json.loads(json.dumps(state)), day)
    ok(bool([a for a in alerts if a.startswith('cn_media_pinchain')]) == (day == 'd3'), 'partial fault alerts on the third day: ' + day)
ok([a for a in alerts if a.startswith('cn_media_meadin')], 'so does a total one')
state, alerts = health.update({'cn_media_pinchain': {'status': 'unchanged'}}, state, 'd4')
ok(state['cn_media_pinchain']['failures'] == 0, 'a clean read clears the count')
ok(health.outcome({'status': 'unchanged', 'companies_failed': [{'company': 'x'}]}) == 'failed', 'an unread company counts')
ok(health.outcome({'status': 'skipped', 'reason': 'not enough time left in the job'}) == 'failed', 'a budget cut counts')

# ---- R04: a refused or rate-limited rules file means no request
sent = []
def rules(answer):
    gate._rules.clear(), gate._limited.clear()
    def read(url):
        sent.append(url)
        if isinstance(answer, BaseException):
            raise answer
        return answer
    gate._read = read
real_read, real_open = gate._read, gate._plain_open
for code in (401, 403, 429, 500, 503):
    rules(http(code))
    raises(lambda: gate.require('https://news.example.com/a'), urllib.error.URLError, 'robots %d: nothing requested' % code)
for code in (404, 410):
    rules(http(code))
    ok(gate.require('https://news.example.com/a') is None, 'robots %d: no rules' % code)
rules(OSError('reset'))
raises(lambda: gate.require('https://news.example.com/a'), urllib.error.URLError, 'robots unreadable: nothing requested')
rules(http(429, {'Retry-After': '3600'}))
raises(lambda: gate.require('https://news.example.com/a'), urllib.error.URLError, 'rate limit on rules')
del sent[:]
error = raises(lambda: gate.require('https://news.example.com/b'), urllib.error.URLError, 'host left alone afterwards')
ok(not sent and 'Retry-After 3600' in str(error.reason), 'no second request, wait recorded')
rules(b'User-agent: *\nAllow: /')
opened = []
def limited(self, address, *args, **kwargs):
    opened.append(address)
    raise http(429, {'Retry-After': '60'})
gate._plain_open = limited
raises(lambda: gate._checked_open(None, 'https://api.example.com/one'), urllib.error.HTTPError, 'a page answers 429')
raises(lambda: gate._checked_open(None, 'https://api.example.com/two'), urllib.error.URLError, 'and the next is not sent')
ok(len(opened) == 1, 'exactly one request')
table = 'https://tablebuilder.singstat.gov.sg'
rules(http(403))
ok(gate.require(table + '/api/table/tabledata/x') is None, 'documented public API stays usable')
raises(lambda: gate.require(table + '/table/TS/x'), urllib.error.URLError, 'only its /api/ paths')
rules(http(429))
raises(lambda: gate.require(table + '/api/table/tabledata/x'), urllib.error.URLError, 'a rate limit still stops it')
gate._read, gate._plain_open = real_read, real_open
gate._rules.clear(), gate._limited.clear()

asked = []
def throttled(url):
    asked.append(url)
    if url.endswith('robots.txt'):
        return b'User-agent: *\nAllow: /'
    raise http(429)
web = m.Polite(throttled, quiet)
raises(lambda: web('https://www.pinchain.com/feed'), urllib.error.HTTPError, 'news reader: 429')
raises(lambda: web('https://www.pinchain.com/article/1'), OSError, 'news reader: host left alone')
ok(len(asked) == 2, 'rules and one page only')

# permission register: only confirmed or owner-accepted sources add anything
ok(set(rights.RIGHTS) == set(m.SOURCES) | set(e.SOURCES), 'every source has a recorded basis')
ok(all(rights.may_add(s) for s in rights.RIGHTS), 'confirmed or accepted by the owner')
ok(all(rights.RIGHTS[s][0] == 'unconfirmed' for s in rights.OWNER_ACCEPTS), 'the record still says which were not confirmed')
accepted, rights.OWNER_ACCEPTS = rights.OWNER_ACCEPTS, frozenset()
del asked[:]
result = m.collect((), now, m.Polite(throttled, quiet))
ok(all('paused' in entry for entry in result.values()) and not asked, 'a source not accepted is not even requested')
rights.OWNER_ACCEPTS = accepted
# pictures: every one shown has a recorded source and licence, and nothing else is in the folder
import ast, re  # build_site.py writes pages when imported, so read its tables instead
source = ast.parse((ROOT / 'build_site.py').read_text(encoding='utf-8'))
tables = {node.targets[0].id: ast.literal_eval(node.value) for node in source.body
          if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('PHOTO_ALT', 'THEME_PHOTOS')}
listed = set(json.loads((ROOT / 'content' / 'photo_sources.json').read_text(encoding='utf-8'))['photos'])
shipped = {f.stem for f in (ROOT / 'assets' / 'img' / 'news' / 'photos').glob('*.webp')}
ok(set(tables['PHOTO_ALT']) == listed == shipped, 'pictures, their record and the files agree')
ok({k for pool in tables['THEME_PHOTOS'].values() for k in pool} <= listed, 'no theme asks for an unrecorded picture')
used = {m for page in (ROOT.parent / 'news').rglob('*.html') for m in re.findall(r'news/photos/([a-z]+)\.webp', page.read_text(encoding='utf-8'))}
ok(used and used <= listed, 'no published page uses an unrecorded picture')
shown = re.findall(r'class="oh-nrow-img" src="[^"]*/([a-z]+)\.webp', (ROOT.parent / 'news' / 'index.html').read_text(encoding='utf-8'))
ok(shown and len(shown) == len(set(shown)), 'no picture appears twice in the Chinese list')

for name in ('daily-content.yml', 'en-news-daily.yml'):
    flow = (ROOT.parent / '.github' / 'workflows' / name)
    if flow.exists():
        ok('OH_TEST_ALL_SOURCES' not in flow.read_text(encoding='utf-8'), 'production never lifts the gate: ' + name)
print('PASS %d checks' % count)
