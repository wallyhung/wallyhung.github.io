"""Eurostat HICP: annual rate of change for hotels & similar accommodation services.

Publishes an official, EU-owned statistical series on accommodation price levels.
This is a market-demand/operating-data indicator, not a pricing or revenue-management
story: it belongs to 市场需求与经营数据.  No model/API calls, no subscriptions, no
new servers. Same fact-gate pattern as trip_news.py: exact series gate ->
independent recomputation -> idempotent merge.
"""
import hashlib, json, math, re, sys, time, urllib.request, urllib.error, urllib.robotparser
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from themes import strip_theme_fields
from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import urlencode, urlsplit, parse_qs

BASE = 'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr'
POLICY = 'https://ec.europa.eu/eurostat/help/copyright-notice'
SERIES = {'freq': 'M', 'unit': 'RCH_A', 'coicop18': 'CP11201', 'geo': 'EU27_2020'}
AGENT = 'OrientalHorizonPublicDataValidation/1.0 (+https://orientalhorizon.com.cn/)'
ALLOWED = set(SERIES) | {'lang', 'lastTimePeriod', 'time'}
FLAGS = ('', 'p', 'e', 'ep', 'pe')


def query(params):
    return BASE + '?' + urlencode([('lang', 'EN'), *SERIES.items(), *params])


URL = query([('lastTimePeriod', '14')])


def rights(url):
    u = urlsplit(url)
    if u.scheme != 'https' or u.hostname != 'ec.europa.eu' or u.path != urlsplit(BASE).path:
        return False
    if u.username or u.password or u.port not in (None, 443):
        return False
    q = parse_qs(u.query)
    if not all(q.get(k) == [v] for k, v in SERIES.items()) or q.get('lang') != ['EN']:
        return False
    return set(q) <= ALLOWED


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):
        return None


def get(url, limit=500000):
    if not (url == URL or url == 'https://ec.europa.eu/robots.txt' or (rights(url) and 'time' in parse_qs(urlsplit(url).query))):
        raise ValueError('URL forbidden')
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    req = urllib.request.Request(url, headers={'User-Agent': AGENT, 'Accept': 'application/json, text/plain;q=0.8'})
    for attempt in range(3):
        try:
            with op.open(req, timeout=25) as res:
                b = res.read(limit + 1)
                if res.status != 200 or len(b) > limit:
                    raise ValueError('Invalid response size/status')
                return b
        except (urllib.error.URLError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def fetch(url):
    robot = urllib.robotparser.RobotFileParser()
    try:
        robot.parse(get('https://ec.europa.eu/robots.txt', 250000).decode('utf-8', 'replace').splitlines())
    except urllib.error.HTTPError as e:
        if e.code not in (404, 410):
            raise
        robot = None
    if robot is not None and not robot.can_fetch(AGENT, url):
        raise ValueError('Robots deny')
    return get(url)


def category(d, k):
    c = d['dimension'][k]['category']['index']
    if isinstance(c, list):
        c = {v: i for i, v in enumerate(c)}
    if not isinstance(c, dict) or set(c.values()) != set(range(len(c))):
        raise ValueError('Bad dimension index')
    return c


def parse_time(x):
    d = datetime.fromisoformat(x.replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('Unknown data update timezone')
    return d.astimezone(timezone.utc)


def extract(d, now=None):
    now = now or datetime.now(timezone.utc)
    if d.get('class') != 'dataset' or not isinstance(d.get('id'), list) or set(d['id']) != set(SERIES) | {'time'}:
        raise ValueError('Wrong dataset dimensions')
    if str(d.get('source', '')).lower() not in ('eurostat', 'estat'):
        raise ValueError('Wrong or unidentified source')
    for k, v in SERIES.items():
        if category(d, k) != {v: 0}:
            raise ValueError('Scope mismatch ' + k)
    label = d['dimension']['coicop18']['category'].get('label', {})
    if 'Hotels' not in label.get('CP11201', ''):
        raise ValueError('Unexpected series label')
    times = category(d, 'time')
    if not times or len(times) > 24 or d['size'] != [len(category(d, k)) for k in d['id']]:
        raise ValueError('Bad dimension sizes')
    updated = parse_time(d['updated'])
    if updated > now or (now - updated).days > 60:
        raise ValueError('Bad or stale source update')
    values, statuses = d['value'], d.get('status', {})
    def cell(i):
        return values[i] if isinstance(values, list) and i < len(values) else values.get(str(i)) if isinstance(values, dict) else None
    def status(i):
        return statuses[i] if isinstance(statuses, list) and i < len(statuses) else str(statuses.get(str(i), '') or '') if isinstance(statuses, dict) else ''
    good = {}
    for period, i in times.items():
        if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])', period):
            raise ValueError('Bad month')
        if datetime.fromisoformat(period + '-01T00:00:00+00:00') > now:
            continue
        v = cell(i)
        if v is None or (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
            continue
        if str(status(i)).strip() not in FLAGS:
            continue
        good[period] = (Decimal(str(v)), str(status(i)).strip())
    if not good:
        raise ValueError('No data')
    current = max(good)
    prior = '%d-%02d' % (int(current[:4]) - (current[5:] == '01'), 12 if current[5:] == '01' else int(current[5:]) - 1)
    if prior not in good:
        raise ValueError('Missing comparison month')
    if (now - datetime.fromisoformat(current + '-01T00:00:00+00:00')).days > 150:
        raise ValueError('Stale reference month')
    rate, flag = good[current]
    prev, prevflag = good[prior]
    if abs(rate) > 100 or abs(prev) > 100:
        raise ValueError('Unexpected magnitude')
    return dict(period=current, prior=prior, rate=str(rate), prior_rate=str(prev),
                flags=[flag, prevflag], updated=updated.isoformat(),
                updated_original=datetime.fromisoformat(d['updated'].replace('Z', '+00:00')).isoformat())


def candidate(url, f):
    if not rights(url):
        raise ValueError('Source URL forbidden')
    q = parse_qs(urlsplit(url).query)
    if q.get('time') != [f['period'], f['prior']]:
        raise ValueError('URL periods do not match facts')
    cn = lambda x: x[:4] + '年' + str(int(x[5:])) + '月'
    r = Decimal(f['rate'])
    direction = '上涨' if r > 0 else '下跌' if r < 0 else '持平'
    pct = str(abs(r))
    prev = Decimal(f['prior_rate'])
    note = '数据含初步或估算值，后续可能修订。' if any(f['flags']) else ''
    title = cn(f['period']) + '欧盟酒店住宿服务价格同比' + direction + (pct + '%' if r != 0 else '')
    summary = ('据欧盟统计局，' + cn(f['period']) + '欧盟27国酒店、汽车旅馆及类似住宿服务的调和消费者价格指数（HICP）同比'
               + direction + (pct + '%' if r != 0 else '') + '，' + cn(f['prior']) + '为同比'
               + ('上涨' if prev > 0 else '下跌' if prev < 0 else '持平') + (str(abs(prev)) + '%' if prev != 0 else '')
               + '。该指数衡量住宿服务价格水平的变化，不是平均房价或酒店收入。' + note
               + '数据更新日期：' + f['updated_original'][:10] + '。本站据原数据计算整理，欧盟统计局不对此整理负责。')
    impact = ('经营观察：酒店可将住宿服务价格指数作为观察欧洲住宿价格环境的一个外部指标，'
              '结合自身客源结构、竞对价格与预订进度验证；不直接推导单店房价、入住率或中国酒店市场价格。')
    return dict(id='eurostat-hotel-price-' + f['period'], kind='news', title=title,
                summary=summary, impact=impact, source_name='Eurostat（欧盟统计局）',
                source_url=url, category='市场需求与经营数据', theme='市场需求与经营数据',
                published_at=f['updated_original'], original_date_type='dataset_updated',
                status='sample', public_approved=False, source_verified=True,
                source_id='eurostat_prc_hicp_minr', rights_url=POLICY, facts=f,
                license='Eurostat EU-owned statistical data; source acknowledged; adapted in Chinese')


def live(now=None):
    raw = fetch(URL)
    d = json.loads(raw)
    f = extract(d, now)
    url = query([('time', f['period']), ('time', f['prior'])])
    assert rights(url)
    return candidate(url, f), hashlib.sha256(raw).hexdigest()


def merge(existing, r):
    if r != candidate(r['source_url'], r['facts']):
        raise ValueError('Candidate forgery')
    c = {**r, 'status': 'published', 'public_approved': True,
         'approval_basis': 'automatic_source_and_fact_eurostat_price_v1'}
    for x in existing:
        if x['id'] == c['id'] or x['source_url'] == c['source_url']:
            if strip_theme_fields(x) == strip_theme_fields(c):
                return list(existing), 'unchanged'
            raise ValueError('Conflict: refuse overwrite existing item')
    return list(existing) + [c], 'added'


def self_test():
    now = datetime.now(timezone.utc)
    latest = now.strftime('%Y-%m')
    prior = '%d-%02d' % (now.year - (now.month == 1), 12 if now.month == 1 else now.month - 1)
    dim = {k: {'category': {'index': {v: 0}}} for k, v in SERIES.items()}
    dim['coicop18']['category']['label'] = {'CP11201': 'Hotels, motels, inns and similar accommodation services (S)'}
    dim['time'] = {'category': {'index': {prior: 0, latest: 1}}}
    sample = {'class': 'dataset', 'source': 'ESTAT', 'id': list(SERIES) + ['time'],
              'size': [1] * len(SERIES) + [2], 'dimension': dim,
              'updated': now.isoformat(), 'value': {'0': 3.1, '1': 4.2}, 'status': {'1': 'p'}}
    f = extract(sample, now)
    assert f['rate'] == '4.2' and f['prior_rate'] == '3.1' and f['flags'] == ['p', '']
    url = query([('time', f['period']), ('time', f['prior'])])
    r = candidate(url, f)
    assert r['theme'] == '市场需求与经营数据' and '不对此整理负责' in r['summary']
    a, m = merge([], r)
    b, n = merge(a, r)
    assert m == 'added' and n == 'unchanged' and a == b
    # Theme-only edits are owned by the theme workflow, not the source gate.
    revised = [{**a[0], 'theme': '定价与收益管理'}]
    b2, n2 = merge(revised, r)
    assert n2 == 'unchanged' and b2 == revised
    try:
        merge([{**a[0], 'summary': a[0]['summary'] + ' 999%'}], r)
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted modified factual field')
    for changes in ({'source': 'Unknown'}, {'size': [2, 1, 1, 1, 2]}, {'value': {'1': 4.2}},
                    {'status': {'1': 'c'}}, {'updated': '2020-01-01T00:00:00+00:00'}):
        s = {**sample, **changes}
        try:
            extract(s, now)
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted invalid response')
    for changes in ({'summary': r['summary'] + ' 999%'}, {'public_approved': True},
                    {'source_url': 'https://evil.example/'}, {'facts': {**f, 'rate': '99'}}):
        try:
            merge([], {**r, **changes})
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted forged draft')
    assert not rights(URL.replace('EU27_2020', 'CN'))
    assert not rights(URL.replace('ec.europa.eu', 'evil.example'))
    assert not rights(URL + '&coicop18=CP112')
    print('Eurostat price gate tests: 16 passed')


if __name__ == '__main__':
    self_test()
    if len(sys.argv) > 1:
        r, sha = live()
        print('EUROSTAT_PRICE_CANDIDATE ' + json.dumps({'record': r, 'sha256': sha}, ensure_ascii=False))
