"""English headlines are read before /en/news/ shows them. Runs right after they are collected.

Same standard as the Chinese list: the site's own rules first (vendor announcements, supplier articles, deals,
launches, praise pieces), then a free model reads the article. An item that passes is marked 'checked' and only
marked items are shown. One that is turned down moves to 'turned_down' so it is not fetched or read again. One
that cannot be read now stays unmarked, off the page, and is read in a later run. Nothing is committed here.
"""
import json, os, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / 'site_source')]
import robots_gate
import cn_media_news as cn
import en_ai_news_fetch as headlines
import en_original_news as en
import news_judge
import zh_from_english as zh

ARCHIVE = ROOT / 'site_source' / 'content' / 'en_ai_news.json'
ARTICLES = ROOT / 'site_source' / 'content' / 'articles.json'
SAME_STORY = 'same story is already listed'
# A headline naming one hotel group is that group's own news, unless something happened to it. Not left to the
# free model: it answered the same such article differently on two runs.
HAPPENED = re.compile(r'\b(fine[ds]?|breach\w*|hack\w*|lawsuits?|sue[ds]?|court|regulat\w+|bans?|banned|strikes?|outage)\b', re.I)


def article_page(url, rules):
    """(text, why not) from the publisher's article page, for items its feeds no longer carry."""
    if not headlines.may_fetch(url, rules):
        raise ValueError('robots deny')
    # Hospitality Net is read by the reader this site has always used for it, under the site's own name
    raw = en.get(url) if en.SOURCES['hnet']['link'].fullmatch(url) else headlines.get(url)
    time.sleep(cn.PAUSE)
    if en.DIGEST.search(raw):
        return '', 'round-up of several stories'
    if en.SUPPLIER_CARD.search(raw):
        return '', 'supplier article or sales pitch'
    return en.article_text(raw), ''


def code_of(item):
    return next((code for code, spec in en.SOURCES.items() if spec['name'] == item['source']), None)


def decide(item, feed, listed, reviewer, page):
    """('keep', who) / ('no', reason) / ('wait', why). `listed` is the Chinese list's record of this address."""
    if listed and listed.get('withdrawn'):
        return 'no', 'withdrawn from the Chinese list: %s' % listed['withdrawn']
    if listed and listed['status'] == 'rejected' and SAME_STORY not in listed.get('review', ''):
        return 'no', listed.get('review', 'turned down for the Chinese list')
    if en.BRAND_TITLE.search(item['title']) and not HAPPENED.search(item['title']):
        return 'no', "rule: one hotel group's own news"
    source = code_of(item)
    categories, text = feed or ((), '')
    if source and not text:
        why = en.refused(source, item['title'])  # the headline alone may settle it: no page to open then
        if why == 'personnel, deal, award, launch or promotion':
            return 'no', why
        try:
            text, why = page(item['url'])
        except (OSError, ValueError) as error:
            return 'wait', 'article page not readable: %s' % str(error)[:60]
        if why:
            return 'no', why
    if len(text) < 400:
        return 'wait', 'article text not available'
    if source:
        why = en.refused(source, item['title'], categories, text, full=source == 'htn')
    else:
        why = 'personnel, deal, award, launch or promotion' if en.REFUSED.search(item['title']) else ''
    if why:
        return 'no', 'rule: ' + why
    try:
        answer = reviewer.verdict(item['title'], text)
    except ValueError as error:
        return 'wait', str(error)[:160]
    if not answer['keep']:
        return 'no', ('%s：%s' % (answer['model'], answer['reason']))[:120]
    return 'keep', answer['model']


def review(data, rows, texts, reviewer, page):
    """Marks and sorts the archive in place, and withdraws from the Chinese rows what is turned down here.
    Returns (shown now, turned down now, still waiting, headlines withdrawn from the Chinese list)."""
    listed = {zh.key(r.get('source_url', '')): r for r in rows}
    items, shown, down, left, withdrawn = [], [], [], [], []
    for item in data['items']:
        if item.get('checked'):
            items.append(item)
            continue
        url = zh.key(item['url'])
        verdict, note = decide(item, texts.get(url), listed.get(url), reviewer, page)
        if verdict == 'keep':
            items.append(dict(item, checked=note))
            shown.append(item['title'])
        elif verdict == 'wait':
            items.append(item)
            left.append((item['title'], note))
        else:
            data.setdefault('turned_down', []).append(
                {'title': item['title'], 'url': item['url'], 'date': item['date'], 'reason': note})
            down.append((item['title'], note))
            record = listed.get(url)
            if record and record['status'] == 'published' and not record.get('withdrawn'):
                record['withdrawn'] = '公司宣传或供应商稿'
                withdrawn.append(item['title'])
    data['items'] = items
    return shown, down, left, withdrawn


def main():
    robots_gate.install()
    data = json.loads(ARCHIVE.read_text(encoding='utf-8'))
    if all(x.get('checked') for x in data['items']):
        print('every headline has been checked')
        return 0
    before = ARTICLES.read_bytes()
    rows = json.loads(before)
    rules = {}
    shown, down, left, withdrawn = review(data, rows, zh.feed_texts(), news_judge.Reviewer(),
                                          lambda url: article_page(url, rules))
    report = ['英文页：新上 %d 条；不收 %d；没查成、不显示、下次再查 %d' % (len(shown), len(down), len(left))]
    report += ['上页面：' + t for t in shown] + ['不收：%s（%s）' % x for x in down]
    report += ['下次再查：%s（%s）' % x for x in left] + ['中文页一并撤下：' + t for t in withdrawn]
    print('\n'.join(report))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('\n\n'.join(report) + '\n')
    ARCHIVE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    if withdrawn:
        out = (json.dumps(rows, ensure_ascii=False, indent=2) + '\n').encode()
        ARTICLES.write_bytes(out.replace(b'\n', b'\r\n') if b'\r\n' in before else out)
        print('Chinese pages written: %s' % zh.rebuild(before))
    if not shown and any('no free model' in why for _, why in left):
        print('::error::no free model answered; nothing unread is shown')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
