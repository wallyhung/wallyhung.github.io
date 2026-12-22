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


h = sec_news.results_headline
AMOUNTS = ' Revenue was RMB6.1 billion (US$850 million) and RevPAR was RMB249.'
# Release headlines as filed.
ok(h('EX-99.1 H World Group Limited Reports Second Quarter and Interim of 2026 Unaudited Financial Results' + AMOUNTS) == ('second', '2026', False), 'quarterly results')
ok(h('<p>Atour Lifestyle Holdings Limited Reports Fourth Quarter and Full Year 2025 Unaudited Financial Results</p>' + AMOUNTS) == ('fourth', '2025', False), 'year-end results')
ok(h('H World Group Limited Announces Preliminary Results for Hotel Operations in the Fourth Quarter of 2025' + AMOUNTS) == ('fourth', '2025', True), 'preliminary operating results')
# Notices of a later release, and other 6-K notices, are not results.
for text in ('Atour Lifestyle Holdings Limited to Report Fourth Quarter and Full Year 2025 Financial Results on March 17, 2026 '
             'SHANGHAI -- Atour today announced that it will report its unaudited financial results for the fourth quarter',
             'H World Group Limited to Announce Second Quarter 2026 Results',
             'Company Announces Date of Third Quarter 2026 Results',
             'H World Group Limited Announces Results of Annual General Meeting'):
    ok(h(text + AMOUNTS) is None, 'not results: ' + text[:50])
# Changed, called off or restated releases, even when amounts follow.
for text in ('Announces Cancellation of First Quarter Results', 'Announces Postponement of First Quarter 2026 Results',
             'Announces Revised Second Quarter Results', 'Announces Correction to Second Quarter 2026 Results',
             'Announces Restatement of Third Quarter 2025 Financial Results', 'Reports First Quarter 2026 Unaudited Financial Results (Amended)',
             'Announces First Quarter 2026 Results Conference Call', 'Announces Delay in Reporting First Quarter 2026 Results'):
    ok(h('H World Group Limited ' + text + AMOUNTS) is None, 'not results: ' + text)
ok(h('H World Group Limited Reports First Quarter of 2026 Unaudited Financial Results. A call follows.') is None, 'no amounts, no announcement')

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
        return b'H World Group Limited Reports Second Quarter and Interim of 2026 Unaudited Financial Results. Revenue was RMB6.1 billion (US$850 million), RevPAR RMB 249.'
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


# ---------- the daily update: the added source cannot break or delay the others ----------
import time
from pathlib import Path
from update_content import transaction


def fail(*a):
    raise OSError('down')


baseline = json.loads((Path(__file__).resolve().parents[1] / 'content/articles.json').read_text(encoding='utf-8-sig'))
others = dict(news_provider=fail, regional_provider=fail, nbs_provider=fail, trip_provider=fail, prnasia_provider=fail, price_provider=fail)
# The daily update refuses old items by the real clock, so these fixtures are dated yesterday.
from datetime import datetime, timedelta, timezone
today = datetime.now(timezone.utc)
day = (today - timedelta(days=1)).strftime('%Y-%m-%d').encode()


def recent(url):
    data = fetch(url)
    return data.replace(b'2026-08-17', day).replace(b'2026-08-18', day)


provider = lambda rows: sec_news.live(rows, today, recent)
new, log = transaction(baseline, True, False, sec_provider=provider, **others)
ok(log['sec_results']['status'] == 'added' and len(new) == len(baseline) + 2, 'added through the daily update')
ok(all(r in new for r in baseline), 'every existing record is kept unchanged')
ok(transaction(new, True, False, sec_provider=provider, **others)[0] == new, 'second run adds nothing')
kept, log = transaction(baseline, True, False, sec_provider=fail, **others)
ok(kept == baseline and log['sec_results']['status'] == 'skipped', 'unreachable: skipped, nothing changes')
started = time.monotonic()
kept, log = transaction(baseline, True, False, sec_provider=lambda rows: time.sleep(30), limits={'sec_results': 1}, **others)
ok(time.monotonic() - started < 10 and kept == baseline and log['sec_results']['status'] == 'skipped', 'a hung source is abandoned')
seen = []


def early(source):
    seen.append(source)
    raise OSError('down')


transaction(baseline, True, False, sec_provider=lambda rows: seen.append('sec') or time.sleep(30), limits={'sec_results': 1},
            **{**others, 'regional_provider': early})
ok(seen[-1] == 'sec' and len(seen) > 1, 'it runs after the earlier sources')

print('PASS', done, 'checks')
