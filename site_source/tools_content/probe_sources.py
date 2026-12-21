"""Bounded connectivity probes; no proxy, model API, login or publication."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib import request, error, robotparser
from urllib.parse import urlsplit
import json, os, hashlib, time
from datetime import datetime, timezone

UA='OrientalHorizonSourceValidation/1.0 (+https://orientalhorizon.com.cn/)'
def parse_feed(body,source):
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    if b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper(): raise ValueError('DTD not allowed')
    xml=ET.fromstring(body);items=[]; rejected=0
    words=('hotel','hospitality','travel','tourism','revenue','distribution','酒店','旅游','定价','渠道','成本')
    for node in xml.findall('.//item')[:50]:
        title=(node.findtext('title') or '').strip()[:300]
        url=(node.findtext('link') or '').strip()
        raw=node.findtext('pubDate')
        try:
            if not title or not raw: raise ValueError('Missing publication metadata')
            dt=parsedate_to_datetime(raw)
            if dt.tzinfo is None: raise ValueError('Missing timezone')
            parts=urlsplit(url)
            if parts.scheme!='https' or not parts.hostname or parts.username or parts.password: raise ValueError('Bad source link')
            if dt>datetime.now(timezone.utc): raise ValueError('Future date')
            items.append(dict(title=title,source_url=url,published_at=dt.isoformat(),source_id=source['id'],keyword_relevant=any(w in title.casefold() for w in words),status='candidate',public_approved=False))
        except (ValueError,TypeError):rejected+=1
    return items,rejected
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def probe(source):
    url=source['url']; parts=urlsplit(url)
    if parts.scheme!='https' or parts.username or parts.password or parts.port not in (None,443):
        return dict(id=source['id'],status='invalid_endpoint')
    op=request.build_opener(request.ProxyHandler({}),NoRedirect())
    result=dict(id=source['id'],url=url,method=source.get('method','HEAD'),checked_at=datetime.now(timezone.utc).isoformat(),execution='github-actions' if os.getenv('GITHUB_ACTIONS')=='true' else 'local-not-cloud',attempts=0)
    try:
        robots_url='https://'+parts.netloc+'/robots.txt'
        try:
            with op.open(request.Request(robots_url,headers={'User-Agent':UA}),timeout=12) as res:
                robots=res.read(256_001)
                if len(robots)>256_000: raise ValueError('Oversize robots')
            rp=robotparser.RobotFileParser(); rp.parse(robots.decode('utf-8',errors='replace').splitlines())
            result['robots_sha256']=hashlib.sha256(robots).hexdigest()
            if not rp.can_fetch(UA,url): return dict(result,status='robots_disallowed')
        except error.HTTPError as exc:
            if exc.code not in (404,410): return dict(result,status='robots_unverified',http_status=exc.code)
            result['robots_status']=exc.code
        for attempt in range(2):
            result['attempts']=attempt+1
            try:
                req=request.Request(url,method=result['method'],headers={'User-Agent':UA,'Accept':'application/rss+xml, application/xml, text/html;q=0.8'})
                with op.open(req,timeout=15) as response:
                    result.update(http_status=response.status,content_type=response.headers.get('Content-Type',''))
                    if result['method']=='GET':
                        body=response.read(2_000_001)
                        if len(body)>2_000_000: raise ValueError('Payload too large')
                        result.update(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
                        items,rejected=parse_feed(body,source)
                        result.update(feed_items=len(items),metadata_candidates=items,rejected_items=rejected)
                return dict(result,status='reachable',republication_permission=source['rights'])
            except error.HTTPError as exc:
                if exc.code not in (429,500,502,503,504) or attempt: raise
                time.sleep(2)
    except error.HTTPError as exc:
        return dict(result,status='http_error',http_status=exc.code)
    except error.URLError as exc:
        denied=getattr(exc.reason,'winerror',None)==10013
        return dict(result,status='execution_network_blocked' if denied else 'failed',error_type=type(exc).__name__)
    except Exception as exc:
        return dict(result,status='failed',error_type=type(exc).__name__)

def main():
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--output',default='evidence/source-probes.json'); args=p.parse_args()
    manifest=Path(__file__).with_name('sources.json')
    sources=json.loads(manifest.read_text(encoding='utf-8'))
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(probe,sources))
    dest=Path(args.output); dest.parent.mkdir(parents=True,exist_ok=True)
    obj=dict(run_id=os.getenv('GITHUB_RUN_ID'),run_attempt=os.getenv('GITHUB_RUN_ATTEMPT'),runner_os=os.getenv('RUNNER_OS'),github_actions=os.getenv('GITHUB_ACTIONS')=='true',results=results)
    dest.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'cloud':obj['github_actions'],'reachable':sum(r['status']=='reachable' for r in results),'total':len(results)}))
    if not any(r['status']=='reachable' for r in results):raise SystemExit(2)
if __name__=='__main__': main()
