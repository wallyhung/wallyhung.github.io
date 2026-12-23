"""Every automated request obeys the site's robots rules.

The check sits on urllib's opener, the one door all source modules use, so list pages, feeds, article pages,
paged addresses and redirect targets are all covered without each module having to remember it.
A site with no rules file (any 4xx) has no rules; a rules file that cannot be read for any other reason
means no request (RFC 9309).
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


def _read(address):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with _plain_open(opener, urllib.request.Request(address, headers={'User-Agent': AGENT}), timeout=TIMEOUT) as response:
        return response.read(1_000_000)


def rules_for(origin):
    with _lock:
        if origin in _rules:
            return _rules[origin]
    parser = urllib.robotparser.RobotFileParser()
    try:
        parser.parse(_read(origin + '/robots.txt').decode('utf-8', 'replace').splitlines())
    except urllib.error.HTTPError as error:
        if not 400 <= error.code < 500:
            raise urllib.error.URLError('robots.txt unreadable: HTTP %d' % error.code) from None
        parser.parse([])
    except OSError as error:
        raise urllib.error.URLError('robots.txt unreadable: %s' % str(error)[:80]) from None
    with _lock:
        _rules[origin] = parser
    return parser


def require(address, agent=AGENT):
    """Raise unless the site's robots rules allow this address."""
    parts = urlsplit(address)
    if parts.scheme not in ('http', 'https') or parts.path == '/robots.txt':
        return
    if not rules_for('%s://%s' % (parts.scheme, parts.netloc)).can_fetch(agent, address):
        raise urllib.error.URLError('robots.txt disallows %s' % parts.path[:80])


def _checked_open(self, fullurl, *args, **kwargs):
    if isinstance(fullurl, urllib.request.Request):
        require(fullurl.full_url, fullurl.get_header('User-agent') or AGENT)
    else:
        require(fullurl)
    return _plain_open(self, fullurl, *args, **kwargs)


def install():
    urllib.request.OpenerDirector.open = _checked_open
