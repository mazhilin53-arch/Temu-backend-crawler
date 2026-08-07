# collected.jsonl 字段说明（依据 data.md）

`collected.jsonl` 每行一条 JSON,代表一次采集(一个店铺某时刻的实时流量数据)。

## 字段规定（来自 data.md）

### 流量指标

| 中文名 | 字段 | 说明 |
|--------|------|------|
| 曝光量 | impressionCount | 商品曝光次数 |
| 曝光量环比增长 | impressionCountLinkRelative | 曝光量环比(-0.5 = 降 50%) |
| 点击量 | clickCount | 商品点击次数 |
| 点击量环比增长 | clickCountLinkRelative | 点击量环比 |
| 点击率 | clickImpressionRate | 点击/曝光 (%) |
| 点击率环比增长 | clickImpressionRateLinkRelative | 点击率环比 |

### 转化指标

| 中文名 | 字段 | 说明 |
|--------|------|------|
| 支付订单量 | orderPayOrderNum | 支付订单数 |
| 支付订单量环比增长 | orderPayOrderNumLinkRelative | 支付订单环比 |
| 支付件数 | orderPayGoodsNum | 支付商品件数 |
| 支付件数环比增长 | orderPayGoodsNumLinkRelative | 支付件数环比 |
| 点击订单转化率 | clickOrderRatio | 下单/点击 (%) |
| 点击订单转化率环比增长 | clickOrderRatioLinkRelative | 环比 |
| 曝光订单转化率 | orderPayImpressionRate | 下单/曝光 (%) |
| 曝光订单转化率环比增长 | orderPayImpressionRateLinkRelative | 环比 |

### 商品标识

| 中文名 | 字段 | 说明 |
|--------|------|------|
| 商品ID | productId | 商品唯一 ID |
| 商品标题 | goodsName | 商品名称 |
| 商品SKU列表 | productSkuExtCodeList | SKU 编码数组 |
| 数据实时日期 | pt | 数据日期(如 2026-07-24) |

### 状态字段（含中文映射）

| 中文名 | 字段 | 取值含义 |
|--------|------|---------|
| 流量限制状态 | flowLimitStatus | **2** = 商品流量待关注；**0** = 商品流量正常 |
| 流量状态 | flowGrowStatus | **0** = 加速器未开启；**1** = 流量加速中 |
| 售卖状态 | siteStatus | **0** = 未售；**1** = 在售 |

### 店铺/站点

| 中文名 | 字段 | 说明 |
|--------|------|------|
| 店铺名称 | supplierName | 店铺名 |
| 店铺ID | supplierId | 店铺 ID |
| 站点 | siteName | 站点(如"美国站") |

## 顶层记录结构

每行 JSON 顶层:
- `capturedAt` / `_received_at`:采集时间
- `shop`:`{ name, mallId }`(采集时标记的店铺)
- `capture.body.result.pageItems[]`:上面的商品字段数组
- `capture.body.result.total`:商品总数
