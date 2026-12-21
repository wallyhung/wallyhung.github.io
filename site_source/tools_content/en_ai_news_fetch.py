#!/usr/bin/env python3
"""English hotel-AI headline list for /en/news/. Standard library only, no AI model, no cost.

Collects headlines (title, outlet, date, link) from public news RSS feeds, keeps hotel + AI items,
ranks market / sales / distribution / revenue items first, and writes content/en_ai_news.json.
It stores no article text. Exit code 1 (file untouched) if nothing could be fetched.
"""
import json, re, sys, html, urllib.parse, urllib.request, email.utils, datetime as dt
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'content' / 'en_ai_news.json'
UA = 'Mozilla/5.0 (compatible; OrientalHorizonHeadlines/1.0; +https://orientalhorizon.com.cn/en/)'
MAX_AGE_DAYS = 90      # how long an item stays in the archive
MAX_ITEMS = 400

GN = 'https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='
QUERIES = [
    'hotel AI (revenue management OR pricing OR "rate strategy") when:60d',
    'hotel AI (distribution OR booking OR "direct booking" OR OTA OR "channel manager") when:60d',
    'hotel AI (marketing OR sales OR "AI search" OR visibility OR loyalty) when:60d',
    'hotel AI when:60d',
]
DIRECT_FEEDS = [('Hospitality Net', 'https://www.hospitalitynet.org/rss/news.xml')]

HOTEL = re.compile(r'\b(hotels?|hoteliers?|hospitality|resorts?|lodging|accommodation|b&bs?)\b', re.I)
AI = re.compile(r'\b(AI|A\.I\.|artificial intelligence|agentic|agents?|LLMs?|ChatGPT|Gemini|Claude|machine learning|generative)\b', re.I)
SALES = re.compile(r'\b(revenue|RevPAR|pricing|prices?|rates?|distribution|booking|bookings|direct|OTAs?|channels?|marketing|sales|'
                   r'demand|forecast\w*|loyalty|upsell\w*|search|visibility|commercial|conversion|metasearch)\b', re.I)
JUNK = re.compile(r'(stock|shares|nasdaq|nyse|tsxv?\b|price target|bull case|marketbeat|\bETF\b|\([A-Z]{2,6}:[A-Z.]{1,6}\)|\bchef\b|best \d+|top \d+|jobs?\b|careers?)', re.I)
JUNK_SOURCES = re.compile(r'(kalkine|simply wall st|marketbeat|motley fool|seeking alpha|benzinga|investing\.com|tipranks)', re.I)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/rss+xml, application/xml, text/xml'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', errors='replace')


def unwrap(s):
    return html.unescape(re.sub(r'<!\[CDATA\[|\]\]>', '', s or '')).strip()


def parse(xml, default_source):
    out = []
    for it in re.findall(r'<item>(.*?)</item>', xml, re.S):
        g = lambda tag: unwrap((re.findall(r'<%s[^>]*>(.*?)</%s>' % (tag, tag), it, re.S) or [''])[0])
        title, link, pub = g('title'), g('link'), g('pubDate')
        src = g('source') or default_source
        if src and title.endswith(' - ' + src):
            title = title[:-(len(src) + 3)].strip()
        elif ' - ' in title and not g('source') is None and g('source'):
            title = title.rsplit(' - ', 1)[0].strip()
        try:
            d = email.utils.parsedate_to_datetime(pub).astimezone(dt.timezone.utc)
        except Exception:
            continue
        if title and link:
            out.append({'title': re.sub(r'\s+', ' ', title), 'source': src or default_source, 'url': link, 'date': d})
    return out


def main():
    now = dt.datetime.now(dt.timezone.utc)
    pool, ok = [], 0
    for q in QUERIES:
        try:
            pool += parse(get(GN + urllib.parse.quote(q)), 'Google News'); ok += 1
        except Exception as e:
            print('feed failed:', q[:40], e, file=sys.stderr)
    for name, url in DIRECT_FEEDS:
        try:
            pool += parse(get(url), name); ok += 1
        except Exception as e:
            print('feed failed:', name, e, file=sys.stderr)
    if not ok:
        print('no feed could be fetched; keeping the old file', file=sys.stderr); return 1
    # new items from this run
    fresh = []
    for x in pool:
        t_ = x['title'].strip(' |')
        if not (HOTEL.search(t_) and AI.search(t_)) or JUNK.search(t_) or JUNK_SOURCES.search(x['source']):
            continue
        fresh.append({'title': re.sub(r'\s+', ' ', t_), 'source': x['source'], 'url': x['url'], 'date': x['date'].strftime('%Y-%m-%d'),
                      'tier': 1 if SALES.search(t_) else 2})
    # archive: keep what we showed before, add the new items, drop the old ones
    try:
        old = json.loads(OUT.read_text(encoding='utf-8')).get('items', [])
    except Exception:
        old = []
    cutoff = (now - dt.timedelta(days=MAX_AGE_DAYS)).strftime('%Y-%m-%d')
    seen, rows = set(), []
    for x in sorted(fresh + old, key=lambda x: x['date'], reverse=True):
        key = re.sub(r'[^a-z0-9]+', ' ', x['title'].lower()).strip()[:70]
        if key in seen or x['date'] < cutoff or JUNK.search(x['title']) or JUNK_SOURCES.search(x['source']):
            continue
        seen.add(key); rows.append(x)
    rows = rows[:MAX_ITEMS]
    OUT.write_text(json.dumps({'updated': now.strftime('%Y-%m-%d'), 'items': rows}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('wrote %d items in the archive (%d market/sales/distribution, %d other)' % (len(rows), sum(r['tier'] == 1 for r in rows), sum(r['tier'] == 2 for r in rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
