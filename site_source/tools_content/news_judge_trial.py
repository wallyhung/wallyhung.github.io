"""Trial only: run the model over articles already judged by hand and count where it disagrees."""
import json, os, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import cn_media_news as cn, en_original_news as en, news_judge, robots_gate


def key(url):
    return url.split('?')[0].rstrip('/')


def english_texts():
    found = {}
    for page in range(1, 9):
        url = 'https://hoteltechnologynews.com/feed/' + ('?paged=%d' % page if page > 1 else '')
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': cn.AGENT}), timeout=30) as r:
                for link, title, _when, _cats, text in en.rows_of(r.read(4_000_000)):
                    found[key(link)] = (title, text)
        except (OSError, ValueError) as error:
            print('feed page %d not read: %s' % (page, str(error)[:80]))
        time.sleep(cn.PAUSE)
    return found


PREFERRED = ('z-ai/glm-5.3:free', 'google/gemma-4-31b-it:free', 'nvidia/nemotron-3-ultra-550b-a55b:free',
             'nvidia/nemotron-3.5-super-vl:free', 'google/gemma-4-26b-a4b-it:free', 'prime-intellect/intellect-4:free',
             'particle-ai/particle-1:free', 'recursive/flint-v1.1:free', 'nvidia/nemotron-3.5-lightning:free')


def answering():
    """One short question to each preferred model: those that answer now, in order of preference."""
    sample = ('携程调整酒店佣金规则', '市场监管部门发布通知，要求在线旅游平台不得强制酒店参加价格活动。' * 8)
    found = []
    for model in PREFERRED:
        start = time.time()
        try:
            a = news_judge.judge(model, *sample, tries=1)
            print('probe %s: answered in %ds (%s)' % (model, time.time() - start, a['category']), flush=True)
            found.append(model)
        except (OSError, ValueError, KeyError) as error:
            print('probe %s: no, %s' % (model, str(error)[:170].replace('\n', ' ')), flush=True)
        time.sleep(4)
    return found


def main(models):
    secret = os.environ.get('OPENROUTER_API_KEY', '')
    print('stored key: %d characters, begins like an OpenRouter key: %s, has spaces or line breaks inside: %s' % (
        len(secret.strip()), secret.strip().startswith('sk-or-'), len(secret.strip().split()) > 1), flush=True)
    print('key found inside it at position %d' % secret.find('sk-or-'), flush=True)
    request = urllib.request.Request('https://openrouter.ai/api/v1/key', headers={
        'Authorization': 'Bearer ' + news_judge.api_key()})
    with urllib.request.urlopen(request, timeout=30) as r:
        info = json.load(r)['data']
    print('key: spending limit %s, free tier %s' % (info.get('limit'), info.get('is_free_tier')), flush=True)
    robots_gate.install()
    models = models or answering()[:3]
    print('models to try: %s' % ', '.join(models), flush=True)
    if not models:
        raise SystemExit('STOP: no free model answered')
    cases = json.loads((HERE / 'news_judge_cases.json').read_text(encoding='utf-8'))
    feed = english_texts()
    web = cn.Polite(seconds=36000)
    ready, missing = [], []
    for case in cases:
        url = case['url']
        if case['lang'] == 'en':
            title, text = feed.get(key(url), ('', ''))
        else:
            try:
                raw = web(url)
                title = cn.clean(raw.decode('utf-8', 'replace').split('<title>')[-1].split('</title>')[0])
                text = cn.body_text(url, raw)
            except (OSError, ValueError) as error:
                print('not read %s: %s' % (url, str(error)[:80]))
                title, text = '', ''
        if len(text) < 200:
            missing.append(url)
        else:
            ready.append((case, title, text))
    print('articles read: %d, not readable: %d' % (len(ready), len(missing)), flush=True)
    for model in models:
        lines, right, let_in, lost, broken = [], 0, 0, 0, 0
        for case, title, text in ready:
            start = time.time()
            try:
                a = news_judge.judge(model, title, text, tries=4)
            except (OSError, ValueError, KeyError) as error:
                broken += 1
                lines.append('| 出错 | %s | %s |  | %s |' % ('收' if case['keep'] else '撤', title[:40], str(error)[:120].replace('|', '/').replace('\n', ' ')))
                print(model, lines[-1], flush=True)
                if broken >= 4 and not right:
                    print(model, 'gives up: every call fails', flush=True)
                    break
                continue
            ok = a['keep'] == case['keep']
            right += ok
            let_in += a['keep'] and not case['keep']
            lost += case['keep'] and not a['keep']
            lines.append('| %s | %s | %s | %s | %s/%s%s%s %s |' % (
                '对' if ok else '**错**', '收' if case['keep'] else '撤', title[:50].replace('|', '/'),
                a['title_zh'][:60].replace('|', '/') if case['lang'] == 'en' else '',
                a['category'], '供应商稿 ' if a['vendor_written'] else '', '夸一家 ' if a['promotes_one_company'] else '',
                '%ds' % (time.time() - start), a['reason'][:40].replace('|', '/').replace('\n', ' ')))
            print(model, lines[-1], flush=True)
            time.sleep(4)  # free models allow 20 calls a minute
        head = '## %s\n读到 %d 篇：判对 %d；不该收的放进来 %d；该收的挡掉 %d；出错 %d；读不到 %d\n' % (
            model, len(ready), right, let_in, lost, broken, len(missing))
        table = head + '\n| 结果 | 应该 | 原标题 | 模型翻的标题 | 模型理由 |\n|---|---|---|---|---|\n' + '\n'.join(lines) + '\n'
        print(head, flush=True)
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
                f.write(table)


if __name__ == '__main__':
    main(sys.argv[1:])
