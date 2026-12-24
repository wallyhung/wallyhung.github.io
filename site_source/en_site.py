# -*- coding: utf-8 -*-
"""English site (/en/...) — top-level column skeleton.

Kept in its own file so the shared Chinese generator (build_site.py) only needs a single call:
    import en_site; en_site.build(page, art, ctx)
Rules for this file:
  * English pages link only to English pages (the only exceptions are the language switch and links
    explicitly labelled "(Chinese)").
  * Nothing here may say a skill, course or tool is "available" unless it really is.
  * No prices, no invented cases, no invented client numbers.
"""
import os

# English URL  ->  Chinese counterpart (None = no Chinese counterpart)
EN_TO_ZH = {
    '/en/': '/',
    '/en/consulting/': '/consult/',
    '/en/skills/': '/skills/',
    '/en/tools/': None,
    '/en/training/': '/training/',
    '/en/training/lesson-01/': '/training/lesson-01/',
    '/en/training/lesson-02/': '/training/lesson-02/',
    '/en/news/': '/news/',
    '/en/about/': '/about/',
}

EN_URLS = list(EN_TO_ZH.keys())


def _head(site_base, en_path, title, desc):
    """canonical + hreflang + twitter card for one English page (appended to the shared <head>)."""
    zh = EN_TO_ZH.get(en_path)
    out = ['<style>@media(min-width:1001px){html[lang=en] .public-links,html[lang=en] .nav-actions{gap:10px}'
           'html[lang=en] .public-links a{font-size:13.5px}}'
           'html[lang=en] .auth-login,html[lang=en] .auth-account{display:none!important}'
           '@media(max-width:1000px){html[lang=en] .quick-nav{display:none}}</style>',
           '<link rel="canonical" href="%s%s">' % (site_base, en_path),
           '<meta property="og:url" content="%s%s">' % (site_base, en_path),
           '<meta property="og:locale" content="en">',
           '<meta property="og:site_name" content="Oriental Horizon">',
           '<meta name="twitter:card" content="summary_large_image">',
           '<meta name="twitter:title" content="%s">' % title,
           '<meta name="twitter:description" content="%s">' % desc]
    out.append('<link rel="alternate" hreflang="en" href="%s%s">' % (site_base, en_path))
    if zh:
        out.append('<link rel="alternate" hreflang="zh-Hans" href="%s%s">' % (site_base, zh))
    out.append('<link rel="alternate" hreflang="x-default" href="%s%s">' % (site_base, en_path))
    return '\n'.join(out) + '\n'


def _hero(h1, lead, ctas=True):
    cta = ''
    if ctas:
        cta = ('<div class="oh-hero-cta"><a class="primary-action" href="/en/about/#contact">Talk to us</a>'
               '<a class="outline-action" href="/en/consulting/#how">See how we work</a></div>')
    return ('<section class="oh-hero"><div class="wrap"><div class="oh-hero-in">'
            '<h1>%s</h1><p class="oh-hero-sub">%s</p>%s</div></div></section>' % (h1, lead, cta))


def _cards(items):
    """items: list of (number, title, [bullets])"""
    out = ['<div class="ohx-biz%s">' % (' ohx-biz4' if len(items) == 4 else '')]
    for n, t, bullets in items:
        # one sentence reads better as a paragraph than as a half-width bullet
        text = '<p>%s</p>' % bullets[0] if len(bullets) == 1 else '<ul class="ohx-kw">%s</ul>' % ''.join('<li>%s</li>' % b for b in bullets)
        num = '<span class="ohx-n">%s</span>' % n if n else ''
        out.append('<article class="ohx-card">%s<h3>%s</h3>%s</article>' % (num, t, text))
    out.append('</div>')
    return ''.join(out)


def _section(h2, inner, alt=False, sid=''):
    return ('<section class="oh-section%s"%s><div class="wrap"><div class="oh-sec-head"><h2>%s</h2></div>%s</div></section>'
            % (' alt' if alt else '', (' id="%s"' % sid) if sid else '', h2, inner))


def _talk_strip(ctx):
    return _section('Talk to us', (
        '<p class="oh-lead">Tell us about your hotel and the problem you most want to solve. '
        'We will reply by email or WhatsApp.</p>'
        '<div class="oh-hero-cta" style="margin-top:0">'
        '<a class="primary-action" style="background:#0D1D21;color:#fff;border-color:#0D1D21" href="mailto:%s">Email us</a>'
        '<a class="outline-action" href="%s" target="_blank" rel="noopener">WhatsApp</a>'
        '<a class="outline-action" href="%s" target="_blank" rel="noopener">LinkedIn</a></div>'
        % (ctx['email'], ctx['whatsapp_link'], ctx['linkedin'])), alt=True, sid='contact')


# ---------------------------------------------------------------- pages

def _consulting(ctx):
    body = '<main id="main">' + _hero(
        'Consulting for independent hotel owners and general managers',
        'Practical help with pricing, channels, sales and profit. We start from the problem you have, not from a tool.') \
        + _section('Four ways to work with us', _cards([
            ('01', 'AI training for your team', ['Using AI in pricing, reviews, sales and content',
                                                 'Hands-on, so your team can use it the same day',
                                                 'Online or on site']),
            ('02', 'Ongoing support', ['Pricing, channel, sales and content operations',
                                       'Regular reviews with your team']),
            ('03', 'Business diagnostic', ['A clear report: what works, what does not, what to do next',
                                           'With an action list']),
            ('04', 'AI business reports and custom builds', ['Give us the data; we run the right AI tools and check the results',
                                                              'Or we build something specific to your hotel']),
        ]) + '<p class="ohx-note">Take one, or combine them.</p>') \
        + _section('AI tools we have built', _cards([
            ('', 'Rate monitoring', ['Your rates against nearby competitors every day: which dates you sold too cheap, which dates they took from you']),
            ('', 'OTA back-office diagnosis', ['Performance, traffic, promotion and advertising data from each platform in one table, compared across platforms']),
            ('', 'Review analysis', ['Reviews from every platform in one report: what guests praise, what they complain about, how to handle bad reviews']),
        ])
            + '<p class="ohx-note">We also take on sales development, short video and social media, marketing materials and hotel photography: if it helps the business, ask us.</p>', alt=True) \
        + _section('How we start', _cards([
            ('1', 'Understand your hotel', ['Location, current performance, the problem you most want to solve']),
            ('2', 'Agree the scope', ['Which channels and data to look at, and what to focus on']),
            ('3', 'Agree the plan', ['What we deliver, in what form, and the follow-up']),
            ('4', 'Deliver', ['Reports, diagnostics or hands-on support, as agreed']),
        ]) + '<p class="ohx-note">Scope and fees are agreed after a first conversation.</p>', sid='how') \
        + _section('What we have done', (
            '<div class="ohx-biz">'
            '<article class="ohx-card"><span class="ohx-n">Case</span><h3>A four-star hotel in a third-tier Chinese city: from loss to profit in one year</h3>'
            '<ul class="ohx-kw"><li>Annual profit: about RMB &minus;1.8 million before, about RMB +2.0 million after (a swing of about RMB 3.8 million)</li>'
            '<li>Online: OTA ranking went from behind its competitive set to among the top</li>'
            '<li>Offline: corporate and meeting clients, many unattended for years, were won back one by one with added sales staff</li>'
            '<li>Cost: fewer roles and merged departments (staff down by half), and even small purchases compared item by item</li></ul></article></div>'
            '<p class="ohx-note">We have turned loss-making hotels profitable, and this is one of them. Our company took over the hotel, with our founder leading the team. The result came from work on online channels, clients and costs, '
            'not from our AI tools. The hotel is not named, to protect its confidentiality. '
            'Our point: a hotel losing money often does not lack guests; price, channels and costs were not being managed.</p>'),
            alt=True, sid='case') \
        + _talk_strip(ctx) + '</main>'
    return ('Consulting for Hotels | Oriental Horizon',
            'Practical hotel consulting on pricing, channels, sales and profit: diagnostics, team training and ongoing support.', body, 'consult')


# Only the skills she has published on GitHub (ludanzhang54) are offered here
READY_SKILLS = ('hotel-competitor-price-survey', 'hotel-review-analysis', 'hotel-sales-prospecting-intl', 'hotel-xiaohongshu-content-pack')


def _zip_size(slug):
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'en', 'skills', 'download', slug + '.zip')
    n = os.path.getsize(fp)
    return '%.1f MB' % (n / 1048576) if n >= 1048576 else '%d KB' % max(1, round(n / 1024))


def _skills(ctx):
    skills = [
        ('Competitor rate check', 'hotel-competitor-price-survey',
         'Puts competitor prices on one board: where you stand today, what changed since the last run, a trend chart and a calendar. It shows data only; it does not write conclusions for you.',
         ['Works from your own price CSV, or the Ctrip collector included in the package (the sample board is fictional and in USD; live Ctrip prices come in the channel&#39;s currency)', 'Built around Ctrip, the channel many mainland-China guests use to book hotels abroad']),
        ('Guest review analysis', 'hotel-review-analysis',
         'Combines reviews from several platforms into one report: the conclusion and what to do first at the top, then charts, complaint themes, low-score reviews one by one and recent change.',
         ['Platforms: Ctrip/Trip.com, Meituan, Fliggy, Booking.com, Agoda; Expedia scores only', 'Report, Excel and charts are in English; review text stays in its original language']),
        ('Sales prospecting for corporate accounts', 'hotel-sales-prospecting-intl',
         'Give it your hotel&#39;s name. The AI searches public sources for nearby companies and other potential customers, ranks them A, B or C, and delivers an Excel prospect list and a Word visit guide.',
         ['For hotels outside mainland China, including Hong Kong, Macau and Taiwan, with source guidance for 18 markets', 'The results are leads to check and visit, not expected bookings']),
        ('Xiaohongshu (RED) post pack', 'hotel-xiaohongshu-content-pack',
         'Turns a hotel or guesthouse brief into a note for Xiaohongshu (RED), a Chinese social app where travellers look for places to stay: title, text, tags, a banned-word check and a cover image.',
         ['It never publishes for you: you paste and post it yourself', 'The files it saves have Chinese names, ready for the app']),
    ]
    cards = ''.join(
        '<article class="ohx-card"><h3>%s</h3><p>%s</p><ul style="margin:10px 0 0;padding-left:18px;line-height:1.6;font-size:15px">%s</ul>'
        '%s</article>'
        % (title, desc, ''.join('<li>%s</li>' % x for x in notes),
           ('<p style="margin-top:14px"><a class="primary-action" style="background:#0D1D21;color:#fff;border-color:#0D1D21" href="/en/skills/download/%s.zip" download>Download (.zip, %s)</a></p>' % (slug, _zip_size(slug)))
           if slug in READY_SKILLS else '<p class="ohx-note" style="margin-top:14px">Coming soon. We are still reviewing this one.</p>')
        for title, slug, desc, notes in skills)
    how = _cards([
        ('1', 'Download', ['Free. No sign-up and no login']),
        ('2', 'Install', ['Extract the ZIP and give your AI tool the whole folder, following SKILL.md. The README inside explains it step by step']),
        ('3', 'Try the sample', ['Each package includes an example with invented data, so you can see what to expect before using your own hotel&#39;s data']),
    ])
    body = '<main id="main">' + _hero(
        'AI skills for everyday hotel work',
        'Free, open-source skills for hotel teams: check competitor rates, read guest reviews, find corporate accounts and draft posts.', ctas=False) \
        + _section('Free to download', '<div class="ohx-biz">%s</div>' % cards
                   + '<p class="ohx-note">Open source under the MIT licence. Several of these skills were built around Chinese channels, so check each README for what it covers. '
                     'They run inside an AI assistant that can run skills and Python, they need your own data or accounts (you log in yourself), and some use platforms whose rules you must follow. '
                     'Want one set up for your hotel, or a different skill? Talk to us.</p>') \
        + _section('How to use them', how, alt=True) \
        + _talk_strip(ctx) + '</main>'
    return ('Free AI Skills for Hotels | Oriental Horizon',
            'Free, open-source AI skills for hotels: competitor rate board, guest review analysis, sales prospecting and Xiaohongshu post packs.', body, 'skills')


def _tools(ctx):
    body = '<main id="main">' + _hero(
        'Online AI tools for hotels',
        'We are building online tools that run in the browser. None is open to the public yet.', ctas=False) \
        + _section('What to expect', '<p class="oh-lead">The first tool will help hotel teams design a menu. '
                   'More will follow. Tell us which hotel problem you would most like a tool for - it helps us choose what to build next.</p>') \
        + _talk_strip(ctx) + '</main>'
    return ('AI Tools for Hotels | Oriental Horizon',
            'Online AI tools for hotel teams, in development. Tell us what you would like them to solve.', body, 'tools')


def _lesson_01(ctx):
    body = '<main id="main">' + _hero(
        'Lesson 1: What is an AI skill?',
        'What an AI skill is and what repetitive hotel work it can take over. 5 min 15 s, free, no login.', ctas=False) \
        + _section('Watch the lesson', '<video controls playsinline preload="metadata" controlslist="nodownload" '
                   'poster="/en/training/lesson-01/poster.jpg" src="/en/training/lesson-01/lesson-01.mp4" '
                   'style="display:block;width:100%;max-width:960px;aspect-ratio:16/9;background:#000;border-radius:10px"></video>') \
        + _section('Try it after the lesson', '<p class="oh-lead">Find one job you often repeat. Note how you do it, what you '
                   'hand over and how you check it. Is it worth turning into an AI skill?</p>'
                   '<p class="oh-lead"><a href="/en/training/lesson-02/">Next: lesson 2, how to install an AI skill</a> &middot; <a href="/en/skills/">See the free skills</a> &middot; <a href="/en/training/">Back to AI Training</a></p>', alt=True) \
        + _talk_strip(ctx) + '</main>'
    return ('Lesson 1: What Is an AI Skill? | Oriental Horizon',
            'Free five-minute lesson for hotel teams: what an AI skill is and which repetitive work it can take over.', body, 'training')


def _lesson_02(ctx):
    body = '<main id="main">' + _hero(
        'Lesson 2: How to install an AI skill',
        'Install an AI skill from zero, run it on your own computer, change it, and let it work on a schedule. 6 min 11 s, free, no login.', ctas=False) \
        + _section('Watch the lesson', '<video controls playsinline preload="metadata" controlslist="nodownload" '
                   'poster="/en/training/lesson-02/poster.jpg" src="/en/training/lesson-02/lesson-02.mp4" '
                   'style="display:block;width:100%;max-width:960px;aspect-ratio:16/9;background:#000;border-radius:10px"></video>') \
        + _section('Try it after the lesson', '<p class="oh-lead">Find an AI skill that suits your hotel, install it, run it once, '
                   'and check whether the result meets your needs.</p>'
                   '<p class="oh-lead"><a href="/en/skills/">See the free skills</a> &middot; <a href="/en/training/lesson-01/">Lesson 1</a> &middot; <a href="/en/training/">Back to AI Training</a></p>', alt=True) \
        + _talk_strip(ctx) + '</main>'
    return ('Lesson 2: How to Install an AI Skill | Oriental Horizon',
            'Free six-minute lesson for hotel teams: install an AI skill, run a competitor price survey, change the skill and schedule it.', body, 'training')


def _training(ctx):
    body = '<main id="main">' + _hero(
        'AI training for hotel teams',
        'Courses built around real hotel work: pricing, channels, reviews and guest acquisition.', ctas=False) \
        + _section('Course path', _cards([
            ('01', 'Free introductory lessons', ['What an AI skill is and what repetitive hotel work it can take over',
                                                '<a href="/en/training/lesson-01/">Lesson 1: What is an AI skill?</a> 5 min 15 s, free, no login',
                                                '<a href="/en/training/lesson-02/">Lesson 2: How to install an AI skill</a> 6 min 11 s, free, no login']),
            ('02', 'Hands-on lessons', ['Pricing, channels, reviews and guest acquisition, step by step']),
            ('03', 'Full series', ['A learning path from first steps to daily use, being completed']),
            ('04', 'Team training', ['Content arranged around your team&#39;s roles and your hotel&#39;s needs']),
        ]) + '<p class="ohx-note">Lessons 1 and 2 are available in English. The other courses are currently recorded in Chinese; '
             'we will list more English lessons here once they are ready.</p>') \
        + _section('Training for your team', '<p class="oh-lead">We also teach hotel teams in person or online. '
                   'Tell us your team and what it needs to do better.</p>', alt=True) \
        + _talk_strip(ctx) + '</main>'
    return ('AI Training for Hotels | Oriental Horizon',
            'AI training for hotel teams: pricing, channels, reviews and guest acquisition. Watch lessons 1 and 2 free in English.', body, 'training')



# ---- English news, generated only from open-data records that already passed the source/rights gate ----
_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
_IMPACT = ('A reference point for demand. Compare it with your own source markets, supply and pricing. '
           'It does not by itself say what rate any one hotel should charge, or what demand looks like elsewhere.')


def _period(s):  # '2026-09' -> 'September 2026'
    y, m = s.split('-')
    return '%s %s' % (_MONTHS[int(m) - 1], y)


def _day(iso):  # '2026-11-30T23:00:00+01:00' -> '30 Nov 2026'
    y, m, d = iso[:10].split('-')
    return '%d %s %s' % (int(d), _MONTHS[int(m) - 1][:3], y)


def _chg(cur, prev, unit):
    d = round(cur - prev, 1)
    return ('up %g%s' % (abs(d), unit)) if d > 0 else (('down %g%s' % (abs(d), unit)) if d < 0 else 'unchanged')


def english_news(records):
    """Return [(date, title, summary, impact, source_name, source_url)] for the open-data sources that have an English source."""
    out = []
    for r in records:
        if r.get('kind') != 'news' or not (r.get('public_approved') and r.get('source_verified') and r.get('status') == 'published'):
            continue
        f = r.get('facts') or {}
        sid = r.get('source_id')
        try:
            if sid == 'eurostat_tour_occ_nim':
                cur, prev = float(f['nights']), float(f['prior_nights'])
                pct = round((cur / prev - 1) * 100, 1)
                word = 'up' if pct > 0 else ('down' if pct < 0 else 'flat')
                title = 'EU hotel nights %s %s%% year on year in %s' % (word, abs(pct), _period(f['period'])) if pct else 'EU hotel nights flat year on year in %s' % _period(f['period'])
                summ = ('According to Eurostat, hotels and similar accommodation in the EU-27 recorded {c:,} nights spent in {p}, '
                        'against {q:,} in {pp} ({s}{a}%). Data updated {u}. Calculated by Oriental Horizon from the source data; '
                        'Eurostat is not responsible for this adaptation.').format(
                    c=int(cur), q=int(prev), p=_period(f['period']), pp=_period(f['prior']), s='+' if pct > 0 else ('-' if pct < 0 else ''),
                    a=abs(pct), u=_day(f['updated_original']))
                src = 'Eurostat'
            elif sid == 'hk_hotel':
                cur, prev = float(f['current']), float(f['previous'])
                title = 'Hong Kong hotel room occupancy %d%% in %s' % (round(cur), _period(f['period']))
                summ = ('According to the Hong Kong Tourism Board and the Culture, Sports and Tourism Bureau, hotel room occupancy in {p} '
                        'was {c:g}%, against {q:g}% in {pp}: {ch} points. Source: DATA.GOV.HK; data rights remain with the original owners. '
                        'Change calculated by Oriental Horizon.').format(p=_period(f['period']), c=cur, q=prev, pp=_period(f['prior']),
                                                                         ch=_chg(cur, prev, '').replace('up ', 'up ').replace('down ', 'down '))
                src = 'Hong Kong Tourism Board / DATA.GOV.HK'
            elif sid == 'sg_hotel':
                cur, prev = float(f['current']), float(f['previous'])
                adr, adrp = float(f['adr']), float(f['adr_prior'])
                title = 'Singapore hotels: average rate S$%g, occupancy %g%% in %s' % (adr, cur, _period(f['period']))
                summ = ('According to public data from the Singapore Tourism Board and SingStat, licensed hotels in the release averaged S${a:g} '
                        'a night in {p} (S${ap:g} a year earlier) with average occupancy of {c:g}% ({q:g}% a year earlier, {ch} points). '
                        'Historical data were revised in November 2026. Compiled by Oriental Horizon.').format(
                    a=adr, ap=adrp, p=_period(f['period']), c=cur, q=prev, ch=_chg(cur, prev, ''))
                src = 'Singapore Tourism Board / SingStat via data.gov.sg'
            else:
                continue
        except (KeyError, ValueError, ZeroDivisionError):
            continue
        out.append((r['published_at'], title, summ, _IMPACT, src, r.get('rights_url') or r.get('source_url'), r.get('source_url') or ''))
    return sorted(out, key=lambda x: x[0], reverse=True)


# Latest episodes of the English podcast "The Hotel Business" (public feed https://media.rss.com/the-hotel-business/feed.xml,
# read on 2026-12-21; 17 episodes, 17 Jun 2026 - 7 Sep 2026). Static for now; to be generated from the feed later.
PODCAST_URL = 'https://rss.com/podcasts/the-hotel-business/'
PODCAST_APPLE = 'https://podcasts.apple.com/us/podcast/the-hotel-business/id6781258824'
PODCAST_EPISODES = [
    ('7 Sep 2026', 'The Hidden Cost of Cutting Hotel Staff', 'Cutting hotel staff can make the payroll report look better while the business quietly gets weaker.'),
    ('30 Aug 2026', 'Blackstone’s Hilton Deal', 'A hotel can be operating badly today and still become an extraordinary investment if the asset can survive, change, and be valued differently.'),
    ('26 Aug 2026', 'Hotel Franchising: Is the Brand Worth It?', 'A hotel can pay for a brand every year and still struggle to prove what that brand adds to property level profit.'),
    ('21 Aug 2026', 'Hotel Breakfast: Buffet, Semi Buffet, or Set Menu?', 'A hotel breakfast can look generous to guests while quietly draining profit from the room rate.'),
    ('18 Aug 2026', 'The Cost of a Bad Hotel Opening', 'A new hotel opens at 20% occupancy while the competitor next door is already at 80%.'),
    ('12 Aug 2026', 'Who Controls Demand?', 'A hotel can be full, rates can rise, and the business can still be more fragile than it looks.'),
]


_HEADLINE_GROUPS = [
    ('Search and visibility', r'\b(search|searches|SEO|visibility|AI-native|discoverab\w*|chatgpt|gemini|perplexity|llms?\.txt)\b'),
    ('Sales, marketing and loyalty', r'\b(sales|marketing|loyalty|upsell\w*|conversion|commercial|campaigns?|guest engagement)\b'),
    ('Revenue and pricing', r'\b(revenue|revpar|pricing|prices?|rates?|forecast\w*|demand|yield|rms)\b'),
    ('Distribution and booking', r'\b(distribution|bookings?|direct|otas?|channels?|metasearch|reservations?|expedia|booking\.com|agents?)\b'),
]


def _headline_list():
    """Auto-collected headlines (content/en_ai_news.json: a 90-day archive refreshed every third day by a GitHub Action).
    Newest day first; within a day, sales / distribution / revenue items come first. Only https links to the listed publishers are rendered.
    Each item carries a topic tag taken from keywords in its headline. Headline, outlet and link only."""
    import json, re, sys, html as _h
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools_content')
    if here not in sys.path:
        sys.path.insert(0, here)
    from en_ai_news_fetch import safe_url
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'content', 'en_ai_news.json')
    try:
        data = json.load(open(fp, encoding='utf-8'))
    except Exception:
        return ''
    topics = [(name, re.compile(rx, re.I)) for name, rx in _HEADLINE_GROUPS]

    def topic(title):
        for name, rx in topics:
            if rx.search(title):
                return name
        return 'Hotel technology'
    days = {}
    for r in data.get('items', []):
        if not safe_url(r.get('url'), r.get('source')):
            continue
        days.setdefault(r['date'], []).append(r)
    shown = []
    for d in sorted(days, reverse=True):
        shown.append((d, sorted(days[d], key=lambda r: r.get('tier', 2))))

    def day_block(d, rows):
        lis = ''.join(
            '<li style="padding:7px 0;border-bottom:1px solid #E6E9E4"><span style="display:inline-block;font-size:12px;color:#7A5514;background:#F5EFE2;border-radius:10px;padding:1px 8px;margin-right:8px">%s</span>'
            '<a href="%s" target="_blank" rel="noopener nofollow">%s</a> <span style="color:#52625F">&middot; %s</span></li>'
            % (topic(r['title']), _h.escape(r['url'], quote=True), _h.escape(r['title']), _h.escape(r['source'])) for r in rows)
        return '<h3 style="margin:20px 0 2px;font-size:1rem;color:#12262B">%s</h3><ul style="list-style:none;padding:0;margin:0;max-width:900px">%s</ul>' % (_day(d), lis)
    head, tail, n = '', '', 0
    for d, rows in shown:
        blk = day_block(d, rows)
        if n < 30:
            head += blk
        else:
            tail += blk
        n += len(rows)
    if not head:
        return ''
    more = ('<details style="margin-top:14px"><summary style="cursor:pointer;color:#7A5514;font-weight:600">Earlier headlines</summary>%s</details>' % tail) if tail else ''
    return (head + more + '<p class="ohx-note" style="margin-top:14px">Most headlines are collected every three days from the public news feed of Hotel Technology News; any from other publishers are picked by hand. Each headline links to the publisher&#39;s own site. '
            'We do not copy their text and have not checked their claims. Topic tags come from keywords in the headline. Updated %s.</p>'
            % _day(data.get('updated', '2026-01-01')))


def _news_cards(ctx):
    items = english_news(ctx.get('records') or [])
    if not items:
        return '<p class="oh-lead">Our English news section is being prepared. New items will appear here as soon as they pass our source checks.</p>'
    cards = ''.join(
        '<article class="ohx-card"><span class="ohx-n">%s</span><h3>%s</h3><p>%s</p><p>%s</p>'
        '<p class="ohx-note" style="margin-top:8px">Source: %s. %s<a href="%s" target="_blank" rel="noopener">Licence and terms</a></p></article>'
        % (_day(d), ti, su, im, src,
           ('<a href="%s" target="_blank" rel="noopener">Source data</a> &middot; ' % surl) if surl and surl != url else '', url)
        for d, ti, su, im, src, url, surl in items)
    return ('<div class="ohx-biz">%s</div><p class="ohx-note">We say where every number comes from, '
            'and we link to the original.</p>' % cards)


def _news(ctx):
    eps = ''.join('<li style="padding:10px 0;border-bottom:1px solid #D9DDD8"><b style="color:#7A5514">%s</b> &middot; <b>%s</b><br><span style="font-size:15px;color:#3a4a4d">%s</span></li>' % (d, t, s) for d, t, s in PODCAST_EPISODES)
    body = '<main id="main">' + _hero(
        'News and insights for hotel business',
        'What is changing in hotel demand, distribution and technology, and what it means for the hotel business.', ctas=False) \
        + (_section('Hotel AI, sales and distribution news, day by day', _headline_list()) if _headline_list() else '') \
        + _section('Market data', _news_cards(ctx), alt=True) \
        + _section('Podcast: The Hotel Business', '<p class="oh-lead">The Hotel Business breaks down why hotels make money and why they '
                   'don&#39;t. Hosted by hotel revenue strategist Ludan Zhang. In English.</p>'
                   '<ul style="list-style:none;padding:0;margin:0 0 18px;display:block;max-width:760px">%s</ul>'
                   '<div class="ohx-links"><a href="%s" target="_blank" rel="noopener">Listen on RSS.com \u2192</a><a href="%s" target="_blank" rel="noopener">Apple Podcasts \u2192</a><a href="https://open.spotify.com/show/033zWKVZhVlcG2zmbOBrEU" target="_blank" rel="noopener">Spotify \u2192</a><a href="https://www.youtube.com/playlist?list=PLBYmQ1sd90hM" target="_blank" rel="noopener">YouTube \u2192</a></div>' % (eps, PODCAST_URL, PODCAST_APPLE), sid='podcast') \
        + _talk_strip(ctx) + '</main>'
    return ('Hotel News and Podcast | Oriental Horizon',
            'Hotel business news and The Hotel Business, an English podcast on why hotels make money and why they do not.', body, 'news')


def _about(ctx):
    body = '<main id="main">' + _hero(
        'About Oriental Horizon Hospitality',
        'Oriental Horizon Hospitality helps hotels win more business with AI, through four services: AI tools, AI training, hands-on coaching and consulting. '
        'Many hotels have no revenue manager, no sales team and no marketing team. Our AI tools are built to take on that work, and we train hotel teams to use AI themselves. '
        'We work with independent hotels, guesthouses and hotel groups of any size.', ctas=False) \
        + _section('Why work with us', _cards([
            ('', 'Hotel professionals', ['From international hotel groups: pre-openings, pricing, channels and sales']),
            ('', 'We have run hotels ourselves', ['An island guesthouse and hotel management: we know where an owner&#39;s money comes from and where it leaks']),
            ('', 'Work that gets done', ['Findings become daily actions and AI tools, not a plan on paper']),
        ]), alt=True) \
        + _section('Our founder', '<div class="oh-team-grid"><article class="oh-person oh-person-photo">'
                   '<img class="oh-person-img" src="/assets/img/team/zhang-ludan.webp" alt="Portrait of Ludan Zhang, founder of Oriental Horizon" width="360" height="450" loading="lazy">'
                   '<div class="oh-person-info"><div class="oh-person-hd"><span class="oh-person-role">Founder &middot; CEO</span><h3>Ludan Zhang</h3></div>'
                   '<div class="oh-timeline">'
                   '<span>14 years in the hotel industry</span>'
                   '<span>Director of Revenue Management: The Standard, Singapore (2024&ndash;2026); Sofitel Singapore Sentosa (2023&ndash;2024); InterContinental Beijing Sanlitun (2021&ndash;2023)</span>'
                   '<span>Director of Revenue: Niccolo Suzhou (2020&ndash;2021)</span>'
                   '<span>Hilton: Cluster Revenue Manager (2017&ndash;2020), including Conrad Singapore and Conrad Maldives; Revenue Manager, Hilton Yantai Golden Coast (2016&ndash;2017); Assistant Revenue Manager and Revenue Analyst, Hilton Beijing Wangfujing (2013&ndash;2016)</span>'
                   '<span>Bachelor&#39;s in hotel management, Stenden University, the Netherlands; MBA, NUS Business School, Singapore</span>'
                   '<span>Has worked with 30+ hotels, from first-tier to third-tier cities in China and in Southeast Asia</span>'
                   '</div><p class="oh-person-focus"><b>Focus: </b>Revenue management, pricing, channels and sales, business diagnosis</p></div>'
                   '</article></div>') \
        + _section('Our vision', '<p class="oh-lead"><b>Make running a hotel business easier, everywhere.</b> Professional tools that small and mid-size hotels and guesthouses can afford, '
                   'so a hotel without a revenue manager, a sales team or a marketing team can still do good business.</p>', alt=True) \
        + _section('What we have done', '<p class="oh-lead">We have turned loss-making hotels profitable. One of them is a four-star hotel in a tier-3 city in China: we took it over, with our founder leading the team, and turned an annual loss of about '
                   'RMB 1.8 million into a profit of about RMB 2 million the following year. <a href="/en/consulting/#case">See the case</a></p>'
                   '<h3 style="margin:28px 0 8px">Our founder&#39;s track record</h3>'
                   '<p class="oh-case-note">Results from Ludan Zhang&#39;s time working at these hotels, or running a guesthouse. A revenue index (RGI) above 100 means a hotel earns more per available room than the average of its competitors.</p>'
                   '<div class="oh-case-line" style="margin-top:12px"><b>InterContinental Beijing Sanlitun</b><span>2021: RGI above 100 for the first time since opening</span><span>2022: RGI above 103, the highest since opening</span></div>'
                   '<div class="oh-case-line" style="margin-top:12px"><b>Sofitel Singapore Sentosa</b><span>RGI above 100 in both November and December 2023</span><span>Brand.com and OTA index up 20 points on January&ndash;October 2023</span></div>'
                   '<div class="oh-case-line" style="margin-top:12px"><b>The Standard, Singapore</b><span>Led pre-opening revenue and systems set-up</span><span>Above-market share on major OTAs from the second month of operations</span></div>'
                   '<div class="oh-case-line" style="margin-top:12px"><b>A seaside guesthouse she ran</b><span>Market leader in its local market for five years running</span></div>') \
        + '<section class="oh-section alt" id="contact"><div class="wrap"><div class="oh-sec-head"><h2>Contact</h2></div>' \
          '<p class="oh-lead">Tell us about your hotel. Use any of these.</p>' \
          '<div class="ohx-biz">' \
          '<article class="ohx-card"><h3>Email</h3><p><a href="mailto:%(email)s">%(email)s</a></p></article>' \
          '<article class="ohx-card"><h3>WhatsApp</h3><p><a href="%(whatsapp_link)s" target="_blank" rel="noopener">%(whatsapp)s</a></p></article>' \
          '<article class="ohx-card"><h3>LinkedIn</h3><p><a href="%(linkedin)s" target="_blank" rel="noopener">linkedin.com/in/ludan-zhang54</a></p></article>' \
          '</div></div></section></main>' % ctx
    return ('About Us | Oriental Horizon Hospitality',
            'Oriental Horizon Hospitality helps hotels win more business with AI: AI tools, AI training, hands-on coaching and consulting. Our founder, our work and how to reach us.', body, 'about')


_PAGES = {
    '/en/consulting/': _consulting,
    '/en/skills/': _skills,
    '/en/tools/': _tools,
    '/en/training/': _training,
    '/en/training/lesson-01/': _lesson_01,
    '/en/training/lesson-02/': _lesson_02,
    '/en/news/': _news,
    '/en/about/': _about,
}


def _home(ctx):
    """English home content (frag/en.html), section by section the same as the Chinese home page."""
    body = open(os.path.join(ctx['frag_dir'], 'en.html'), encoding='utf-8').read()
    return ('Oriental Horizon Hospitality | AI tools, training, coaching and consulting for hotels',
            'Oriental Horizon Hospitality helps hotels win more business with AI: AI tools, AI training, hands-on coaching and consulting for hotels of any size.', body + ctx['home_js'], 'home')


# ---------------------------------------------------------------- member pages (English): email + password

SUBSCRIBE_LIVE = False   # flip to True only after the newsletter backend (/newsletter/...) is reviewed, deployed and tested
MAIL_PROVIDER = ''       # name of the email sending service; goes into the privacy page, required before SUBSCRIBE_LIVE
# Hosted newsletter: when set, the sign-up form posts straight to Buttondown, which sends the confirmation email
# and handles unsubscribing. It takes precedence over the self-built backend above. Email only (no first name).
BUTTONDOWN_USER = 'orientalhorizon'

_REG_BODY = '''
<main id="main" class="oh-page"><div class="wrap"><div class="auth-wrap">
<div class="auth-card" id="regCard">
<h1>Get our newsletter</h1>
<p class="lead">Hotel business news, insights and new AI skills, by email. Leave your first name and email. No password, no account to log in to.</p>
<form id="regForm" novalidate>
  <div class="auth-row"><label for="fName">First name</label><input id="fName" name="name" maxlength="30" autocomplete="given-name" required></div>
  <div class="auth-row"><label for="fEmail">Email</label><input id="fEmail" name="email" type="email" maxlength="100" autocomplete="email" required></div>
  <div style="position:absolute;left:-9999px" aria-hidden="true"><label>Website<input name="website" tabindex="-1" autocomplete="off"></label></div>
  <p class="auth-err" id="regErr" hidden></p>
  <button class="primary-action" type="submit" style="width:100%">Subscribe</button>
  <p class="auth-tip">By subscribing you agree to receive our newsletter by email. You can unsubscribe at any time. See our <a href="/en/privacy/">Privacy Policy</a>.</p>
</form>
</div>
<div class="auth-card" id="cfCard" hidden>
<h1>Confirm your subscription</h1>
<p class="lead" id="cfLead">Press the button to start receiving our newsletter.</p>
<p class="auth-err" id="cfErr" hidden></p>
<button class="primary-action" id="cfBtn" type="button" style="width:100%">Confirm</button>
<p class="auth-alt"><a href="/en/">Back to the website</a></p>
</div>
<div class="auth-card auth-success" id="regOk" hidden>
<h2>Check your email</h2>
<p class="lead">We have sent you a message. Open the link in it to confirm. The link works for 48 hours.</p>
<a class="primary-action" href="/en/" style="display:inline-flex;width:100%;margin-top:8px">Back to the website</a>
</div>
</div></div></main>'''

_REG_FALLBACK = '''
<main id="main" class="oh-page"><div class="wrap"><div class="auth-wrap">
<div class="auth-card">
<h1>Get our newsletter</h1>
<p class="lead">Hotel business news, insights and new AI skills, by email. To subscribe, email us your first name and we will add you to the list.</p>
<a class="primary-action" href="mailto:%(email)s?subject=Subscribe%%20to%%20the%%20newsletter" style="display:inline-flex;width:100%%;margin-top:8px">Email us to subscribe</a>
<p class="auth-tip">We use your name and email only to send the newsletter, and you can unsubscribe at any time. See our <a href="/en/privacy/">Privacy Policy</a>.</p>
<p class="auth-alt"><a href="/en/">Back to the website</a></p>
</div>
</div></div></main>'''

_REG_JS = '''<script>
(function(){
  var GW=%(gw)s;
  var form=document.getElementById('regForm'), err=document.getElementById('regErr');
  var msg={NAME_REQUIRED:'Please enter your first name.',EMAIL_INVALID:'Please enter a valid email address.',RATE_LIMIT:'Too many attempts. Please try again in a minute.',
    NOT_AVAILABLE:'Subscribing is not available yet. Please try again later.',RETRY:'Subscribing was not completed. Please try again later.'};
  function post(path,body){
    return fetch(GW+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
      .then(function(r){return r.json().then(function(j){return {ok:r.ok&&j.ok===true,error:j.error};});});
  }
  function show(el,t){ el.hidden=false; el.textContent=t; }
  form.addEventListener('submit',function(e){
    e.preventDefault(); err.hidden=true;
    var name=form.elements['name'].value.trim(), email=form.elements['email'].value.trim();
    if(!name||!email){ show(err,'Please enter your first name and email.'); return; }
    post('/newsletter/subscribe',{name:name,email:email,website:form.elements['website'].value})
      .then(function(res){
        if(res.ok){ document.getElementById('regCard').hidden=true; document.getElementById('regOk').hidden=false; return; }
        show(err,msg[res.error]||'Subscribing failed. Please try again later.');
      }).catch(function(){ show(err,'Network error. Please try again.'); });
  });
  // link from the confirmation email: confirming needs a button press, so mail scanners cannot confirm by opening it
  var h=/^#confirm=(n_[A-Za-z0-9_-]{16})\\.([A-Za-z0-9_-]{43})$/.exec(location.hash);
  if(!h) return;
  history.replaceState(null,'',location.pathname);
  var card=document.getElementById('cfCard'), lead=document.getElementById('cfLead'), cerr=document.getElementById('cfErr'), btn=document.getElementById('cfBtn');
  document.getElementById('regCard').hidden=true; card.hidden=false;
  btn.addEventListener('click',function(){
    btn.disabled=true; cerr.hidden=true;
    post('/newsletter/confirm',{id:h[1],t:h[2]}).then(function(res){
      if(res.ok){ lead.textContent='Your subscription is confirmed. Thank you.'; btn.hidden=true; return; }
      btn.disabled=false;
      show(cerr,res.error==='LINK_INVALID'?'This link has expired or was already replaced. Please subscribe again.':'Something went wrong. Please try again later.');
    }).catch(function(){ btn.disabled=false; show(cerr,'Network error. Please try again.'); });
  });
})();
</script>'''

_REG_BD = '''
<main id="main" class="oh-page"><div class="wrap"><div class="auth-wrap">
<div class="auth-card">
<h1>Get our newsletter</h1>
<p class="lead">Hotel business news, insights and new AI skills, by email. No password, no account to log in to.</p>
<form action="https://buttondown.com/api/emails/embed-subscribe/%(user)s" method="post">
  <div class="auth-row"><label for="bd-email">Email</label><input id="bd-email" name="email" type="email" maxlength="100" autocomplete="email" required></div>
  <div class="auth-tip" style="text-align:left;margin:0 0 12px">
    <p style="margin:0 0 8px"><b>Before you subscribe.</b> Oriental Horizon Hospitality (北京新视野酒店服务有限责任公司) collects your email address to send you this newsletter. The form sends it to Buttondown, LLC (1210 E. Cary St. #300-7, Richmond, VA 23219, USA), which stores it in the United States, outside China, and also records the time, your IP address and the page you came from. You can unsubscribe at any time, or ask us to see, correct or delete your details at <a href="mailto:%(email)s">%(email)s</a>.</p>
    <p lang="zh-CN" style="margin:0">中文说明：北京新视野酒店服务有限责任公司收集您的邮箱地址，用于发送邮件简报。邮箱提交后由美国公司 Buttondown, LLC（地址见上）处理并存放在美国（中国境外），同时记录提交时间、IP 地址和来源页面。您可以随时退订，也可以发邮件到 %(email)s 要求查阅、更正或删除。</p>
  </div>
  <label class="auth-tip" style="display:flex;gap:8px;align-items:flex-start;text-align:left;margin:0 0 12px"><input type="checkbox" required style="width:auto;margin-top:3px"><span>I agree that my email address is sent to and stored by Buttondown in the United States for this newsletter. <span lang="zh-CN">我单独同意将邮箱地址提供给境外的 Buttondown，用于发送邮件简报。</span></span></label>
  <button class="primary-action" type="submit" style="width:100%%">Subscribe</button>
</form>
<p class="auth-tip">We will send you one email to confirm. You can unsubscribe at any time. See our <a href="/en/privacy/">Privacy Policy</a>.</p>
<p class="auth-alt"><a href="https://buttondown.com/refer/%(user)s" target="_blank" rel="noopener">Powered by Buttondown</a> &middot; <a href="/en/">Back to the website</a></p>
</div>
</div></div></main>'''

_UNSUB_BD = '''
<main id="main" class="oh-page"><div class="wrap"><div class="auth-wrap">
<div class="auth-card">
<h1>Unsubscribe</h1>
<p class="lead">Every newsletter has an unsubscribe link at the bottom. You can also email us and we will remove you.</p>
<a class="primary-action" href="mailto:%(email)s?subject=Unsubscribe" style="display:inline-flex;width:100%%;margin-top:8px">Email us to unsubscribe</a>
<p class="auth-alt"><a href="/en/">Back to the website</a></p>
</div>
</div></div></main>'''

# ---------------------------------------------------------------- privacy policy and unsubscribe (English)

_PRIVACY_BODY = '''
<style>.pp h1{font-size:1.7rem;margin:0 0 6px}.pp h2{font-size:1.1rem;margin:22px 0 4px}.pp p{margin:0 0 8px;font-size:15px}</style>
<main id="main" class="oh-page"><div class="wrap pp" style="max-width:760px;margin:32px auto;padding:0 18px;line-height:1.7">
<h1>Privacy Policy</h1>
<p><small>Last updated: December 2026. This is an English summary for visitors of the English site. It covers what we do today, and we will update it when that changes.</small></p>
<h2>Who we are</h2>
<p>Oriental Horizon Hospitality (<span lang="zh-CN">北京新视野酒店服务有限责任公司</span>, &ldquo;Oriental Horizon&rdquo;). Contact: <a href="mailto:%(email)s">%(email)s</a>.</p>
%(collect)s<h2>What we use it for</h2>
<p>We use %(what)s only to send you our newsletter (hotel business news, insights and new AI skills and lessons) and to answer you if you write to us. We do not sell your details and we do not share them with other companies for their own marketing.</p>
%(keep)s<h2>Cookies and tracking</h2>
<p>The English pages of this site do not set cookies of their own and do not use advertising or analytics trackers.</p>
<h2>Changes</h2>
<p>If we change this policy we will update the date above. The Chinese-language policy at <a href="/privacy/">/privacy/</a> covers the Chinese member site.</p>
</div></main>'''

_UNSUB_BODY = '''
<main id="main" class="oh-page"><div class="wrap"><div class="auth-wrap">
<div class="auth-card" id="uCard">
<h1>Unsubscribe</h1>
<p class="lead" id="uLead">Stop receiving the Oriental Horizon newsletter.</p>
<p class="auth-err" id="uErr" hidden></p>
<button class="primary-action" id="uBtn" type="button" style="width:100%" hidden>Unsubscribe</button>
<p class="auth-alt"><a href="/en/">Back to the website</a></p>
</div>
</div></div></main>'''

_UNSUB_FALLBACK = '''
<main id="main" class="oh-page"><div class="wrap"><div class="auth-wrap">
<div class="auth-card">
<h1>Unsubscribe</h1>
<p class="lead">To stop receiving the Oriental Horizon newsletter, or to have your details deleted, email us and we will remove you.</p>
<a class="primary-action" href="mailto:%(email)s?subject=Unsubscribe" style="display:inline-flex;width:100%%;margin-top:8px">Email us to unsubscribe</a>
<p class="auth-alt"><a href="/en/">Back to the website</a></p>
</div>
</div></div></main>'''

_UNSUB_JS = '''<script>
(function(){
  var GW=%(gw)s;
  var lead=document.getElementById('uLead'), err=document.getElementById('uErr'), btn=document.getElementById('uBtn');
  var h=/^#u=(n_[A-Za-z0-9_-]{16})\\.([A-Za-z0-9_-]{43})$/.exec(location.hash);
  if(!h){ lead.textContent='This link is incomplete. Please use the unsubscribe link in your email, or write to us and we will remove you.'; return; }
  history.replaceState(null,'',location.pathname);
  lead.textContent='Stop receiving the Oriental Horizon newsletter?';
  btn.hidden=false;
  btn.addEventListener('click',function(){
    btn.disabled=true; err.hidden=true;
    fetch(GW+'/newsletter/unsubscribe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:h[1],t:h[2]})})
      .then(function(r){return r.json().then(function(j){return {ok:r.ok&&j.ok===true,error:j.error};});})
      .then(function(res){
        if(res.ok){ lead.textContent='You have been unsubscribed. You will not receive any more newsletters.'; btn.hidden=true; return; }
        btn.disabled=false; err.hidden=false;
        err.textContent=res.error==='LINK_INVALID'?'This link is not valid. Please use the link in your email, or write to us.':'We could not complete this. Please try again later, or write to us and we will remove you.';
      }).catch(function(){ btn.disabled=false; err.hidden=false; err.textContent='Network error. Please try again.'; });
  });
})();
</script>'''

_PRIVACY_NOW = {'collect': '''<h2>What we collect</h2>
<p>Today you can subscribe to our newsletter by emailing us. We then have what you send us: your email address and your first name. If you write to us about anything else, we keep that correspondence. The English pages of this site do not ask for passwords, phone numbers or payment details.</p>
''',
'keep': '''<h2>Where it is kept</h2>
<p>Emails to us arrive in our own mailbox, which is provided by Google (Gmail), and we keep the newsletter list ourselves. Google keeps Gmail data on its own servers, which may be outside your country and outside China. We have not yet chosen a service for sending the newsletter. When we do, we will name it here before we use it. If we later add an online sign-up form, we will say here where that data is stored.</p>
<h2>How long we keep it</h2>
<p>We keep your first name and email address while you are on the newsletter list. When you unsubscribe, we stop sending to you. If you ask us to delete your details, we will handle the request; copies held by our email provider may remain for a limited time under its own policies.</p>
<h2>Unsubscribe and your choices</h2>
<p>To unsubscribe, or to ask us to show, correct or delete your details, email <a href="mailto:%(email)s?subject=Unsubscribe">%(email)s</a> and we will act on it. Once the newsletter starts, each issue will carry an unsubscribe link.</p>
'''}

_PRIVACY_LIVE = {'collect': '''<h2>What we collect</h2>
<p>When you subscribe on this site we collect your first name and email address. We send one email with a link, and you are on the newsletter list only after you confirm it. We also keep the dates you asked, confirmed and unsubscribed. If you write to us about anything else, we keep that correspondence. The English pages of this site do not ask for passwords, phone numbers or payment details.</p>
''',
'keep': '''<h2>Where it is kept</h2>
<p>The newsletter list is kept in our database on Tencent Cloud in Shanghai, mainland China, which may be outside your country. Newsletter and confirmation emails are sent through %(provider)s. Emails to us arrive in our own mailbox, which is provided by Google (Gmail) and whose servers may be outside your country and outside China.</p>
<h2>How long we keep it</h2>
<p>We keep your first name and email address while you are on the newsletter list. When you unsubscribe, we stop sending to you and keep a record that you unsubscribed. An address that is never confirmed receives no newsletters. If you ask us to delete your details, we will handle the request; copies held by our service providers may remain for a limited time under their own policies.</p>
<h2>Unsubscribe and your choices</h2>
<p>To unsubscribe, use the link in any newsletter. To ask us to show, correct or delete your details, email <a href="mailto:%(email)s">%(email)s</a> and we will act on it.</p>
'''}


_PRIVACY_BD = {'collect': '''<h2>What we collect</h2>
<p>When you subscribe on this site you give us your email address. The form sends it to Buttondown, the service that runs our newsletter. Buttondown emails you a link, and you are on the list only after you confirm it. For each subscriber Buttondown records the email address, the time of signing up, whether it was confirmed, the IP address and the page the person came from. These are used to run the list and to stop abuse. Open and click tracking is a paid Buttondown add-on that we have not turned on. We rely on your consent, which you can withdraw at any time by unsubscribing. If you write to us, we keep that correspondence. The English pages of this site do not ask for passwords, phone numbers or payment details.</p>
''',
'keep': '''<h2>Where it is kept</h2>
<p>The newsletter list is kept by Buttondown, LLC, 1210 E. Cary St. #300-7, Richmond, VA 23219, United States. It stores subscriber data in the United States (Amazon Web Services, Oregon), so your details are processed outside China and may be processed outside your country. It uses other service providers of its own, listed on its <a href="https://buttondown.com/legal/subprocessors" target="_blank" rel="noopener">subprocessors page</a>. See also <a href="https://buttondown.com/legal/privacy" target="_blank" rel="noopener">Buttondown&rsquo;s privacy policy</a>. Emails to us arrive in our own mailbox, which is provided by Google (Gmail) and whose servers may be outside your country and outside China.</p>
<h2>How long we keep it</h2>
<p>We keep your email address while you are on the list. After you unsubscribe, Buttondown keeps a record of the address so that nothing more is sent to it and it is not added again by mistake. An address that is never confirmed receives no newsletter. These records stay until you ask us to delete them or we close the newsletter, unless the law requires us to keep something longer. After a subscriber record is permanently deleted, Buttondown says it remains in its database backups for up to two days. We keep emails you send us while we need them to deal with your request.</p>
<h2>Unsubscribe and your choices</h2>
<p>To stop the newsletter, use the unsubscribe link in any issue. Unsubscribing stops the emails but does not erase the record. To have your details deleted, or to see or correct them, email <a href="mailto:%(email)s">%(email)s</a> from the address concerned; once we have checked it is yours, we will act on it. You may also complain to the data protection authority where you live.</p>
'''}


def _privacy(ctx):
    if SUBSCRIBE_LIVE and not BUTTONDOWN_USER:
        assert MAIL_PROVIDER, 'set MAIL_PROVIDER before turning the form on: the privacy page has to name it'
    values = {'email': ctx['email'], 'provider': MAIL_PROVIDER,
              'what': 'your email address' if BUTTONDOWN_USER else 'your first name and email address'}
    parts = _PRIVACY_BD if BUTTONDOWN_USER else (_PRIVACY_LIVE if SUBSCRIBE_LIVE else _PRIVACY_NOW)
    return _PRIVACY_BODY % dict(values, **{k: v % values for k, v in parts.items()})


def _member_pages(ctx):
    ap, css = ctx['auth_page'], ctx['auth_css']
    ap('en/register/index.html', 'Subscribe | Oriental Horizon',
       'Subscribe to the Oriental Horizon newsletter by email.',
       (_REG_BD % {'user': BUTTONDOWN_USER, 'email': ctx['email']} + css) if BUTTONDOWN_USER else
       (_REG_BODY + css + _REG_JS % {'gw': repr(ctx['gw'])}) if SUBSCRIBE_LIVE else (_REG_FALLBACK % {'email': ctx['email']} + css),
       extra_head=ctx['register_head'], lang='en')
    ap('en/privacy/index.html', 'Privacy Policy | Oriental Horizon',
       'How Oriental Horizon handles the details you give us when you subscribe.',
       _privacy(ctx), extra_head='<link rel="canonical" href="%s/en/privacy/">' % ctx['site_base'], lang='en')
    ap('en/unsubscribe/index.html', 'Unsubscribe | Oriental Horizon', 'Unsubscribe from the Oriental Horizon newsletter.',
       (_UNSUB_BD % {'email': ctx['email']} + css) if BUTTONDOWN_USER else
       (_UNSUB_BODY + css + _UNSUB_JS % {'gw': repr(ctx['gw'])}) if SUBSCRIBE_LIVE else (_UNSUB_FALLBACK % {'email': ctx['email']} + css),
       extra_head=ctx['register_head'] + '<link rel="canonical" href="%s/en/unsubscribe/">' % ctx['site_base'], lang='en')
    ap('en/login/index.html', 'Oriental Horizon', 'Oriental Horizon',
       '<main id="main" class="oh-page"><div class="wrap"><p class="oh-lead">Free content on this site needs no login. <a href="/en/">Back to the website</a></p></div></main>'
       '<script>location.replace("/en/")</script><noscript><main><h1>Oriental Horizon</h1><p><a href="/en/">Go to the English website</a></p></main></noscript>',
       extra_head=ctx['register_head'], lang='en')


def build(page, ctx):
    """Write all English pages. `page` is build_site.page; ctx carries site constants."""
    site_base = ctx['site_base']
    for en_path, fn in [('/en/', _home)] + list(_PAGES.items()):
        title, desc, body, cur = fn(ctx)
        zh = EN_TO_ZH.get(en_path)
        page(en_path.strip('/') + '/index.html', title, desc, body, cur=cur,
             extra_head=(ctx['home_css'] if en_path == '/en/' else '') + _head(site_base, en_path, title, desc), lang='en', alt_href=zh or '/', alt_text=None if zh else '\u4e2d\u6587\u9996\u9875 (Chinese homepage)')
    _member_pages(ctx)
    base = ctx.get('out_dir')
    for en_path in ['/en/'] + list(_PAGES) + ['/en/register/', '/en/privacy/', '/en/unsubscribe/']:
        fp = os.path.join(base, en_path.strip('/'), 'index.html')
        s = open(fp, encoding='utf-8').read()
        if 'href="/claim/"' in s:
            open(fp, 'w', encoding='utf-8', newline='\n').write(s.replace('href="/claim/"', 'href="/en/register/"'))
