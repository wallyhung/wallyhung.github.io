"""Prepare a guarded release of changed podcast pages and feeds."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import podcast_en
from build_preview import build
from update_content import transaction


CN_ARCHIVE = 'content/articles.json'
CONTENT_PATHS = {CN_ARCHIVE, podcast_en.ARCHIVE}


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def allowed(path):
    return path in ('sitemap.xml', 'en/podcast/index.html') or bool(
        re.fullmatch(r'podcast/(?:[a-z0-9][a-z0-9-]{0,79}/)?index\.html', path)
    )


def pages(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob('*.html') if p.is_file()} | {'sitemap.xml': (root / 'sitemap.xml').read_bytes()}


def stage(source, current, out, *, cn_provider=None, en_provider=podcast_en.fetch):
    source, current, out = (Path(path).resolve() for path in (source, current, out))
    if out.exists() or out in (source, current) or source in out.parents or current in out.parents:
        raise ValueError('Output must be isolated and absent')
    original = {path: (source / path).read_bytes() for path in CONTENT_PATHS}
    existing = {path: json.loads(data) for path, data in original.items()}
    previous_cn = existing[CN_ARCHIVE]
    podcast_rows = [row for row in previous_cn if row['kind'] == 'insight']
    refreshed, logs = transaction(podcast_rows, False, True, podcast_provider=cn_provider)
    by_id = {row['id']: row for row in refreshed}
    cn = [by_id.pop(row['id']) if row['kind'] == 'insight' else row for row in previous_cn]
    cn.extend(by_id.values())
    en, logs['podcast_en'] = podcast_en.update(existing[podcast_en.ARCHIVE], en_provider)
    changes = {path: rows for path, rows in ((CN_ARCHIVE, cn), (podcast_en.ARCHIVE, en))
               if rows != existing[path]}
    if not changes:
        return {'changed': False, 'sources': logs, 'reason': 'No new episodes; preserve published pages'}

    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        copy = tmp / 'src'
        shutil.copytree(source, copy, ignore=shutil.ignore_patterns('__pycache__'))
        # English skill metadata reads file sizes from the static site.
        downloads = source.parent / 'en/skills/download'
        if downloads.is_dir():
            shutil.copytree(downloads, tmp / 'en/skills/download')
        previous = pages(build(copy, tmp / 'old', False))
        data_after = {}
        for path, rows in changes.items():
            data_after[path] = (json.dumps(rows, ensure_ascii=False, indent=2) + '\n').encode()
            (copy / path).write_bytes(data_after[path])
        current_build = pages(build(copy, tmp / 'new', False))
        if previous.keys() - current_build.keys():
            raise ValueError('Deletion forbidden')
        delta = sorted(path for path, data in current_build.items() if data != previous.get(path))
        expected = {'podcast/index.html' if path == CN_ARCHIVE else 'en/podcast/index.html' for path in changes}
        if not expected.issubset(delta) or any(not allowed(path) for path in delta):
            raise ValueError('Unexpected changed podcast pages: ' + ', '.join(delta))
        for path in delta:
            live = current / path
            if (live.read_bytes() if live.is_file() else None) != previous.get(path):
                raise ValueError('Live page differs from canonical build: ' + path)
        if any((source / path).read_bytes() != data for path, data in original.items()):
            raise ValueError('Source changed concurrently')
        out.mkdir(parents=True)
        for path, data in {**data_after, **{path: current_build[path] for path in delta}}.items():
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        manifest = {
            'changed': True, 'sources': logs, 'actual_deploy': False,
            'content': [{'path': path, 'before': digest(original[path]), 'after': digest(data_after[path]),
                         'records': len(changes[path])} for path in sorted(changes)],
            'pages': [{'path': path, 'before': digest(previous.get(path)), 'after': digest(current_build[path])}
                      for path in delta],
        }
        (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        return manifest


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--current', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(stage(args.source, args.current, args.output), ensure_ascii=False))
