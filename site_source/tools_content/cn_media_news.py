"""Chinese hotel-industry trade media: headline, date, source and link only.

No article text, lead, image or translation is stored, and no model or paid service is used.
Meadin: hotel channel, columns, supplier channel (AI only) and reports. Pinchain and Jinlv (劲旅网): feeds.

A headline is taken only when all of these hold (nothing later can rescue an item an earlier one refused):
1. it is not personnel, equity/finance, promotion, a product pitch, an event or an award, or campus news;
2. it is about running a hotel (or a booking channel's dealings with hotels), in this order of priority:
   hotel AI; operating know-how and cases; market data and booking-channel news;
3. the article itself does not read as a company's own release or a soft article;
4. it is not a story already listed, from this or another source.
Every address fetched is checked against that site's robots rules; if the rules cannot be read, nothing is fetched.
"""
import hashlib, html, re, sys, time, unicodedata, urllib.error, urllib.request, urllib.robotparser, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from content_support import validate, fingerprint, title_key
import source_rights
from themes import classify_news_text

AGENT = 'OrientalHorizonPublicData/1.0 (+https://orientalhorizon.com.cn/)'
BEIJING = timezone(timedelta(hours=8))
MAX_AGE = timedelta(days=7)
# News is collected every third day and the job can start late: numbered pages are read back this far.
LOOKBACK = timedelta(days=4)
PER_DAY = 8  # per source and publication day
# Taken down by an editorial decision: never listed again.
BLOCKED = {'https://www.meadin.com/jd/305889.html',  # brand features praising one hotel company
           'https://www.btiii.com/article/13961'}
READS = 96           # articles opened per source in one run, at most: several days of a busy channel
PAUSE = 2            # seconds between two requests: one site blocks rapid ones
TIMEOUT = 20         # seconds for one request
SOURCE_SECONDS = 420  # one source, per run
TOTAL_SECONDS = 720   # all Chinese sources together, per run
APPROVAL = 'automatic_cn_trade_media_headline_v1'
IMPACT = '本条只收录标题与原文链接，未做解读；是否影响您的酒店，请结合原文和本店情况判断。'

SOURCES = {
    'meadin': {
        'name': '迈点网',
        'page': 'https://www.meadin.com/jd/',
        'robots': 'https://www.meadin.com/robots.txt',
        'link': re.compile(r'https://www\.meadin\.com/jd/(\d{5,9})\.html'),
        'editorial_prefix': '迈点网',  # byline required: the newsdesk only, its writers sign 迈点网·名字
        # a page holds about one day
        'more': tuple('https://www.meadin.com/jd/%d' % n for n in range(2, 10)),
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
        # ten items a page, about thirty a day
        'more': tuple('https://www.pinchain.com/feed?paged=%d' % n for n in range(2, 16)),
        'robots': 'https://www.pinchain.com/robots.txt',
        'link': re.compile(r'https://www\.pinchain\.com/article/(\d{4,9})'),
    },
    'jinlv': {
        'name': '劲旅网',
        'page': 'https://www.btiii.com/rss.xml',
        'robots': 'https://www.btiii.com/robots.txt',
        'link': re.compile(r'https://www\.btiii\.com/article/(\d{4,9})'),
        'categories': ('酒店民宿', '文旅数字化和人工智能', '劲旅智库'),  # the publisher's own sections
    },
}

# 1. Refused whatever else the headline says (an AI keyword never rescues it).
EXCLUDE = [
    ('人事任命', re.compile(r'任命|履新|卸任|辞任|离任|接任|出任|上任|掌舵|高管|总裁|副总|总经理|董事|CEO|CFO|COO|CTO|新帅|换帅|加盟.{0,6}(任|担任)')),
    ('股权财务', re.compile(r'股权|股份|股价|控制权|停牌|复牌|担保|贷款|拍卖|起拍|挂牌|破产|清算|IPO|上市|港股|A股|募资|募集|融资|天使轮|[A-E]轮|入股|增资|减持|增持|质押|回购|分红|收购|并购|认购|ABS|REIT|中报|财报|季报|年报|营收|净利|净亏|亏损|盈利预|财务|估值|债务|现金支取|拿地|招标|中标|投资额')),
    ('开业签约宣传', re.compile(r'开业|开幕|开工|封顶|启幕|盛启|启航|揭牌|揭幕|签约|签署|落户|进驻|落子|首秀|首店|首入|亮相|焕新|焕启|盛大|璀璨|重磅|匠心|臻|奢享|传奇|标杆|诠释|邂逅|礼遇|新地标|新体验|新篇章|钜献|献礼|携手|强强联合|战略合作|共铸|共筑|共绘|打造|助力|助推|赋能|绽放|耀世|布局.{0,6}版图|版图')),
    ('促销招商', re.compile(r'招商|招募|加盟热线|优惠|特惠|折扣价|套餐|下午茶|礼包|抽奖|福利|限时|抢购|值得购买|值得买|种草|测评|代言|大使|短片|品鉴')),
    ('活动获奖', re.compile(r'荣获|荣膺|荣登|荣耀|获评|斩获|喜获|摘得|大奖|榜单|评选|颁奖|盛典|盛会|峰会|论坛|年会|大会|晚宴|发布会|圆桌|沙龙|聚首|共议|名人堂|受邀|成功举办|成功召开|主题分享')),
    ('院校教育', re.compile(r'学院|大学|高校|职业学校|学生|校企|实训|招生|毕业生')),
]
# A company announcing its own product; reports, data, rules and policies are not that.
LAUNCH = re.compile(r'发布|推出|上线|首发|问世|面市|正式启用')
LAUNCH_OK = re.compile(r'报告|数据|指数|白皮书|调查|政策|办法|规定|标准|规则|通知|指南|公告|新规')
SUBSIDIARY = re.compile(r'旗下.{2,30}(上半年|半年|前三季度|季度)')
# A "how / why" headline asks something about the trade. Words that only suggest a promotion or a company's
# money do not decide it: the article is read (news_judge). Events in VAGUE's absence still decide.
HOWTO = re.compile(r'如何|怎么|怎样|为什么|为何')
VAGUE = re.compile(r'打造|助力|助推|赋能|绽放|标杆|诠释|匠心|重磅|版图|传奇|携手|营收|财务|估值|上市|挂牌|收购|并购|融资')
# booking demand told without the word hotel
DEMAND = re.compile(r'预订量|预订热度|订单量')

# 2. About running a hotel.
BRANDS = '华住|锦江|首旅|如家|汉庭|亚朵|东呈|尚美|君亭|开元|万豪|希尔顿|洲际|雅高|凯悦|香格里拉|温德姆|OYO'
LODGING = re.compile('酒店|酒管|住宿|饭店业|民宿|宾馆|客房|房型|房价|订房|入住|单房|间夜|房晚|住客|住店|旅宿|酒旅|RevPAR|' + BRANDS, re.I)
PLATFORM = re.compile(r'携程|美团|飞猪|同程|爱彼迎|缤客|途家|去哪儿|Airbnb|Booking|Agoda|OTA', re.I)
MERCHANT = re.compile(r'商家|商户|佣金|抽成|扣点|流量|排名|规则|监管|处罚|罚单|反垄断|立案|约谈|二选一|价格管控|展示|下架|上架|房源|退改|取消政策')
TRANSPORT = re.compile(r'机票|购票|火车|高铁|航班|机场|民航|租车|打车|自驾|门票|景区|景点')
AI = re.compile(r'(?<![A-Za-z])AI(?![A-Za-z])|AIGC|人工智能|大模型|智能体|机器人|ChatGPT|DeepSeek|豆包|千问')
KNOWHOW = re.compile(r'如何|怎么|怎样|为什么|案例|解析|复盘|实践|经营|运营|收益|定价|营销|服务|体验|点评|口碑|成本|能耗|用工|人效|效率|管理|场景|方法|逻辑|模型')


def refused(title):
    """Why a headline may never be listed; '' when nothing forbids it."""
    said = VAGUE.sub('', title) if HOWTO.search(title) else title
    for reason, words in EXCLUDE:
        if words.search(said):
            return reason
    if LAUNCH.search(title) and not LAUNCH_OK.search(title):
        return '企业产品发布'
    if SUBSIDIARY.search(title):
        return '股权财务'
    return ''


def level(title):
    """1 hotel AI, 2 know-how and cases, 3 other hotel and market news; 0 not worth reading.

    This is only the first sieve: whatever it lets through is read in full by a model before it is listed."""
    if refused(title):
        return 0
    hotel = bool(LODGING.search(title))
    if not hotel and not (PLATFORM.search(title) and MERCHANT.search(title)) and not DEMAND.search(title):
        return 0
    if PLATFORM.search(title) and TRANSPORT.search(title) and not re.search('酒店|住宿|民宿|客房|房', title):
        return 0
    if AI.search(title):
        return 1 if hotel else 0
    if KNOWHOW.search(title):
        return 2
    return 3


def acceptable(title, source=None):
    spec = SOURCES.get(source, {})
    if not 8 <= len(title) <= 70 or re.search(r'[<>]|[\x00-\x1f]|https?://', title):
        return False
    found = level(title)
    # a column: signed by name, or plainly about the trade; a single hotel's portrait is neither
    if spec.get('column') and not (re.match(r'[\u4e00-\u9fff]{2,4}[：:]', title) or found in (1, 2) or '酒店业' in title):
        return False
    if spec.get('report') and not re.search('酒店|住宿|民宿', title):
        return False
    if spec.get('ai_only'):
        return found == 1 or found > 0 and '智能' in title
    return found > 0


# 3. The article itself. Read to decide, never stored.
BODY = [('www.meadin.com', r'class="article js-article[^"]*"[^>]*>', r'随时GET|下载迈点APP|分享到|相关推荐'),
        ('www.pinchain.com', r'class="article-content"[^>]*>', r'class="article-(?:footer|tags|nav)|转载请注明'),
        ('www.btiii.com', r'class="article-content[^"]*"[^>]*>', r'相关文章|</article>|<footer')]
DISCLOSURE = re.compile(r'(本文|本稿|本内容)(为|系).{0,10}(广告|推广|供稿|投稿|企业)|【广告】|（广告）|商业推广|企业供稿|本文由[^。]{2,20}供稿|品牌供稿')
SELLING = re.compile(r'(招商|加盟|订购|合作|服务|咨询)热线|扫码(咨询|下单|领取|报名|购买)|联系电话|欢迎(来电|垂询|洽谈)|立即(咨询|购买|预约|下单)|限时(优惠|特惠)')
PUFFERY = re.compile(r'赋能|匠心|打造|携手|重磅|一站式|全链路|行业领先|领先的|引领|标杆|首创|开创|深度融合|生态圈|焕新|臻选|解决方案|服务商')
# A maker presenting its new product, however the headline is worded.
LAUNCHING = re.compile(r'发布\s*了?\s*(全新|新一代|首款|首个|首台)')
SELF = re.compile(r'该公司|公司表示|本公司|创始人[^。]{0,6}表示|负责人表示|公司相关人士')
# operating figures: what a real case study or market piece has and an advertisement lacks
FIGURES = re.compile(r'(出租率|入住率|房价|RevPAR|GOP|营收|收入|坪效|人房比|间夜)[^。；]{0,12}?\d')
COMPANY = re.compile(BRANDS + '|' + r'[\u4e00-\u9fff]{2,4}(?=酒管|酒店集团|科技公司|系统服务商)')


def body_text(url, raw):
    host = urlsplit(url).hostname
    for name, start, end in BODY:
        if name != host:
            continue
        page = raw.decode('utf-8', 'replace')
        found = re.search(start, page)
        if not found:
            return ''
        part = page[found.end():]
        stop = re.search(end, part)
        part = part[:stop.start()] if stop else part[:30000]
        part = re.sub(r'<(script|style)\b.*?</\1>', ' ', part, flags=re.S)
        return clean(re.sub(r'<[^>]+>', ' ', part))
    return ''


def soft(text):
    """Why an article reads as advertising; '' when nothing shows it."""
    if len(text) < 200:
        return '正文读不到'
    if DISCLOSURE.search(text):
        return '标明是供稿或推广'
    if SELLING.search(text):
        return '带招揽联系方式'
    if LAUNCHING.search(text):
        return '企业产品发布'
    per = 1000 / len(text)
    puff = len(PUFFERY.findall(text))
    if puff >= 6 and puff * per >= 2 and len(FIGURES.findall(text)) < 5:
        return '宣传用语密集'
    if len(SELF.findall(text)) >= 4 and len(SELF.findall(text)) * per >= 1:
        return '以一家公司自述为主'
    names = [n for n in COMPANY.findall(text)]
    if names:
        top = max(set(names), key=names.count)
        if names.count(top) >= 8 and names.count(top) * per >= 3 and puff >= 3:
            return '围绕一家公司的宣传'
    return ''


# 4. The same story twice. Deliberately conservative: two headlines are one story only when they say the same
# thing token for token, apart from spelling-level variants. Comparisons and hedges (超过, 约, over, nearly),
# currencies, 同比/环比 and status (已, 将, 正式) are facts and are kept: listing a story twice is better
# than losing one.
SYNONYMS = (
    (r'上涨|上升|提升|攀升|增加', '增长'), (r'下滑|下跌|回落|减少', '下降'), (r'预定', '预订'),
    (r'q1|第?一季度', '一季度'), (r'q2|第?二季度', '二季度'), (r'q3|第?三季度', '三季度'), (r'q4|第?四季度', '四季度'),
    (r'\b(rose|rises|rise|grew|grows|climbed|climbs|increased|increases)\b', 'up'),
    (r'\b(fell|falls|dropped|drops|declined|declines|decreased|decreases)\b', 'down'),
    (r'\b(per ?cent|pct)\b', '%'),
)
FILLER = re.compile(r'^(快讯|最新)[:|｜丨]|的|了|\b(a|an|the)\b')  # carries no fact
# figures, Chinese characters, words of any alphabet, and the signs that change what a figure means
TOKEN = re.compile(r'\d+(?:\.\d+)?|[\u4e00-\u9fff]|[^\W\d_\u4e00-\u9fff]+|[%‰$€£¥₩₹฿₫₱₽₺₪<>≥≤≈~±+]'
                   r'|(?<![^\W\d_])[-−](?=\d)')
SAME_STORY_DAYS = 5  # shorter than a week, so a weekly column with a fixed headline is not swallowed


def plain(title):
    text = unicodedata.normalize('NFKC', title).casefold()
    for pattern, word in SYNONYMS:
        text = re.sub(pattern, word, text)
    return TOKEN.findall(FILLER.sub(' ', text))


def text_key(body):
    """The same article reprinted under another headline has the same opening text."""
    words = re.sub(r'[\W_]', '', unicodedata.normalize('NFKC', body))[:300]
    return hashlib.sha256(words.encode('utf-8')).hexdigest()[:20] if len(words) >= 100 else ''


def same_story(one, two):
    return plain(one) == plain(two)


def reported(record, rows):
    """A story already listed, whichever source it came from."""
    day = datetime.fromisoformat(record['published_at']).date()
    return any(r['kind'] == 'news'
               and abs((datetime.fromisoformat(r['published_at']).date() - day).days) <= SAME_STORY_DAYS
               and same_story(r['title'], record['title']) for r in rows)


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
        rows.append(((item.findtext('link') or '').strip(), clean(item.findtext('title') or ''), date.astimezone(BEIJING),
                     tuple(clean(c.text or '') for c in item.findall('category'))))
    return rows


PARSERS = {'meadin': meadin_rows, 'meadin-zl': meadin_rows, 'meadin-gyl': meadin_rows, 'meadin-report': meadin_rows,
           'pinchain': feed_rows, 'jinlv': feed_rows}


def extract(source, raw, now, rejected=None):
    """Headlines that pass the headline gates, best first."""
    if len(raw) > 4_000_000:
        raise ValueError('Response too large')
    spec, out, seen = SOURCES[source], [], set()
    for row in PARSERS[source](raw):
        url, title, date = row[:3]
        if url in seen or url in BLOCKED or date > now or now - date > spec.get('max_age', MAX_AGE):
            continue
        seen.add(url)
        allowed = spec.get('categories')
        if allowed and not set(row[3] if len(row) > 3 else ()) & set(allowed):
            continue
        try:
            record = candidate(source, url, title, date.isoformat())
            validate(record, now)
        except (ValueError, TypeError):
            if rejected is not None:
                rejected.append((title, refused(title) or '与酒店经营无关'))
            continue
        out.append(record)
    out.sort(key=lambda r: r['published_at'], reverse=True)
    return sorted(out, key=lambda r: level(r['title']))  # AI first, so limits never cut it


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


def byline(raw):
    """Publisher and writer shown before the date on a Meadin article; '' when the page has none."""
    found = re.search(r'class="author-time">(.{0,600}?)\d{4}-\d\d-\d\d \d\d:\d\d', raw.decode('utf-8', 'replace'), re.S)
    parts = clean(re.sub(r'<[^>]+>', ' ', found[1])).split('·') if found else []
    return '·'.join(p.strip() for p in parts if p.strip())


def approved_url(url):
    pages = {s[k] for s in SOURCES.values() for k in ('page', 'robots')}
    pages.update(u for s in SOURCES.values() for u in s.get('more', ()))
    return url in pages or any(s['link'].fullmatch(url) for s in SOURCES.values())


def get(url, limit=4_000_000, timeout=TIMEOUT):
    """One request to an approved address, without redirects; a network hiccup is retried once."""
    if not approved_url(url):
        raise ValueError('Unapproved fetch URL')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    for attempt in (1, 2):
        try:
            with opener.open(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=timeout) as response:
                raw = response.read(limit + 1)
                if response.status != 200 or len(raw) > limit:
                    raise ValueError('Response cap or status')
                return raw
        except urllib.error.HTTPError:
            raise  # refused or missing: not retried
        except OSError:
            if attempt == 2:
                raise
            time.sleep(PAUSE)


class Polite:
    """Every address is checked against its site's robots rules before it is asked for."""

    def __init__(self, fetch=get, sleep=time.sleep, clock=time.monotonic, seconds=TOTAL_SECONDS):
        self.fetch, self.sleep, self.clock = fetch, sleep, clock
        self.deadline = clock() + seconds
        self.rules, self.asked, self.limited = {}, False, set()

    def request(self, url):
        if self.clock() >= self.deadline:
            raise TimeoutError('time budget used up')
        host = urlsplit(url).hostname
        if host in self.limited:
            raise OSError('rate limited by %s: not asked again in this run' % host)
        if self.asked:
            self.sleep(PAUSE)
        self.asked = True
        try:
            return self.fetch(url)
        except urllib.error.HTTPError as error:
            if error.code == 429:
                self.limited.add(host)
            raise

    def __call__(self, url):
        host = urlsplit(url).hostname
        if host not in self.rules:
            parser = urllib.robotparser.RobotFileParser()
            parser.parse(self.request('https://%s/robots.txt' % host).decode('utf-8', 'replace').splitlines())
            self.rules[host] = parser
        if not self.rules[host].can_fetch(AGENT, url):
            raise ValueError('Robots deny: ' + urlsplit(url).path)
        return self.request(url)


def trouble(error):
    """A site saying no is not the same as a fault."""
    said_no = getattr(error, 'code', None) in (401, 403, 429) or re.search(r'Robots deny|disallows|refused: HTTP 4|rate limit', str(error), re.I)
    return '%s：%s' % ('网站拒绝' if said_no else '读取故障', str(error)[:60])


def vetted(source, records, web, rejected=None, problems=None, tally=None, texts=None):
    """Open each article: publisher's own desk where that is required, and no advertising."""
    spec = SOURCES[source]
    wanted, prefix = spec.get('editorial'), spec.get('editorial_prefix')
    problems = [] if problems is None else problems  # what stopped us judging; empty on a healthy read
    kept, read, failed, unreadable, judged, gone, fetched = [], 0, 0, 0, 0, 0, 0
    batch = records[:READS]
    for position, record in enumerate(batch):
        try:
            raw = web(record['source_url'])
        except TimeoutError:
            problems.append('时间用完：%d 条没读到' % (len(batch) - position))
            break
        except (OSError, ValueError) as error:
            failed += 1
            if getattr(error, 'code', None) in (404, 410):
                gone += 1  # withdrawn by the publisher: not our failure unless nothing else can be read
            else:
                problems.append(trouble(error))
            if rejected is not None:
                rejected.append((record['title'], '打不开或 robots 不允许：%s' % str(error)[:60]))
            continue
        fetched += 1
        why = ''
        body = body_text(record['source_url'], raw)
        if texts is not None:
            texts[record['source_url']] = body  # for the reading step; never stored
        author = byline(raw) if wanted or prefix else ''
        if (wanted or prefix) and not author:
            why = '读不到署名'
        elif wanted or prefix:
            read += 1
            if not (author.startswith(prefix) if prefix else author in wanted):
                why = '不是本站编辑部稿件'
        why = why or soft(body)
        unreadable += why == '正文读不到'
        if why in ('正文读不到', '读不到署名'):
            problems.append(why)
        else:
            judged += 1
        if why:
            if rejected is not None:
                rejected.append((record['title'], why))
        else:
            kept.append(record)
    if tally is not None:
        tally.update(candidates=len(batch), judged=judged, failed=failed, unread=len(batch) - fetched - failed)
    if (wanted or prefix) and fetched and not read:
        raise ValueError('No byline found on any article: page format changed')
    if unreadable >= 3 and unreadable == fetched:
        raise ValueError('No article text found: page format changed')
    if batch and not judged:
        raise ValueError('No article could be checked: %s' % (problems[-1] if problems else 'all %d gone' % gone))
    return kept


def live(source, known=(), now=None, web=None, rejected=None, problems=None, tally=None, texts=None):
    now = now or datetime.now(timezone.utc)
    spec, web = SOURCES[source], web or Polite()
    problems = [] if problems is None else problems
    raw = web(spec['page'])
    found = extract(source, raw, now, rejected)
    for url in spec.get('more', ()):
        try:
            page = web(url)
            dates = [row[2] for row in PARSERS[source](page)]
            found += [r for r in extract(source, page, now, rejected) if r['id'] not in {f['id'] for f in found}]
        except (OSError, ValueError, ET.ParseError) as error:
            problems.append('分页' + trouble(error))
            break  # keep what the earlier pages gave
        if not dates or max(dates) < now - LOOKBACK:
            break  # everything from here on is older than what a missed run could have left behind
    fresh = [r for r in found if r['source_url'] not in known]  # stored ones are not reopened
    return vetted(source, fresh, web, rejected, problems, tally, texts), hashlib.sha256(raw).hexdigest()


def collect(known=(), now=None, web=None):
    """All sources in turn; one that fails or is slow never stops the others."""
    web = web or Polite()
    end, out = web.clock() + TOTAL_SECONDS, {}
    for source in SOURCES:
        if not source_rights.may_add(source):
            out[source] = source_rights.paused(source)
            continue
        rejected, problems, tally, texts = [], [], {}, {}
        web.deadline = min(end, web.clock() + SOURCE_SECONDS)
        try:
            records, sha = live(source, known, now, web, rejected, problems, tally, texts)
            out[source] = {'records': records, 'sha': sha, 'rejected': rejected, 'problems': problems, 'tally': tally,
                           'texts': texts}
        except Exception as error:
            out[source] = {'error': type(error).__name__ + ': ' + str(error)[:150], 'rejected': rejected, 'tally': tally}
    return out


def merge(existing, incoming, now=None, keys=None):
    now = now or datetime.now(timezone.utc)
    rows = list(existing)
    ids = {r['id'] for r in rows}
    urls = {fingerprint(r) for r in rows}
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
        opening = (keys or {}).get(r['id'])
        if r['id'] in ids or fingerprint(r) in urls or reported(r, rows):
            continue
        if opening and any(x.get('text_key') == opening for x in rows):
            continue  # this article is already listed, under this or another headline
        key = (r['source_id'], r['published_at'][:10])
        if taken.get(key, 0) >= PER_DAY:
            continue
        rows.append({**r, 'status': 'published', 'public_approved': True, 'approval_basis': APPROVAL,
                     **({'text_key': opening} if opening else {})})
        ids.add(r['id'])
        urls.add(fingerprint(r))
        taken[key] = taken.get(key, 0) + 1
        added += 1
    return rows, 'added' if added else 'unchanged'
