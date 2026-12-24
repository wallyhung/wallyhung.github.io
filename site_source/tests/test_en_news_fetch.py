"""Checks for the English headline fetch. Run: python site_source/tests/test_en_news_fetch.py
Works on a temporary archive and never touches the network or the real archive."""
import sys, json, io, contextlib, tempfile, datetime as dt, email.utils
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools_content'))
import en_ai_news_fetch as f

HTN = 'Hotel Technology News'
NOW = dt.datetime.now(dt.timezone.utc)
failed = []


def check(label, ok):
    print('ok  ' if ok else 'FAIL', label)
    if not ok:
        failed.append(label)


def rss(title, link):
    return ('<?xml version="1.0"?><rss version="2.0"><channel><item><title>%s</title><link>%s</link><pubDate>%s</pubDate></item>'
            '</channel></rss>' % (title, link, email.utils.format_datetime(NOW))).encode()


bad = ['javascript:alert(1)', 'http://hoteltechnologynews.com/a', 'https://evil.com/a', 'https://hoteltechnologynews.com.evil.com/a',
       'https://u:p@hoteltechnologynews.com/a', 'https://news.google.com/x', 'https://hoteltechnologynews.com/a"b',
       'https://hoteltechnologynews.com:8080/a', '//hoteltechnologynews.com/a', '']
check('bad links refused', not any(f.safe_url(u) for u in bad))
check('publisher links accepted', f.safe_url('https://www.hoteltechnologynews.com/2026/12/a/', HTN))
check('link must belong to the credited publisher', not f.safe_url('https://skift.com/a', HTN))
check('removed publisher refused', not f.safe_url('https://hotelspeak.com/a'))
check('Hospitality Net: opinion and editorial only',
      bool(f.SECTIONS['Hospitality Net'].search('https://www.hospitalitynet.org/opinion/4136229/a'))
      and not f.SECTIONS['Hospitality Net'].search('https://www.hospitalitynet.org/news/4136229/a')
      and f.safe_url('https://www.hospitalitynet.org/opinion/4136229/a', 'Hospitality Net'))
check('non-English headline left out', not f.wanted('酒店人工智能新产品') and f.wanted('Accor’s café-style AI concierge'))
hop = f._SameSite()
req = f.urllib.request.Request('https://hoteltechnologynews.com/feed/')
try:
    hop.redirect_request(req, None, 301, 'moved', {}, 'https://evil.com/feed/')
    refused = False
except ValueError:
    refused = True
check('redirect to another site refused before it is followed', refused)

with tempfile.TemporaryDirectory() as d:
    f.OUT = Path(d) / 'archive.json'
    old = {'updated': '2026-01-01', 'items': [{'title': 'AI booking test', 'source': HTN, 'url': 'https://hoteltechnologynews.com/a',
                                               'date': NOW.strftime('%Y-%m-%d'), 'tier': 1}]}
    f.OUT.write_text(json.dumps(old), encoding='utf-8')
    before = f.OUT.read_bytes()

    def run(get):
        f.get = get
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            return f.main()

    for label, payload in [('empty rss', b'<?xml version="1.0"?><rss version="2.0"><channel></channel></rss>'),
                           ('html page', b'<!DOCTYPE html><html></html>'), ('blank', b''), ('garbage', b'xxx'),
                           ('links to another site', rss('AI thing', 'https://evil.com/x'))]:
        check(label + ': error, archive untouched', run(lambda u, p=payload: p) == 1 and f.OUT.read_bytes() == before)

    def down(u):
        raise OSError('down')
    check('network down: error, archive untouched', run(down) == 1 and f.OUT.read_bytes() == before)

    same = rss('AI booking test', 'https://hoteltechnologynews.com/a')
    check('nothing new: success, file and date unchanged', run(lambda u: same) == 0 and f.OUT.read_bytes() == before)
    other = rss('New chef appointed', 'https://hoteltechnologynews.com/w')
    check('only unrelated items: date unchanged', run(lambda u: other) == 0 and f.OUT.read_bytes() == before)
    new = rss('AI pricing arrives', 'https://hoteltechnologynews.com/b')
    check('new item: date moves', run(lambda u: new) == 0 and json.loads(f.OUT.read_text(encoding='utf-8'))['updated'] == NOW.strftime('%Y-%m-%d'))

    check('AI first, then sales and distribution, then the rest',
          [f.tier(x) for x in ('AI lifts hotel revenue', 'AI concierge opens', 'Direct bookings grow', 'New door locks')] == [1, 2, 3, 4])

    f.OUT.write_bytes(b'{broken')
    check('unreadable archive: error, untouched', run(lambda u: new) == 1 and f.OUT.read_bytes() == b'{broken')

# Only what has been read is shown, and the reading survives the next fetch.
today = NOW.strftime('%Y-%m-%d')
read = {'title': 'AI pricing study', 'source': HTN, 'url': 'https://hoteltechnologynews.com/r', 'date': today, 'checked': 'model'}
gone = {'title': 'AI tool news', 'url': 'https://hoteltechnologynews.com/g', 'date': today}
rows = f.merge([dict(x, ai_cat=False) for x in (read, dict(gone, source=HTN))], [read], NOW, [gone])
check('mark kept, turned-down item not brought back',
      [(r['url'], r.get('checked')) for r in rows] == [(read['url'], 'model')])

import en_review as rv


class Says:
    def __init__(self, keep):
        self.keep, self.asked = keep, 0

    def verdict(self, title, text, usable=None):
        self.asked += 1
        return {'keep': self.keep, 'model': 'm', 'reason': 'why'}


def item(title, url):
    return {'title': title, 'source': HTN, 'url': url, 'date': today}


TEXT = 'Hotels can plan rates for quiet dates by watching booking pace. ' * 10
feed = {rv.zh.key(u): (('Viewpoints',), TEXT) for u in (read['url'], gone['url'])}
no_page = lambda u: (_ for _ in ()).throw(OSError('down'))
data = {'items': [item('How Hotels Can Plan Rates', read['url']), item('Acme Launches Hotel Tool', gone['url']),
                  item('How to Choose a Hotel Partner', 'https://hoteltechnologynews.com/n')]}
model = Says(True)
shown, down, left, withdrawn = rv.review(data, [], feed, model, no_page)
check('read and passed: marked', data['items'][0].get('checked') == 'm')
check('launch refused without asking the model', [t for t, _ in down] == ['Acme Launches Hotel Tool'] and model.asked == 1)
check('cannot be read: kept off the page, tried again',
      [t for t, _ in left] == ['How to Choose a Hotel Partner'] and not data['items'][1].get('checked'))
check("a founder's own column refused by the author card",
      rv.en.refused('hnet', 'Hotel art that guests remember', (), TEXT + ' A B Hospitality Net Contributor A B is founder of Acme.', False))
check('a hotelier author is not refused for the card',
      not rv.en.refused('hnet', 'Hotel check-in advice', (), TEXT + ' A B Hospitality Net Contributor A B has led hotels for years.', False))
check('bought-in guest post refused by the rules',
      rv.en.refused('htn', 'How Hotels Can Prevent Attacks', ('Viewpoints',), 'By A B, HTN guest contributor - 1.1.2026 ' + TEXT))
data = {'items': [item('How Hyatt Unifies Its Teams', read['url'])]}
rv.review(data, [], feed, Says(True), no_page)
check("one hotel group's own news refused whatever the model says", data['items'] == [])
row = {'source_url': read['url'], 'status': 'published'}
data = {'items': [item('How Hotels Can Plan Rates', read['url'])]}
rv.review(data, [row], feed, Says(False), no_page)
check('model refusal: gone from the archive, withdrawn from the Chinese list',
      data['items'] == [] and len(data['turned_down']) == 1 and row.get('withdrawn'))

sys.exit(1 if failed else 0)
