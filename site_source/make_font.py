"""标题用的宋体：从思源宋体 Heavy（SIL OFL 1.1，可免费商用和嵌入网页）里只取本站固定页面标题用到的字。
改了标题文字后重跑：python site_source/make_font.py  （需要本机装有 Source Han Serif SC Heavy）"""
import glob, os, re, string, html
from fontTools import subset
from fontTools.ttLib import TTFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = next(p for d in (r'C:\Windows\Fonts', os.path.expandvars(r'%LOCALAPPDATA%\Microsoft\Windows\Fonts'))
           for p in glob.glob(os.path.join(d, 'Source Han Serif SC Heavy*')))
chars = set(string.printable.strip() + ' ，。、：；？！（）“”《》—–−+·年万家亏赚元')
for p in glob.glob(os.path.join(ROOT, '**', 'index.html'), recursive=True):
    rel = os.path.relpath(p, ROOT).replace('\\', '/')
    if rel.startswith(('news/', 'en/news/', 'podcast/', 'cn/')) and rel.count('/') > 1:
        continue  # 快讯、洞察正文标题每天都在变，用黑体
    t = open(p, encoding='utf-8').read()
    for m in re.findall(r'<(?:h1|h2|dt|b)\b[^>]*>(.*?)</(?:h1|h2|dt|b)>', t, re.S):
        chars |= set(html.unescape(re.sub(r'<[^>]+>', '', m)))
f = TTFont(SRC)
o = subset.Options()
o.layout_features = ['kern', 'liga', 'palt']
o.name_IDs = [0, 13, 14]
s = subset.Subsetter(o)
s.populate(text=''.join(chars))
s.subset(f)
for i, v in ((1, 'OH Song'), (2, 'Regular'), (4, 'OH Song'), (6, 'OHSong')):
    f['name'].setName(v, i, 3, 1, 0x409)
f.flavor = 'woff2'
for d in ('assets/fonts', 'site_source/assets/fonts'):
    os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    f.save(os.path.join(ROOT, d, 'oh-song.woff2'))
print(len(chars), 'chars', os.path.getsize(os.path.join(ROOT, 'assets/fonts/oh-song.woff2')) // 1024, 'KB')
