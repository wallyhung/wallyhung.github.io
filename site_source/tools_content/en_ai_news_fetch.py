#!/usr/bin/env python3
"""English hotel-AI headline list for /en/news/. Standard library only, no AI model, no cost.

Reads the public RSS feeds that hotel trade publishers offer on their own sites, keeps AI items,
ranks market / sales / distribution / revenue items first, and merges them into content/en_ai_news.json.
Only the headline, publisher, date and a direct link to the publisher's page are stored. No article text.
No aggregator feeds (their terms limit them to personal use). Before adding a publisher, read its terms of use. Left out for that reason:
Boutique Hotel News and Asian Hospitality (no display without permission), eHotelier (commercial use needs permission),
Industry Dive / Hotel Dive (no automated access), Lodging Magazine (all rights reserved, rights changing hands).

An item is shown on the page only after en_review.py has read it and marked it 'checked'.

The file is rewritten only when the list of items changes, so its date is the date of the last real change.
Exit code 1 with the archive left untouched when: no source returns a valid feed, the existing archive
cannot be read, or the result would be empty.
"""
import json, re, sys, html, urllib.parse, urllib.request, urllib.robotparser, email.utils, datetime as dt
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'content' / 'en_ai_news.json'
UA = 'Mozilla/5.0 (compatible; OrientalHorizonHeadlines/1.0; +https://orientalhorizon.com.cn/en/)'
MAX_AGE_DAYS = 90      # how long an item stays in the archive
MAX_ITEMS = 400
MIN_GOOD_SOURCES = 1
MAX_BYTES = 4_000_000



def _pages(url, n):
    """A WordPress feed and its older pages."""
    return [url] + ['%s%spaged=%d' % (url, '&' if '?' in url else '?', i) for i in range(2, n + 1)]


# publisher name -> (site host, feeds). A publisher with no feeds is no longer fetched: its archived items stay until they age out.
SOURCES = {
    # the owner's decision of 2026-12-23 (source_rights.OWNER_ACCEPTS): headline, source, date and link only
    'Hospitality Net': ('hospitalitynet.org', ['https://www.hospitalitynet.org/rss/news.xml']),
    # terms of use say linking to its public articles is welcome and needs no permission
    'Hotel Technology News': ('hoteltechnologynews.com', _pages('https://hoteltechnologynews.com/feed/', 3)
                              + ['https://hoteltechnologynews.com/?s=%s&feed=rss2' % q
                                 for q in ('AI', 'revenue', 'distribution', 'booking', 'marketing')]),
    # Hotel Speak was removed: it gives no permission to show a running list of its headlines
    # linking is welcome, automated collection is not: items are added to the archive by hand, never fetched
    'Skift': ('skift.com', []),
}
ALLOWED_HOSTS = {h for h, _ in SOURCES.values()}
# only these parts of a publisher's feed are taken: its news and case-study sections carry company releases
SECTIONS = {'Hospitality Net': re.compile(r'hospitalitynet\.org/(?:opinion|editorial)/\d')}

AI = re.compile(r'\b(AI|A\.I\.|artificial intelligence|agentic|LLMs?|ChatGPT|Gemini|machine learning|generative)\b', re.I)
SALES = re.compile(r'\b(revenue|RevPAR|pricing|prices?|rates?|distribution|booking|bookings|direct|OTAs?|channels?|marketing|sales|'
                   r'demand|forecast\w*|loyalty|upsell\w*|search|searches|visibility|commercial|conversion|metasearch|reservations?|SEO|recommend\w*)\b', re.I)
JUNK = re.compile(r'(\bstocks?\b|\bshares\b|nasdaq|nyse|\btsxv?\b|\botcq?[bx]?\b|price target|bull case|\bETF\b|\([A-Z]{2,6}:[A-Z.]{1,6}\)|'
                  r'\bchef\b|culinary|best \d+|top \d+|\bjobs?\b|careers?|appoint\w*|\bnamed\b|\bhires?\b|promoted to|webinar|register now|'
                  r'free assessment|free guide|free e-?book|white ?paper|sponsored|\bawards?\b|\bwins\b)', re.I)


def _host(u):
    h = (urllib.parse.urlsplit(u).hostname or '').lower()
    return h[4:] if h.startswith('www.') else h


def safe_url(u, source=None):
    """True only for a plain https link to one of the listed publishers (to that publisher, when source is given)."""
    if not isinstance(u, str) or len(u) > 500 or re.search(r'[\s<>"\'`\\]', u):
        return False
    try:
        p = urllib.parse.urlsplit(u)
        host = (p.hostname or '').lower()
        if p.scheme != 'https' or p.username or p.password or p.port not in (None, 443):
            return False
    except ValueError:
        return False
    host = host[4:] if host.startswith('www.') else host
    if source is not None:
        return source in SOURCES and host == SOURCES[source][0]
    return host in ALLOWED_HOSTS


class _SameSite(urllib.request.HTTPRedirectHandler):
    """Refuse a redirect to another site before any request is sent there."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if _host(newurl) != _host(req.full_url):
            raise ValueError('feed redirected to another site')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameSite)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/rss+xml, application/xml, text/xml'})
    with _OPENER.open(req, timeout=30) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('feed too large')
    return data


def may_fetch(url, rules):
    """The site's robots rules, read once per run. Rules that cannot be read mean no fetch."""
    host = urllib.parse.urlsplit(url).netloc
    if host not in rules:
        parser = urllib.robotparser.RobotFileParser()
        parser.parse(get('https://%s/robots.txt' % host).decode('utf-8', 'replace').splitlines())
        rules[host] = parser
    return rules[host].can_fetch(UA, url)


def parse(data):
    """Items of an RSS 2.0 document. Raises when the response is not RSS, so a blank or HTML page never counts as a success."""
    if b'<!DOCTYPE' in data[:2000] and b'<rss' not in data[:2000]:
        raise ValueError('not an RSS document')
    root = ET.fromstring(data.lstrip())
    if root.tag != 'rss':
        raise ValueError('not an RSS document')
    out = []
    for it in root.iter('item'):
        title = re.sub(r'\s+', ' ', html.unescape(it.findtext('title') or '')).strip(' |')
        link = (it.findtext('link') or '').strip()
        try:
            d = email.utils.parsedate_to_datetime((it.findtext('pubDate') or '').strip()).astimezone(dt.timezone.utc)
        except Exception:
            continue
        if title and safe_url(link):
            ai_cat = any((c.text or '').strip().lower() in ('ai', 'artificial intelligence') for c in it.findall('category'))
            out.append({'title': title[:220], 'url': link, 'date': d, 'ai_cat': ai_cat})
    return out


def wanted(title):
    """English headlines only, and no stock notes, job moves, awards, sales pitches and the like."""
    other_script = sum(c.isalpha() and ord(c) > 0x24F for c in title)
    return not other_script and not JUNK.search(title)


def tier(title, ai_cat=False):
    """Order within a day: AI about sales / distribution / revenue, other AI, sales / distribution / revenue, the rest."""
    ai, sales = bool(ai_cat or AI.search(title)), bool(SALES.search(title))
    return (1 if sales else 2) if ai else (3 if sales else 4)


def same_story(row, rows):
    """Another publisher's version of the same announcement: same first four words within a week."""
    head = re.findall(r'[a-z0-9]+', row['title'].lower())[:4]
    day = dt.date.fromisoformat(row['date'])
    return any(r['source'] != row['source'] and re.findall(r'[a-z0-9]+', r['title'].lower())[:4] == head
               and abs((dt.date.fromisoformat(r['date']) - day).days) <= 7 for r in rows)


def merge(fresh, old, now, turned_down=()):
    cutoff = (now - dt.timedelta(days=MAX_AGE_DAYS)).strftime('%Y-%m-%d')
    latest = (now + dt.timedelta(days=1)).strftime('%Y-%m-%d')
    seen_t, seen_u, rows = set(), {x.get('url') for x in turned_down}, []
    checked = {x.get('url'): x['checked'] for x in old if x.get('checked')}
    for x in sorted(fresh + old, key=lambda x: x.get('date', ''), reverse=True):
        title, url, date = x.get('title'), x.get('url'), x.get('date', '')
        if not (isinstance(title, str) and title and safe_url(url, x.get('source')) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', date)):
            continue
        key = re.sub(r'[^a-z0-9]+', ' ', title.lower()).strip()[:70]
        if key in seen_t or url in seen_u or not (cutoff <= date <= latest) or not wanted(title):
            continue
        seen_t.add(key); seen_u.add(url)
        row = {'title': title, 'source': x.get('source') or '', 'url': url, 'date': date, 'tier': tier(title, x.get('ai_cat'))}
        if x.get('ai_cat'):
            row['ai_cat'] = True
        if url in checked:
            row['checked'] = checked[url]
        if same_story(row, rows):
            continue
        rows.append(row)
    return rows[:MAX_ITEMS]


def main():
    now = dt.datetime.now(dt.timezone.utc)
    fresh, good, rules = [], 0, {}
    for name, (_host, feeds) in SOURCES.items():
        got = 0
        for url in feeds:
            try:
                if not may_fetch(url, rules):
                    raise ValueError('robots deny')
                for x in parse(get(url)):
                    if not safe_url(x['url'], name) or name in SECTIONS and not SECTIONS[name].search(x['url']):
                        continue
                    got += 1
                    fresh.append({'title': x['title'], 'source': name, 'url': x['url'], 'date': x['date'].strftime('%Y-%m-%d'), 'ai_cat': x['ai_cat']})
            except Exception as e:
                print('feed failed:', url, type(e).__name__, e, file=sys.stderr)
        good += bool(got)
    if good < MIN_GOOD_SOURCES:
        print('only %d sources returned a valid feed; archive left as it is' % good, file=sys.stderr)
        return 1
    old, turned_down = [], []
    if OUT.exists():
        try:
            data = json.loads(OUT.read_text(encoding='utf-8'))
            old, turned_down = data['items'], data.get('turned_down', [])
            assert isinstance(old, list) and all(isinstance(x, dict) for x in old)
        except Exception as e:
            print('existing archive cannot be read; left as it is:', e, file=sys.stderr)
            return 1
    rows = merge(fresh, old, now, turned_down)
    if not rows:
        print('nothing to show; archive left as it is', file=sys.stderr)
        return 1
    if rows == old:
        print('no new or expired items; archive not rewritten')
        return 0
    cutoff = (now - dt.timedelta(days=MAX_AGE_DAYS)).strftime('%Y-%m-%d')
    turned_down = [x for x in turned_down if x.get('date', '') >= cutoff]
    OUT.write_text(json.dumps({'updated': now.strftime('%Y-%m-%d'), 'items': rows, 'turned_down': turned_down},
                              ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('%d sources ok; %d items in the archive (by tier 1-4: %s)'
          % (good, len(rows), '/'.join(str(sum(r['tier'] == n for r in rows)) for n in (1, 2, 3, 4))))
    return 0


if __name__ == '__main__':
    import robots_gate
    robots_gate.install()  # a rate limit or refusal stops further requests here too
    sys.exit(main())
