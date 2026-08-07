# 串行采集:流量分析 + 广告(ads_detail)

## 目标
每个店铺串行采两个接口:
1. 流量分析(现有):`agentseller-us.temu.com/api/flow/analysis/list`(实时数据)
2. 广告(新增):`ads.temu.com/api/v1/coconut/ad/ads_detail`(目标ROAS/推广日预算/每笔成交花费/总花费)

采完流量 -> 采广告 -> 关页 -> 下一个店铺。

## 关键信息(来自 data1.md)
- 广告接口:`POST https://ads.temu.com/api/v1/coconut/ad/ads_detail`
- 广告页面:`https://ads.temu.com/ad-list.html`
- 触发按钮:`<div class="u3UDJZcPO _2urnY2Tw">商品推广</div>`(文字"商品推广")
- 要的字段:`roas_str`、`budget_str`、`transaction_cost.total.trans_val`、`spend.total.trans_val`
- 时间范围:当天(用户要求)

## 实现方案

### 1. background.js:加"阶段"概念
现在流程是"采流量实时(done=true)就关页调度下一个"。改成:
- 给 runtime 加 `phase`(当前采集阶段:'flow' | 'ads')
- 流量实时采完(done=true)后,**不关页不调度下一个**,而是:
  - 关流量 tab
  - 开 ads tab(`ads.temu.com/ad-list.html`),attach debugger
  - 设 phase='ads'
- ads_detail 拦截到后,提取 4 字段,回传,**这才关页 + 调度下一个**

### 2. background.js:拦截 ads_detail
- `TARGET_API` 改成支持多个:加 `TARGET_AD_API = '/api/v1/coconut/ad/ads_detail'`
- CDP `Network.responseReceived` 里,URL 命中 flow 或 ads 都记 pendingBodies,但区分类型
- ads 命中后:不开新 tab、不切实时(那是 flow 专有的),直接取 body -> 提取字段 -> 回传 -> done

### 3. background.js:点"商品推广"按钮
ads 页打开后,要触发 ads_detail 请求。用户说"点按钮才发",按钮文字"商品推广"。
- ads tab 加载完成后(等 status=complete),用 CDP Runtime.evaluate 找文字"商品推广"的元素并点击
- 类似切实时 onClick,但找的是 `<div>` 含"商品推广"文字
- 点击后等 ads_detail 命中

### 4. 回传数据结构区分
回传时加 `dataType` 字段('flow' / 'ads'),让 receiver 入库时区分。
- flow:现有结构(商品列表)
- ads:含 4 个字段(roas_str/budget_str/transaction_cost/spend)

### 5. receiver_server.py:ads 数据入库
- 新建 `ad_metric` 表:collection_id、roas_str、budget_str、transaction_cost、spend
- 接收时按 `dataType` 分流:flow 入 product_metric,ads 入 ad_metric
- 加 API `/api/ad-snapshot` 返回最新广告数据

### 6. dashboard.html:加广告数据展示
- 看板加一个"广告数据"区块(或标签页切换 流量/广告)
- 显示各店铺的 目标ROAS/推广日预算/每笔成交花费/总花费

### 7. options.html:加 ads 开关和 URL
- 加"是否采集广告"开关(默认开)
- 加"广告页 URL"(默认 https://ads.temu.com/ad-list.html)

## 实施顺序(分步,每步可测)
1. **第一步(最小)**:background 加 ads 拦截 + 串行开 ads 页(先不点按钮,看 ads 页打开后会不会自动发请求,或先手动验证)
2. **第二步**:加"商品推广"点击
3. **第三步**:ads 数据回传 + receiver 入库 + 看板展示
4. **第四步**:options 加开关

## 待确认/风险点
1. **时间范围=当天**:点"商品推广"后,请求体的 start_time/end_time 是不是当天?如果不是,可能要点页面时间选择器选"今天"。**先实现,采到后看实际请求体时间,不对再调整**。
2. **ads 页登录态**:ads.temu.com 用 auth_token cookie。同一 Profile 登录了应该共享。若未登录会跳登录页,attach 会失败 -> 看门狗兜底跳过。
3. **"商品推广"按钮定位**:用文字匹配 `textContent==='商品推广'`。若页面上有多个同名,可能点错。先按文字找,不行再用 class。
4. **ads_detail 可能分页**:请求体有 page_size/page_number。先采第 1 页。若要多页,后续再加。

## 第一步先做(本次实施)
为降低风险,本次只做第一步+第二步+第三步的核心:
- background:ads 拦截 + 串行开 ads 页 + 点"商品推广" + ads 命中回传(带 dataType='ads')
- receiver:ads 入 ad_metric 表 + API
- 看板:加广告区块
- options:加 ads 开关 + URL

先不做时间范围调整(采到看实际请求体再定)。
