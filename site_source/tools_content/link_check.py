"""An item whose original cannot be opened is not shown.

Every daily run opens each listed original. Refused or missing (401, 403, 404, 410, or the site's robots
rules forbid the request) takes the item off the list; it comes back by itself once it opens again.
A timeout or a server error says nothing about the article and changes nothing.
"""
import time, urllib.error, urllib.request
from urllib.parse import urlsplit

import cn_media_news as cn

GONE = (401, 403, 404, 410)
# This many or more from one site, all closed: the site is refusing the checker, not missing that many
# articles. They stay, and the run says so.
WHOLE_SITE = 5
PAUSE = 2


def closed(url, opening=urllib.request.urlopen):
    """The HTTP code or 'robots' when the original is closed to us, None when it opened, '' when unknown."""
    try:
        with opening(urllib.request.Request(url, headers={'User-Agent': cn.AGENT}), timeout=cn.TIMEOUT):
            return None
    except urllib.error.HTTPError as error:
        return error.code if error.code in GONE else ''
    except urllib.error.URLError as error:
        said = str(error.reason)
        refused = said.startswith(('robots.txt refused', 'robots.txt disallows')) and '429' not in said
        return 'robots' if refused else ''
    except (OSError, ValueError):
        return ''


def check(rows, seconds, probe=closed, sleep=time.sleep, clock=time.monotonic):
    end = clock() + seconds
    found, last = {}, {}
    for r in rows:
        url = r.get('source_url') or ''
        if r['kind'] != 'news' or r.get('withdrawn') or r.get('status') == 'rejected' or not url.startswith('http') or url in found:
            continue
        if clock() >= end:
            break
        host = urlsplit(url).netloc
        if host in last:
            sleep(max(0, PAUSE - (clock() - last[host])))
        found[url] = probe(url)
        last[host] = clock()
    sites = {}
    for url, result in found.items():
        sites.setdefault(urlsplit(url).netloc, []).append(result)
    blocking = {host for host, results in sites.items() if len(results) >= WHOLE_SITE and all(results)}
    out, hidden, back = [], [], []
    for r in rows:
        url = r.get('source_url') or ''
        if url in found and urlsplit(url).netloc not in blocking and not r.get('withdrawn'):
            if found[url] and not r.get('unreadable'):
                r = dict(r, unreadable=str(found[url]))
                hidden.append(r['id'])
            elif found[url] is None and r.get('unreadable'):
                r = {k: v for k, v in r.items() if k != 'unreadable'}
                back.append(r['id'])
        out.append(r)
    report = {'status': 'unchanged', 'opened': len(found), 'hidden': hidden, 'back': back}
    if blocking:
        report['degraded'] = 'site refuses the checker: ' + ', '.join(sorted(blocking))
    return out, report
