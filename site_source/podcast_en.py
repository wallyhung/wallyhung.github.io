"""Local archive and daily RSS intake for the English podcast."""

from datetime import timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree


FEED = 'https://media.rss.com/the-hotel-business/feed.xml'
ARCHIVE = 'content/podcast_en.json'
EPISODE_URL = re.compile(r'https://rss\.com/podcasts/the-hotel-business/[0-9]+/?')
MAX_FEED_BYTES = 4_000_000


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, text):
        self.parts.append(text)


def extract(xml):
    episodes = []
    seen = set()
    for item in ElementTree.fromstring(xml).findall('./channel/item'):
        title = (item.findtext('title') or '').strip()
        link = (item.findtext('link') or '').strip()
        if not title or not EPISODE_URL.fullmatch(link):
            raise ValueError('Missing English episode title or unexpected episode link')
        # The public episode URL is stable even if feed metadata is edited.
        link = link.rstrip('/') + '/'
        if link in seen:
            raise ValueError('Duplicate English episode link')
        seen.add(link)
        raw_date = item.findtext('pubDate')
        published = parsedate_to_datetime(raw_date)
        if published.tzinfo is None:
            raise ValueError('English episode date has no timezone')
        parser = PlainText()
        parser.feed(item.findtext('description') or '')
        summary = ' '.join(' '.join(parser.parts).split()).removeprefix('Episode Description ')
        episodes.append({'url': link, 'title': title, 'published_at': published.astimezone(timezone.utc).isoformat(),
                         'summary': summary})
    if not episodes:
        raise ValueError('English podcast feed is empty')
    return sorted(episodes, key=lambda item: (item['published_at'], item['url']), reverse=True)


def fetch():
    request = Request(FEED, headers={'User-Agent': 'Oriental Horizon podcast archive/1.0'})
    with urlopen(request, timeout=15) as response:
        data = response.read(MAX_FEED_BYTES + 1)
    if len(data) > MAX_FEED_BYTES:
        raise ValueError('English podcast feed exceeds size limit')
    return data


def load(root):
    archive = Path(root) / ARCHIVE
    return json.loads(archive.read_text(encoding='utf-8'))


def update(existing, provider=fetch):
    try:
        feed = extract(provider())
    except (OSError, ValueError, TypeError, ElementTree.ParseError) as exc:
        return existing, {'status': 'skipped', 'reason': f'{type(exc).__name__}: {str(exc)[:150]}'}
    merged = {episode['url']: episode for episode in existing}
    merged.update((episode['url'], episode) for episode in feed)
    rows = sorted(merged.values(), key=lambda item: (item['published_at'], item['url']), reverse=True)
    changes = sum(episode not in existing for episode in feed)
    return rows, {'status': 'added' if changes else 'unchanged', 'count': changes}
