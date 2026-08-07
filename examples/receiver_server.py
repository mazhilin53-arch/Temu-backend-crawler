#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Temu Backend Crawler - 本地数据接收服务
========================================
接收 background.js 回传的拦截数据：
  - 写 collected.jsonl（备份）
  - 入 SQLite（供看板查询）
  - 提供看板与 API（GET / 看板，/api/snapshot 最新快照，/api/history 历史）

启动：
    python examples/receiver_server.py
    浏览器打开 http://127.0.0.1:8000/  看看板

CORS：扩展 SW 的 fetch 跨域，本服务返回 CORS 头并通过 OPTIONS 预检。
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import datetime
import os
import sqlite3
import threading
import urllib.request
import urllib.error
import base64
import io
import csv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, 'collected.jsonl')
DB_FILE = os.path.join(BASE_DIR, 'collected.db')

# SQLite 连接：check_same_thread=False 让多线程 HTTP handler 共用
_db_lock = threading.RLock()  # RLock：允许同一线程在持锁时再 acquire（snapshot 函数持锁内调 apply_spu_alias 还要查 alias）
_conn = None


# 飞书告警配置
FEISHU_WEBHOOK = 'https://open.feishu.cn/open-apis/bot/v2/hook/b34e3825-7013-4d6e-bf44-db5f0ec12143'


def send_feishu(title, content):
    """发飞书群消息（自定义机器人 Webhook，文本消息）。"""
    try:
        payload = json.dumps({
            'msg_type': 'text',
            'content': {'text': title + '\n' + content},
        }, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(FEISHU_WEBHOOK, data=payload, headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            resp.read()
        print('[feishu] 告警已发送')
    except Exception as e:
        print(f'[feishu] 发送失败: {e}')


def get_latest_flow_alerts():
    """查所有店铺最新一次采集里 flowLimitStatus=1/2 的商品，返回汇总列表。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        cur.execute('SELECT mall_id, MAX(id) as cid FROM collection GROUP BY mall_id')
        shops = cur.fetchall()
        alerts = []
        for s in shops:
            cur.execute(
                'SELECT p.goods_name, p.product_id, p.flow_limit_status, p.impression_count, '
                'p.site_name, c.shop_name, c.mall_id, c.captured_at '
                'FROM product_metric p JOIN collection c ON p.collection_id=c.id '
                'WHERE p.collection_id=? AND p.flow_limit_status IN (1,2) '
                'ORDER BY p.flow_limit_status DESC', (s['cid'],)
            )
            for r in cur.fetchall():
                alerts.append(dict(r))
        return alerts


def get_latest_enroll_failures():
    """查所有店铺最新一次活动采集中 enrollStatus=2（报名失败/驳回）的商品。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        cur.execute('SELECT mall_id, MAX(captured_at) as m FROM activity_metric GROUP BY mall_id')
        shops = cur.fetchall()
        fails = []
        for s in shops:
            cur.execute(
                'SELECT product_name, product_id, activity_thematic_name, enroll_status, '
                'c.shop_name, c.mall_id, c.captured_at '
                'FROM activity_metric c WHERE c.mall_id=? AND c.captured_at=? AND c.enroll_status=2 '
                'ORDER BY c.id', (s['mall_id'], s['m'])
            )
            for r in cur.fetchall():
                fails.append(dict(r))
        return fails


def send_alert_summary():
    """定时任务：查最新流量，汇总限流商品发飞书。每次都发（无异常也发"正常"）。"""
    try:
        alerts = get_latest_flow_alerts()
        now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        if not alerts:
            send_feishu('流量监控报告（全部正常）', f'检查时间：{now}\n所有店铺最新流量商品均正常，无限流商品。')
            return
        lines = [f'检查时间：{now}', f'共发现 {len(alerts)} 个限流商品：', '']
        cur_shop = None
        for a in alerts:
            shop_name = a.get('shop_name') or '-'
            if shop_name != cur_shop:
                lines.append(f'【{shop_name}】')
                cur_shop = shop_name
            status_text = '预测下滑' if a.get('flow_limit_status') == 1 else '待关注'
            name = (a.get('goods_name') or '')[:25]
            lines.append(f'  - {name}（{a.get("product_id")}）：流量{status_text}，曝光{a.get("impression_count")}')
        send_feishu('流量监控报告（有限流）', '\n'.join(lines))
    except Exception as e:
        print(f'[alert] 汇总告警异常: {e}')


def start_alert_scheduler(interval_sec=3600):
    """启动定时告警线程，每 interval_sec 秒发一次汇总。"""
    def run():
        import time
        while True:
            time.sleep(interval_sec)
            send_alert_summary()
    th = threading.Thread(target=run, daemon=True)
    th.start()
    print(f'[alert] 定时告警已启动，每 {interval_sec} 秒汇总发送一次')


def init_db():
    global _conn
    _conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    cur = _conn.cursor()
    # 采集记录表（一次采集 = 一行）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS collection (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at INTEGER,           -- 拦截时间戳(ms)
            received_at TEXT,              -- 入库时间
            shop_name TEXT,
            mall_id TEXT,
            tab_id INTEGER,
            source_url TEXT,
            total INTEGER                  -- 商品总数
        )
    ''')
    # 商品明细表（一次采集的每个商品 = 一行）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS product_metric (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collection_id INTEGER,
            product_id TEXT,
            goods_name TEXT,
            main_image_url TEXT,
            pt TEXT,                       -- 数据日期
            supplier_name TEXT,
            site_name TEXT,
            -- 流量
            impression_count REAL,
            impression_count_link_relative REAL,
            click_count REAL,
            click_count_link_relative REAL,
            click_impression_rate REAL,
            click_impression_rate_link_relative REAL,
            -- 转化
            order_pay_order_num REAL,
            order_pay_order_num_link_relative REAL,
            order_pay_goods_num REAL,
            order_pay_goods_num_link_relative REAL,
            click_order_ratio REAL,
            click_order_ratio_link_relative REAL,
            order_pay_impression_rate REAL,
            order_pay_impression_rate_link_relative REAL,
            -- 状态
            flow_limit_status INTEGER,
            flow_grow_status INTEGER,
            site_status INTEGER,
            sku_list TEXT,
            FOREIGN KEY(collection_id) REFERENCES collection(id)
        )
    ''')
    # 索引：按店铺 + 时间查
    cur.execute('CREATE INDEX IF NOT EXISTS idx_collection_mall_time ON collection(mall_id, captured_at)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_product_collection ON product_metric(collection_id)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_product_pid ON product_metric(product_id)')
    # 广告数据表（ads_detail：目标ROAS/推广日预算/每笔成交花费/总花费）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS ad_metric (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at INTEGER,
            received_at TEXT,
            shop_name TEXT,
            mall_id TEXT,
            ad_id TEXT,
            spu_id TEXT,
            goods_title TEXT,
            goods_image_url TEXT,
            roas_str TEXT,
            budget_str TEXT,
            transaction_cost_total REAL,
            spend_total REAL,
            raw TEXT
        )
    ''')
    # 兼容已建的旧表：补列（ALTER TABLE 忽略已存在）
    for col, typ in [('ad_id','TEXT'),('spu_id','TEXT'),('goods_title','TEXT'),('goods_image_url','TEXT')]:
        try:
            cur.execute(f'ALTER TABLE ad_metric ADD COLUMN {col} {typ}')
        except Exception:
            pass
    cur.execute('CREATE INDEX IF NOT EXISTS idx_ad_mall_time ON ad_metric(mall_id, captured_at)')
    # 活动报名记录表（enroll/list，每个活动商品一条主记录，sessionStatus 只存 1/2）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS activity_metric (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at INTEGER,
            received_at TEXT,
            shop_name TEXT,
            mall_id TEXT,
            product_name TEXT,
            product_id TEXT,
            picture_url TEXT,
            activity_thematic_name TEXT,
            activity_type_name TEXT,
            activity_stock REAL,
            remaining_activity_stock REAL,
            start_date_str TEXT,
            end_date_str TEXT,
            session_status INTEGER,
            sku_detail TEXT,
            enroll_time INTEGER,
            enroll_status INTEGER,
            enroll_id TEXT,
            raw TEXT
        )
    ''')
    # 兼容旧表补 enroll_time / picture_url / enroll_status / enroll_id 列
    for col, typ in [('enroll_time', 'INTEGER'), ('picture_url', 'TEXT'), ('enroll_status', 'INTEGER'), ('enroll_id', 'TEXT')]:
        try:
            cur.execute(f'ALTER TABLE activity_metric ADD COLUMN {col} {typ}')
        except Exception:
            pass
    cur.execute('CREATE INDEX IF NOT EXISTS idx_activity_mall_time ON activity_metric(mall_id, captured_at)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_activity_status ON activity_metric(session_status)')
    # 生效活动表（enroll/semiEffectiveProductList，每个生效活动一行，enrollId 与活动报名表关联）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS effective_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at INTEGER,
            received_at TEXT,
            shop_name TEXT,
            mall_id TEXT,
            enroll_id TEXT,
            activity_name TEXT,
            raw TEXT
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_effective_mall_time ON effective_activity(mall_id, captured_at)')
    # effective_activity 加列：商品归属 + 申报价（旧库 ALTER 补）
    for col, typ in [('product_id', 'TEXT'), ('product_name', 'TEXT'),
                     ('min_eff_price', 'REAL'), ('max_eff_price', 'REAL'),
                     ('min_daily_price', 'REAL'), ('max_daily_price', 'REAL')]:
        try:
            cur.execute(f'ALTER TABLE effective_activity ADD COLUMN {col} {typ}')
        except Exception:
            pass
    cur.execute('CREATE INDEX IF NOT EXISTS idx_effective_product ON effective_activity(mall_id, product_id)')
    # 前台售价表（人工填写，按 sku_id（每个 SKU 具体规格）+ mall_id 存）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS product_front_price (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mall_id TEXT,
            sku_id TEXT,
            front_price REAL,
            updated_at TEXT,
            UNIQUE(mall_id, sku_id)
        )
    ''')
    # 兼容旧库（曾用 product_id 建表，列不符）：若缺 sku_id 列则删表重建
    cols = [r[1] for r in cur.execute('PRAGMA table_info(product_front_price)')]
    if 'sku_id' not in cols:
        cur.execute('DROP TABLE product_front_price')
        cur.execute('''
            CREATE TABLE product_front_price (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mall_id TEXT,
                sku_id TEXT,
                front_price REAL,
                updated_at TEXT,
                UNIQUE(mall_id, sku_id)
            )
        ''')
    # 仓库真实库存表（人工填写，按 sku_id + mall_id 存）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS product_real_stock (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mall_id TEXT,
            sku_id TEXT,
            real_stock REAL,
            updated_at TEXT,
            UNIQUE(mall_id, sku_id)
        )
    ''')
    # SKU 产品名表（人工填写，按 sku_id + mall_id 存，商品详情页每个 SKU 行显示）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS product_sku_name (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mall_id TEXT,
            sku_id TEXT,
            sku_name TEXT,
            updated_at TEXT,
            UNIQUE(mall_id, sku_id)
        )
    ''')
    # 商品详情表（visage-agent-seller/product/skc/pageQuery，每个 SKU 一行）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS product_detail (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at INTEGER,
            received_at TEXT,
            shop_name TEXT,
            mall_id TEXT,
            product_id TEXT,         -- SPU ID (productId)
            product_name TEXT,       -- 商品标题 (productName)
            product_image_url TEXT,  -- 商品主图（SPU 级取 pictureUrl/mainImageUrl 等，SKU 级兜底）
            sku_id TEXT,             -- SKU ID (productSkuId)
            spec_name TEXT,          -- 规格型号 (productSkuSpecList[].specName 多个用 / 拼)
            ext_code TEXT,           -- 货号 (extCode)
            virtual_stock REAL,      -- 后台库存 (virtualStock)
            supplier_price REAL,     -- 申报价格 (siteSupplierPrices[0].supplierPrice / 100)
            raw TEXT
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_product_detail_mall_time ON product_detail(mall_id, captured_at)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_product_detail_spu ON product_detail(product_id)')
    for col, typ in [('product_image_url', 'TEXT')]:
        try:
            cur.execute(f'ALTER TABLE product_detail ADD COLUMN {col} {typ}')
        except Exception:
            pass
    # SPU 别名表（人工给 spu_id 起一个易记的中文名，跨店铺共享，主键 spu_id）
    cur.execute('''
        CREATE TABLE IF NOT EXISTS spu_alias (
            spu_id TEXT PRIMARY KEY,
            alias_name TEXT,
            updated_at TEXT
        )
    ''')
    _conn.commit()


def insert_record(obj):
    """把一条回传数据插入 SQLite。"""
    if not _conn:
        return
    capture = obj.get('capture') or {}
    body = capture.get('body') or {}
    result = body.get('result') or {}
    items = result.get('pageItems') or []
    shop = obj.get('shop') or {}
    if not items:
        return  # 没商品数据，不入库
    captured_at = capture.get('ts') or obj.get('capturedAt')
    with _db_lock:
        cur = _conn.cursor()
        cur.execute(
            'INSERT INTO collection (captured_at, received_at, shop_name, mall_id, tab_id, source_url, total) '
            'VALUES (?,?,?,?,?,?,?)',
            (captured_at, obj.get('_received_at'), shop.get('name'), shop.get('mallId'),
             obj.get('sourceTabId'), obj.get('sourceUrl'), result.get('total'))
        )
        cid = cur.lastrowid
        for it in items:
            # 流量分析只采"在售中"状态的商品（siteStatus=1），其余不入库
            if it.get('siteStatus') != 1:
                continue
            cur.execute(
                'INSERT INTO product_metric ('
                'collection_id, product_id, goods_name, main_image_url, pt, supplier_name, site_name, '
                'impression_count, impression_count_link_relative, click_count, click_count_link_relative, '
                'click_impression_rate, click_impression_rate_link_relative, '
                'order_pay_order_num, order_pay_order_num_link_relative, '
                'order_pay_goods_num, order_pay_goods_num_link_relative, '
                'click_order_ratio, click_order_ratio_link_relative, '
                'order_pay_impression_rate, order_pay_impression_rate_link_relative, '
                'flow_limit_status, flow_grow_status, site_status, sku_list'
                ') VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (
                    cid, it.get('productId'), it.get('goodsName'), it.get('mainImageUrl'),
                    it.get('pt'), it.get('supplierName'), it.get('siteName'),
                    num(it.get('impressionCount')), num(it.get('impressionCountLinkRelative')),
                    num(it.get('clickCount')), num(it.get('clickCountLinkRelative')),
                    num(it.get('clickImpressionRate')), num(it.get('clickImpressionRateLinkRelative')),
                    num(it.get('orderPayOrderNum')), num(it.get('orderPayOrderNumLinkRelative')),
                    num(it.get('orderPayGoodsNum')), num(it.get('orderPayGoodsNumLinkRelative')),
                    num(it.get('clickOrderRatio')), num(it.get('clickOrderRatioLinkRelative')),
                    num(it.get('orderPayImpressionRate')), num(it.get('orderPayImpressionRateLinkRelative')),
                    it.get('flowLimitStatus'), it.get('flowGrowStatus'), it.get('siteStatus'),
                    json.dumps(it.get('productSkuExtCodeList') or [], ensure_ascii=False),
                )
            )
        _conn.commit()
    # 告警改为定时汇总（见 start_alert_scheduler），不在入库时发


def parse_money(v):
    """从 '¥0.89' / '0.89' / 0.89 等提取 float。失败返回 None。"""
    if v is None or v == '':
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace('¥', '').replace(',', '').replace('￥', '').strip()
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def insert_ad_record(obj):
    """把一条 ads_detail 回传数据插入 ad_metric 表。
    响应结构：body.result.ads_detail[] = 每个广告一条。
    每个广告含 roas_str / budget_str / spend.total.trans_val / transaction_cost.total.trans_val。
    一个店铺多个广告 -> 插入多行。
    """
    if not _conn:
        return
    capture = obj.get('capture') or {}
    body = capture.get('body') or {}
    result = body.get('result') if isinstance(body, dict) else None
    if not isinstance(result, dict):
        return
    ads_list = result.get('ads_detail') or []
    if not ads_list:
        return
    shop = obj.get('shop') or {}
    captured_at = capture.get('ts') or obj.get('capturedAt')
    raw_str = ''  # 不再存 raw
    with _db_lock:
        cur = _conn.cursor()
        for ad in ads_list:
            if not isinstance(ad, dict):
                continue
            roas_str = ad.get('roas_str')
            budget_str = ad.get('budget_str')
            # spend / transaction_cost 在每个广告自己的 summary 里（每个广告不同）
            ad_summary = ad.get('summary') or {}
            tc = ad_summary.get('transaction_cost') or {}
            sp = ad_summary.get('spend') or {}
            trans_total = (tc.get('total') or {}).get('trans_val') if isinstance(tc, dict) else None
            spend_total = (sp.get('total') or {}).get('trans_val') if isinstance(sp, dict) else None
            cur.execute(
                'INSERT INTO ad_metric (captured_at, received_at, shop_name, mall_id, '
                'ad_id, spu_id, goods_title, goods_image_url, roas_str, budget_str, '
                'transaction_cost_total, spend_total, raw) '
                'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (captured_at, obj.get('_received_at'), shop.get('name'), shop.get('mallId'),
                 ad.get('ad_id'), ad.get('spu_id'), ad.get('goods_title'), ad.get('goods_image_url'),
                 roas_str, budget_str, parse_money(trans_total), parse_money(spend_total), raw_str)
            )
        _conn.commit()


def query_ad_snapshot(mall_id=None):
    """取每个店铺最新一次采集的所有广告明细（只保留在售商品的广告）。
    在售判定：该 SPU 在该店商品详情最新一次采集（product_detail，"在售中"tab）里出现过。
    （不能用流量表判断：在售但流量为 0 的商品不会出现在流量界面，但会出现在商品详情。）"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        # 先找每个 mall_id 的最新 captured_at
        if mall_id:
            cur.execute('SELECT MAX(captured_at) as m FROM ad_metric WHERE mall_id=?', (mall_id,))
            rows = cur.fetchall()
        else:
            cur.execute('SELECT mall_id, MAX(captured_at) as m FROM ad_metric GROUP BY mall_id')
            rows = cur.fetchall()
        result = []
        for r in rows:
            if not r['m']:
                continue
            mid = r['mall_id'] if 'mall_id' in r.keys() else mall_id
            # 该店商品详情最新一次采集的在售 SPU 集合
            cur.execute('SELECT MAX(captured_at) as m FROM product_detail WHERE mall_id=?', (mid,))
            cr = cur.fetchone()
            onsale = set()
            if cr and cr['m']:
                cur.execute(
                    'SELECT DISTINCT product_id FROM product_detail WHERE mall_id=? AND captured_at=?',
                    (mid, cr['m']))
                onsale = {str(x['product_id']) for x in cur.fetchall() if x['product_id']}
            cur.execute('SELECT * FROM ad_metric WHERE mall_id=? AND captured_at=? ORDER BY id', (mid, r['m']))
            for x in cur.fetchall():
                d = dict(x)
                if str(d.get('spu_id') or '') not in onsale:
                    continue
                result.append(d)
        return apply_spu_alias(result, 'spu_id', 'goods_title')


def insert_activity_record(obj):
    """把 enroll/list 回传数据插入 activity_metric 表。
    字段需求（huodong.md）：productName/productId/skcList[].skcId/skuList[].{extCode,skuId,properties,sitePriceList[].activityPrice}/
    activityThematicName/activityTypeName/activityStock/remainingActivityStock/startDateStr/endDateStr/sessionStatus(只存1/2)。
    先存 raw + dump 到文件供结构分析，并尽力提取主字段。
    """
    if not _conn:
        return
    capture = obj.get('capture') or {}
    body = capture.get('body') or {}
    shop = obj.get('shop') or {}
    captured_at = capture.get('ts') or obj.get('capturedAt')

    # 尽力定位活动商品列表：常见结构 result.list / result.data / result.records / result.items，或顶层 list
    result = body.get('result') if isinstance(body, dict) else None
    src = result if isinstance(result, dict) else (body if isinstance(body, dict) else {})
    items = None
    for key in ('list', 'data', 'records', 'items', 'enrollList', 'pageItems'):
        v = src.get(key)
        if isinstance(v, list):
            items = v
            break
    if items is None and isinstance(src, list):
        items = src
    if not items:
        # 没有商品列表（如 done 信号、空响应），不入库
        print(f'[activity] 响应无商品列表，不入库。capture keys={list(capture.keys())} body keys={list((body if isinstance(body, dict) else {}).keys())} '
              f'src keys={list((src if isinstance(src, dict) else {}).keys())} status={body.get("status") if isinstance(body, dict) else None}')
        return

    # 诊断：统计各 sessionStatus 数量，看看是否有数据被过滤
    status_counts = {}
    for it in items:
        if isinstance(it, dict):
            s = it.get('sessionStatus')
            status_counts[s] = status_counts.get(s, 0) + 1
    print(f'[activity] 收到 {len(items)} 条商品，sessionStatus 分布={status_counts}，captured_at={captured_at}')

    with _db_lock:
        cur = _conn.cursor()
        for it in items:
            if not isinstance(it, dict):
                continue
            session_status = it.get('sessionStatus')
            # 只存 sessionStatus = 1（未开始）或 2（进行中）；3=已结束 4=已退出 不存
            if session_status not in (1, 2):
                continue
            # 提取 SKU 详情（skcList -> skuList -> extCode/skuId/properties/sitePriceList.activityPrice）
            sku_detail = extract_sku_detail(it)
            # 日期：响应里是 sessionStartTime/sessionEndTime（毫秒时间戳），转成可读字符串
            start_str = ts_to_str(it.get('sessionStartTime'))
            end_str = ts_to_str(it.get('sessionEndTime'))
            raw_str = json.dumps(it, ensure_ascii=False)
            cur.execute(
                'INSERT INTO activity_metric (captured_at, received_at, shop_name, mall_id, '
                'product_name, product_id, picture_url, activity_thematic_name, activity_type_name, '
                'activity_stock, remaining_activity_stock, start_date_str, end_date_str, '
                'session_status, sku_detail, enroll_time, enroll_status, enroll_id, raw) '
                'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (captured_at, obj.get('_received_at'), shop.get('name'), shop.get('mallId'),
                 it.get('productName'), it.get('productId'), it.get('pictureUrl'),
                 it.get('activityThematicName'), it.get('activityTypeName'),
                 num(it.get('activityStock')), num(it.get('remainingActivityStock')),
                 start_str, end_str,
                 session_status, json.dumps(sku_detail, ensure_ascii=False),
                 it.get('enrollTime'), it.get('enrollStatus'),
                 str(it.get('enrollId')) if it.get('enrollId') is not None else None, raw_str)
            )
        _conn.commit()


def insert_effective_record(obj):
    """把 semiEffectiveProductList 回传数据按 effectiveProductList 入库（每个商品×每个活动一行，带申报价）。
    响应结构：body.result.effectiveProductList[] = {productId, productName, effectiveActivityList[
      {enrollId, activityName, minEffectiveActivityPrice, maxEffectiveActivityPrice, minDailyPrice, maxDailyPrice, ...}]}
    """
    if not _conn:
        return
    capture = obj.get('capture') or {}
    body = capture.get('body') or {}
    shop = obj.get('shop') or {}
    captured_at = capture.get('ts') or obj.get('capturedAt')
    result = body.get('result') if isinstance(body, dict) else None
    products = result.get('effectiveProductList') if isinstance(result, dict) else None
    if not isinstance(products, list) or not products:
        return
    with _db_lock:
        cur = _conn.cursor()
        for p in products:
            pid = p.get('productId')
            pname = p.get('productName')
            acts = p.get('effectiveActivityList') or []
            if not acts:
                # 即便没有活动也存一条商品占位（无 enrollId），便于价格关联
                cur.execute(
                    'INSERT INTO effective_activity (captured_at, received_at, shop_name, mall_id, '
                    'product_id, product_name, enroll_id, activity_name) '
                    'VALUES (?,?,?,?,?,?,?,?)',
                    (captured_at, obj.get('_received_at'), shop.get('name'), shop.get('mallId'),
                     str(pid) if pid is not None else None, pname, None, None)
                )
                continue
            for a in acts:
                cur.execute(
                    'INSERT INTO effective_activity (captured_at, received_at, shop_name, mall_id, '
                    'product_id, product_name, enroll_id, activity_name, '
                    'min_eff_price, max_eff_price, min_daily_price, max_daily_price, raw) '
                    'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (captured_at, obj.get('_received_at'), shop.get('name'), shop.get('mallId'),
                     str(pid) if pid is not None else None, pname,
                     str(a.get('enrollId')) if a.get('enrollId') is not None else None,
                     a.get('activityName') or a.get('activityThematicName') or None,
                     a.get('minEffectiveActivityPrice'), a.get('maxEffectiveActivityPrice'),
                     a.get('minDailyPrice'), a.get('maxDailyPrice'),
                     '')  # 不再存 raw
                )
        _conn.commit()


def query_effective_snapshot(mall_id=None):
    """取每个店铺最新一次采集的生效活动（enrollId 列表）。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        if mall_id:
            cur.execute('SELECT MAX(captured_at) as m FROM effective_activity WHERE mall_id=?', (mall_id,))
            rows = cur.fetchall()
        else:
            cur.execute('SELECT mall_id, MAX(captured_at) as m FROM effective_activity GROUP BY mall_id')
            rows = cur.fetchall()
        result = []
        for r in rows:
            if not r['m']:
                continue
            cur.execute('SELECT * FROM effective_activity WHERE mall_id=? AND captured_at=? ORDER BY id',
                        (r['mall_id'] if 'mall_id' in r.keys() else mall_id, r['m']))
            result.extend(dict(x) for x in cur.fetchall())
        result = apply_spu_alias(result, 'product_id', 'product_name')
        return result


def query_effective_sku_price(mall_id=None):
    """返回每个生效活动 SKU 的活动申报价（按 sku_id 聚合：取最低价 + 活动名拼接）。
    数据来源：activity_metric（含 sku_detail.activityPrice）筛出 enroll_id ∈ 最新生效活动 enrollId 集合的行。
    """
    if not _conn or not mall_id:
        return []
    with _db_lock:
        cur = _conn.cursor()
        # 最新生效活动的 enrollId 集合
        cur.execute('SELECT MAX(captured_at) as m FROM effective_activity WHERE mall_id=?', (mall_id,))
        r = cur.fetchone()
        if not r or not r['m']:
            return []
        ecap = r['m']
        cur.execute('SELECT DISTINCT enroll_id FROM effective_activity WHERE mall_id=? AND captured_at=? AND enroll_id IS NOT NULL', (mall_id, ecap))
        enroll_ids = [str(x['enroll_id']) for x in cur.fetchall()]
        if not enroll_ids:
            return []
        # 最新 activity_metric 报名记录中属于生效活动的行
        cur.execute('SELECT MAX(captured_at) as m FROM activity_metric WHERE mall_id=?', (mall_id,))
        ar = cur.fetchone()
        if not ar or not ar['m']:
            return []
        acap = ar['m']
        placeholders = ','.join('?' * len(enroll_ids))
        cur.execute(
            f'SELECT enroll_id, activity_thematic_name, sku_detail FROM activity_metric '
            f'WHERE mall_id=? AND captured_at=? AND enroll_id IN ({placeholders}) AND sku_detail IS NOT NULL',
            [mall_id, acap] + enroll_ids)
        price_map = {}
        for row in cur.fetchall():
            try:
                skus = json.loads(row['sku_detail'] or '[]')
            except Exception:
                continue
            aname = row['activity_thematic_name']
            for s in skus:
                sid = s.get('skuId') or s.get('sku_id')
                if sid is None:
                    continue
                key = str(sid)
                ap = s.get('activityPrice')
                if key not in price_map:
                    price_map[key] = {'price': ap, 'acts': set()}
                if ap is not None:
                    if price_map[key]['price'] is None or ap < price_map[key]['price']:
                        price_map[key]['price'] = ap
                if aname:
                    price_map[key]['acts'].add(aname)
        return [{'sku_id': k, 'activity_price': v['price'], 'activity_name': '/'.join(sorted(v['acts']))}
                for k, v in price_map.items()]


def query_effective_price(mall_id=None):
    """返回最新一次生效活动采集中每个商品的活动申报价（按 product_id 聚合：取 min-min / max-max）。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        if mall_id:
            cur.execute('SELECT MAX(captured_at) as m FROM effective_activity WHERE mall_id=?', (mall_id,))
            r = cur.fetchone()
            if not r or not r['m']:
                return []
            cap = r['m']
            cur.execute('SELECT product_id, MIN(min_eff_price) as pmin, MAX(max_eff_price) as pmax, '
                        'GROUP_CONCAT(DISTINCT activity_name) as acts '
                        'FROM effective_activity WHERE mall_id=? AND captured_at=? AND product_id IS NOT NULL '
                        'GROUP BY product_id', (mall_id, cap))
        else:
            return []
        return [dict(x) for x in cur.fetchall()]


def _attach_front_price(rows, mall_id, id_field='sku_id'):
    """给一组行附上 front_price 字段（前台售价，人工填，按 SKU）。rows: list[dict]，原样返回多了 front_price 键。"""
    if not _conn or not rows:
        for r in rows:
            r['front_price'] = None
        return rows
    ids = []
    for r in rows:
        sid = r.get(id_field)
        if sid is not None:
            ids.append(str(sid))
    if not ids:
        for r in rows:
            r['front_price'] = None
        return rows
    with _db_lock:
        cur = _conn.cursor()
        placeholders = ','.join('?' * len(ids))
        cur.execute(f'SELECT sku_id, front_price FROM product_front_price WHERE mall_id=? AND sku_id IN ({placeholders})',
                    [mall_id] + ids)
        m = {str(x['sku_id']): x['front_price'] for x in cur.fetchall()}
    for r in rows:
        r['front_price'] = m.get(str(r.get(id_field) or ''))
    return rows


def upsert_front_price(mall_id, sku_id, price):
    """新增/更新一个 SKU 的前台售价。price 为空则删除该条。"""
    if not _conn:
        return
    try:
        price = float(price) if price not in (None, '',) else None
    except (TypeError, ValueError):
        price = None
    with _db_lock:
        cur = _conn.cursor()
        if price is None:
            cur.execute('DELETE FROM product_front_price WHERE mall_id=? AND sku_id=?', (mall_id, str(sku_id)))
        else:
            cur.execute('''
                INSERT INTO product_front_price (mall_id, sku_id, front_price, updated_at)
                VALUES (?,?,?,?)
                ON CONFLICT(mall_id, sku_id) DO UPDATE SET
                  front_price=excluded.front_price, updated_at=excluded.updated_at
            ''', (mall_id, str(sku_id), price, datetime.datetime.now().isoformat(timespec='seconds')))
        _conn.commit()


def _attach_real_stock(rows, mall_id, id_field='sku_id'):
    """给一组行附上 real_stock 字段（仓库真实库存，人工填，按 SKU）。"""
    if not _conn or not rows:
        for r in rows:
            r['real_stock'] = None
        return rows
    ids = [str(r.get(id_field) or '') for r in rows if r.get(id_field) is not None]
    if not ids:
        for r in rows:
            r['real_stock'] = None
        return rows
    with _db_lock:
        cur = _conn.cursor()
        placeholders = ','.join('?' * len(ids))
        cur.execute(f'SELECT sku_id, real_stock FROM product_real_stock WHERE mall_id=? AND sku_id IN ({placeholders})',
                    [mall_id] + ids)
        m = {str(x['sku_id']): x['real_stock'] for x in cur.fetchall()}
    for r in rows:
        r['real_stock'] = m.get(str(r.get(id_field) or ''))
    return rows


def upsert_real_stock(mall_id, sku_id, stock):
    """新增/更新一个 SKU 的仓库真实库存。stock 为空则删除该条。"""
    if not _conn:
        return
    try:
        stock = float(stock) if stock not in (None, '',) else None
    except (TypeError, ValueError):
        stock = None
    with _db_lock:
        cur = _conn.cursor()
        if stock is None:
            cur.execute('DELETE FROM product_real_stock WHERE mall_id=? AND sku_id=?', (mall_id, str(sku_id)))
        else:
            cur.execute('''
                INSERT INTO product_real_stock (mall_id, sku_id, real_stock, updated_at)
                VALUES (?,?,?,?)
                ON CONFLICT(mall_id, sku_id) DO UPDATE SET
                  real_stock=excluded.real_stock, updated_at=excluded.updated_at
            ''', (mall_id, str(sku_id), stock, datetime.datetime.now().isoformat(timespec='seconds')))
        _conn.commit()


def _attach_sku_name(rows, mall_id, id_field='sku_id'):
    """给一组行附上 sku_name 字段（SKU 产品名，人工填，按 SKU）。rows: list[dict]，原样返回多了 sku_name 键。"""
    if not _conn or not rows:
        for r in rows:
            r['sku_name'] = None
        return rows
    ids = [str(r.get(id_field) or '') for r in rows if r.get(id_field) is not None]
    if not ids:
        for r in rows:
            r['sku_name'] = None
        return rows
    with _db_lock:
        cur = _conn.cursor()
        placeholders = ','.join('?' * len(ids))
        cur.execute(f'SELECT sku_id, sku_name FROM product_sku_name WHERE mall_id=? AND sku_id IN ({placeholders})',
                    [mall_id] + ids)
        m = {str(x['sku_id']): x['sku_name'] for x in cur.fetchall()}
    for r in rows:
        r['sku_name'] = m.get(str(r.get(id_field) or ''))
    return rows


def upsert_sku_name(mall_id, sku_id, sku_name):
    """新增/更新一个 SKU 的产品名。sku_name 为空则删除该条。"""
    if not _conn:
        return
    sku_name = (sku_name or '').strip() or None
    with _db_lock:
        cur = _conn.cursor()
        if sku_name is None:
            cur.execute('DELETE FROM product_sku_name WHERE mall_id=? AND sku_id=?', (mall_id, str(sku_id)))
        else:
            cur.execute('''
                INSERT INTO product_sku_name (mall_id, sku_id, sku_name, updated_at)
                VALUES (?,?,?,?)
                ON CONFLICT(mall_id, sku_id) DO UPDATE SET
                  sku_name=excluded.sku_name, updated_at=excluded.updated_at
            ''', (mall_id, str(sku_id), sku_name, datetime.datetime.now().isoformat(timespec='seconds')))
        _conn.commit()


# ---------- SKU 人工数据 Excel 导入（按货号匹配） ----------

_IMPORT_HEADER_MAP = {
    'ext_code': ['货号', 'extcode', 'ext_code', 'ext code', 'extcode码', 'sku货号'],
    'real_stock': ['真实库存', '仓库库存', '实际库存', 'real_stock', 'realstock'],
    'sku_name': ['sku产品名', 'sku产品名称', '产品名', '产品名称', 'sku_name', 'skuname'],
}


def _norm_header(h):
    return str(h or '').strip().lower().replace(' ', '')


def parse_sku_import(raw, filename='import.xlsx'):
    """解析导入文件（.xlsx / .csv），返回 [{ext_code, real_stock, sku_name}]。

    - 货号列必填；真实库存 / SKU产品名 至少其一。
    - 单元格为空表示该字段不更新（不覆盖、不删除已有值）。
    """
    name = (filename or '').lower()
    if name.endswith('.csv'):
        text = raw.decode('utf-8-sig', 'replace')
        rows = list(csv.reader(io.StringIO(text)))
        grid = [[str(c).strip() for c in row] for row in rows]
    else:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        ws = wb.worksheets[0]
        grid = [[str(c).strip() if c is not None else '' for c in row] for row in ws.iter_rows(values_only=True)]
    if not grid:
        raise ValueError('文件为空')

    # 找表头行：前 20 行内，能匹配到“货号”列的行
    header_idx = None
    header_pos = None
    for i, row in enumerate(grid[:20]):
        pos = {}
        for j, cell in enumerate(row):
            n = _norm_header(cell)
            for key, aliases in _IMPORT_HEADER_MAP.items():
                if key in pos:
                    continue
                if n in [a.lower().replace(' ', '') for a in aliases]:
                    pos[key] = j
        if 'ext_code' in pos:
            header_idx, header_pos = i, pos
            break
    if header_idx is None:
        raise ValueError('未识别到“货号”表头（前 20 行内），请检查列名')
    if 'real_stock' not in header_pos and 'sku_name' not in header_pos:
        raise ValueError('表头里需要包含“真实库存”或“SKU产品名”之一')

    out = []
    for row in grid[header_idx + 1:]:
        if len(row) <= header_pos.get('ext_code', 0):
            continue
        ext = row[header_pos['ext_code']]
        if not ext:
            continue
        item = {'ext_code': ext}
        if 'real_stock' in header_pos and len(row) > header_pos['real_stock']:
            v = row[header_pos['real_stock']]
            item['real_stock'] = v
        if 'sku_name' in header_pos and len(row) > header_pos['sku_name']:
            v = row[header_pos['sku_name']]
            item['sku_name'] = v
        out.append(item)
    if not out:
        raise ValueError('表头之后没有数据行')
    return out


def import_by_ext_code(items, mall_id=None, dry_run=False):
    """按货号把人工数据写进真实库存 / SKU产品名表（取各店最新一次商品详情采集的 SKU）。

    mall_id 为空时匹配所有店铺（同货号会命中多店时全部更新）。
    dry_run=True 只解析匹配、不写库（预览用）。
    返回 {'total', 'updated', 'will_update', 'matched_rows', 'unmatched'}。
    """
    if not _conn or not items:
        return {'total': len(items or []), 'updated': 0, 'will_update': 0, 'matched_rows': 0, 'unmatched': []}
    # 1. 建索引：最新采集里的 ext_code -> [(mall_id, sku_id)]
    with _db_lock:
        cur = _conn.cursor()
        if mall_id:
            caps = [(mall_id, cur.execute('SELECT MAX(captured_at) FROM product_detail WHERE mall_id=?', (mall_id,)).fetchone()[0])]
        else:
            caps = cur.execute('SELECT mall_id, MAX(captured_at) FROM product_detail GROUP BY mall_id').fetchall()
        idx = {}
        for m, cap in caps:
            if not cap:
                continue
            for ext, sku in cur.execute(
                'SELECT DISTINCT ext_code, sku_id FROM product_detail WHERE mall_id=? AND captured_at=? AND ext_code IS NOT NULL AND ext_code != ?',
                (m, cap, '')):
                if ext:
                    idx.setdefault(str(ext).strip(), []).append((m, str(sku)))
    # 2. 逐行匹配并写入（空单元格 = 该字段不更新）
    updated = 0
    will_update = 0
    matched_rows = 0
    unmatched = []
    for it in items:
        ext = str(it.get('ext_code') or '').strip()
        if not ext:
            continue
        targets = idx.get(ext)
        if not targets:
            unmatched.append(ext)
            continue
        matched_rows += 1
        for m, sku in targets:
            rs = it.get('real_stock')
            if rs not in (None, ''):
                will_update += 1
                if not dry_run:
                    upsert_real_stock(m, sku, rs)
                updated += 1
            sn = it.get('sku_name')
            if sn not in (None, ''):
                will_update += 1
                if not dry_run:
                    upsert_sku_name(m, sku, sn)
                updated += 1
    return {'total': len(items), 'updated': updated, 'will_update': will_update,
            'matched_rows': matched_rows, 'unmatched': unmatched}


def ts_to_str(ts):
    """毫秒时间戳转 'YYYY-MM-DD HH:MM' 字符串，None 返回 None。"""
    if not ts:
        return None
    try:
        return datetime.datetime.fromtimestamp(int(ts) / 1000).strftime('%Y-%m-%d %H:%M')
    except (TypeError, ValueError):
        return None


def extract_sku_detail(item):
    """从活动商品项提取 SKU 详情：skcList[].skuList[].{extCode, skuId, properties, sitePriceList}"""
    detail = []
    skc_list = item.get('skcList') or []
    if not isinstance(skc_list, list):
        return detail
    for skc in skc_list:
        if not isinstance(skc, dict):
            continue
        skc_id = skc.get('skcId')
        sku_list = skc.get('skuList') or []
        if not isinstance(sku_list, list):
            continue
        for sku in sku_list:
            if not isinstance(sku, dict):
                continue
            # sitePriceList 含 siteName/dailyPrice/activityPrice，存第一个站点的
            site_name = None
            daily_price = None
            activity_price = None
            spl = sku.get('sitePriceList') or []
            if isinstance(spl, list) and spl:
                sp = spl[0] if isinstance(spl[0], dict) else {}
                site_name = sp.get('siteName')
                daily_price = sp.get('dailyPrice')
                activity_price = sp.get('activityPrice')
            detail.append({
                'skcId': skc_id,
                'extCode': sku.get('extCode'),
                'skuId': sku.get('skuId'),
                'properties': sku.get('properties'),
                'siteName': site_name,
                'dailyPrice': daily_price,
                'activityPrice': activity_price,
                'sitePriceList': spl,  # 完整保留，便于看板取多站点
            })
    return detail


def query_activity_snapshot(mall_id=None):
    """取每个店铺最新一次采集的活动报名记录（sessionStatus 1/2）。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        if mall_id:
            cur.execute('SELECT MAX(captured_at) as m FROM activity_metric WHERE mall_id=?', (mall_id,))
            rows = cur.fetchall()
        else:
            cur.execute('SELECT mall_id, MAX(captured_at) as m FROM activity_metric GROUP BY mall_id')
            rows = cur.fetchall()
        result = []
        for r in rows:
            if not r['m']:
                continue
            cur.execute('SELECT * FROM activity_metric WHERE mall_id=? AND captured_at=? ORDER BY id', (r['mall_id'] if 'mall_id' in r.keys() else mall_id, r['m']))
            result.extend(dict(x) for x in cur.fetchall())
        return apply_spu_alias(result, 'product_id', 'product_name')


def insert_product_detail_record(obj):
    """把一条 product/skc/pageQuery 回传数据插入 product_detail 表（每个 SKU 一行）。
    响应结构：body.result.pageItems[] = 每个商品(SPU)一条，含 productSkuSummaries[] = SKU 列表。
    """
    if not _conn:
        return
    capture = obj.get('capture') or {}
    body = capture.get('body') or {}
    result = body.get('result') if isinstance(body, dict) else None
    if not isinstance(result, dict):
        return
    items = result.get('pageItems') or []
    if not items:
        return
    shop = obj.get('shop') or {}
    captured_at = capture.get('ts') or obj.get('capturedAt')
    with _db_lock:
        cur = _conn.cursor()
        for it in items:
            if not isinstance(it, dict):
                continue
            product_id = it.get('productId')
            product_name = it.get('productName')
            # 商品主图：SPU 级候选字段优先，SKU 级兜底
            image_url = None
            for key in ('mainImageUrl', 'pictureUrl', 'imageUrl', 'mainPictureUrl', 'thumbUrl', 'productImageUrl'):
                v = it.get(key)
                if isinstance(v, str) and v:
                    image_url = v
                    break
            sku_summaries = it.get('productSkuSummaries') or []
            if not isinstance(sku_summaries, list) or not sku_summaries:
                continue
            raw_str = ''  # 不再存 raw
            for sku in sku_summaries:
                if not isinstance(sku, dict):
                    continue
                sku_id = sku.get('productSkuId')
                if image_url is None:
                    for key in ('imageUrl', 'pictureUrl', 'mainImageUrl', 'thumbUrl'):
                        v = sku.get(key)
                        if isinstance(v, str) and v:
                            image_url = v
                            break
                # 规格型号：把 productSkuSpecList 里所有 specName 用 / 拼
                spec_list = sku.get('productSkuSpecList') or []
                spec_name = ' / '.join(
                    s.get('specName', '') for s in spec_list
                    if isinstance(s, dict) and s.get('specName')
                ) or None
                ext_code = sku.get('extCode') or None
                virtual_stock = sku.get('virtualStock')
                # 申报价格：siteSupplierPrices[0].supplierPrice，单位是分，除以100
                supplier_price = None
                ssp = sku.get('siteSupplierPrices') or []
                if isinstance(ssp, list) and ssp and isinstance(ssp[0], dict):
                    sp = ssp[0].get('supplierPrice')
                    if sp is not None:
                        try:
                            supplier_price = round(float(sp) / 100, 2)
                        except (TypeError, ValueError):
                            supplier_price = None
                cur.execute(
                    'INSERT INTO product_detail (captured_at, received_at, shop_name, mall_id, '
                    'product_id, product_name, product_image_url, sku_id, spec_name, ext_code, '
                    'virtual_stock, supplier_price, raw) '
                    'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (captured_at, obj.get('_received_at'), shop.get('name'), shop.get('mallId'),
                     product_id, product_name, image_url, sku_id, spec_name, ext_code,
                     num(virtual_stock), supplier_price, raw_str)
                )
        _conn.commit()


def query_product_detail_snapshot(mall_id=None):
    """取每个店铺最新一次采集的商品详情（每个 SKU 一行）。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        if mall_id:
            cur.execute('SELECT MAX(captured_at) as m FROM product_detail WHERE mall_id=?', (mall_id,))
            rows = cur.fetchall()
        else:
            cur.execute('SELECT mall_id, MAX(captured_at) as m FROM product_detail GROUP BY mall_id')
            rows = cur.fetchall()
        result = []
        for r in rows:
            if not r['m']:
                continue
            cur.execute('SELECT * FROM product_detail WHERE mall_id=? AND captured_at=? ORDER BY id', (r['mall_id'] if 'mall_id' in r.keys() else mall_id, r['m']))
            result.extend(dict(x) for x in cur.fetchall())
        result = apply_spu_alias(result, 'product_id', 'product_name')
        if mall_id:
            result = _attach_front_price(result, mall_id, 'sku_id')
            result = _attach_real_stock(result, mall_id, 'sku_id')
            result = _attach_sku_name(result, mall_id, 'sku_id')
        else:
            # 全店视图：按每行的 mall_id 分组后分别 attach 人工字段
            by_mall = {}
            for r in result:
                by_mall.setdefault(r.get('mall_id'), []).append(r)
            for m, group in by_mall.items():
                if not m:
                    for r in group:
                        r['front_price'] = r['real_stock'] = r['sku_name'] = None
                    continue
                _attach_front_price(group, m, 'sku_id')
                _attach_real_stock(group, m, 'sku_id')
                _attach_sku_name(group, m, 'sku_id')
        return result



def num(v):
    """转 float，失败返回 None。"""
    if v is None or v == '':
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def query_snapshot(mall_id=None):
    """取每个店铺最新一次采集的商品明细（快照）。返回 list[dict]。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        # 找每个 mall_id 的最新 collection_id
        if mall_id:
            cur.execute(
                'SELECT id FROM collection WHERE mall_id=? ORDER BY captured_at DESC LIMIT 1', (mall_id,)
            )
            rows = cur.fetchall()
        else:
            cur.execute(
                'SELECT mall_id, MAX(id) as id FROM collection GROUP BY mall_id'
            )
            rows = cur.fetchall()
        result = []
        for r in rows:
            cid = r['id']
            cur.execute(
                'SELECT p.*, c.captured_at, c.shop_name, c.mall_id, c.total '
                'FROM product_metric p JOIN collection c ON p.collection_id=c.id '
                'WHERE p.collection_id=? AND p.site_status = 1 ORDER BY p.impression_count DESC', (cid,)
            )
            for pr in cur.fetchall():
                result.append(dict(pr))
        return apply_spu_alias(result, 'product_id', 'goods_name')


# 流量分析导出字段：key = 数据字段, label = 中文表头（顺序即勾选界面与导出列顺序）
FLOW_EXPORT_FIELDS = [
    ('shop_name', '店铺名'),
    ('product_id', 'SPU'),
    ('goods_name', '标题'),
    ('impression_count', '曝光量'),
    ('click_count', '点击量'),
    ('click_impression_rate', '点击率'),
    ('order_pay_order_num', '支付订单量'),
    ('order_pay_goods_num', '支付件数'),
    ('click_order_ratio', '点击订单转化率'),
    ('order_pay_impression_rate', '曝光订单转化率'),
    ('flow_limit_status', '流量限制'),
    ('flow_grow_status', '流量加速'),
    ('site_status', '售卖'),
    ('site_name', '站点'),
    ('captured_at', '采集时间'),
    ('roas_str', '目标ROAS'),
    ('budget_str', '推广日预算'),
    ('transaction_cost_total', '每笔成交花费(全域)'),
    ('spend_total', '总花费'),
    ('alias_name', '产品名'),
]

# SKU 明细导出字段（基于 SPU 下每个 SKU 一行，来自商品详情页最新采集）
SKU_EXPORT_FIELDS = [
    ('shop_name', '店铺名'),
    ('product_id', 'SPU'),
    ('product_name', '标题'),
    ('sku_id', 'SKU'),
    ('spec_name', '规格型号'),
    ('sku_name', 'SKU产品名'),
    ('ext_code', '货号'),
    ('virtual_stock', '后台库存'),
    ('real_stock', '真实库存'),
    ('supplier_price', '申报价格'),
    ('activity_price', '活动价格'),
    ('front_price', '前台售价'),
    ('alias_name', '产品名'),
    ('captured_at', '采集日期'),
]

# 状态码 → 中文（导出时转换）
FLOW_STATUS_TEXT = {
    'flow_limit_status': {0: '正常', 1: '预测下滑', 2: '待关注'},
    'site_status': {0: '未售', 1: '在售'},
}


def _flow_cell_text(k, v):
    """把某字段的值转成导出文本（状态码/时间戳/加速状态）。"""
    if k == 'captured_at':
        return ts_to_str(v)
    if k == 'flow_grow_status':
        return '加速中' if v == 1 else '未开启'
    return FLOW_STATUS_TEXT.get(k, {}).get(v, v)


def build_flow_export(shop_ids, field_keys):
    """流量分析导出：单表，店铺名列为区分；店铺范围 shop_ids（全部店 = 全部传入）。
    广告字段（目标ROAS/推广日预算/每笔成交花费/总花费）按 SPU 关联该店最新广告（仅在售）。"""
    from openpyxl import Workbook
    from io import BytesIO
    wb = Workbook()
    ws = wb.active
    ws.title = '流量分析'
    fdef = FLOW_EXPORT_FIELDS
    sel = fdef if not field_keys else [f for f in fdef if f[0] in field_keys]
    ws.append([lbl for _, lbl in sel])
    for mid in shop_ids:
        # 该店最新广告（已在售过滤）按 SPU 取一条
        ad_by_spu = {}
        for a in query_ad_snapshot(mid):
            spu = str(a.get('spu_id') or '')
            if spu and spu not in ad_by_spu:
                ad_by_spu[spu] = a
        for r in query_snapshot(mid):
            a = ad_by_spu.get(str(r.get('product_id') or '')) or {}
            row = dict(r)
            row['roas_str'] = a.get('roas_str')
            row['budget_str'] = a.get('budget_str')
            row['transaction_cost_total'] = a.get('transaction_cost_total')
            row['spend_total'] = a.get('spend_total')
            ws.append([_flow_cell_text(k, row.get(k)) for k, _ in sel])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_sku_export(shop_ids, field_keys):
    """SKU 明细导出：单表，店铺名列为区分；每个 SPU 下每个 SKU 一行（商品详情最新采集）。
    活动价格 = 生效活动中该 SKU 的活动申报价；前台售价 = 人工填写；产品名 = 命名界面别名。
    勾选了"货号"字段时，只导出有货号的行（货号为空的行剔除）。"""
    from openpyxl import Workbook
    from io import BytesIO
    wb = Workbook()
    ws = wb.active
    ws.title = 'SKU明细'
    fdef = SKU_EXPORT_FIELDS
    sel = fdef if not field_keys else [f for f in fdef if f[0] in field_keys]
    # 勾选了货号：只保留有货号的行
    filter_has_ext_code = 'ext_code' in field_keys
    ws.append([lbl for _, lbl in sel])
    for mid in shop_ids:
        rows = query_product_detail_snapshot(mid)
        # 生效活动 SKU 申报价按 sku_id 关联
        prices = query_effective_sku_price(mid)
        pm = {str(x.get('sku_id') or ''): x for x in prices if x.get('sku_id') is not None}
        for r in rows:
            if filter_has_ext_code and not (r.get('ext_code') or '').strip():
                continue
            x = pm.get(str(r.get('sku_id') or ''))
            r['activity_price'] = x.get('activity_price') if x else None
            ws.append([_row_get(r, k) for k, _ in sel])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _row_get(r, k):
    v = r.get(k) if isinstance(r, dict) else None
    if k == 'captured_at':
        return ts_to_str(v)
    return v


def query_shops():
    """取所有店铺列表（按 mall_id 去重，店铺名取最新一次采集的 supplier_name）。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        # 用 Temu 接口返回的 supplier_name（真实店铺名），取该 mall_id 最新一次采集的值
        cur.execute('''
            SELECT c.mall_id, (
                SELECT p.supplier_name FROM product_metric p
                JOIN collection cc ON p.collection_id = cc.id
                WHERE cc.mall_id = c.mall_id
                ORDER BY cc.captured_at DESC, cc.id DESC, p.id DESC LIMIT 1
            ) as shop_name
            FROM collection c
            GROUP BY c.mall_id
            ORDER BY c.mall_id
        ''')
        return [dict(r) for r in cur.fetchall()]


def query_spu_list():
    """SPU 命名表：只列各店最新一次商品详情采集（"在售中"tab）里出现的 SPU。
    返回 list[dict]: {spu_id, goods_name, alias_name} —— 未绑 alias_name 为 None。
    """
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        # 各店最新一次商品详情采集的 SPU + 最新标题（按 spu_id 去重，取先入库的那条）
        cur.execute('''
            SELECT product_id, product_name, captured_at FROM product_detail
            WHERE (mall_id, captured_at) IN (
                SELECT mall_id, MAX(captured_at) FROM product_detail GROUP BY mall_id
            ) AND product_id IS NOT NULL AND product_id != ''
            ORDER BY id
        ''')
        spu_rows = cur.fetchall()
        result = []
        seen = set()
        for r in spu_rows:
            spu_id = str(r['product_id'])
            if spu_id in seen:
                continue
            seen.add(spu_id)
            cur.execute('SELECT alias_name FROM spu_alias WHERE spu_id=?', (spu_id,))
            arow = cur.fetchone()
            result.append({
                'spu_id': spu_id,
                'goods_name': r['product_name'],
                'alias_name': arow['alias_name'] if arow else None,
                'latest_seen': r['captured_at'],
            })
        # 排序：未绑的排前（alias_name 为空优先），然后按 spu_id
        result.sort(key=lambda x: (x['alias_name'] is not None, str(x['spu_id'])))
        return result


def prune_spu_alias():
    """商品详情采集完成后调用：剔除 spu_alias 中不在任意店铺最新商品详情里的 SPU。返回删除条数。"""
    if not _conn:
        return 0
    with _db_lock:
        cur = _conn.cursor()
        cur.execute('''
            SELECT DISTINCT product_id FROM product_detail
            WHERE (mall_id, captured_at) IN (
                SELECT mall_id, MAX(captured_at) FROM product_detail GROUP BY mall_id
            ) AND product_id IS NOT NULL AND product_id != ''
        ''')
        valid = [str(x['product_id']) for x in cur.fetchall()]
        if not valid:
            return 0
        ph = ','.join('?' * len(valid))
        cur.execute(f'DELETE FROM spu_alias WHERE spu_id NOT IN ({ph})', valid)
        deleted = cur.rowcount
        _conn.commit()
        return deleted


def query_spu_alias():
    """返回全部 SPU 别名映射 list[dict]: {spu_id, alias_name}。"""
    if not _conn:
        return []
    with _db_lock:
        cur = _conn.cursor()
        cur.execute('SELECT spu_id, alias_name FROM spu_alias ORDER BY spu_id')
        return [dict(r) for r in cur.fetchall()]


def upsert_spu_alias(spu_id, alias_name):
    """新增/更新一个 SPU 别名。alias_name 为空字符串则删除该条。"""
    if not _conn or not spu_id:
        return False
    spu_id = str(spu_id).strip()
    alias_name = (alias_name or '').strip()
    with _db_lock:
        cur = _conn.cursor()
        if not alias_name:
            cur.execute('DELETE FROM spu_alias WHERE spu_id=?', (spu_id,))
        else:
            cur.execute('''
                INSERT INTO spu_alias (spu_id, alias_name, updated_at)
                VALUES (?,?,?) ON CONFLICT(spu_id) DO UPDATE SET
                  alias_name=excluded.alias_name, updated_at=excluded.updated_at
            ''', (spu_id, alias_name, datetime.datetime.now().isoformat(timespec='seconds')))
        _conn.commit()
    return True


def delete_spu_alias(spu_id):
    if not _conn or not spu_id:
        return False
    with _db_lock:
        cur = _conn.cursor()
        cur.execute('DELETE FROM spu_alias WHERE spu_id=?', (str(spu_id).strip(),))
        _conn.commit()
    return True


def apply_spu_alias(rows, spu_id_field, title_field):
    """给一组行附上 alias_name 字段（前端按别名匹配/展示）。rows: list[dict]。原样返回，多了 alias_name 键。"""
    if not _conn or not rows:
        return rows
    spu_ids = []
    for r in rows:
        v = r.get(spu_id_field)
        if v is not None and v != '':
            spu_ids.append(str(v))
    spu_ids = list(dict.fromkeys(spu_ids))  # 去重保序
    alias_map = {}
    if spu_ids:
        placeholders = ','.join('?' * len(spu_ids))
        with _db_lock:
            cur = _conn.cursor()
            cur.execute(f'SELECT spu_id, alias_name FROM spu_alias WHERE spu_id IN ({placeholders})', spu_ids)
            for r in cur.fetchall():
                alias_map[r['spu_id']] = r['alias_name']
    for r in rows:
        r['alias_name'] = alias_map.get(str(r.get(spu_id_field) or ''), None)
    return rows


class Handler(BaseHTTPRequestHandler):
    CORS_ORIGIN = '*'

    def _cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', self.CORS_ORIGIN)
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        print(f'[http] OPTIONS {self.path} from {self.client_address[0]}', flush=True)
        self.send_response(204)
        self._cors_headers()
        self.send_header('Content-Length', '0')
        self.end_headers()

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self._cors_headers()
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, fname, ctype):
        fpath = os.path.join(BASE_DIR, fname)
        if not os.path.exists(fpath):
            self._send(404, {'error': 'file not found'})
            return
        with open(fpath, 'rb') as f:
            body = f.read()
        self.send_response(200)
        self._cors_headers()
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        print(f'[http] POST {self.path} from {self.client_address[0]}', flush=True)
        length = int(self.headers.get('Content-Length', 0) or 0)
        raw = self.rfile.read(length) if length else b''
        try:
            obj = json.loads(raw.decode('utf-8'))
        except Exception:
            obj = {'raw': raw.decode('utf-8', 'replace')}

        obj['_received_at'] = datetime.datetime.now().isoformat(timespec='seconds')

        # 直接入 SQLite（不再写 jsonl 备份）

        # SPU 别名管理（独立于采集回传的 dataType）
        path0 = self.path.split('?')[0]
        if path0 == '/api/spu-alias':
            try:
                spu_id = obj.get('spu_id')
                alias_name = obj.get('alias_name')
                upsert_spu_alias(spu_id, alias_name)
                self._send(200, {'ok': True})
                print(f"[spu-alias] 已保存 spu_id={spu_id} alias={alias_name!r}")
                return
            except Exception as e:
                print(f'[spu-alias] 保存失败: {e}')
                self._send(400, {'ok': False, 'error': str(e)})
                return

        # 前台售价管理（人工填写，按 SKU）
        if path0 == '/api/front-price':
            try:
                fp_mall = obj.get('mall_id')
                fp_sku = obj.get('sku_id')
                fp_price = obj.get('front_price')
                upsert_front_price(fp_mall, fp_sku, fp_price)
                self._send(200, {'ok': True})
                print(f"[front-price] 已保存 mall={fp_mall} sku={fp_sku} price={fp_price!r}")
                return
            except Exception as e:
                print(f'[front-price] 保存失败: {e}')
                self._send(400, {'ok': False, 'error': str(e)})
                return

        # 仓库真实库存管理（人工填写，按 SKU）
        if path0 == '/api/real-stock':
            try:
                rs_mall = obj.get('mall_id')
                rs_sku = obj.get('sku_id')
                rs_val = obj.get('real_stock')
                upsert_real_stock(rs_mall, rs_sku, rs_val)
                self._send(200, {'ok': True})
                print(f"[real-stock] 已保存 mall={rs_mall} sku={rs_sku} stock={rs_val!r}")
                return
            except Exception as e:
                print(f'[real-stock] 保存失败: {e}')
                self._send(400, {'ok': False, 'error': str(e)})
                return

        # SKU 产品名管理（人工填写，按 SKU）
        if path0 == '/api/sku-name':
            try:
                sn_mall = obj.get('mall_id')
                sn_sku = obj.get('sku_id')
                sn_val = obj.get('sku_name')
                upsert_sku_name(sn_mall, sn_sku, sn_val)
                self._send(200, {'ok': True})
                print(f"[sku-name] 已保存 mall={sn_mall} sku={sn_sku} name={sn_val!r}")
                return
            except Exception as e:
                print(f'[sku-name] 保存失败: {e}')
                self._send(400, {'ok': False, 'error': str(e)})
                return

        # SKU 人工数据 Excel 导入（按货号匹配；dry_run 预览不写库）
        if path0 == '/api/import-sku':
            try:
                fn = obj.get('filename') or 'import.xlsx'
                b64 = obj.get('data') or ''
                if not b64:
                    raise ValueError('缺少文件内容')
                dry_run = bool(obj.get('dry_run'))
                raw = base64.b64decode(b64.split(',', 1)[1] if ',' in b64 else b64)
                items = parse_sku_import(raw, fn)
                mall = obj.get('mall_id')
                res = import_by_ext_code(items, mall, dry_run=dry_run)
                res['dry_run'] = dry_run
                res['preview'] = items[:50]
                tag = '预览' if dry_run else '导入'
                print(f"[import-sku] {tag} {fn} 行数={res['total']} 匹配={res['matched_rows']} 未匹配={len(res['unmatched'])} "
                      f"将写入={res['will_update']} 未匹配货号: {res['unmatched'][:20]}")
                self._send(200, {'ok': True, **res})
                return
            except Exception as e:
                print(f'[import-sku] 失败: {e}')
                self._send(400, {'ok': False, 'error': str(e)})
                return

        # 入 SQLite（按 dataType 分流）
        try:
            data_type = (obj.get('capture') or {}).get('dataType')
            if data_type == 'ads':
                insert_ad_record(obj)
            elif data_type == 'activity':
                insert_activity_record(obj)
            elif data_type == 'effective':
                insert_effective_record(obj)
            elif data_type == 'product':
                insert_product_detail_record(obj)
            else:
                insert_record(obj)
        except Exception as e:
            print(f'[receive] 入库失败: {e}')

        capture = obj.get('capture') or {}
        shop = obj.get('shop') or {}
        dt = capture.get('dataType', 'flow')
        # 商品详情阶段全部采完（done 信号）：清理不在最新详情里的 SPU 别名
        if dt == 'product' and capture.get('done'):
            try:
                n = prune_spu_alias()
                if n:
                    print(f'[receive] [product] 详情采集完成，剔除 {n} 个不在最新商品详情中的 SPU 别名')
            except Exception as e:
                print(f'[receive] 别名清理失败: {e}')
        if dt == 'ads':
            print(f"[receive] [ads] shop={shop.get('name')} mallId={shop.get('mallId')} 入库 -> {DB_FILE}")
        elif dt == 'activity':
            print(f"[receive] [activity] shop={shop.get('name')} mallId={shop.get('mallId')} 入库 -> {DB_FILE}")
        elif dt == 'effective':
            lst = ((capture.get('body') or {}).get('result') or {}).get('effectiveProductList') or []
            print(f"[receive] [effective] shop={shop.get('name')} mallId={shop.get('mallId')} 商品数={len(lst)} 入库 -> {DB_FILE}")
        elif dt == 'product':
            items = ((capture.get('body') or {}).get('result') or {}).get('pageItems') or []
            sku_count = sum(len(it.get('productSkuSummaries') or []) for it in items if isinstance(it, dict))
            print(f"[receive] [product] shop={shop.get('name')} mallId={shop.get('mallId')} SPU数={len(items)} SKU数={sku_count} 入库 -> {DB_FILE}")
        else:
            items = ((capture.get('body') or {}).get('result') or {}).get('pageItems') or []
            print(
                f"[receive] [flow] shop={shop.get('name')} mallId={shop.get('mallId')} "
                f"商品数={len(items)} 入库 -> {DB_FILE}"
            )
        self._send(200, {'ok': True})

    def do_GET(self):
        ip = self.client_address[0]
        print(f'[http] GET  {self.path} from {ip}', flush=True)
        path = self.path.split('?')[0]
        if path in ('/', '/dashboard.html'):
            self._send_file('dashboard.html', 'text/html; charset=utf-8')
            return
        if path == '/collected.jsonl':
            self._send_file('collected.jsonl', 'application/json')
            return
        if path == '/api/shops':
            self._send(200, query_shops())
            return
        if path == '/api/snapshot':
            # 支持过滤某店铺：/api/snapshot?mallId=xxx
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            self._send(200, query_snapshot(mall_id))
            return
        if path == '/api/ad-snapshot':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            self._send(200, query_ad_snapshot(mall_id))
            return
        if path == '/api/activity-snapshot':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            self._send(200, query_activity_snapshot(mall_id))
            return
        if path == '/api/effective-snapshot':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            self._send(200, query_effective_snapshot(mall_id))
            return
        if path == '/api/effective-price':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            self._send(200, query_effective_price(mall_id))
            return
        if path == '/api/effective-sku-price':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            self._send(200, query_effective_sku_price(mall_id))
            return
        if path == '/api/front-price':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            rows = []
            if mall_id and _conn:
                with _db_lock:
                    cur = _conn.cursor()
                    cur.execute('SELECT sku_id, front_price, updated_at FROM product_front_price WHERE mall_id=? ORDER BY sku_id', (mall_id,))
                    rows = [dict(x) for x in cur.fetchall()]
            self._send(200, rows)
            return
        if path == '/api/real-stock':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            rows = []
            if mall_id and _conn:
                with _db_lock:
                    cur = _conn.cursor()
                    cur.execute('SELECT sku_id, real_stock, updated_at FROM product_real_stock WHERE mall_id=? ORDER BY sku_id', (mall_id,))
                    rows = [dict(x) for x in cur.fetchall()]
            self._send(200, rows)
            return
        if path == '/api/product-detail-snapshot':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            mall_id = qs.get('mallId', [None])[0]
            self._send(200, query_product_detail_snapshot(mall_id))
            return
        if path == '/api/spu-list':
            self._send(200, query_spu_list())
            return
        if path == '/api/spu-alias':
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            spu_id = qs.get('spu_id', [None])[0]
            if spu_id:
                delete_spu_alias(spu_id)
                self._send(200, {'ok': True, 'deleted': spu_id})
                return
            self._send(200, query_spu_alias())
            return
        if path == '/api/export':
            # 导出：type=flow（SPU 流量广告）| sku（SPU 下 SKU 明细）；f=key1,key2 勾选字段
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            etype = qs.get('type', ['flow'])[0]
            if etype == 'sku':
                fdef = SKU_EXPORT_FIELDS
                builder = build_sku_export
                fname_prefix = 'temu_sku'
            else:
                fdef = FLOW_EXPORT_FIELDS
                builder = build_flow_export
                fname_prefix = 'temu_flow'
            shops = (qs.get('shops', [''])[0] or '')
            if not shops:
                shop_list = query_shops()
                shop_ids = [str(s['mall_id']) for s in shop_list]
            else:
                shop_ids = [s for s in shops.split(',') if s]
            field_keys = []
            for kv in qs.get('f', []):
                field_keys.extend(c for c in kv.split(',') if c)
            field_keys = list(dict.fromkeys(field_keys))
            valid = {k for k, _ in fdef}
            field_keys = [k for k in field_keys if k in valid]
            if not shop_ids:
                self._send(400, {'ok': False, 'error': 'missing shops'})
                return
            try:
                data = builder(shop_ids, field_keys)
            except Exception as e:
                self._send(500, {'ok': False, 'error': str(e)})
                return
            fname = fname_prefix + '_' + datetime.datetime.now().strftime('%Y%m%d_%H%M') + '.xlsx'
            self.send_response(200)
            self._cors_headers()
            self.send_header('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            self.send_header('Content-Disposition', 'attachment; filename="' + fname + '"')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path == '/api/export-fields':
            self._send(200, {
                'flow': [{'key': k, 'label': lbl} for k, lbl in FLOW_EXPORT_FIELDS],
                'sku': [{'key': k, 'label': lbl} for k, lbl in SKU_EXPORT_FIELDS],
            })
            return
        self._send(200, {'ok': True, 'service': 'temu-crawler-receiver', 'endpoints': ['/api/shops', '/api/snapshot', '/api/ad-snapshot', '/api/activity-snapshot', '/api/product-detail-snapshot', '/api/spu-list', '/api/spu-alias', '/api/export', '/api/export-fields']})

    def do_DELETE(self):
        from urllib.parse import urlparse, parse_qs
        path = self.path.split('?')[0]
        if path == '/api/spu-alias':
            qs = parse_qs(urlparse(self.path).query)
            spu_id = qs.get('spu_id', [None])[0]
            if not spu_id:
                self._send(400, {'ok': False, 'error': 'missing spu_id'})
                return
            delete_spu_alias(spu_id)
            self._send(200, {'ok': True, 'deleted': spu_id})
            return
        self._send(404, {'ok': False, 'error': 'not found'})

    def log_message(self, fmt, *args):
        pass


if __name__ == '__main__':
    init_db()
    start_alert_scheduler(7200)  # 每 2 小时汇总限流商品发飞书
    # 监听 0.0.0.0：局域网内其他机器可访问看板与回传数据
    import socket
    addr = ('0.0.0.0', 8000)
    # 取本机局域网 IP，便于打印给用户
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        lan_ip = s.getsockname()[0]
        s.close()
    except Exception:
        lan_ip = '<本机IP>'
    print(f'Receiver listening on 0.0.0.0:{addr[1]}  (局域网可访问)')
    print(f'本机局域网 IP: {lan_ip}')
    print(f'SQLite 数据库: {DB_FILE}')
    print(f'看板(本机):   http://127.0.0.1:{addr[1]}/')
    print(f'看板(局域网): http://{lan_ip}:{addr[1]}/')
    print(f'扩展回传地址: http://{lan_ip}:{addr[1]}/receive  (填到其他机器扩展配置页)')
    print(f'API:          /api/shops  /api/snapshot?mallId=xxx')
    ThreadingHTTPServer(addr, Handler).serve_forever()
