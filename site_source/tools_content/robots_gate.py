"""Every automated request obeys the site's robots rules.

The check sits on urllib's opener, the one door all source modules use, so list pages, feeds, article pages,
paged addresses and redirect targets are all covered without each module having to remember it.
Only a rules file that is plainly missing (404, 410) means there are no rules. A refusal (401, 403), a
rate limit (429) or any other failure means no request; this is stricter than RFC 9309 on purpose, so that
a site's limit is never worked around. After a rate limit, that host is left alone for the rest of the run.
"""
import threading
import urllib.error
import urllib.request
import urllib.robotparser
from urllib.parse import urlsplit

AGENT = 'OrientalHorizonPublicData/1.0 (+https://orientalhorizon.com.cn/)'
TIMEOUT = 20
_plain_open = urllib.request.OpenerDirector.open
_rules, _lock = {}, threading.Lock()
_limited = {}  # host -> why it is left alone for the rest of this run
MISSING = (404, 410)
# A publisher's documented public API whose rules file answers 403. Only that host's /api/ paths, and only
# because the publisher documents programmatic access and its rate limit on the page named here.
DOCUMENTED_API = {'https://tablebuilder.singstat.gov.sg': 'https://tablebuilder.singstat.gov.sg/view-api/for-developers'}


def _read(address):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with _plain_open(opener, urllib.request.Request(address, headers={'User-Agent': AGENT}), timeout=TIMEOUT) as response:
        return response.read(1_000_000)


def _limit(host, error):
    wait = (error.headers or {}).get('Retry-After')
    _limited[host] = 'rate limited (HTTP %d%s)' % (error.code, ', Retry-After %s' % str(wait)[:40] if wait else '')


def rules_for(origin):
    with _lock:
        if origin in _rules:
            return _rules[origin]
    parser = urllib.robotparser.RobotFileParser()
    try:
        parser.parse(_read(origin + '/robots.txt').decode('utf-8', 'replace').splitlines())
    except urllib.error.HTTPError as error:
        if error.code == 429:
            _limit(urlsplit(origin).netloc, error)
        if not (error.code in MISSING or error.code == 403 and origin in DOCUMENTED_API):
            said = 'refused' if error.code < 500 else 'unreadable'
            raise urllib.error.URLError('robots.txt %s: HTTP %d' % (said, error.code)) from None
        parser.parse([])
    except OSError as error:
        raise urllib.error.URLError('robots.txt unreadable: %s' % str(error)[:80]) from None
    with _lock:
        _rules[origin] = parser
    return parser


def require(address, agent=AGENT):
    """Raise unless this address may be asked for now."""
    parts = urlsplit(address)
    if parts.scheme not in ('http', 'https'):
        return
    if parts.netloc in _limited:
        raise urllib.error.URLError(_limited[parts.netloc])
    if parts.path == '/robots.txt':
        return
    origin = '%s://%s' % (parts.scheme, parts.netloc)
    if origin in DOCUMENTED_API and not parts.path.startswith('/api/'):
        raise urllib.error.URLError('only the documented API of %s may be used' % parts.netloc)
    if not rules_for(origin).can_fetch(agent, address):
        raise urllib.error.URLError('robots.txt disallows %s' % parts.path[:80])


def _checked_open(self, fullurl, *args, **kwargs):
    if isinstance(fullurl, urllib.request.Request):
        address = fullurl.full_url
        require(address, fullurl.get_header('User-agent') or AGENT)
    else:
        address = fullurl
        require(address)
    try:
        return _plain_open(self, fullurl, *args, **kwargs)
    except urllib.error.HTTPError as error:
        if error.code == 429 or error.code == 503 and (error.headers or {}).get('Retry-After'):
            _limit(urlsplit(address).netloc, error)
        raise


def install():
    urllib.request.OpenerDirector.open = _checked_open
