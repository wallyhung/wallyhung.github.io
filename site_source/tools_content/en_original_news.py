"""English trade news for the Chinese list: the original headline, its date and a link to the publisher.

No translation is made: the cloud has no free translation that can be trusted with direction, numbers and
names (GitHub Models was retired on 30 July 2026), so the headline stays as published, marked as English,
under a Chinese theme. Read every third day (Beijing date).

Hotel Technology News: its terms welcome links to public articles.
Hospitality Net: terms 6.6 permit search-like services to index and cite with the source named and linked,
robots rules respected, no bulk copying.

Refused: company announcements and supplier articles (the publisher's own labels), personnel, funding,
deals, awards, launches and partnerships, and articles that sell their author's product.
"""
import hashlib, html, os, re, time, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import cn_media_news as cn
from content_support import validate, fingerprint, title_key

APPROVAL = 'automatic_english_original_headline_v1'
EVERY_DAYS = 3
MAX_AGE = timedelta(days=14)
PER_RUN = 4       # per publisher
READS = 10        # article pages opened per publisher, at most
SECONDS = 45      # per publisher
SUMMARY = '英文原文报道。'
_HTN = 'https://hoteltechnologynews.com/feed/'

SOURCES = {
    'htn': {
        'name': 'Hotel Technology News',
        'feeds': (_HTN, _HTN + '?paged=2', _HTN + '?paged=3'),
        'robots': 'https://hoteltechnologynews.com/robots.txt',
        'rights': 'https://hoteltechnologynews.com/terms-of-use/',
        'link': re.compile(r'https://hoteltechnologynews\.com/20\d\d/\d\d/(?P<slug>[a-z0-9-]+)/'),
        # the publisher's own categories
        'sections': frozenset(('Market Research', 'Viewpoints', 'Hotel Technology News')),
        'vendor': frozenset(('Announcement', 'Solution Provider News')),
    },
    'hnet': {
        'name': 'Hospitality Net',
        'feeds': ('https://www.hospitalitynet.org/rss/news.xml',),
        'robots': 'https://www.hospitalitynet.org/robots.txt',
        'rights': 'https://www.hospitalitynet.org/terms-conditions',
        # opinion and editorial only: its news and case-study sections carry company releases
        'link': re.compile(r'https://www\.hospitalitynet\.org/(?:opinion|editorial)/(?P<slug>\d+(?:/[a-z0-9-]+)?)(?:\.html)?'),
        'read_article': True,
    },
}

REFUSED = re.compile(
    r"\b(appoint\w*|names?|named|hires?|hiring|promot(?:es|ed|ion|ions)|joins?|rais(?:es|ed)|funding|series [a-e]|invest(?:s|ed|ment|or|ors)?"
    r"|acqui\w+|merger|merges|ipo|stake|awards?|wins?|winner|finalist|partners?|partners?hips?|join(?:s|ing)? forces|teams? up|collaborat\w+"
    r"|launch\w*|unveil\w*|announc\w+|introduc\w+|debuts?|selects?|chooses|deploys|implements|completes|opens?|opening|sponsored|webinar"
    r"|register|free trial|christmas)\b", re.I)
HOTEL = re.compile(r'hotel|hospitality|lodging|resort|guest|RevPAR|\bOTAs?\b|booking', re.I)
SELLS = re.compile(r'book a demo|request a demo|schedule a demo|contact us (?:at|today)|for more information,? (?:visit|contact)'
                   r'|sign up for (?:a )?(?:demo|trial)|\bour (?:platform|solution|product|software|customers|clients)\b', re.I)
SUPPLIER_AUTHOR = re.compile(r'\bSupplier\b.{0,900}?Visit Website', re.S)
THEMES = (  # first match wins
    ('AI与酒店技术', r'\b(AI|A\.I\.|artificial intelligence|agentic|agents?|ChatGPT|robot\w*|automation)\b'),
    ('定价与收益管理', r'\b(revenue|RevPAR|pricing|prices?|rates?|profit)\b'),
    ('OTA与渠道分销', r'\b(OTAs?|distribution|bookings?|direct|metasearch|channels?|reservations?)\b'),
    ('销售与营销', r'\b(marketing|sales|loyalty|search|visibility|upsell\w*|commercial|email|reviews?|SEO)\b'),
    ('市场需求与经营数据', r'\b(demand|occupancy|forecast\w*|travelers?|survey|report|research)\b'),
    ('成本与经营效率', r'\b(costs?|labou?r|staff\w*|operations?|operational|efficiency|housekeeping|maintenance|productivity|security|safety)\b'),
)


def due(now):
    if os.environ.get('OH_FORCE_ENGLISH') == '1':  # test runs only
        return True
    return now.astimezone(cn.BEIJING).date().toordinal() % EVERY_DAYS == 0


def refused(source, title, categories=(), text=''):
    """Why an item may not be listed; '' when nothing forbids it."""
    spec = SOURCES[source]
    if set(categories) & spec.get('vendor', frozenset()):
        return 'vendor announcement'
    if spec.get('sections') and categories and not set(categories) & spec['sections']:
        return 'not an editorial section'
    if REFUSED.search(title):
        return 'personnel, deal, award, launch or promotion'
    if not HOTEL.search(title + ' ' + text[:600]):
        return 'not about hotels'
    if SELLS.search(text) or SUPPLIER_AUTHOR.search(text):
        return 'supplier article or sales pitch'
    return ''


def theme_of(title):
    return next((theme for theme, words in THEMES if re.search(words, title, re.I)), None)


def candidate(source, url, title, published):
    spec = SOURCES[source]
    found = spec['link'].fullmatch(url)
    if not found:
        raise ValueError('Unapproved article URL')
    if not 12 <= len(title) <= 160 or re.search(r'[<>]|[\x00-\x1f]|https?://', title) or REFUSED.search(title):
        raise ValueError('Headline not accepted')
    day = datetime.fromisoformat(published).astimezone(cn.BEIJING).date().isoformat()
    theme = theme_of(title)
    slug = found['slug'].replace('/', '-')
    record = dict(
        id=('%s-%s-%s' % (source, day, slug[:60]))[:80].rstrip('-'), kind='news', title=title, summary=SUMMARY,
        card_summary=SUMMARY, impact=cn.IMPACT, source_name=spec['name'], source_url=url,
        category=theme or '行业动态', published_at=published, original_date_type='publisher_datetime',
        status='sample', public_approved=False, source_verified=True, source_id=source + '_original',
        rights_url=spec['rights'], language='en', facts={'headline': title, 'publication': published, 'source': source})
    if theme:
        record['theme'] = theme
    else:
        record['theme_unclassified'] = True
        record['theme_unclassified_reason'] = '英文标题里没有可靠的主题关键词；保留在「全部」。'
    return record


def plain_text(markup):
    markup = re.sub(r'<(script|style)\b.*?</\1>', ' ', markup, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', markup))).strip()


def article_text(raw):
    found = re.search(r'<article[^>]*>(.*?)</article>', raw.decode('utf-8', 'replace'), re.S)
    return plain_text(found[1]) if found else ''


def rows_of(raw):
    if len(raw) > 4_000_000 or re.search(br'<!ENTITY', raw, re.I):
        raise ValueError('Response too large or XML declaration')
    items = ET.fromstring(raw.lstrip(b'\xef\xbb\xbf \t\r\n')).findall('./channel/item')
    if not items:
        raise ValueError('No feed items or feed format changed')
    for item in items:
        try:
            date = parsedate_to_datetime(item.findtext('pubDate') or '').astimezone(cn.BEIJING)
        except (ValueError, TypeError):
            continue
        yield ((item.findtext('link') or '').strip(),
               re.sub(r'\s+', ' ', html.unescape(item.findtext('title') or '')).strip(), date,
               tuple((c.text or '').strip() for c in item.findall('category')),
               plain_text(item.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or ''))


def approved_url(url):
    return any(url == s['robots'] or url in s['feeds'] or s.get('read_article') and s['link'].fullmatch(url)
               for s in SOURCES.values())


def get(url):
    if not approved_url(url):
        raise ValueError('Unapproved fetch URL')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), cn.NoRedirect())
    for attempt in (1, 2):
        try:
            with opener.open(urllib.request.Request(url, headers={'User-Agent': cn.AGENT}), timeout=cn.TIMEOUT) as response:
                raw = response.read(4_000_001)
                if response.status != 200 or len(raw) > 4_000_000:
                    raise ValueError('Response cap or status')
                return raw
        except urllib.error.HTTPError:
            raise
        except OSError:
            if attempt == 2:
                raise
            time.sleep(cn.PAUSE)


def live_one(source, known, now, web, rejected):
    """The publisher's PER_RUN places go to its newest acceptable items, AI first. An item already listed
    keeps its place, so running again adds nothing instead of reaching further back."""
    spec = SOURCES[source]
    found, seen, digest = [], set(), hashlib.sha256()
    for number, feed in enumerate(spec['feeds']):
        try:
            raw = web(feed)
            rows = list(rows_of(raw))
        except (OSError, ValueError, ET.ParseError):
            if not number:
                raise
            break  # keep what the first page gave
        digest.update(raw)
        for url, title, date, categories, text in rows:
            url = url.split('?')[0]
            if url in seen or date > now or now - date > MAX_AGE or not spec['link'].fullmatch(url):
                continue
            seen.add(url)
            why = refused(source, title, categories, text)
            if why and url not in known:
                rejected.append((title, why))
            else:
                found.append((url, title, date, categories))
    found.sort(key=lambda row: row[2], reverse=True)
    found.sort(key=lambda row: theme_of(row[1]) != 'AI与酒店技术')
    out, places, reads = [], PER_RUN, 0
    for url, title, date, categories in found:
        if not places:
            break
        if url in known:
            places -= 1
            continue
        why = ''
        if spec.get('read_article'):
            if reads >= READS:
                break
            reads += 1
            try:
                body = article_text(web(url))
                why = 'article text not found' if len(body) < 400 else refused(source, title, categories, body)
            except (OSError, ValueError) as error:
                why = 'article not readable: %s' % str(error)[:60]
        if not why:
            try:
                record = candidate(source, url, title, date.isoformat())
                validate(record, now)
                out.append(record)
                places -= 1
                continue
            except (ValueError, TypeError) as error:
                why = str(error)
        rejected.append((title, why))
    return out, digest.hexdigest()


def collect(known=(), now=None, web=None):
    """Both publishers; one that fails or is slow never stops the other."""
    now = now or datetime.now(timezone.utc)
    web = web or cn.Polite(fetch=get, seconds=SECONDS * len(SOURCES))
    end, out = web.clock() + SECONDS * len(SOURCES), {}
    for source in SOURCES:
        rejected = []
        web.deadline = min(end, web.clock() + SECONDS)
        try:
            records, sha = live_one(source, known, now, web, rejected)
            out[source] = {'records': records, 'sha': sha, 'rejected': rejected}
        except Exception as error:
            out[source] = {'error': type(error).__name__ + ': ' + str(error)[:150], 'rejected': rejected}
    return out


def merge(existing, incoming, now=None):
    now = now or datetime.now(timezone.utc)
    rows = list(existing)
    ids = {r['id'] for r in rows}
    urls = {fingerprint(r) for r in rows}
    titles = {title_key(r['title']) for r in rows if r['kind'] == 'news'}
    added = 0
    for r in incoming:
        source = r['facts']['source']
        if r != candidate(source, r['source_url'], r['facts']['headline'], r['facts']['publication']):
            raise ValueError('Candidate mismatch')
        validate(r, now)
        if now - datetime.fromisoformat(r['published_at']) > MAX_AGE:
            continue
        if r['id'] in ids or fingerprint(r) in urls or title_key(r['title']) in titles or cn.reported(r, rows):
            continue
        rows.append({**r, 'status': 'published', 'public_approved': True, 'approval_basis': APPROVAL})
        ids.add(r['id'])
        urls.add(fingerprint(r))
        titles.add(title_key(r['title']))
        added += 1
    return rows, 'added' if added else 'unchanged'
