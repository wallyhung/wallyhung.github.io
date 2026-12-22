"""The Chinese daily job must survive a new open-data record that also shows on the English news page.
Run: python site_source/tests/test_daily_stage_english.py. Works on temporary copies only; no network."""
import sys, json, copy, tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / 'tools_content'))
import stage_release, apply_stage
from build_preview import build

records = json.loads((SOURCE / 'content/articles.json').read_text(encoding='utf-8-sig'))
base = next(r for r in records if r.get('source_id') == 'eurostat_tour_occ_nim' and r.get('status') == 'published')
new = copy.deepcopy(base)
new['id'] = base['id'] + '-x'
new['source_url'] = base['source_url'] + ('&' if '?' in base['source_url'] else '?') + 'test=1'
new['facts'].update(nights=float(new['facts']['nights']) * 1.07, period='2030-10', prior='2029-10')

for bad in ('en/index.html', 'en/about/index.html', 'index.html', 'en/news/../index.html'):
    assert not stage_release.allowed(bad), bad
print('ok   other pages still refused')

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    current = build(SOURCE, d / 'current', False)

    stage_release.transaction = lambda existing, a, b, **k: (list(existing), {})
    assert stage_release.stage(SOURCE, current, d / 'none')['changed'] is False
    print('ok   no new record: nothing staged')

    stage_release.transaction = lambda existing, a, b, **k: (list(existing) + [new], {})
    pages = [p['path'] for p in stage_release.stage(SOURCE, current, d / 'patch')['pages']]
    assert 'en/news/index.html' in pages, pages
    assert [p for p in pages if p.startswith('en/')] == ['en/news/index.html'], pages
    disposable = d / 'src'
    (disposable / 'content').mkdir(parents=True)
    (disposable / 'content/articles.json').write_bytes((SOURCE / 'content/articles.json').read_bytes())
    apply_stage.apply(disposable, current, d / 'patch')
    print('ok   new record staged and applied:', pages)
