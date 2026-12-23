"""Chinese hotel-industry trade media: headline, date and link only.

No article text, lead, image or translation is copied, and no model or paid service is used.
Meadin: hotel channel list page. Pinchain and Jinlv (劲旅网): public feeds; Pinchain asks for attribution.
Meadin also publishes companies' own releases and brand features, so an article is taken only when it
is its newsdesk's: bylined Meadin with no writer, or with the newsflash writer. Headline wording then drops
promotion, including single openings and signings.

Only what helps run a hotel is taken, in this order: hotel AI; operating know-how (columns, hotel
reports); market trends and booking-channel news. Personnel, equity and filing items are left out.
"""
import hashlib, html, re, time, urllib.request, urllib.robotparser, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from content_support import validate, fingerprint, title_key
from themes import classify_news_text

AGENT = 'OrientalHorizonPublicData/1.0 (+https://orientalhorizon.com.cn/)'
BEIJING = timezone(timedelta(hours=8))
MAX_AGE = timedelta(days=7)
PER_DAY = 8  # per source and publication day
# Taken down by an editorial decision: never listed again.
BLOCKED = {'https://www.meadin.com/jd/305889.html',  # brand features praising one hotel company
           'https://www.btiii.com/article/13961'}
BYLINE_SECONDS = 60  # total time for reading bylines in one run
BYLINE_READS = 12    # articles opened in one run, at most
BYLINE_PAUSE = 2     # seconds between two of them: the site blocks rapid requests
APPROVAL = 'automatic_cn_trade_media_headline_v1'
IMPACT = '本条只收录标题与原文链接，未做解读；是否影响您的酒店，请结合原文和本店情况判断。'

SOURCES = {
    'meadin': {
        'name': '迈点网',
        'page': 'https://www.meadin.com/jd/',
        'robots': 'https://www.meadin.com/robots.txt',
        'link': re.compile(r'https://www\.meadin\.com/jd/(\d{5,9})\.html'),
        'editorial': ('迈点网', '迈点网·小点'),  # byline required: the newsdesk only
    },
    'meadin-zl': {  # columns by named people: know-how, which stays useful for longer
        'name': '迈点网',
        'page': 'https://www.meadin.com/zl/',
        'robots': 'https://www.meadin.com/robots.txt',
        'link': re.compile(r'https://www\.meadin\.com/zl/(\d{5,9})\.html'),
        'what': '专栏文章', 'column': True, 'max_age': timedelta(days=30),
    },
    'meadin-gyl': {  # suppliers' channel: only its AI items, and only Meadin's own
        'name': '迈点网',
        'page': 'https://www.meadin.com/gyl/',
        'robots': 'https://www.meadin.com/robots.txt',
        'link': re.compile(r'https://www\.meadin\.com/gyl/(\d{5,9})\.html'),
        'ai_only': True, 'editorial_prefix': '迈点网',
    },
    'meadin-report': {
        'name': '迈点网',
        'page': 'https://www.meadin.com/report/',
        'robots': 'https://www.meadin.com/robots.txt',
        'link': re.compile(r'https://www\.meadin\.com/report/(\d{5,9})\.html'),
        'what': '研究报告', 'report': True, 'max_age': timedelta(days=30),
    },
    'pinchain': {
        'name': '品橙旅游',
        'page': 'https://www.pinchain.com/feed',
        # ten items a page and most are not about hotels, so read further back
        'more': ('https://www.pinchain.com/feed?paged=2', 'https://www.pinchain.com/feed?paged=3'),
        'robots': 'https://www.pinchain.com/robots.txt',
        'link': re.compile(r'https://www\.pinchain\.com/article/(\d{4,9})'),
    },
    'jinlv': {
        'name': '劲旅网',
        'page': 'https://www.btiii.com/rss.xml',
        'robots': 'https://www.btiii.com/robots.txt',
        'link': re.compile(r'https://www\.btiii\.com/article/(\d{4,9})'),
    },
}

# About hotels, or about a company or channel that sells their rooms.
HOTEL = re.compile(r'酒店|酒管|住宿|饭店业|民宿|宾馆|客房|订房|华住|锦江|首旅|如家|汉庭|亚朵|东呈|尚美|君亭|金陵|开元'
                   r'|万豪|希尔顿|洲际|雅高|凯悦|香格里拉|温德姆|OYO|携程|美团|飞猪|同程|爱彼迎|Airbnb|Booking|Agoda'
                   r'|入住率|RevPAR', re.I)
# Headlines that read as a company promoting itself or selling something.
PROMOTION = re.compile(r'荣获|荣膺|荣登|荣耀|获评|斩获|喜获|摘得|大奖|榜单|评选|颁奖'
                       r'|启幕|盛启|启航|焕新|重磅|盛大|璀璨|匠心|臻|奢享|美学|传奇|标杆|赋能|诠释|邂逅|礼遇|之旅|旅居|生活哲学|恰如其分'
                       r'|携手|强强联合|战略合作|共铸|共筑|共绘|助力|助推|绽放|耀世|焕启|献礼|钜献|首秀|新地标|新体验|新篇章'
                       r'|受邀|圆满|聚首|共议|名人堂|亮相|主题分享|成功举办|成功召开|盛会|峰会|论坛|年会|大会|晚宴'
                       r'|招商|招募|优惠|特惠|折扣|套餐|下午茶|礼包|抽奖|福利|限时'
                       r'|最具|夯实|勾勒|品鉴会|发布会|创未来|共舞|稳拓|重塑|领航|领跑|深耕|短片|代言|大使'
                       r'|开业|开幕|揭牌|揭幕|签约|落户|进驻')

# What a hotel operator can use. AI comes first, then know-how, then trends and channels.
AI = re.compile(r'(?<![A-Za-z])AI(?![A-Za-z])|AIGC|人工智能|大模型|智能体|机器人|ChatGPT|DeepSeek|豆包|千问')
TRAVEL = re.compile(HOTEL.pattern + r'|缤客|途家|酒旅|旅宿|文旅|旅游|旅行', re.I)
# Trends and know-how must be about hotels or the channels that sell them, not travel in general.
CORE = re.compile(HOTEL.pattern + r'|缤客|途家|酒旅|旅宿', re.I)
LODGING = re.compile(r'酒店|住宿|民宿|客房|房型|订房|入住')
TOPIC = re.compile(r'收益|定价|房价|价格|涨价|降价|入住率|RevPAR|预订|订单|需求|客源|客流|OTA|渠道|佣金|直订|会员|营销|流量'
                   r'|点评|口碑|服务|体验|成本|能耗|用工|人效|效率|运营|经营|管理|监管|政策|新规|处罚|罚单|立案|趋势|报告|数据'
                   r'|调查|淡季|旺季|节假日|元旦|春节|跨年|假期|入境|增长|下滑|复苏|内卷|安全|系统|数字化', re.I)
# Company paperwork and personnel: no use to someone running a hotel.
CORPORATE = re.compile(r'任命|履新|卸任|高管|总裁|董事|股权|股份|控制权|停牌|复牌|担保|贷款|拍卖|起拍|挂牌|破产|IPO|上市|募资|融资'
                       r'|ABS|中报|财报|季报|营收|净利|亏损|财务|拿地|招标|中标|收购|并购|认购|回购|现金支取|精装|内装')

# A listed company's subsidiary figures: too small to matter to a hotel.
SUBSIDIARY = re.compile(r'旗下.{2,30}(上半年|半年|前三季度|季度)')
# A booking platform's ticket or transport news is not about lodging.
PLATFORM = re.compile(r'携程|美团|飞猪|同程|爱彼迎|缤客|途家|Airbnb|Booking|Agoda', re.I)
TRANSPORT = re.compile(r'机票|购票|火车|高铁|航班|机场|民航|租车|打车|自驾|门票')

# Companies and channels, to tell whether two headlines are about the same one.
NAMES = re.compile(r'华住|锦江|首旅|如家|汉庭|亚朵|东呈|尚美|君亭|金陵|开元|万豪|希尔顿|洲际|雅高|凯悦|香格里拉|温德姆|雅阁'
                   r'|OYO|携程|美团|飞猪|同程|途家|去哪儿|缤客|爱彼迎|Airbnb|Booking|Agoda', re.I)
# Too common to show that two headlines tell one story.
COMMON = frozenset('酒店 住宿 中国 公司 集团 旅行 旅游 上线 发布 推出 预订 订单 热度 增长 同比 报告 数据 全国 联合 用户 民宿 元旦 跨年'.split())
SAME_STORY_DAYS = 2

# Used only when the site's general keywords give no theme. First match wins.
THEMES = [
    ('定价与收益管理', r'房价|涨价|降价|价格|定价|收益'),
    ('OTA与渠道分销', r'携程|美团|飞猪|同程|爱彼迎|Airbnb|Booking|Agoda|订房|预订|佣金'),
    ('市场需求与经营数据', r'入住率|RevPAR|数据|报告|财报|营收|业绩|净利|亏损|指数|趋势|增长|下滑'),
    ('AI与酒店技术', r'AI|人工智能|机器人|智能|系统|数字化'),
    ('成本与经营效率', r'成本|能耗|用工|裁员|人效|效率'),
    ('酒店品牌与供给', r'开业|开店|签约|落户|落子|收购|并购|融资|上市|投资|控制权|翻牌|改造|转型|加盟|品牌|酒管|关店|停业|拍卖|出售|进军|布局'),
]


def theme_of(title):
    return classify_news_text(title) or next((t for t, words in THEMES if re.search(words, title, re.I)), None)


def clean(text):
    return re.sub(r'\s+', ' ', html.unescape(text)).strip().rstrip('，,、')


def level(title):
    """1 hotel AI, 2 know-how, 3 trends and channels; 0 not useful to a hotel."""
    if AI.search(title) and TRAVEL.search(title):
        return 1
    if CORPORATE.search(title) or SUBSIDIARY.search(title):
        return 0
    if PLATFORM.search(title) and TRANSPORT.search(title) and not HOTEL.search(PLATFORM.sub('', title)):
        return 0
    if PLATFORM.search(title) and LODGING.search(title):
        return 3
    return 3 if CORE.search(title) and TOPIC.search(title) else 0


def acceptable(title, source=None):
    spec = SOURCES.get(source, {})
    if not 8 <= len(title) <= 70 or re.search(r'[<>]|[\x00-\x1f]|https?://', title):
        return False
    if spec.get('column'):  # "author：headline"; a column's wording is its author's, not an advertisement
        return bool(re.match(r'[\u4e00-\u9fff]{2,4}[：:]', title) and (CORE.search(title) or level(title) == 1)
                    and not CORPORATE.search(title) and not re.search('招商|招募|优惠|发布会', title))
    if PROMOTION.search(title):
        return False
    if spec.get('report'):
        return bool(re.search('酒店|住宿|民宿', title)) and not CORPORATE.search(title)
    if spec.get('ai_only'):
        return level(title) == 1
    return level(title) > 0


def pieces(title):
    """Two-character pieces of the Chinese runs, plus longer latin words and numbers."""
    out = set()
    for run in re.findall(r'[\u4e00-\u9fff]+|[A-Za-z]{3,}|\d{2,}', title):
        if re.match(r'[\u4e00-\u9fff]', run):
            out.update(run[i:i + 2] for i in range(len(run) - 1))
        else:
            out.add(run.lower())
    return out


def same_story(one, two):
    """Both name the same company and share two telling pieces, or are mostly the same words."""
    a, b = pieces(one), pieces(two)
    if not a or not b:
        return False
    names = {n.lower() for n in NAMES.findall(one)} & {n.lower() for n in NAMES.findall(two)}
    telling = (a & b) - COMMON - {p for n in names for p in pieces(n)}
    return bool(names and len(telling) >= 2) or len(a & b) / min(len(a), len(b)) >= 0.6


def reported(record, rows):
    """Another source already has this story."""
    day = datetime.fromisoformat(record['published_at']).date()
    return any(r.get('approval_basis') == APPROVAL and r['source_id'] != record['source_id']
               and abs((datetime.fromisoformat(r['published_at']).date() - day).days) <= SAME_STORY_DAYS
               and same_story(r['title'], record['title']) for r in rows)


def candidate(source, url, title, published):
    spec = SOURCES[source]
    found = spec['link'].fullmatch(url)
    if not found:
        raise ValueError('Unapproved article URL')
    if not acceptable(title, source):
        raise ValueError('Headline not accepted')
    day = datetime.fromisoformat(published).astimezone(BEIJING).date().isoformat()
    theme = 'AI与酒店技术' if AI.search(title) else theme_of(title)
    record = dict(
        id='%s-%s' % (source, found[1]), kind='news', title=title,
        summary='%s %s 发布的%s。本站只列标题与原文链接，内容请到原网站阅读。' % (spec['name'], day, spec.get('what', '行业报道')),
        card_summary='来自%s，点开查看原文链接。' % spec['name'],
        impact=IMPACT, source_name=spec['name'], source_url=url, category=theme or '行业动态',
        published_at=published, original_date_type='publisher_datetime', status='sample',
        public_approved=False, source_verified=True, source_id='cn_media_' + source,
        rights_url=spec['page'], facts={'headline': title, 'publication': published, 'source': source})
    # Set the theme from the headline alone, so the fixed wording above never influences it.
    if theme:
        record['theme'] = theme
    else:
        record['theme_unclassified'] = True
        record['theme_unclassified_reason'] = '标题里没有可靠的主题关键词；保留在「全部」。'
    return record


def meadin_rows(raw):
    text = raw.decode('utf-8', 'replace')
    rows = []
    for block in re.split(r'class="news-box', text)[1:]:
        link = re.search(r'<h3>\s*<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>\s*</h3>', block, re.S)
        when = re.search(r'class="rf-news"[^>]*>\s*(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\s*<', block)
        if not link or not when:
            continue
        date = datetime.strptime(when[1], '%Y-%m-%d %H:%M:%S').replace(tzinfo=BEIJING)
        rows.append((link[1].strip(), clean(re.sub(r'<[^>]+>', '', link[2])), date))
    if not rows:
        raise ValueError('List page format changed')
    return rows


def feed_rows(raw):
    if re.search(br'<!DOCTYPE|<!ENTITY', raw, re.I):
        raise ValueError('XML declaration')
    items = ET.fromstring(raw).findall('./channel/item')
    if not items:
        raise ValueError('No feed items or feed format changed')
    rows = []
    for item in items:
        try:
            date = parsedate_to_datetime(item.findtext('pubDate') or '')
        except (ValueError, TypeError):
            continue
        if date.tzinfo is None:
            continue
        rows.append(((item.findtext('link') or '').strip(), clean(item.findtext('title') or ''), date.astimezone(BEIJING)))
    return rows


PARSERS = {'meadin': meadin_rows, 'meadin-zl': meadin_rows, 'meadin-gyl': meadin_rows, 'meadin-report': meadin_rows,
           'pinchain': feed_rows, 'jinlv': feed_rows}


def extract(source, raw, now):
    if len(raw) > 4_000_000:
        raise ValueError('Response too large')
    out, seen = [], set()
    for url, title, date in PARSERS[source](raw):
        if url in seen or url in BLOCKED or date > now or now - date > SOURCES[source].get('max_age', MAX_AGE):
            continue
        seen.add(url)
        try:
            record = candidate(source, url, title, date.isoformat())
            validate(record, now)
        except (ValueError, TypeError):
            continue
        out.append(record)
    out.sort(key=lambda r: r['published_at'], reverse=True)
    return sorted(out, key=lambda r: level(r['title']) or 2)  # AI first, so limits never cut it


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


def byline(raw):
    """Publisher and writer shown before the date on a Meadin article; '' when the page has none."""
    found = re.search(r'class="author-time">(.{0,600}?)\d{4}-\d\d-\d\d \d\d:\d\d', raw.decode('utf-8', 'replace'), re.S)
    parts = clean(re.sub(r'<[^>]+>', ' ', found[1])).split('·') if found else []
    return '·'.join(p.strip() for p in parts if p.strip())


def editorial_only(source, records, fetch, clock=time.monotonic, sleep=time.sleep):
    """Keep the source's own articles. Anything unread or unrecognised is left out."""
    wanted, prefix = SOURCES[source].get('editorial'), SOURCES[source].get('editorial_prefix')
    if not wanted and not prefix:
        return records
    deadline, kept, read = clock() + BYLINE_SECONDS, [], 0
    for number, record in enumerate(records[:BYLINE_READS]):
        if number:
            sleep(BYLINE_PAUSE)
        if clock() >= deadline:
            break
        try:
            author = byline(fetch(record['source_url']))
        except (OSError, ValueError):
            continue
        read += bool(author)
        if author.startswith(prefix) if prefix else author in wanted:
            kept.append(record)
    if records and not read:
        raise ValueError('No byline found on any article: page format changed')
    return kept


def get(url, limit=4_000_000):
    pages = {s[k] for s in SOURCES.values() for k in ('page', 'robots')}
    pages.update(u for s in SOURCES.values() for u in s.get('more', ()))
    if url not in pages and not any(SOURCES[s]['link'].fullmatch(url) for s in ('meadin', 'meadin-gyl')):
        raise ValueError('Unapproved fetch URL')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=20) as response:
        raw = response.read(limit + 1)
        if response.status != 200 or len(raw) > limit:
            raise ValueError('Response cap or status')
        return raw


def live(source, known=(), now=None, fetch=get, sleep=time.sleep):
    now = now or datetime.now(timezone.utc)
    spec = SOURCES[source]
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(fetch(spec['robots']).decode('utf-8', 'replace').splitlines())
    if not robots.can_fetch(AGENT, spec['page']):
        raise ValueError('Robots deny')
    sleep(BYLINE_PAUSE)  # several sections of one site are read in a row
    raw = fetch(spec['page'])
    found = extract(source, raw, now)
    for url in spec.get('more', ()):
        sleep(BYLINE_PAUSE)
        try:
            found += [r for r in extract(source, fetch(url), now) if r['id'] not in {f['id'] for f in found}]
        except (OSError, ValueError, ET.ParseError):
            break  # keep what the first page gave
    fresh = [r for r in found if r['source_url'] not in known]  # stored ones are not reopened
    return editorial_only(source, fresh, fetch, sleep=sleep), hashlib.sha256(raw).hexdigest()


def merge(existing, incoming, now=None):
    now = now or datetime.now(timezone.utc)
    rows = list(existing)
    ids = {r['id'] for r in rows}
    urls = {fingerprint(r) for r in rows}
    titles = {title_key(r['title']) for r in rows if r['kind'] == 'news'}
    taken = {}
    for r in rows:
        if r.get('approval_basis') == APPROVAL:
            key = (r['source_id'], r['published_at'][:10])
            taken[key] = taken.get(key, 0) + 1
    added = 0
    for r in incoming:
        source = r['facts']['source']
        if r != candidate(source, r['source_url'], r['facts']['headline'], r['facts']['publication']):
            raise ValueError('Candidate mismatch')
        validate(r, now)
        if now - datetime.fromisoformat(r['published_at']) > SOURCES[source].get('max_age', MAX_AGE):
            continue
        if r['id'] in ids or fingerprint(r) in urls or title_key(r['title']) in titles or reported(r, rows):
            continue
        key = (r['source_id'], r['published_at'][:10])
        if taken.get(key, 0) >= PER_DAY:
            continue
        rows.append({**r, 'status': 'published', 'public_approved': True, 'approval_basis': APPROVAL})
        ids.add(r['id'])
        urls.add(fingerprint(r))
        titles.add(title_key(r['title']))
        taken[key] = taken.get(key, 0) + 1
        added += 1
    return rows, 'added' if added else 'unchanged'
