"""Offline tests for the SEC results-announcement source."""
import json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / 'tools_content')]
import sec_news

done = 0


def ok(value, label):
    global done
    if not value:
        raise AssertionError(label)
    done += 1
    print('ok  ', label)


from datetime import date

HW, AT = 1483994, 1853717
FILED = date(2026, 8, 17)


def doc(*paragraphs):
    """An exhibit laid out the way the filed ones are: label, investor contacts, then paragraphs."""
    return ('<DOCUMENT>\n<TYPE>EX-99.1\n<SEQUENCE>2\n<FILENAME>a_ex99-1.htm\n<DESCRIPTION>EXHIBIT 99.1\n<TEXT><html><body>'
            '<p>Exhibit 99.1</p>' + ''.join('<p>%s</p>' % x for x in paragraphs) + '</body></html>')


CONTACTS = ('Contact Information', 'Investor Relations', 'Tel: +86 (21) 6195 9561', 'Email: ir@hworld.com',
            '<a href="https://ir.hworld.com">https://ir.hworld.com</a>')
HOTELS = '\u00b7A total of 13,539 hotels or 1,335,445 hotel rooms in operation as of June 30, 2026.'
REVENUE = '\u00b7Revenue in the second quarter of 2026 increased 10.8% year-over-year to RMB7.1 billion (US$1.1 billion).'
Q2 = 'H World Group Limited Reports Second Quarter and Interim of 2026 Unaudited Financial Results'


def release(headline=Q2, facts=(HOTELS, REVENUE), before=CONTACTS):
    return doc(*before, headline, *facts)


def h(document, cik=HW, filed=FILED):
    return sec_news.results_headline(document, cik, filed)


ok(h(release()) == ('second', '2026', False), 'quarterly results')
ok(h(doc(*CONTACTS, 'H World Group Limited Reports Second Quarter and Interim of 2026', 'Unaudited Financial Results',
         HOTELS, REVENUE)) == ('second', '2026', False), 'a heading set over two lines')
ok(h(doc('Atour Lifestyle Holdings Limited Reports First Quarter 2026 Unaudited Financial Results',
         '\u00b7A total of 2,088 hotels were in operation.',
         '\u25cfNet revenues for the first quarter of 2026 increased to RMB2,469 million (US$345 million).'),
     AT, date(2026, 5, 13)) == ('first', '2026', False), 'results of the other company')
PRELIMINARY = ('Singapore/Shanghai, China, January 22, 2024 \u2013 H World Group Limited (NASDAQ: HTHT and HKEX: 1179) '
               '(\u201cH World\u201d), today announced preliminary results for hotel operations in the fourth quarter '
               '(\u201cQ4 2023\u201d) and the full year ended December 31, 2023.')
ok(h(doc(*CONTACTS, 'H World Group Limited Announces Preliminary Results for Hotel Operations',
         'in the Fourth Quarter and the Full Year of 2023', PRELIMINARY), filed=date(2024, 1, 22))
   == ('fourth', '2023', True), 'preliminary operating results')

# The review's four counter-examples, as running text and with revenue lines laid out like a release.
COUNTER = (
    ('H World Group Limited Reports First Quarter 2026 Results of Share Repurchase Program.',
     'Repurchased shares for US$3 million; authorization US$50 million; remaining US$47 million.'),
    ('H World Group Limited Reports First Quarter 2026 Results of Customer Satisfaction Survey.',
     'Prizes US$100, US$200 and US$300.'),
    ('H World Group Limited Reports First Quarter 2026 Results Will Be Published Next Month.',
     'Last year revenue US$3 million, US$5 million, US$6 million.'),
    ('Atour Lifestyle Holdings Limited Reports First Quarter 2026 Results.',
     'Revenue was US$100 million, US$20 million, US$3 million.'),
)
Q1_REVENUE = '\u00b7Revenue in the first quarter of 2026 increased to RMB6.0 billion (US$870 million).'
for title, rest in COUNTER:
    ok(h(title + ' ' + rest, filed=date(2026, 5, 15)) is None
       and h(doc(*CONTACTS, title, rest), filed=date(2026, 5, 15)) is None
       and h(doc(*CONTACTS, title, Q1_REVENUE), filed=date(2026, 5, 15)) is None, 'refused: ' + title[:80])

for headline in (
        'H World Group Limited Schedules Third Quarter of 2025 Earnings Release on November 17, 2025',
        'Atour Lifestyle Holdings Limited to Report Second Quarter 2026 Financial Results on August 20, 2026',
        'H World Group Limited Announces Voting Results of 2026 Annual General Meeting',
        'H World Group Limited Announces Cash Dividend',
        'H World Group Limited Announces Cancellation of Second Quarter 2026 Results',
        'H World Group Limited Announces Postponement of Second Quarter 2026 Financial Results',
        'H World Group Limited Announces Revised Second Quarter 2026 Financial Results',
        'H World Group Limited Announces Correction to Second Quarter 2026 Financial Results',
        'H World Group Limited Announces Restatement of Second Quarter 2026 Financial Results',
        Q2 + ' (Amended)',
        'AMENDED: ' + Q2,
        Q2 + ' Conference Call',
        'Atour Lifestyle Holdings Limited Reports Second Quarter 2026 Unaudited Financial Results',
        'H World Group Limited Posts Strong Second Quarter 2026'):
    ok(h(release(headline)) is None, 'refused: ' + headline[:90])
ok(h(release(before=('Correction notice: this replaces the release of August 3.',) + CONTACTS)) is None, 'a note above the heading')
ok(h(release(facts=('This release corrects the figures previously announced.', HOTELS, REVENUE))) is None, 'a note below the heading')
ok(h(release(facts=(HOTELS,))) is None, 'no revenue of that quarter')
ok(h(release(facts=(HOTELS, '\u00b7Revenue in the second quarter of 2025 was RMB6.4 billion.'))) is None, 'revenue of another quarter only')
ok(h(release(facts=(HOTELS, '\u00b7Prizes for the second quarter of 2026 total RMB1 million.'))) is None, 'another kind of amount')
ok(h(release(), filed=date(2026, 6, 1)) is None, 'filed before the quarter ended')
ok(h(release(), filed=date(2027, 8, 17)) is None, 'filed far too late to be that release')
ok(h(doc(*CONTACTS, 'H World Group Limited Announces Preliminary Results for Hotel Operations',
         'in the Third Quarter of 2023', PRELIMINARY), filed=date(2024, 1, 22)) is None, 'dateline names another quarter')

now = datetime(2026, 8, 20, tzinfo=timezone.utc)


def submissions(cik, form, accepted, items=''):
    return json.dumps({'cik': str(cik), 'name': sec_news.COMPANIES[cik][0] + ' Inc', 'filings': {'recent': {
        'form': [form], 'items': [items], 'acceptanceDateTime': [accepted],
        'accessionNumber': ['0000000000-26-000001']}}}).encode()


def fetch(url):
    if url.endswith('CIK0001483994.json'):
        return submissions(1483994, '6-K', '2026-08-17T10:00:00.000Z')
    if url.endswith('CIK0001048286.json'):
        return submissions(1048286, '8-K', '2026-08-03T10:00:00.000Z', '7.01')  # not a results item, and old
    if url.endswith('CIK0001585689.json'):
        return submissions(1585689, '8-K', '2026-08-18T10:00:00.000Z', '2.02,9.01')
    if url.endswith('index.json'):
        return json.dumps({'directory': {'item': [{'name': 'a_ex99-1.htm'}]}}).encode()
    if url.endswith('ex99-1.htm'):
        return release().encode('utf-8')
    raise OSError('down')


rows, _, report = sec_news.live([], now, fetch)
ok([r['title'] for r in rows] == ['希尔顿集团发布业绩公告（2026年8月18日提交美国证监会）', '华住集团公布2026年第二季度业绩'], 'two announcements')
ok(len(report['companies_failed']) == 7, 'unreachable companies are reported, the rest still run')
merged, status = sec_news.merge([], rows, now)
ok(status == 'added' and len(merged) == 2 and all(r['status'] == 'published' for r in merged), 'published')
ok(sec_news.merge(merged, rows, now)[1] == 'unchanged' and not sec_news.live(merged, now, fetch)[0], 'second run adds nothing')
try:
    sec_news.merge([], [{**rows[0], 'title': rows[0]['title'] + '!'}], now)
    ok(False, 'tampered record refused')
except ValueError:
    ok(True, 'tampered record refused')
try:
    sec_news.get('https://example.com/x')
    ok(False, 'other hosts refused')
except ValueError:
    ok(True, 'other hosts refused')


# The review's full path: a buyback exhibit filed by H World must add nothing.
def buyback(url):
    if url.endswith('ex99-1.htm'):
        return doc(*CONTACTS, COUNTER[0][0], Q1_REVENUE, COUNTER[0][1]).encode('utf-8')
    return fetch(url)


found = sec_news.live([], now, buyback)[0]
ok([r['facts']['cik'] for r in found] == [1585689], 'the buyback filing is not published')


# ---------- a request is never started after the time is used ----------
ticks = [0.0]
asked = []


def slow(url):
    asked.append(url)
    ticks[0] += 40
    return fetch(url)


rows_slow, _, report = sec_news.live([], now, slow, budget=120, clock=lambda: ticks[0])
ok(len(asked) == 3 and [r['facts']['cik'] for r in rows_slow] == [HW], 'stops asking, keeps what it has')
ok(any(c['reason'].startswith('TimeUp') for c in report['companies_failed']), 'the unread companies are reported')


# ---------- the daily update: the added source cannot break or delay the others ----------
import copy, re, subprocess, tempfile, time
import update_content
from update_content import transaction, sec_isolated, job_started


def fail(*a):
    raise OSError('down')


baseline = json.loads((Path(__file__).resolve().parents[1] / 'content/articles.json').read_text(encoding='utf-8-sig'))
others = dict(news_provider=fail, regional_provider=fail, nbs_provider=fail, trip_provider=fail, price_provider=fail, cn_media_provider=fail, english_provider=fail)
# The daily update refuses old items by the real clock, so these fixtures are dated yesterday.
from datetime import datetime, timedelta, timezone
today = datetime.now(timezone.utc)
day = (today - timedelta(days=1)).strftime('%Y-%m-%d').encode()


def recent(url):
    if url.endswith('ex99-1.htm'):
        quarter_end = [date(y, m, d) for y in (today.year - 1, today.year) for m, d in ((3, 31), (6, 30), (9, 30), (12, 31))
                       if date(y, m, d) < today.date() - timedelta(days=2)][-1]
        word = {3: 'First', 6: 'Second', 9: 'Third', 12: 'Fourth'}[quarter_end.month]
        return release('H World Group Limited Reports %s Quarter of %d Unaudited Financial Results' % (word, quarter_end.year),
                       ('\u00b7Revenue in the %s quarter of %d was RMB6.1 billion.' % (word.lower(), quarter_end.year),)).encode('utf-8')
    return fetch(url).replace(b'2026-08-17', day).replace(b'2026-08-18', day)


given = []


def provider(rows, seconds):
    given.append(seconds)
    return sec_news.live(rows, today, recent)


new, log = transaction(baseline, True, False, sec_provider=provider, **others)
ok(log['sec_results']['status'] == 'added' and len(new) == len(baseline) + 2, 'added through the daily update')
ok(all(r in new for r in baseline), 'every existing record is kept unchanged')
ok(transaction(new, True, False, sec_provider=provider, **others)[0] == new, 'second run adds nothing')
kept, log = transaction(baseline, True, False, sec_provider=fail, **others)
ok(kept == baseline and log['sec_results']['status'] == 'skipped', 'unreachable: skipped, nothing changes')
seen = []


def early(source):
    seen.append(source)
    raise OSError('down')


transaction(baseline, True, False, sec_provider=lambda rows, seconds: seen.append('sec') or fail(),
            **{**others, 'regional_provider': early})
ok(seen[-1] == 'sec' and len(seen) > 1, 'it runs after the earlier sources')

# Time: the job's limit, 5 minutes kept back, at most 180 seconds for this source.
spare = update_content.JOB_SECONDS - update_content.CLOSING_SECONDS
start = time.time()
del given[:]
transaction(baseline, True, False, sec_provider=provider, started=start, clock=lambda: start + 60, **others)
transaction(baseline, True, False, sec_provider=provider, started=start, clock=lambda: start + spare - 100, **others)
ok(given == [180, 100], 'gets its own limit, or less when the job has less to spare')
del given[:]
kept, log = transaction(baseline, True, False, sec_provider=provider, started=start, clock=lambda: start + spare - 20, **others)
ok(not given and kept == baseline and log['sec_results']['reason'] == 'not enough time left in the job', 'too little left: not started')
ok(job_started({'OH_JOB_STARTED': str(update_content.LOADED - 300)}) == update_content.LOADED - 300, 'the recorded job start is used')
for env in ({}, {'OH_JOB_STARTED': ''}, {'OH_JOB_STARTED': 'nan'}):
    ok(job_started(env) == update_content.LOADED - 120, 'no usable record: setup time assumed used ' + repr(env))
workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/daily-content.yml').read_text(encoding='utf-8')
ok(int(re.search(r'timeout-minutes: (\d+)', workflow)[1]) * 60 == update_content.JOB_SECONDS, 'same limit as the workflow')
ok(0 < workflow.find('OH_JOB_STARTED') < workflow.find('uses: actions/checkout'), 'the job start is recorded first')

# A hung collection is a process of its own and is gone afterwards.
with tempfile.TemporaryDirectory() as tmp:
    mark = Path(tmp) / 'still-running'
    sleeper = [sys.executable, '-c', 'import time,sys; time.sleep(4); open(sys.argv[1], "w").close()', str(mark)]
    began = time.monotonic()
    kept, log = transaction(baseline, True, False, started=time.time(),
                            sec_provider=lambda rows, seconds: sec_isolated(rows, 1, sleeper), **others)
    ok(time.monotonic() - began < 4 and kept == baseline and 'TimeoutError' in log['sec_results']['reason'], 'a hung source is stopped')
    time.sleep(5)
    ok(not mark.exists(), 'and nothing of it keeps running')

# The real process entry point, with the network replaced inside the child.
tools = str(Path(__file__).resolve().parents[1] / 'tools_content')
child = ('import sys; sys.path.insert(0, %r); import sec_news\n'
         'def get(url, **kw):\n'
         '    if url.endswith("robots.txt"): return b""\n'
         '    if url.endswith("CIK0001483994.json"): return b\'{"cik":"1483994","name":"H World Group","filings":{"recent":{"form":[]}}}\'\n'
         '    raise OSError("down")\n'
         'sec_news.get = get; sec_news.main()') % tools
records, sha, report = sec_isolated(baseline, 60, [sys.executable, '-c', child])
ok(records == [] and len(sha) == 64 and len(report['companies_failed']) == 9, 'request and answer pass between the processes')

# Earlier sources used up the job but found something: it is still staged and applies cleanly.
import stage_release, apply_stage
from build_preview import build

SOURCE = Path(__file__).resolve().parents[1]
base = next(r for r in baseline if r.get('source_id') == 'eurostat_tour_occ_nim' and r.get('status') == 'published')
extra = copy.deepcopy(base)
extra['id'] = base['id'] + '-x'
extra['source_url'] = base['source_url'] + ('&' if '?' in base['source_url'] else '?') + 'test=1'
extra['facts'].update(nights=float(extra['facts']['nights']) * 1.07, period='2030-10', prior='2029-10')
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    current = build(SOURCE, tmp / 'current', False)
    late = {**others, 'price_provider': lambda: (None, 'fixture'), 'price_merge_fn': lambda rows, r: (rows + [extra], 'added'),
            'started': time.time() - 700, 'sec_provider': lambda rows, seconds: ok(False, 'must not start')}
    manifest = stage_release.stage(SOURCE, current, tmp / 'patch', True, False, providers=late)
    ok(manifest['records_after'] == len(baseline) + 1 and manifest['sources']['sec_results']['status'] == 'skipped',
       'out of time: the earlier item is staged without the added source')
    (tmp / 'src/content').mkdir(parents=True)
    (tmp / 'src/content/articles.json').write_bytes((SOURCE / 'content/articles.json').read_bytes())
    ok(len(apply_stage.apply(tmp / 'src', current, tmp / 'patch')) == len(manifest['pages']) + 1, 'and the patch applies')

print('PASS', done, 'checks')
