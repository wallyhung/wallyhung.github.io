"""English site's headlines -> Chinese news list. Runs after the English headlines are collected.

Only what the Chinese list does not have yet is looked at. Each article is read (the site's own rules, then a
free model) before its translated headline is listed. One that cannot be read now waits for the next run; one
that is turned down is recorded so it is not read again. Nothing is committed here: the workflow does that.
"""
import json, os, re, shutil, sys, tempfile, time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / 'site_source')]
import robots_gate
import cn_media_news as cn
import en_ai_news_fetch as headlines
import en_original_news as en
import news_judge
from content_support import validate, fingerprint

WINDOW = timedelta(days=21)
APPROVAL = 'model_read_translated_headline_v1'


def key(url):
    return url.split('?')[0].rstrip('/')


def waiting_items(rows, items, today):
    """Headlines of the last three weeks that the Chinese list has neither listed nor turned down."""
    have = {key(r.get('source_url', '')) for r in rows}
    return [x for x in items if x.get('checked') and key(x['url']) not in have and date.fromisoformat(x['date']) >= today - WINDOW]


def feed_texts():
    """Article text and categories, from the publisher's own feeds that the headline list comes from."""
    texts = {}
    for feed in headlines.SOURCES[en.SOURCES['htn']['name']][1]:
        try:
            for url, _title, _when, categories, text in en.rows_of(headlines.get(feed)):
                texts[key(url)] = (categories, text)
        except (OSError, ValueError) as error:
            print('feed not read: %s %s' % (feed, str(error)[:80]))
        time.sleep(cn.PAUSE)
    return texts


def usable_title(title, source):
    """A plain Chinese headline whose figures all stand in the original."""
    title = title.strip()
    return bool(6 <= len(title) <= 60 and re.search(r'[\u4e00-\u9fff]', title)
                and not re.search(r'[<>\x00-\x1f]|https?://', title) and news_judge.numbers(title) <= news_judge.numbers(source))


def record(item, title):
    url, day = key(item['url']), item['date']
    slug = re.sub(r'[^a-z0-9-]', '', url.split('/')[-1].lower())
    code = next((c for c, spec in en.SOURCES.items() if spec['name'] == item['source']), 'htn')
    theme = en.theme_of(item['title'])
    r = dict(
        id=('%s-%s-%s' % (code, day, slug))[:80].rstrip('-'), kind='news', title=title,
        summary='原题：%s。中文标题为本站翻译。' % item['title'].rstrip('.'),
        card_summary='英文报道，中文标题为本站翻译。', impact=cn.IMPACT, source_name=item['source'],
        source_url=item['url'], category=theme or '行业动态', published_at=day + 'T00:00:00+00:00',
        original_date_type='publisher_date', status='published', public_approved=True, source_verified=True,
        source_id=code + '_title_zh', rights_url='https://%s/' % item['url'].split('/')[2], approval_basis=APPROVAL,
        language='en', facts={'headline': item['title'], 'publication': day, 'source': code})
    if theme:
        r['theme'] = theme
    else:
        r['theme_unclassified'] = True
        r['theme_unclassified_reason'] = '英文标题里没有可靠的主题关键词；保留在「全部」。'
    return r


def decide(rows, waiting, texts, reviewer):
    """(rows with the new records, listed titles, turned-down titles, addresses still waiting)."""
    rows, added, down, left = list(rows), [], [], []
    for item in waiting:
        url = key(item['url'])
        categories, text = texts.get(url, ((), ''))
        if text and item['source'] == en.SOURCES['htn']['name']:
            why = en.refused('htn', item['title'], categories, text)
        else:
            why = ('personnel, deal, award, launch or promotion'
                   if en.REFUSED.search(item['title']) and not en.HOWTO.match(item['title']) else '')
        entry = None
        if why:
            entry = news_judge.turned_down(record(item, item['title']), 'rule: ' + why)
        elif not text:
            left.append((url, 'article text not available'))
        else:
            try:
                answer = reviewer.verdict(item['title'], text,
                                          lambda a: usable_title(a['title_zh'], item['title'] + ' ' + text))
            except ValueError as error:
                left.append((url, str(error)[:160]))
            else:
                if not answer['keep']:
                    entry = news_judge.turned_down(record(item, item['title']), answer)
                else:
                    entry = record(item, answer['title_zh'].strip())
                    if cn.reported(entry, rows):
                        entry = news_judge.turned_down(entry, 'same story is already listed')
        if entry is None:
            continue
        validate(entry)
        if any(x['id'] == entry['id'] or fingerprint(x) == fingerprint(entry) for x in rows):
            continue
        rows.append(entry)
        (added if entry['status'] == 'published' else down).append(entry['title'])
    return rows, added, down, left


def rebuild(before):
    """Write only the pages the new records change; stop if a page on disk is not what the old records give."""
    from build_preview import build
    files = lambda r: {f.relative_to(r).as_posix(): f.read_bytes() for f in r.rglob('*') if f.is_file()}
    with tempfile.TemporaryDirectory() as t:
        built = []
        for name, content in (('old', before), ('new', None)):
            src = Path(t) / name / 'src'
            shutil.copytree(ROOT / 'site_source', src, ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copytree(ROOT / 'en' / 'skills' / 'download', Path(t) / name / 'en' / 'skills' / 'download')
            if content is not None:
                (src / 'content' / 'articles.json').write_bytes(content)
            build(src, Path(t) / name / 'out', False)
            built.append(files(Path(t) / name / 'out'))
    old, new = built
    changed = []
    for k in sorted(old.keys() | new.keys()):
        if old.get(k) == new.get(k):
            continue
        current = (ROOT / k).read_bytes() if (ROOT / k).is_file() else None
        if (current or b'').replace(b'\r\n', b'\n') != old.get(k, b'').replace(b'\r\n', b'\n') or k not in new:
            sys.exit('STOP: page on disk differs from the build, or would be deleted: ' + k)
        (ROOT / k).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / k).write_bytes(new[k])
        changed.append(k)
    return changed


def main():
    robots_gate.install()
    target = ROOT / 'site_source' / 'content' / 'articles.json'
    before = target.read_bytes()
    rows = json.loads(before)
    items = json.loads((ROOT / 'site_source' / 'content' / 'en_ai_news.json').read_text(encoding='utf-8'))['items']
    waiting = waiting_items(rows, items, date.today())
    if not waiting:
        print('nothing is waiting for a Chinese headline')
        return 0
    texts, rules = feed_texts(), {}
    import en_review  # here, not at the top: en_review itself builds on this module
    for item in waiting:
        if key(item['url']) not in texts:  # a publisher whose feed carries no text
            try:
                text, _why = en_review.article_page(item['url'], rules)
            except (OSError, ValueError) as error:
                print('page not read: %s %s' % (item['url'], str(error)[:80]))
                continue
            if text:
                texts[key(item['url'])] = ((), text)
    rows, added, down, left = decide(rows, waiting, texts, news_judge.Reviewer())
    report = ['英文 → 中文：要看 %d 条；上页面 %d；不收 %d；没查成、下次再查 %d' % (len(waiting), len(added), len(down), len(left))]
    report += ['上页面：' + t for t in added] + ['不收：' + t for t in down] + ['下次再查：%s（%s）' % x for x in left]
    print('\n'.join(report))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('\n\n'.join(report) + '\n')
    if added or down:
        out = (json.dumps(rows, ensure_ascii=False, indent=2) + '\n').encode()
        target.write_bytes(out.replace(b'\n', b'\r\n') if b'\r\n' in before else out)
        print('pages written: %s' % rebuild(before))
    # Every item that needed a model got no answer: say so loudly, after what was decided has been kept.
    no_answer = [x for x in left if 'no free model' in x[1]]
    if no_answer and not added:
        print('::error::no free model answered; nothing unread was listed')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
