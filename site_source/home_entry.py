"""Bilingual home entry points and excerpts from the public report samples."""
from html import escape


SAMPLE_PATHS = {
    'H01': '/skills/skill-01/sample/rate-board.html',
    'H04': '/skills/skill-02/sample/report.html',
}

COPY = {
    'zh': {
        'title': '用 AI 做好酒店生意',
        'paths': (
            ('我想用 AI 做好酒店工作', '查竞对房价、分析点评、找客户。',
             ('探索 AI 工具', '/skills/'), ('学习 AI 课程', '/training/')),
            ('我想改善酒店生意', '没有商业团队，也能做好酒店生意。',
             ('查看经营诊断', '/reports/'), ('咨询与陪跑', '/consult/')),
        ),
        'legend': '切换报告样例',
        'tabs': ('竞对价格调查', '酒店点评分析'),
        'fictional': '虚构示例数据',
        'rate_note': '12 月 25 日入住 · 美元',
        'rate_title': '同一晚，一家涨了 <span class="nb">22 美元</span>，另一家降了 <span class="nb">16 美元</span>',
        'rate_context': '两次查价间隔 24 小时，以下是 5 家酒店中的 3 家。',
        'rate_headers': ('酒店', '现价', '较上次'),
        'hotels': ('你的酒店', '中央公园酒店', '海湾套房酒店'),
        'rate_takeaway': '海湾套房酒店降价后，仍比你的酒店贵 11 美元。',
        'review_note': '海景酒店 · 160 条点评',
        'review_title': '点评平均 8.6 分，抱怨噪音的点评平均 4.7 分',
        'review_context': '满分 10 分。一条点评可能提到多个问题。',
        'review_headers': ('抱怨主题', '点评条数'),
        'themes': ('噪音', '维修', '早餐与餐饮'),
        'review_takeaway': '按房号登记噪音和维修问题，确认是否集中在少数房间。',
        'full': ('看完整价格板', '看完整点评报告'),
        'request': ('竞对价格申请说明', '点评报告申请说明'),
    },
    'en': {
        'title': 'Put AI to work at your hotel',
        'paths': (
            ('Use AI in my daily work', 'Track competitor rates, analyse reviews and find new clients.',
             ('Explore AI tools', '/en/skills/'), ('Browse AI training', '/en/training/')),
            ("Improve my hotel's performance", 'Run a better hotel business without a commercial team.',
             ('Diagnostics', '/en/reports/'), ('Consulting & coaching', '/en/consulting/')),
        ),
        'legend': 'Choose a report sample',
        'tabs': ('Competitor rates', 'Guest reviews'),
        'fictional': 'Fictional sample data',
        'rate_note': 'Check-in 25 Dec · USD',
        'rate_title': 'Same night. One rival raised its rate by $22. Another cut it by $16.',
        'rate_context': 'Three of five hotels shown. Rates were checked 24 hours apart.',
        'rate_headers': ('Hotel', 'Rate', 'Change'),
        'hotels': ('Your hotel', 'Central Park', 'Bay Suites'),
        'rate_takeaway': 'Even after the cut, Bay Suites is still $11 more expensive than your hotel.',
        'review_note': 'Seaview Hotel · 160 reviews',
        'review_title': 'An average of 8.6 across all reviews, and 4.7 among noise complaints',
        'review_context': 'Scores are out of 10. One review may mention several issues.',
        'review_headers': ('Complaint topic', 'Reviews'),
        'themes': ('Noise', 'Maintenance', 'Breakfast and dining'),
        'review_takeaway': 'Log noise and maintenance complaints by room to see whether they recur in a few rooms.',
        'full': ('Full rate board (Chinese)', 'Full review report (Chinese)'),
        'request': ('Rate report request details', 'Review report request details'),
    },
}


def render(lang):
    c = COPY[lang]
    report_root = '/en/reports/' if lang == 'en' else '/reports/'
    paths = ''.join(
        f'<section class="hm-path"><h2>{escape(title)}</h2><p>{escape(desc)}</p>'
        f'<div class="hm-path-links"><a href="{href1}">{escape(first)} <span aria-hidden="true">→</span></a>'
        f'<a href="{href2}">{escape(second)} <span aria-hidden="true">→</span></a></div></section>'
        for title, desc, (first, href1), (second, href2) in c['paths']
    )
    rates = ''.join(
        f'<tr><th scope="row">{hotel}</th><td>{rate}</td>'
        f'<td class="hm-move"><span class="hm-move-bar" aria-hidden="true" style="--move:{abs(change) / 22 * 48:.1f}%">'
        f'<i class="{"hm-down" if change < 0 else ""}"></i></span>'
        f'<b>{format(change, "+").replace("-", "−")}</b></td></tr>'
        for hotel, rate, change in zip(c['hotels'], (346, 350, 357), (6, 22, -16))
    )
    reviews = ''.join(
        f'<tr><th scope="row">{theme}</th><td><span class="hm-review-bar" aria-hidden="true">'
        f'<i style="width:{count / 11:.1%}"></i></span><b>{count}</b></td></tr>'
        for theme, count in zip(c['themes'], (11, 9, 6))
    )
    panels = []
    for index, (kind, code, rows) in enumerate((('rate', 'H01', rates), ('review', 'H04', reviews))):
        headers = ''.join(f'<th scope="col">{value}</th>' for value in c[kind + '_headers'])
        panels.append(f'''
<div class="hm-sample-panel hm-{kind}-panel">
<div class="hm-sample-meta"><strong>{c['fictional']}</strong><span>{c[kind + '_note']}</span></div>
<h2 id="hm-{kind}-title">{c[kind + '_title']}</h2>
<p class="hm-sample-context">{c[kind + '_context']}</p>
<table class="hm-sample-table" aria-labelledby="hm-{kind}-title"><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table>
<p class="hm-takeaway">{c[kind + '_takeaway']}</p>
<div class="hm-sample-links"><a href="{SAMPLE_PATHS[code]}" hreflang="zh-Hans" target="_blank" rel="noopener">{c['full'][index]} <span aria-hidden="true">↗</span></a>
<a href="{report_root}{code.lower()}/">{c['request'][index]} <span aria-hidden="true">→</span></a></div>
</div>''')
    return f'''
<section class="hm-entries"><div class="wrap hm-entry-grid">
<div class="hm-entry-copy"><h1>{c['title']}</h1><div class="hm-paths">{paths}</div></div>
<fieldset class="hm-samples"><legend class="hm-visually-hidden">{c['legend']}</legend>
<input class="hm-visually-hidden" id="hm-rate" type="radio" name="hm-sample" checked>
<input class="hm-visually-hidden" id="hm-review" type="radio" name="hm-sample">
<div class="hm-sample-switch"><label for="hm-rate">{c['tabs'][0]}</label><label for="hm-review">{c['tabs'][1]}</label></div>
{''.join(panels)}
</fieldset>
</div></section>'''
