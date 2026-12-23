"""Which news sources may be added automatically, and on what basis. Terms read 2026-12-23.

Being allowed by robots rules, or offering a feed, is not permission to list someone's headlines.
Only 'allowed' sources add new items. An 'unconfirmed' one adds nothing unless the owner has decided to
list it and is named in OWNER_ACCEPTS. Items already published are not touched. Not legal advice.
"""
import os

_MEADIN = ('unconfirmed', 'https://i.meadin.com/useragreement.html', '只声明知识产权保护，没有找到自动收录许可')
RIGHTS = {
    'htn': ('allowed', 'https://hoteltechnologynews.com/terms-of-use/',
            'Linking to an HTN article does not require permission'),
    'hnet': ('allowed', 'https://www.hospitalitynet.org/terms-conditions',
             '6.2: Quote or cite Content, with attribution and a link to the original; share links'),
    'meadin': _MEADIN, 'meadin-zl': _MEADIN, 'meadin-gyl': _MEADIN, 'meadin-report': _MEADIN,
    'pinchain': ('unconfirmed', 'https://www.pinchain.com/aboutus', '机构介绍页，没有找到自动收录许可'),
    'jinlv': ('unconfirmed', 'https://www.btiii.com/about', '机构介绍页，没有找到自动收录许可'),
}
# Unconfirmed sources the owner has decided to list (headline, source, date and link only). On 2026-12-23
# she asked for news from these Chinese outlets and approved them going live.
OWNER_ACCEPTS = frozenset(('meadin', 'meadin-zl', 'meadin-gyl', 'meadin-report', 'pinchain', 'jinlv'))


def may_add(source):
    if os.environ.get('OH_TEST_ALL_SOURCES') == '1':  # test branch runs only; nothing is published there
        return True
    return RIGHTS[source][0] == 'allowed' or source in OWNER_ACCEPTS


def paused(source):
    return {'paused': '自动收录许可未确认，暂停新增：%s' % RIGHTS[source][2]}
