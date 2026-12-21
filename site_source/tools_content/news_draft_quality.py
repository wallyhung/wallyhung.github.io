"""Guard and render one public RSS draft. No publication or paid API."""
import hashlib, html, json, re
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

NUM = r'\d+(?:,\d{3})*(?:\.\d+)?'
USD = re.compile(r'\$\s*('+NUM+r')\s*([KMB])?\b', re.I)
CNYTEXT = re.compile(r'('+NUM+r')\s*([\u4e07\u4ebf])?\s*\u7f8e\u5143')
PCT = re.compile(r'('+NUM+r')\s*%')
def dec(s): return Decimal(s.replace(',', ''))
def facts(sample):
    s = sample['title'] + ' ' + sample['excerpt']
    a = {dec(m[1])*{'':1,'K':1000,'M':1000000,'B':100000000}[m[2].upper() if m[2] else ''] for m in USD.finditer(s)}
    p = {dec(m[1]) for m in PCT.finditer(s)}
    n = {dec(m[0]) for m in re.finditer(NUM,s)} | a
    for i,word in enumerate('one two three four five six seven eight nine ten'.split(),1):
        if re.search(r'\b'+word+r'\b',s,re.I): n.add(Decimal(i))
    return a,p,n
def hints(sample):
    a,p,n=facts(sample)
    return {'USD amounts':[str(x) for x in sorted(a)],'percentages':[str(x) for x in sorted(p)],'source numerals':[str(x) for x in sorted(n)]}
def pairs(items):
    d={}
    for k,v in items:
        if k in d: raise ValueError('Duplicate key')
        d[k]=v
    return d
def validate(raw,sample):
    if len(raw)>4000: raise ValueError('Oversized')
    d=json.loads(raw,object_pairs_hook=pairs)
    if not isinstance(d,dict) or set(d)!={'title','summary','impact'}: raise ValueError('Wrong fields')
    for k,lo,hi in [('title',8,65),('summary',25,170),('impact',12,100)]:
        v=d[k]
        if not isinstance(v,str) or not lo<=len(v.strip())<=hi or '\n' in v or not re.search(r'[\u4e00-\u9fff]',v): raise ValueError('Invalid '+k)
        d[k]=v.strip()
    if len(set(d.values()))!=3 or any(re.search(r'(?:\u4e2d\u6587\u6807\u9898|\u7ecf\u8425\u542f\u793a|\u4e8b\u5b9e\u6458\u8981)\s*[:\uff1a]',s) for s in d.values()): raise ValueError('Repeated field')
    if not d['impact'].startswith('\u53ef\u5173\u6ce8'): raise ValueError('Impact not a suggestion')
    a,p,n=facts(sample)
    ua,up=set(),set()
    for k in ['title','summary']:
        s=d[k]
        for m in CNYTEXT.finditer(s):
            v=dec(m[1])*{None:1,'\u4e07':10000,'\u4ebf':100000000}[m[2]]
            if v not in a: raise ValueError('Unsupported USD amount')
            ua.add(v)
        for m in PCT.finditer(s):
            v=dec(m[1])
            if v not in p: raise ValueError('Unsupported percentage')
            up.add(v)
        rest=PCT.sub('',CNYTEXT.sub('',s))
        if re.search(r'[\u96f6\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\u767e\u5343\u4e07\u4ebf]+\s*(?:\u7f8e\u5143|\u4e07\u5143|\u5143|%)',rest): raise ValueError('Ambiguous amount')
        if any(dec(m[0]) not in n for m in re.finditer(NUM,rest)): raise ValueError('Unsupported number')
    if a-ua: raise ValueError('Missing USD amount')
    if p-up: raise ValueError('Missing percentage')
    if re.search(NUM,d['impact']): raise ValueError('Numeric impact')
    return d
def record(d,sample):
    u=urlsplit(sample['link'])
    if u.scheme!='https' or u.hostname not in ('www.hospitalitynet.org','hospitalitynet.org') or u.username or u.password: raise ValueError('Bad link')
    date=datetime.fromisoformat(sample['published_at'])
    if not date.tzinfo or date>datetime.now(timezone.utc): raise ValueError('Bad date')
    return dict(id='hn-'+hashlib.sha256(sample['link'].encode()).hexdigest()[:12],kind='news',published_at=sample['published_at'],title=d['title'],summary=d['summary'],impact=d['impact'],source_name='Hospitality Net',source_url=sample['link'],category='AI',status='sample',public_approved=False,source_verified=False,provenance='RSS only; editorial review required')
def render(r,root):
    if r['public_approved'] or r['status']!='sample': raise ValueError('Preview only')
    root=Path(root)
    detail=root/'news'/r['id']/'index.html'
    detail.parent.mkdir(parents=True,exist_ok=True)
    e=html.escape
    prefix='<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><title>'+e(r['title'])+'</title>'
    detail.write_text(prefix+'<main><h1>'+e(r['title'])+'</h1><p>'+e(r['published_at'])+'</p><h2>\u6458\u8981</h2><p>'+e(r['summary'])+'</p><h2>\u7ecf\u8425\u542f\u793a</h2><p>'+e(r['impact'])+'</p><a href="'+e(r['source_url'],quote=True)+'">Hospitality Net</a><a href="../">\u8fd4\u56de</a></main></html>',encoding='utf-8')
    listing=root/'news'/'index.html'
    listing.write_text(prefix+'<main><h1>\u884c\u4e1a\u5feb\u8baf</h1><article><a href="'+r['id']+'/">'+e(r['title'])+'</a><p>'+e(r['summary'])+'</p></article></main></html>',encoding='utf-8')
    ns='http://www.sitemaps.org/schemas/sitemap/0.9'
    ET.register_namespace('',ns)
    sitemap=ET.Element('{'+ns+'}urlset')
    for path in ('news/','news/'+r['id']+'/'):
        ET.SubElement(ET.SubElement(sitemap,'{'+ns+'}url'),'{'+ns+'}loc').text='https://orientalhorizon.com.cn/'+path
    ET.ElementTree(sitemap).write(root/'sitemap.xml',encoding='utf-8',xml_declaration=True)
    (root/'draft.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    return [listing,detail,root/'sitemap.xml',root/'draft.json']
def check():
    import tempfile
    s={'title':'Hotel AI case','excerpt':'Vendor reported $80K and 70% containment','link':'https://www.hospitalitynet.org/example','published_at':'2026-12-19T19:09:44+00:00'}
    d={'title':'\u9152\u5e97\u4eba\u5de5\u667a\u80fd\u6848\u4f8b\u5206\u4eab','summary':'\u4f9b\u5e94\u5546\u62a5\u544a\u63d0\u53ca80000\u7f8e\u5143\u548c70%\u7684\u5904\u7406\u7387\uff0c\u8fd9\u662f\u4e2a\u6848\u62a5\u544a\u6570\u636e\u3002','impact':'\u53ef\u5173\u6ce8\u81ea\u52a8\u5316\u5728\u9152\u5e97\u5ba2\u670d\u4e2d\u7684\u9002\u7528\u6761\u4ef6\u3002'}
    raw=json.dumps(d,ensure_ascii=False)
    assert validate(raw,s)==d
    assert validate(raw.replace('80000','8\u4e07'),s)
    bad=[raw.replace('80000','8000'),raw.replace('70%','90%'),raw.replace('80000','99999'),raw.replace('80000\u7f8e\u5143','80'),raw[:-1]+',"title":"x"}',raw+' junk',raw.replace('70%','70% 999')]
    for x in bad:
        try: validate(x,s)
        except ValueError: pass
        else: raise AssertionError('Accepted bad draft')
    with tempfile.TemporaryDirectory() as td:
        r=record(d,s)
        paths=render(r,td)
        before=[x.read_bytes() for x in paths]
        assert before==[x.read_bytes() for x in render(r,td)]
        try: render({**r,'public_approved':True},td)
        except ValueError: pass
        else: raise AssertionError('Accepted production')
    print('Guard tests: 11 passed, preview idempotent, production rejected')
if __name__=='__main__': check()

