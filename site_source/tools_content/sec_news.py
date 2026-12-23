"""Results announcements of listed hotel and booking companies, from the US SEC's EDGAR system.

SEC: EDGAR public filing content is free to access and reuse; automated requests must declare a
User-Agent and stay under 10 per second. Only the fact that a results announcement was filed is
published, with a link: no figures are extracted, so nothing needs translating or interpreting.
US filers: form 8-K item 2.02 (results of operations). Foreign filers (H World, Atour): form 6-K whose
first exhibit is, block by block, the results release the company itself writes: the exhibit label and
investor contacts only, then a heading that is nothing but "<issuer> Reports <quarter> ... Financial
Results" (or H World's preliminary hotel operating results), then the facts of that same quarter.
The match is on the whole of each part, so anything else in or before the heading is simply not a
results release; a release the company words differently is not published either.

Run as a script, it reads one request on stdin and prints what it found: the daily update does that so
the whole collection can be killed when its time is up.
"""
import hashlib, html, json, re, sys, time, urllib.request
import urllib.error, urllib.robotparser
from urllib.parse import urlsplit
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from content_support import validate, fingerprint, title_key
from themes import strip_theme_fields
from trip_news import AGENT  # the site's declared SEC contact, already used by the Trip.com source

# CIK -> (word that must appear in the registrant name, Chinese name, form)
COMPANIES = {
    1483994: ('H World', '华住集团', '6-K'),
    1853717: ('Atour', '亚朵集团', '6-K'),
    1048286: ('MARRIOTT', '万豪国际', '8-K'),
    1585689: ('Hilton', '希尔顿集团', '8-K'),
    1468174: ('Hyatt', '凯悦酒店集团', '8-K'),
    1722684: ('Wyndham', '温德姆酒店集团', '8-K'),
    1046311: ('CHOICE', '精选国际酒店集团', '8-K'),
    1075531: ('Booking', 'Booking Holdings', '8-K'),
    1324424: ('Expedia', 'Expedia 集团', '8-K'),
    1559720: ('Airbnb', '爱彼迎', '8-K'),
}
SOURCE_ID = 'sec_results'
APPROVAL = 'automatic_sec_results_v1'
RIGHTS = 'https://www.sec.gov/about/webmaster-frequently-asked-questions'
MAX_AGE = timedelta(days=14)
BUDGET = 120  # seconds; companies not reached in time are read on a later day
QUARTER = {'first': '第一', 'second': '第二', 'third': '第三', 'fourth': '第四'}
QUARTER_END = {'first': (3, 31), 'second': (6, 30), 'third': (9, 30), 'fourth': (12, 31)}
MONTH = {3: 'March', 6: 'June', 9: 'September', 12: 'December'}
FILED_WITHIN = timedelta(days=150)  # a quarter's release is filed within a few months of its end
ISSUER = {1483994: 'H World Group Limited', 1853717: 'Atour Lifestyle Holdings Limited'}
BULLET = '[·•●▪]'
# The only lines a release carries above its heading.
PREAMBLE = re.compile(r'EX-99\.1 \d+ \S+\.htm(?: .{0,40})?|Exhibit 99\.1|Contact Information|(?:H World )?Investor Relations'
                      r'|Tel: ?\+?[\d ()+-]{6,30}|Email: ?\S+@\S+|https?://\S+', re.I)
_QUARTER = r'(?P<q>First|Second|Third|Fourth) Quarter(?: and (?:the )?(?:Full Year|Interim|Half Year))?'
HEADINGS = (  # (preliminary operating results?, the whole heading)
    (False, r'%s (?:Reports|Announces) ' + _QUARTER + r'(?: of)? (?P<y>20\d\d)(?: Unaudited)? Financial Results'),
    (True, r'%s Announces Preliminary(?: Operating)? Results for Hotel Operations in the ' + _QUARTER + r' of (?P<y>20\d\d)'),
)
BLOCK_TAG = re.compile(r'(?i)</?(?:p|div|br|tr|table|h[1-6]|li|ul|ol|center|body|head|hr)\b[^>]*>')
RECENT = 60  # newest filings looked at per company
SUBMISSIONS = 'https://data.sec.gov/submissions/CIK%010d.json'
ARCHIVE = 'https://www.sec.gov/Archives/edgar/data/%d/%s/'
ALLOWED = re.compile(r'https://((?:data|www)\.sec\.gov/robots\.txt|data\.sec\.gov/submissions/CIK\d{10}\.json|www\.sec\.gov/Archives/edgar/data/\d+/\d{18}/[A-Za-z0-9_.\-]+)\Z')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


class TimeUp(OSError):
    pass


def get(url, limit=6_000_000, timeout=20):
    if not ALLOWED.match(url):
        raise ValueError('Unapproved URL')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=timeout) as res:
        raw = res.read(limit + 1)
    time.sleep(0.3)
    if res.status != 200 or len(raw) > limit:
        raise ValueError('HTTP status or size')
    return raw


def filings(cik, data, now):
    """Fresh filings of the expected form for this company."""
    keyword, _, form = COMPANIES[cik]
    if int(data['cik']) != cik or keyword.lower() not in data['name'].lower():
        raise ValueError('Unexpected registrant')
    r = data['filings']['recent']
    out = []
    for i, f in enumerate(r['form'][:RECENT]):
        if f != form or (form == '8-K' and '2.02' not in r['items'][i].split(',')):
            continue
        accepted = datetime.fromisoformat(r['acceptanceDateTime'][i].replace('Z', '+00:00'))
        if not timedelta(0) <= now - accepted <= MAX_AGE:
            continue
        accession = r['accessionNumber'][i]
        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession):
            continue
        out.append((accession, accepted))
    return out[:6]


def blocks(document, limit=60):
    """The document's text, one entry per paragraph, heading or table row."""
    text = re.sub(r'(?is)<(script|style|title)\b.*?</\1>', ' ', document)
    text = BLOCK_TAG.sub('\n', re.sub(r'\s+', ' ', text))
    out = []
    for line in html.unescape(re.sub(r'<[^>]+>', '', text)).split('\n'):
        line = ' '.join(line.replace('\u200b', '').split())
        if not line:
            continue
        if out and re.fullmatch(BULLET, out[-1]):
            out[-1] += line  # a bullet laid out in its own cell
        elif len(out) < limit:
            out.append(line)
        else:
            break
    return out


def heading(rows, cik):
    """(match, preliminary, index of the block after it) for the release heading, else None."""
    for start, first in enumerate(rows):
        for size in (1, 2, 3):  # a long heading is set over several lines
            text = ' '.join(rows[start:start + size])
            for preliminary, pattern in HEADINGS:
                m = re.fullmatch(pattern % re.escape(ISSUER[cik]), text, re.I)
                if m:
                    return m, preliminary, start + size
        if not PREAMBLE.fullmatch(first):
            return None
    return None


def results_headline(document, cik, filed):
    """(quarter word, year, preliminary) when the exhibit is this company's quarterly results release.

    None for anything that cannot be shown to be one.
    """
    rows = blocks(document)
    found = heading(rows, cik)
    if not found or found[2] >= len(rows):
        return None
    m, preliminary, after = found
    quarter, year = m['q'].lower(), int(m['y'])
    month, day = QUARTER_END[quarter]
    if not timedelta(0) < filed - date(year, month, day) <= FILED_WITHIN:
        return None
    if preliminary:
        # The dateline paragraph says what is announced, for which quarter and to which day.
        facts = re.match(r'[^–—]{0,90}[–—-]{1,2} ?' + re.escape(ISSUER[cik])
                         + r' \(NASDAQ: HTHT\b.{0,200}?\btoday announced (?:its )?preliminary (?:operating )?results for '
                         + r'(?:its )?hotel operations in the ' + quarter + r' quarter\b.{0,80}?\bended '
                         + '%s %d, %d' % (MONTH[month], day, year), rows[after], re.I)
    else:
        # The bullet list opens straight under the heading and gives that quarter's revenue.
        facts = re.match(BULLET, rows[after]) and any(
            re.match(BULLET + r' ?(?:Net )?Revenues?\b', row, re.I)
            and re.search(r'\b%s quarter of %d\b' % (quarter, year), row, re.I)
            and re.search(r'\bRMB ?\d[\d,.]* ?(?:million|billion)\b', row)
            for row in rows[after:after + 12])
    return (quarter, str(year), preliminary) if facts else None


def build(cik, accession, when, detail):
    keyword, name, form = COMPANIES[cik]
    day = datetime.fromisoformat(when).strftime('%Y年%m月%d日').replace('年0', '年').replace('月0', '月')
    if form == '8-K':
        if detail is not None:
            raise ValueError('Unexpected detail')
        title = '%s发布业绩公告（%s提交美国证监会）' % (name, day)
        what = '8-K 文件第 2.02 项（经营业绩与财务状况）'
    else:
        quarter, year, preliminary = detail
        period = ('%s年' % year if year else '') + QUARTER[quarter] + '季度' + ('初步经营数据' if preliminary else '业绩')
        title = '%s公布%s' % (name, period)
        what = '6-K 文件'
    url = ARCHIVE % (cik, accession.replace('-', '')) + accession + '-index.htm'
    return dict(
        id='sec-' + hashlib.sha256(url.encode()).hexdigest()[:24], kind='news', title=title,
        summary='上市公司公告（%s向美国证监会提交的%s，提交日期%s）。本条只提示公告已发布，不摘录数字；具体数据与口径以原文为准。' % (name, what, day),
        card_summary='上市公司公告（美国证监会 EDGAR 披露文件）。',
        impact='可对照公告里的平均房价、入住率和门店数量变化，观察同档次品牌的经营走向；集团数据不等同于本地单店表现。',
        source_name='美国证监会 EDGAR（公司公告）', source_url=url, category='酒店经营数据', theme='市场需求与经营数据',
        published_at=when, original_date_type='sec_acceptance_datetime', status='sample', public_approved=False,
        source_verified=True, source_id=SOURCE_ID, rights_url=RIGHTS,
        facts={'cik': cik, 'accession': accession, 'publication': when, 'detail': list(detail) if detail else None})


def exhibit_name(index):
    names = [x['name'] for x in index['directory']['item']]
    for name in names:
        if re.search(r'ex[-_]?99[-_.d]?0?1\.htm', name, re.I):
            return name
    return None


def polite(fetch):
    """Check each site's robots rules before asking for a page; refuse when they cannot be read."""
    rules = {}

    def read(url):
        host = urlsplit(url).netloc
        if host not in rules:
            parser = urllib.robotparser.RobotFileParser()
            try:
                parser.parse(fetch('https://%s/robots.txt' % host).decode('utf-8', 'replace').splitlines())
            except urllib.error.HTTPError as error:
                if error.code not in (404, 410):
                    raise
                parser = None  # the site publishes no rules
            rules[host] = parser
        if rules[host] is not None and not rules[host].can_fetch(AGENT, url):
            raise ValueError('Robots deny')
        return fetch(url)

    return read


def live(existing, now=None, fetch=None, budget=BUDGET, clock=time.monotonic):
    now = now or datetime.now(timezone.utc)
    urls = {r.get('source_url') for r in existing}
    records, failed, digest = [], [], hashlib.sha256()
    deadline = clock() + budget
    if fetch is None:
        fetch = polite(lambda url: get(url, timeout=max(1, min(20, deadline - clock()))))

    def read(url):  # no request is started once the time is used
        if clock() >= deadline:
            raise TimeUp('not read: time budget used')
        return fetch(url)

    for cik, (_, name, form) in COMPANIES.items():
        try:
            raw = read(SUBMISSIONS % cik)
            digest.update(raw)
            for accession, accepted in filings(cik, json.loads(raw), now):
                url = ARCHIVE % (cik, accession.replace('-', '')) + accession + '-index.htm'
                if url in urls:
                    continue
                detail = None
                if form == '6-K':
                    base = ARCHIVE % (cik, accession.replace('-', ''))
                    exhibit = exhibit_name(json.loads(read(base + 'index.json')))
                    detail = exhibit and results_headline(read(base + exhibit).decode('utf-8', 'replace'), cik, accepted.date())
                    if not detail:
                        continue  # an ordinary 6-K (meeting notice, buyback, ...)
                record = build(cik, accession, accepted.isoformat(), detail)
                validate(record, now)
                records.append(record)
        except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
            failed.append({'company': name, 'reason': type(exc).__name__ + ': ' + str(exc)[:120]})
    if len(failed) == len(COMPANIES):
        raise OSError('No company could be read: ' + failed[0]['reason'])
    records.sort(key=lambda r: r['published_at'], reverse=True)
    return records, digest.hexdigest(), {'announcements': len(records), 'companies_failed': failed}


def merge(existing, incoming, now=None):
    now = now or datetime.now(timezone.utc)
    rows = list(existing)
    ids = {r['id'] for r in rows}
    urls = {fingerprint(r) for r in rows}
    titles = {title_key(r['title']) for r in rows if r['kind'] == 'news'}
    added = 0
    for r in incoming:
        f = r['facts']
        detail = tuple(f['detail']) if f['detail'] else None
        if strip_theme_fields(r) != strip_theme_fields(build(f['cik'], f['accession'], f['publication'], detail)) or r.get('theme') != '市场需求与经营数据':
            raise ValueError('Candidate mismatch')
        validate(r, now)
        if not timedelta(0) <= now - datetime.fromisoformat(r['published_at']) <= MAX_AGE:
            continue
        if r['id'] in ids or fingerprint(r) in urls or title_key(r['title']) in titles:
            continue
        rows.append({**r, 'status': 'published', 'public_approved': True, 'approval_basis': APPROVAL})
        ids.add(r['id'])
        urls.add(fingerprint(r))
        titles.add(title_key(r['title']))
        added += 1
    return rows, 'added' if added else 'unchanged'


def main():
    request = json.loads(sys.stdin.read())
    seconds = request['seconds']
    # Stop on its own a little before the caller would kill it, so what was found is kept.
    records, sha, report = live([{'source_url': u} for u in request['urls']], budget=max(1, seconds - min(15, seconds / 4)))
    sys.stdout.write(json.dumps({'records': records, 'sha': sha, 'report': report}))


if __name__ == '__main__':
    import robots_gate
    robots_gate.install()  # a rate limit or refusal stops further requests here too
    main()
