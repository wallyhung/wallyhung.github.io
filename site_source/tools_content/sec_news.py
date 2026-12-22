"""Results announcements of listed hotel and booking companies, from the US SEC's EDGAR system.

SEC: EDGAR public filing content is free to access and reuse; automated requests must declare a
User-Agent and stay under 10 per second. Only the fact that a results announcement was filed is
published, with a link: no figures are extracted, so nothing needs translating or interpreting.
US filers: form 8-K item 2.02 (results of operations). Foreign filers (H World, Atour): form 6-K whose
first exhibit is headed as quarterly results or preliminary quarterly operating results and states
amounts. Cancellations, postponements, date notices, corrections and anything unrecognised are skipped.
"""
import hashlib, html, json, re, time, urllib.request
from datetime import datetime, timezone, timedelta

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
# A release of results opens "<company> Reports/Announces <quarter> ... Results". Only the words below may
# stand between the verb and "Results", so a cancellation, postponement, date notice, correction or any
# wording not foreseen simply does not match and nothing is published.
_Q = r'(?P<q>first|second|third|fourth) quarter'
_ALSO = r'(?:,? and (?:full[- ]year|interim|half[- ]year|first half|second half|nine months|fiscal year))?'
_YEAR = r'(?:(?: of| for)? (?:fiscal )?20\d\d)?'
_KIND = r'(?:(?: preliminary| unaudited| financial| operating))*'
HEADLINE = re.compile(
    r'(?<!\bto )(?<!\bwill )\b(?:announces|reports|announced|reported) (?:its )?(?:(?:preliminary|unaudited) )*'
    r'(?:' + _Q + _ALSO + _YEAR + _ALSO + _YEAR + _KIND + r' results'
    r'|(?:operating )?results(?: for hotel operations)? (?:in|for|of) the (?P<q2>first|second|third|fourth) quarter'
    + _YEAR + r')\b', re.I)
CHANGED = re.compile(r'\b(cancel\w*|postpone\w*|delay\w*|reschedul\w*|revis\w+|restat\w+|correct\w*|amend\w*|withdr[ae]w\w*|'
                     r'supplement\w*|re-?issu\w*|clarif\w+)\b', re.I)
SCHEDULING = re.compile(r'\b(?:(?:to|will) (?:report|announce|release)|announces? (?:the )?(?:date|timing)|(?:earnings|results) (?:release|announcement|call) date)\b', re.I)
# "... Results Conference Call" announces an event, not the results
EVENT_AFTER = re.compile(r'\W*(?:conference|earnings call|call\b|webcast|briefing|release date|announcement date|date\b)', re.I)
FIGURE = re.compile(r'(?:RMB|US\$|\$)\s?\d')  # an actual release states amounts; a notice does not
RECENT = 60  # newest filings looked at per company
QUARTER_WORD = re.compile(r'\b(first|second|third|fourth) quarter\b', re.I)
SUBMISSIONS = 'https://data.sec.gov/submissions/CIK%010d.json'
ARCHIVE = 'https://www.sec.gov/Archives/edgar/data/%d/%s/'
ALLOWED = re.compile(r'https://(data\.sec\.gov/submissions/CIK\d{10}\.json|www\.sec\.gov/Archives/edgar/data/\d+/\d{18}/[A-Za-z0-9_.\-]+)\Z')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


def get(url, limit=6_000_000):
    if not ALLOWED.match(url):
        raise ValueError('Unapproved URL')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=20) as res:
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


def results_headline(document):
    """(quarter word, year or None, preliminary) when the exhibit is an actual quarterly results release.

    None for anything else: notices, cancellations, postponements, corrections, revised releases,
    unfamiliar wording, or a document that states no amounts.
    """
    text = re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', document)
    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', text)).split())
    top = text[:700]
    m = HEADLINE.search(top)
    if not m or SCHEDULING.search(top[:max(250, m.end())]) or CHANGED.search(top[:m.end() + 80]) \
            or EVENT_AFTER.match(top, m.end()):
        return None
    if len(FIGURE.findall(text[:40_000])) < 3:
        return None
    quarter = m['q'] or m['q2']
    year = re.search(r'\b20\d\d\b', m[0])
    return quarter.lower(), year and year[0], bool(re.search(r'preliminary|operating results|hotel operations', m[0], re.I))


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


def live(existing, now=None, fetch=get, budget=BUDGET, clock=time.monotonic):
    now = now or datetime.now(timezone.utc)
    urls = {r.get('source_url') for r in existing}
    records, failed, digest = [], [], hashlib.sha256()
    start = clock()
    for cik, (_, name, form) in COMPANIES.items():
        if clock() - start > budget:
            failed.append({'company': name, 'reason': 'not read: time budget used'})
            continue
        try:
            raw = fetch(SUBMISSIONS % cik)
            digest.update(raw)
            for accession, accepted in filings(cik, json.loads(raw), now):
                url = ARCHIVE % (cik, accession.replace('-', '')) + accession + '-index.htm'
                if url in urls:
                    continue
                detail = None
                if form == '6-K':
                    base = ARCHIVE % (cik, accession.replace('-', ''))
                    exhibit = exhibit_name(json.loads(fetch(base + 'index.json')))
                    detail = exhibit and results_headline(fetch(base + exhibit).decode('utf-8', 'replace'))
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
