from email.utils import format_datetime
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.sax.saxutils import escape


SOURCE = Path(__file__).resolve().parents[1]
SITE = SOURCE.parent
sys.path[:0] = [str(SOURCE), str(SOURCE / 'tools_content')]
import content_columns
import newsletter
import podcast_en
from autonomous_podcast import ALBUM, SHOW
from apply_stage import apply
from build_preview import build
from stage_release import allowed, stage


def feed(title, link, guid, episode):
    day = format_datetime(datetime.now(timezone.utc) - timedelta(days=1), usegmt=True)
    return (
        f'<rss version="2.0"><channel><title>{escape(title)}</title><link>{link}</link>'
        f'<item><title>{escape(episode)}</title><link>{link}</link><guid>{guid}</guid>'
        f'<pubDate>{day}</pubDate><description>测试播客说明，介绍酒店收益管理与如何查看收入变化。</description>'
        '</item></channel></rss>'
    ).encode()


def chinese_feed(episode_id):
    link = f'https://www.ximalaya.com/sound/{episode_id}'
    xml = feed(SHOW, link, 'xmly_track_' + episode_id, '酒店收益管理如何改善利润')
    return xml.replace(f'<link>{link}</link>'.encode(), f'<link>{ALBUM}</link>'.encode(), 1)


def english_feed():
    return feed('The Hotel Business', 'https://rss.com/podcasts/the-hotel-business/99999999',
                'test-podcast-en', 'An unpublished English test episode')


def failed_feed():
    raise OSError('simulated offline feed')


class ContentColumns(unittest.TestCase):
    def test_retired_paths_and_article_lists(self):
        archived = json.loads((SOURCE / 'content/retired_news_paths.json').read_text(encoding='utf-8'))
        tracked = subprocess.check_output(['git', '-C', str(SITE), 'ls-files', '-z', 'news', 'en/news']).decode().split('\0')
        self.assertEqual(set(archived), {path for path in tracked if path.endswith('/index.html')})
        self.assertTrue(allowed('en/podcast/index.html'))
        self.assertFalse(allowed('en/news/index.html'))
        self.assertFalse(allowed('news/index.html'))
        self.assertFalse(allowed('newsletter/index.html'))
        with tempfile.TemporaryDirectory() as directory:
            for lang in ('zh', 'en'):
                content_columns.redirects(directory, 'https://orientalhorizon.com.cn', lang)
            for path in archived:
                body = (Path(directory) / path).read_text(encoding='utf-8')
                target = '/en/podcast/' if path.startswith('en/') else '/podcast/'
                self.assertIn(f'content="0;url={target}"', body)
                self.assertIn(f'rel="canonical" href="https://orientalhorizon.com.cn{target}"', body)
                self.assertIn(f'<a href="{target}">', body)
                self.assertIn('noindex,follow', body)
        numbered = newsletter.render_body('1. One\n2. Two [source](https://example.com/)\n3. Three')
        self.assertIn('<ol start="1"><li>One</li><li>Two <a', numbered)
        self.assertIn('<li>Three</li></ol>', numbered)
        self.assertIn('<p>One</p>', newsletter.render_body('One'))

    def release(self, lang):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            source = temp / 'site_source'
            shutil.copytree(SOURCE, source, ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copytree(SITE / 'en/skills/download', temp / 'en/skills/download')
            current = build(source, temp / 'current', False)
            archived = (current / 'news/index.html').read_bytes()
            cn = source / 'content/articles.json'
            en = source / 'content/podcast_en.json'
            previous = {p: p.read_bytes() for p in (cn, en)}
            patch = temp / 'patch'
            change = stage(source, current, patch,
                           cn_provider=(lambda: chinese_feed('999999991')) if lang == 'zh' else failed_feed,
                           en_provider=english_feed if lang == 'en' else lambda: b'<rss><channel/></rss>')
            self.assertTrue(change['changed'])
            self.assertEqual(set(change['sources']) - {'theme_unclassified'}, {'podcast', 'podcast_en'})
            updated = 'podcast/index.html' if lang == 'zh' else 'en/podcast/index.html'
            other = 'en/podcast/index.html' if lang == 'zh' else 'podcast/index.html'
            self.assertIn(updated, [row['path'] for row in change['pages']])
            self.assertNotIn(other, [row['path'] for row in change['pages']])
            path = 'content/articles.json' if lang == 'zh' else 'content/podcast_en.json'
            self.assertEqual([row['path'] for row in change['content']], [path])

            # Execute the same manifest-based stage allowlist as the daily workflow.
            def git(*args):
                subprocess.run(['git', '-C', str(current), *args], check=True, capture_output=True)
            git('init')
            for name in ('articles.json', 'podcast_en.json'):
                file = current / 'site_source' / 'content' / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes((source / 'content' / name).read_bytes())
            git('add', '--', 'site_source/content', 'news/index.html', 'en/news/index.html',
                'podcast', 'en/podcast', 'sitemap.xml')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'Fixture base')
            original_page = (current / updated).read_bytes()
            (current / updated).write_bytes(original_page + b'changed outside the workflow')
            with self.assertRaises(ValueError):
                apply(current / 'site_source', current, patch)
            self.assertEqual((current / 'site_source' / path).read_bytes(), (source / path).read_bytes())
            (current / updated).write_bytes(original_page)
            apply(current / 'site_source', current, patch)
            stage_paths = ['site_source/' + row['path'] for row in change['content']] + [row['path'] for row in change['pages']]
            git('add', '--', *stage_paths)
            names = subprocess.check_output(['git', '-C', str(current), 'diff', '--cached', '--name-only', '-z'])
            self.assertEqual(set(names.decode().strip('\0').split('\0')), set(stage_paths))
            self.assertEqual((current / 'news/index.html').read_bytes(), archived)
            self.assertNotEqual((current / updated).read_bytes(), original_page)
            if lang == 'zh':
                original_records = json.loads(previous[cn])
                new_records = json.loads((current / 'site_source' / path).read_bytes())
                self.assertEqual([r for r in original_records if r['kind'] == 'news'],
                                 [r for r in new_records if r['kind'] == 'news'])
            fallback = stage(source, current, temp / 'offline', cn_provider=failed_feed,
                             en_provider=lambda: b'<rss><channel/></rss>')
            self.assertFalse(fallback['changed'])
            self.assertFalse((temp / 'offline').exists())

    def test_chinese_only(self):
        self.release('zh')

    def test_english_only(self):
        self.release('en')

    def test_rss_preserves_existing_archive_on_failure(self):
        existing = podcast_en.load(SOURCE)
        self.assertEqual(podcast_en.update(existing, failed_feed)[0], existing)
        self.assertEqual(podcast_en.update(existing, lambda: b'<rss/>')[0], existing)
        updated, state = podcast_en.update(existing, english_feed)
        self.assertEqual(state['count'], 1)
        self.assertEqual(len(updated), len(existing) + 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
