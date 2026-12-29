"""Navigation, lists and retired content redirects shared by the two sites."""

from html import escape
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
LABELS = {
    'zh': ('经营分享', '听播客', '看文章', '更多'),
    'en': ('Podcast & Articles', 'Podcast', 'Articles', 'More'),
}
OLD_PATH = re.compile(r'(?:en/)?news/(?:[a-z0-9][a-z0-9-]*/)*index\.html')


def tabs(lang, current):
    prefix = '/en' if lang == 'en' else ''
    title, podcast, articles, _ = LABELS[lang]
    links = []
    for column, label, route in (('podcast', podcast, 'podcast'), ('articles', articles, 'newsletter')):
        selected = ' aria-current="page"' if column == current else ''
        links.append(f'<a href="{prefix}/{route}/"{selected}>{label}</a>')
    return f'<nav class="oh-tabs" aria-label="{escape(title)}">' + ''.join(links) + '</nav>'


def paged(rows, lang):
    """Render six items immediately. All entries remain available with JS disabled."""
    markup = ''.join(rows)
    if len(rows) <= 6:
        return f'<div class="oh-content-list">{markup}</div>'
    # Scope the control to this list and keep ordinary links keyboard accessible.
    more = LABELS[lang][3]
    return f'''<div class="oh-content-list" id="contentRows">{markup}</div>
<div class="oh-more-wrap"><button type="button" class="oh-more" id="contentMore" aria-controls="contentRows" hidden>{more}</button></div>
<script>
(function () {{
  const rows = Array.from(document.getElementById('contentRows').children);
  const more = document.getElementById('contentMore');
  let shown = 6;
  function render() {{
    rows.forEach((row, index) => {{ row.hidden = index >= shown; }});
    more.hidden = shown >= rows.length;
  }}
  more.addEventListener('click', () => {{
    const firstNew = rows[shown];
    shown += 6;
    render();
    const link = firstNew?.querySelector('a');
    if (link) link.focus({{preventScroll: true}});
  }});
  render();
}})();
</script>'''


STYLE = '''<style>
.oh-page .oh-content-title{margin-bottom:12px}
.oh-content-list{max-width:900px}
.oh-content-row{display:grid;grid-template-columns:108px 1fr;gap:12px;padding:11px 0;border-bottom:1px solid var(--line,#dbe6e2)}
.oh-content-row time{color:var(--muted,#4a6360);font-size:14px}
.oh-content-row h2,.oh-content-row h3{margin:0;font-size:17px;line-height:1.35}
.oh-content-row p{margin:4px 0 0;font-size:14px;line-height:1.45;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.oh-content-list [hidden],#contentMore[hidden]{display:none!important}
.oh-content-list .oh-issue-feature{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);align-items:center;gap:20px;border-bottom:1px solid var(--line,#dbe6e2);padding:16px 0}
.oh-issue-feature h2{font-size:20px;margin:5px 0 0}
.oh-issue-feature img{width:100%;height:auto;display:block;border-radius:8px}
.oh-newsletter-actions{display:flex;gap:8px 12px;flex-wrap:wrap;margin:10px 0 6px}
.oh-pod-platforms.oh-content-platforms{gap:6px 12px;flex-wrap:wrap;margin:8px 0 12px}
.oh-content-platforms a{font-size:14px}
@media(max-width:560px){
  .oh-content-row{grid-template-columns:1fr;gap:2px;padding:8px 0}
  .oh-content-list .oh-issue-feature{gap:10px;padding:11px 0;grid-template-columns:minmax(0,1fr)}
  .oh-issue-feature h2{font-size:16px}
  .oh-newsletter-actions{gap:7px}
  .oh-newsletter-actions a{padding:7px 10px;min-height:36px;font-size:13px}
}
</style>'''


def redirects(out, site_base, lang):
    paths = json.loads((ROOT / 'content/retired_news_paths.json').read_text(encoding='utf-8'))
    english = lang == 'en'
    target = '/en/podcast/' if english else '/podcast/'
    title = 'Podcast & Articles' if english else '经营分享'
    label = 'Continue to Podcast & Articles' if english else '前往经营分享'
    for path in paths:
        if not OLD_PATH.fullmatch(path):
            raise ValueError(f'Invalid retired content path: {path}')
        if path.startswith('en/') != english:
            continue
        file = Path(out) / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(
            f'<!doctype html>\n<html lang="{lang}"><head><meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>\n'
            f'<meta name="robots" content="noindex,follow"><meta http-equiv="refresh" content="0;url={target}">\n'
            f'<link rel="canonical" href="{site_base}{target}"></head>\n'
            f'<body><p><a href="{target}">{escape(label)}</a></p></body></html>\n',
            encoding='utf-8', newline='\n',
        )
