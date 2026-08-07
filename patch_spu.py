# -*- coding: utf-8 -*-
"""ad_metric 加 spu_id；看板广告显示 spu_id（不显示 ad_id/goods_id）；流量 ID 加 SPU 前缀。"""
p = 'examples/receiver_server.py'
t = open(p, 'rb').read().decode('utf-8')

# 1) ad_metric 表加 spu_id 列
old_ad_col = "            ad_id TEXT,\n            goods_id TEXT,\n            goods_title TEXT,"
new_ad_col = "            ad_id TEXT,\n            goods_id TEXT,\n            spu_id TEXT,\n            goods_title TEXT,"
assert old_ad_col in t, "ad col not found"
t = t.replace(old_ad_col, new_ad_col, 1)

# 2) ALTER 兼容旧表加 spu_id
old_ad_alter = "    for col, typ in [('ad_id','TEXT'),('goods_id','TEXT'),('goods_title','TEXT'),('goods_image_url','TEXT')]:"
new_ad_alter = "    for col, typ in [('ad_id','TEXT'),('goods_id','TEXT'),('goods_title','TEXT'),('goods_image_url','TEXT'),('spu_id','TEXT')]:"
assert old_ad_alter in t, "ad alter not found"
t = t.replace(old_ad_alter, new_ad_alter, 1)

# 3) insert_ad_record 入库 spu_id
old_ad_ins = "                 ad.get('ad_id'), ad.get('goods_id'), ad.get('goods_title'), ad.get('goods_image_url'),"
new_ad_ins = "                 ad.get('ad_id'), ad.get('goods_id'), ad.get('spu_id'), ad.get('goods_title'), ad.get('goods_image_url'),"
assert old_ad_ins in t, "ad insert not found"
t = t.replace(old_ad_ins, new_ad_ins, 1)

# INSERT 语句的列名也要加 spu_id
old_ad_cols = "'ad_id, goods_id, goods_title, goods_image_url, roas_str, budget_str, '"
new_ad_cols = "'ad_id, goods_id, spu_id, goods_title, goods_image_url, roas_str, budget_str, '"
assert old_ad_cols in t, "ad cols not found"
t = t.replace(old_ad_cols, new_ad_cols, 1)

# VALUES 占位符 +1（原来 ?,?,?,? 加一个）
old_vals = "'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',"
new_vals = "'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',"
assert old_vals in t, "ad vals not found"
t = t.replace(old_vals, new_vals, 1)

open(p, 'wb').write(t.encode('utf-8'))
print('receiver done')

# ===== dashboard.html =====
p2 = 'examples/dashboard.html'
t2 = open(p2, 'rb').read().decode('utf-8')

# 广告 renderAd：把 ad_id/goods_id 换成 spu_id
# 找广告卡片里显示 id 的地方
old_ad_view = "      <td class=\"sticky-col\"><div class=\"goods-cell\">${img}<div><div style=\"font-weight:600;font-size:12px\">${r.shop_name||''}</div><div class=\"name\" style=\"font-size:12px\">${title}</div><div style=\"font-size:11px;color:#9ca3af\">${r.mall_id||''} ｜ 广告${r.ad_id||''}</div></div></div></td>"
new_ad_view = "      <td class=\"sticky-col\"><div class=\"goods-cell\">${img}<div><div style=\"font-weight:600;font-size:12px\">${r.shop_name||''}</div><div class=\"name\" style=\"font-size:12px\">${title}</div><div style=\"font-size:11px;color:#9ca3af\">SPU ${r.spu_id||r.goods_id||''}</div></div></div></td>"
if old_ad_view in t2:
    t2 = t2.replace(old_ad_view, new_ad_view, 1)
    print('ad view updated')
else:
    print('ad view not found, skip')

# 流量 render：ID 前加 SPU
old_flow_view = "<div style=\"font-size:11px;color:#9ca3af\">ID ${it.product_id||''}</div>"
new_flow_view = "<div style=\"font-size:11px;color:#9ca3af\">SPU ${it.product_id||''}</div>"
if old_flow_view in t2:
    t2 = t2.replace(old_flow_view, new_flow_view, 1)
    print('flow view updated')
else:
    print('flow view not found, skip')

open(p2, 'wb').write(t2.encode('utf-8'))
print('all done')
