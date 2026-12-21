# -*- coding: utf-8 -*-
"""Fixed theme taxonomy for 行业快讯 and 经营洞察.

- The theme lists are the single source of truth for page navigation and counts.
- Existing records carry an explicit ``theme`` field (editorial classification by
  reading title + show introduction).  New records are classified automatically
  by deterministic keyword rules below: no model/API calls, no extra cost.
- A record without a theme (e.g. personal sharing that cannot be placed clearly)
  is still kept in the content store and appears under 「全部」 only.
"""
import re

NEWS_THEMES = [
    '市场需求与经营数据',
    '酒店品牌与供给',
    '定价与收益管理',
    'OTA与渠道分销',
    '销售与营销',
    'AI与酒店技术',
    '成本与经营效率',
]

INSIGHT_THEMES = [
    '定价与收益管理',
    '销售与营销',
    'OTA与渠道分销',
    '酒店产品与客群',
    '运营管理与利润',
    '投资、品牌与资产管理',
    'AI与酒店技术实操',
    '市场趋势与行业观察',
]

# Old free-form news categories (used by existing providers and legacy records).
LEGACY_NEWS_THEME = {
    '酒店 AI': 'AI与酒店技术',
    '酒店分销': 'OTA与渠道分销',
    'OTA与酒店分销': 'OTA与渠道分销',
    '营销获客': '销售与营销',
    '经营效率': '成本与经营效率',
    '酒店经营数据': '市场需求与经营数据',
    '旅游需求': '市场需求与经营数据',
    '中国内地酒店经营环境': '市场需求与经营数据',
    '品牌与供给': '酒店品牌与供给',
}

# Fields maintained exclusively by the theme workflow.  Source-merge gates
# compare factual records only, so a later editorial theme change can never
# turn an unchanged source into a "conflict".
THEME_FIELDS = ('theme', 'theme_unclassified', 'theme_unclassified_reason')


def strip_theme_fields(record):
    return {k: v for k, v in record.items() if k not in THEME_FIELDS}

# Deterministic fallback rules for news records whose category is unknown or
# too coarse (e.g. PR Newswire's 分销与技术).  Earlier themes win ties.
NEWS_KEYWORDS = [
    ('定价与收益管理', ('收益管理', '动态定价', '定价', '平均房价', '房价指数', '价格指数', '调价', '涨价', '降价', '价格策略', 'revpar')),
    ('OTA与渠道分销', ('ota', '渠道', '分销', '元搜索', '直订', '直销', '预订平台', '佣金', '携程', 'booking', '旅行社', '代理商')),
    ('销售与营销', ('营销', '获客', '会员', '忠诚', '复购', '客户数据', '社群', '协议价', '消费券', '促销', '广告', '公关')),
    ('AI与酒店技术', ('人工智能', 'ai', '大模型', '智能体', '数字化', 'pms', 'rms', '支付系统', '机器人', '算法', '智能助手', '预订系统')),
    ('成本与经营效率', ('成本', '能耗', '节能', '用工', '人力', '人效', '自动化', '经营效率', '采购', '清洁', '损耗', '利润', '费用')),
    ('酒店品牌与供给', ('开业', '启幕', '首入', '开门迎客', '投入运营', '签约', '布局', '扩张', '收购', '并购', '新开', '加盟', '品牌', '供给', '管理协议')),
    ('市场需求与经营数据', ('入住率', '住客夜数', '生产指数', '住宿', '餐饮收入', '需求', '客流', '预订量', '统计', '指数', '同比', '市场')),
]

# Deterministic rules for new podcast episodes (title + public introduction).
# A keyword found in the title scores 4; found in the introduction scores 1.
# No theme is assigned when the best score is below INSIGHT_MIN_SCORE.
INSIGHT_KEYWORDS = [
    ('定价与收益管理', ('收益管理', 'revpar', '平均房价', '动态定价', '定价', '涨价', '降价', '价格战', '调价', '满房', '空房', '临期', '早订',
                    '追加销售', 'upsell', '取消政策', '价格纪律', '价格体系', '溢价', '房费', '比价', '定价权', '价格保护', '折扣', '加价', '价格')),
    ('OTA与渠道分销', ('ota', '携程', '飞猪', '美团', '去哪儿', '同程', '分销', '渠道', '元搜索', '代运营', '佣金', '旅行社', '代订', '闲鱼',
                    '上架', '平台规则', '流量分配', '会员价')),
    ('销售与营销', ('营销', '获客', '协议价', '宴会', '会议', '社群', '私域', '复购', '忠诚', '会员', '推广', '广告', '公关', '种草',
                  '内容平台', '流量', '转化', '直订', '直销', '客户数据', '消费券', '促销', '销售', '客源')),
    ('酒店产品与客群', ('房型', '早餐', '酒廊', '大堂', '健身房', '宠物', '亲子', '银发', '老年', '年轻', '研学', '民宿', '青旅', '电竞',
                    '主题房', '安睡', '疗愈', '度假', '客群', '体验', '设施', '零售', '餐饮', '乐园', '一价全包', '康养', '入境客', '产品')),
    ('运营管理与利润', ('成本', '采购', '布草', '人房比', '用工', '人力', '人效', '流程', '标准', '利润', '保险', '赔偿', '损耗', '能耗',
                    '清洁', '外包', '配套', '库存', '盘点', '漏损', '自助', '爬坡', '排班', '合规', '开业')),
    ('投资、品牌与资产管理', ('资产', '收购', '并购', '估值', '融资', '贷款', '卖楼', '出售', '物业', '装修', '翻新', '改造', '投资', '回报',
                        '回本', '租约', '租金', '保底', '加盟', '品牌', '出海', '退出', '换业态', '评星', '五星', '业主', '资本', '上市',
                        '扩张', '管理合同', '特许经营', '存量', '地产')),
    ('AI与酒店技术实操', ('人工智能', 'ai', '大模型', '智能体', '技能', 'skill', '豆包', '千问', '聊天工具', '定时任务', '自动化', '系统',
                      '数字化', '算法', '搜索优化', '预订系统', 'pms', 'rms', '机器人', '智能')),
    ('市场趋势与行业观察', ('行业', '趋势', '内卷', '供给', '过剩', '竞争', '战争', '气候', '入境游', '机票', '高铁', '消费', '需求',
                        '城市', '商圈', '宏观', '政策', '经济', '淡季', '旺季', '困局', '寒冬', '观察', '红利', '市场')),
]


# v2: 从 114 条历史标题与原始 RSS 完整介绍归纳出的通用语义词。
# 归纳的是主题语义，不按单条标题硬编码；回放测试见 cat_task/verify_data.py。
NEWS_KEYWORDS_EXT = {
    'AI与酒店技术': ('助手', '结构化数据', 'chatgpt', 'gemini', 'ai 助手', '大模型', '智能体', '实时房价', '预订页'),
    '成本与经营效率': ('pos', '支付', '员工操作', '流程', '入口', '效率', '人效', '自动化'),
    'OTA与渠道分销': ('携程', '住宿预订', 'ota', '平台', '订单'),
    '市场需求与经营数据': ('价格指数', 'hicp', '调和消费者', '同比', '住宿服务', '指数'),
    '销售与营销': ('口碑', '复购', '达人', '种草'),
    '酒店品牌与供给': ('改牌', '换牌', '物业', '租赁合同'),
    '定价与收益管理': ('收益管理', '动态定价', '平均房价', '定价'),
}

INSIGHT_KEYWORDS_EXT = {
    '定价与收益管理': ('收入管理', '收益', '房价', '控房', '房态', '高价', '收入结构', '收入中心', '满收', '多付钱', '竞品', '竞争对手', '竞争集', '看错对手', '价格感知', '价格漏洞', '收费', '取消权', '订单确认', '稀缺库存', '爽约', '免费升级', '追加销售', '追加', '到店前', '调房价', '价格底线', '定价底线', '价值', '愿意付', '付高价'),
    'OTA与渠道分销': ('订房平台', '预订平台', '平台订单', '平台后台', '平台规则', '直连', '点评分', '曝光', '后台数据', '分销', '渠道'),
    '销售与营销': ('口碑', '达人', '短视频', '网红', '信任', '打卡', '内容表达', '注意力', '留客', '客源结构', '社群', '需求解释权', '复购', '种草', '流量'),
    '酒店产品与客群': ('一价全包', '假期系统', '场景', '行程', '路线', '套餐', '客源', '服务', '设计', '景观', '儿童', '亲子', '宠物', '餐饮', '零售', '早餐', '度假', '山居', '民宿', '客群', '体验'),
    '运营管理与利润': ('礼遇', '客用品', '权益', '补偿', '核验', '验收', '返洗', '报废', '保险', '赔偿', '免责', '保障范围', '投保', '外包', '合作方', '人工', '面积机会成本', '标准执行', '编制', '漏洞', '客诉', '蹭吃', '食物中毒', '工伤', '财务失窃', '库存', '成本', '利润', '流程', '标准', '损耗', '选品', '发货', '自营', '关掉', '必要服务'),
    '投资、品牌与资产管理': ('奢华', '品牌文化', '资产价值', '债务', '退出', '改牌', '换牌', '租赁合同', '商业地产', '业主', '现金流', '资本市场', '房量增长', '旗舰店', '管理费', '谈判筹码', '合同控制权', '收费平台', '估值', '并购', '收购', '金融', '持续投入', '翻新', '老酒店', '单体酒店', '区域品牌', '网点', '资本'),
    'AI与酒店技术实操': ('结构化数据', '实时房价', '助手', '大模型', '智能体', '豆包', '千问', 'gemini', 'chatgpt', '数字化', '后台', '自动化'),
    '市场趋势与行业观察': ('演唱会', '高铁', '口岸', '商圈', '城市', '旺季', '淡季', '红利', '环境', '转行', '职业', '大厂', '裁员', '出境', '冬游', '外部需求', '新供给', '改造型', '低价新竞对', '扎堆', '抢客人', '价格战', '内卷', '供给', '需求', '市场', '行业', '观察'),
}

# 去重合并，保持主题顺序（并列时靠前的具体主题优先）。
NEWS_KEYWORDS = [(t, tuple(dict.fromkeys(k + NEWS_KEYWORDS_EXT.get(t, ())))) for t, k in NEWS_KEYWORDS]
INSIGHT_KEYWORDS = [(t, tuple(dict.fromkeys(k + INSIGHT_KEYWORDS_EXT.get(t, ())))) for t, k in INSIGHT_KEYWORDS]

# 标题命中优先于介绍命中；介绍里同一主题的命中数设上限，避免长介绍里
# 通用词堆叠压过标题信号，也避免无标题信号时被长介绍带偏。
INSIGHT_TITLE_WEIGHT = 6
INTRO_HIT_CAP = 6

INSIGHT_MIN_SCORE = 4


def _hits(text, keyword):
    """Case-insensitive hit; ASCII keywords must match as a whole token."""
    text = text or ''
    low = text.lower()
    if keyword.isascii():
        return re.search(r'(?<![a-z0-9])' + re.escape(keyword.lower()) + r'(?![a-z0-9])', low) is not None
    return keyword in text


def _score(texts, rules, title_weight, intro_cap=None):
    """texts[0] is the title (weight title_weight), later texts weight 1."""
    scores = []
    for theme, keywords in rules:
        total, nintro = 0, 0
        for kw in keywords:
            if _hits(texts[0], kw):
                total += title_weight
            elif (intro_cap is None or nintro < intro_cap) and any(_hits(t, kw) for t in texts[1:]):
                total += 1
                if intro_cap is not None:
                    nintro += 1
        scores.append((total, theme))
    return scores


def _best(scores, minimum):
    best_score, best_theme = 0, None
    for score, theme in scores:  # ties keep the earlier (more specific) theme
        if score > best_score:
            best_score, best_theme = score, theme
    return best_theme if best_score >= minimum else None


def classify_news_text(title, summary='', impact=''):
    return _best(_score([title or '', summary or '', impact or ''], NEWS_KEYWORDS, 3, INTRO_HIT_CAP), 3)


def classify_insight_text(title, summary=''):
    return _best(_score([title or '', summary or ''], INSIGHT_KEYWORDS,
                        INSIGHT_TITLE_WEIGHT, INTRO_HIT_CAP), INSIGHT_MIN_SCORE)


def news_theme(record):
    theme = record.get('theme')
    if theme in NEWS_THEMES:
        return theme
    if record.get('theme_unclassified'):
        return None
    cat = (record.get('category') or '').strip()
    if cat in NEWS_THEMES:
        return cat
    if cat in LEGACY_NEWS_THEME:
        return LEGACY_NEWS_THEME[cat]
    return classify_news_text(record.get('title'), record.get('summary'), record.get('impact'))


def insight_theme(record):
    theme = record.get('theme')
    if theme in INSIGHT_THEMES:
        return theme
    if record.get('theme_unclassified'):
        return None
    # Future episodes carry the full public show introduction, not just the
    # short on-site summary (which can be a placeholder link-only sentence).
    text = record.get('introduction') or record.get('summary') or ''
    return classify_insight_text(record.get('title'), text)


def assign_themes(rows):
    """Fill/refresh ``theme`` for news and insight records without touching other fields.

    Records that cannot be placed clearly are marked ``theme_unclassified`` and
    stay under 「全部」 only; the marker prevents later runs from reclassifying them.
    """
    out = []
    for r in rows:
        kind = r.get('kind')
        if kind not in ('news', 'insight'):
            out.append(r)
            continue
        theme = news_theme(r) if kind == 'news' else insight_theme(r)
        if theme:
            if r.get('theme') == theme:
                out.append(r)
            else:
                out.append({**r, 'theme': theme})
        elif r.get('theme_unclassified'):
            out.append(r)
        else:
            copy = {k: v for k, v in r.items() if k != 'theme'}
            copy['theme_unclassified'] = True
            copy['theme_unclassified_reason'] = (
                '标题与完整节目介绍的确定性关键词得分低于阈值，无法可靠归类；'
                '保留在「全部」，不使用付费 AI 推断。')
            out.append(copy)
    return out


def theme_counts(rows, kind, themes):
    counts = {t: 0 for t in themes}
    total = 0
    for r in rows:
        if r.get('kind') != kind:
            continue
        total += 1
        t = r.get('theme')
        if t in counts:
            counts[t] += 1
    return total, counts
