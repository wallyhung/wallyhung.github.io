"""Generate the website archive from approved newsletter issues."""

import content_columns
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
LINK = re.compile(r'\[([^\]\n]+)\]\((https?://[^\s)]+)\)')
TEXT = {
    'en': ('Articles', 'The Hotel Business · Articles by Ludan Zhang on hotel operations and AI.',
           'All articles', 'Read in English', 'Subscribe by email', 'Subscribe on LinkedIn'),
    'zh': ('看文章', 'The Hotel Business · 张露丹的酒店经营与 AI 文章。', '全部文章', '阅读中文版',
           '订阅英文邮件', '在领英订阅英文简报'),
}


def read():
    manifest = ROOT / 'content/newsletter.json'
    if not manifest.is_file():
        return '', []
    catalog = json.loads(manifest.read_text(encoding='utf-8'))
    linkedin = catalog.get('linkedin', '')
    if linkedin:
        url = urlsplit(linkedin)
        if (url.scheme != 'https' or url.netloc not in ('linkedin.com', 'www.linkedin.com')
                or not url.path.startswith(('/newsletters/', '/build-relation/newsletter-follow'))):
            raise ValueError('Use the verified LinkedIn newsletter link, not a profile link')
    issues = sorted(catalog['issues'], key=lambda issue: (issue['date'], issue['slug']))
    seen = set()
    for index, issue in enumerate(issues):
        slug = issue['slug']
        if not SLUG.fullmatch(slug) or slug in seen:
            raise ValueError(f'Invalid or repeated newsletter slug: {slug}')
        seen.add(slug)
        if date.fromisoformat(issue['date']).isoformat() != issue['date']:
            raise ValueError(f'Use YYYY-MM-DD for {slug}')
        cover = issue['cover']
        if cover not in {f'{slug}.{ext}' for ext in ('jpg', 'jpeg', 'png', 'webp')}:
            raise ValueError(f'Cover filename must match issue slug: {slug}')
        if not (ROOT / 'assets/img/newsletter' / cover).is_file():
            raise ValueError(f'Cover missing for {slug}')
        if 'zh' not in issue and index != 0:
            raise ValueError(f'Missing Chinese edition for {slug}')
        for lang in ('en', 'zh'):
            if lang == 'zh' and lang not in issue:
                continue
            fields = issue[lang]
            if not all(isinstance(fields.get(key), str) and fields[key].strip()
                       for key in ('title', 'summary', 'cover_alt', 'body')):
                raise ValueError(f'Incomplete {lang} edition for {slug}')
    return linkedin, issues


def archive(lang):
    return '/en/newsletter/' if lang == 'en' else '/newsletter/'


def urls(issues):
    return [
        path for lang in TEXT if any(lang in issue for issue in issues)
        for path in [archive(lang)] + [archive(lang) + issue['slug'] + '/' for issue in issues if lang in issue]
    ]


def linkedin_link(linkedin, lang='en'):
    if not linkedin:
        return ''
    return (f'<a href="{escape(linkedin)}" target="_blank" rel="noopener noreferrer">'
            f'{TEXT[lang][5]}</a>')


def inline(text):
    parts = []
    start = 0
    for match in LINK.finditer(text):
        parts.append(escape(text[start:match.start()]))
        label, href = match.groups()
        parts.append(f'<a href="{escape(href)}" rel="noopener noreferrer">{escape(label)}</a>')
        start = match.end()
    return ''.join(parts) + escape(text[start:])


def render_body(text):
    blocks = []
    for block in re.split(r'\n[ \t]*\n', text.strip()):
        lines = block.splitlines()
        if len(lines) == 1 and lines[0].startswith('## '):
            blocks.append(f'<h2>{inline(lines[0][3:])}</h2>')
        elif all(re.fullmatch(r'\d+\. .+', line) for line in lines):
            start = int(lines[0].split('.', 1)[0])
            items = ''.join(f'<li>{inline(line.split(". ", 1)[1])}</li>' for line in lines)
            blocks.append(f'<ol start="{start}">{items}</ol>')
        elif all(line.startswith('- ') for line in lines):
            blocks.append('<ul>' + ''.join(f'<li>{inline(line[2:])}</li>' for line in lines) + '</ul>')
        else:
            blocks.append(f'<p>{inline(" ".join(lines))}</p>')
    return '\n'.join(blocks)


def alternates(site, en, zh):
    if not zh:
        return ''
    return (f'<link rel="alternate" hreflang="en" href="{site}{en}">'
            f'<link rel="alternate" hreflang="zh-Hans" href="{site}{zh}">')


def subscribe(lang, linkedin):
    alternate = ' hreflang="en"' if lang == 'zh' else ''
    social = (f'<a class="outline-action" href="{escape(linkedin)}" target="_blank" '
              f'rel="noopener noreferrer">{TEXT[lang][5]}</a>') if linkedin else ''
    return ('<div class="oh-newsletter-actions">'
            f'<a class="primary-action" href="/en/register/"{alternate}>{TEXT[lang][4]}</a>'
            f'{social}</div>')


def build(page, site, linkedin, issues, lang, contact=''):
    translated = [issue for issue in issues if lang in issue]
    if not translated:
        return
    root, labels = archive(lang), TEXT[lang]
    localized = any('zh' in issue for issue in issues)
    other = archive('zh' if lang == 'en' else 'en')
    newest, *older = reversed(translated)
    fields = newest[lang]
    href = root + newest['slug'] + '/'
    image = '/assets/img/newsletter/' + newest['cover']
    rows = [
        f'<article class="oh-issue-feature"><a href="{href}">'
        f'<img src="{image}" alt="{escape(fields["cover_alt"])}"></a>'
        f'<div><time datetime="{newest["date"]}">{newest["date"]}</time>'
        f'<h2><a href="{href}">{escape(fields["title"])}</a></h2><p>{escape(fields["summary"])}</p></div></article>'
    ]
    rows.extend(
        f'<article class="oh-content-row"><time datetime="{issue["date"]}">{issue["date"]}</time>'
        f'<div><h2><a href="{root}{issue["slug"]}/">{escape(issue[lang]["title"])}</a></h2></div></article>'
        for issue in older
    )
    site_title = 'Oriental Horizon' if lang == 'en' else '新视野酒店服务'
    page(root.strip('/') + '/index.html', labels[0] + ' | ' + site_title, labels[1],
         f'<main id="main" class="oh-page"><div class="wrap">{content_columns.tabs(lang, "articles")}'
         f'<h1 class="oh-content-title">{labels[0]}</h1><p class="oh-lead">{labels[1]}</p>'
         f'{subscribe(lang, linkedin)}{content_columns.paged(rows, lang)}</div>{contact}</main>',
         cur='insight', lang=lang,
         extra_head=content_columns.STYLE + alternates(site, archive('en'), archive('zh') if localized else ''),
         alt_href=other if localized else None)

    for issue in translated:
        fields = issue[lang]
        tail = issue['slug'] + '/'
        alternate = other + tail if 'zh' in issue else None
        image = f'/assets/img/newsletter/{issue["cover"]}'
        caption = escape(fields['cover_alt'])
        title = escape(fields['title'])
        author = 'Ludan Zhang' if lang == 'en' else '张露丹'
        summary = escape(fields['summary'])
        translated_link = (f'<a href="{alternate}" hreflang="{"zh-Hans" if lang == "en" else "en"}">'
                           f'{TEXT["zh" if lang == "en" else "en"][3]}</a>' if alternate else '')
        content = (
            f'<main id="main" class="oh-page oh-article"><article class="wrap">'
            f'<p class="oh-back"><a href="{root}">{labels[2]}</a> {translated_link}</p>'
            f'<h1>{title}</h1><p>{author} · <time datetime="{issue["date"]}">{issue["date"]}</time></p>'
            f'<p class="oh-lead">{summary}</p>'
            f'<img src="{image}" alt="{caption}" style="display:block;width:100%;height:auto;border-radius:12px">'
            f'{render_body(fields["body"])}{subscribe(lang, linkedin)}</article></main>'
        )
        page((root + tail).strip('/') + '/index.html', title, summary, content, cur='insight', lang=lang,
             extra_head=content_columns.STYLE + alternates(site, archive('en') + tail, archive('zh') + tail if alternate else ''),
             alt_href=alternate or (other if localized else None))
