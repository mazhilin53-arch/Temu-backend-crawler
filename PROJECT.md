# Temu Backend Crawler 项目文档

## 一、项目介绍

### 1.1 项目目标

Temu Backend Crawler 是一个 Chrome 扩展（Manifest V3），用于**自动化采集 Temu 卖家后台的流量分析与广告数据**，并将数据回传至本地服务器，通过网页看板实时展示。

它解决的核心问题：
- Temu 卖家后台数据需要**人工逐个店铺、逐个页面查看**，效率低
- 后台接口有 **`anti-content` 反爬签名**，无法用普通爬虫直接调用
- 需要同时监控**多个账号、多个店铺**的实时数据

### 1.2 工作方式

扩展**复用浏览器已登录的会话**，打开后台页面，在页面层面拦截其自身发出的接口响应（而非伪造请求），从而绕过反爬签名。每个店铺串行采集两类数据：

1. **流量分析**（`/api/flow/analysis/list`）：商品维度的曝光、点击、转化、流量状态等
2. **广告数据**（`/api/v1/coconut/ad/ads_detail`）：每个广告的目标 ROAS、推广日预算、每笔成交花费、总花费

采集流程（每个店铺一轮）：

```
打开流量分析页 → 拦截"近一日"数据 → 自动点"实时"tab → 拦截"实时"数据 → 回传
   ↓
关闭流量页 → 打开广告页 → 点"商品推广" → 点"刷新" → 拦截 ads_detail → 翻页采全部 → 回传
   ↓
关闭广告页 → 进入下一个店铺（或长冷却后开始下一轮）
```

### 1.3 部署架构

采用**多 Profile 并行**架构：每个账号/店铺用一个独立的 Chrome 用户（Profile），提前登录好，各装一份扩展，独立轮询自己那一个店铺。

```
Profile 1 (账号A·店铺1) ──┐
Profile 2 (账号A·店铺2) ──┤
Profile 3 (账号A·店铺3) ──┼──→  本地服务器 (192.168.2.22:8000)  ──→  看板
Profile 4 (账号B·店铺X) ──┤        ├─ SQLite 数据库
...                      └        ├─ JSONL 备份
                                  └─ 网页看板 (局域网可访问)
```

这样设计的原因：Temu 切店铺需要同时改多个会随登录变化的 cookie（`seller_temp`/`_nano_fp`/`api_uid` 等），扩展改 cookie 会破坏登录态导致要求重新登录。因此采用"一 Profile 一店铺"，扩展不切店铺，只采当前登录的那一个。

### 1.4 数据流

```
Chrome 扩展 (background.js)
   │ POST JSON (含 dataType: flow/ads)
   ▼
receiver_server.py (Python, 0.0.0.0:8000)
   ├─→ SQLite (collected.db)  ── 按 dataType 分流入 collection/product_metric/ad_metric 表
   ├─→ collected.jsonl        ── 备份
   └─→ dashboard.html         ── 看板，通过 /api/snapshot、/api/ad-snapshot 读 SQLite
```

### 1.5 目录结构

```
Temu-backend-crawler/
├── manifest.json              # MV3 清单
├── background.js              # Service Worker：调度 + debugger 拦截 + 采集流程
├── content.js                 # Isolated World，极简（接收 REALTIME_DONE）
├── injected.js                # Main World 空壳占位（拦截已由 debugger 接管）
├── options.html / options.js  # 配置页
├── PROJECT.md                 # 本文档
├── PLAN.md                    # 串行采集实施计划
├── data.md                    # 流量字段映射需求
├── data1.md                   # 广告字段映射 + ads_detail 接口参考
├── list.md                    # 流量接口手动调用参考脚本
└── examples/
    ├── receiver_server.py     # 本地数据接收服务 + SQLite + 看板 API
    ├── dashboard.html         # 网页看板
    ├── collected.db           # SQLite 数据库（运行时生成）
    ├── collected.jsonl        # JSONL 备份（运行时生成）
    └── FIELDS.md              # 字段说明
```

---

## 二、技术介绍

### 2.1 技术栈

| 层 | 技术 |
|----|------|
| 浏览器扩展 | Chrome Extension Manifest V3，Service Worker |
| 接口拦截 | `chrome.debugger`（Chrome DevTools Protocol，CDP） |
| 页面交互 | CDP `Runtime.evaluate` 调用 React `onClick` |
| 数据存储 | SQLite（Python 标准库 `sqlite3`） |
| 接收服务 | Python `http.server.ThreadingHTTPServer`（零第三方依赖） |
| 看板 | 纯 HTML/CSS/JS，fetch API |

### 2.2 Manifest V3 关键配置

```json
{
  "permissions": ["storage", "tabs", "alarms", "cookies", "debugger"],
  "host_permissions": ["https://*.temu.com/*", "http://192.168.2.22:8000/*", "http://127.0.0.1:8000/*"],
  "background": { "service_worker": "background.js" },
  "content_scripts": [
    { "matches": ["https://*.temu.com/*"], "js": ["injected.js"], "run_at": "document_start", "world": "MAIN" },
    { "matches": ["https://*.temu.com/*"], "js": ["content.js"], "run_at": "document_start", "world": "ISOLATED" }
  ]
}
```

- `debugger` 权限：用于 CDP 层拦截响应（核心）
- `cookies` 权限：历史遗留（切店铺已弃用，但权限保留无害）
- `host_permissions` 含 `*.temu.com/*`：覆盖流量域 `agentseller-us.temu.com` 和广告域 `ads.temu.com`；含本地服务器 IP 用于回传

### 2.3 接口拦截：为什么用 chrome.debugger

**背景**：最初尝试用 `injected.js` 在 Main World 重写 `window.fetch` / `XMLHttpRequest`，但被 Temu 绕过：
- `XMLHttpRequest` 是不可重写的全局属性，`Object.defineProperty` 也无法覆盖
- Temu 的网络库在 `document_start` 前已缓存了原始引用

**最终方案**：用 `chrome.debugger`（CDP）在浏览器网络层拦截，页面无法绕过：

```js
async function attachDebugger(tabId) {
  await chrome.debugger.attach({ tabId }, '1.3');
  await chrome.debugger.sendCommand({ tabId }, 'Network.enable');
}

// CDP 事件
chrome.debugger.onEvent.addListener((source, method, params) => {
  if (method === 'Network.responseReceived') {
    // URL 命中目标接口 -> 记下 requestId
  } else if (method === 'Network.loadingFinished') {
    // 用 Network.getResponseBody 取响应 body
  }
});
```

CDP 在浏览器内核层抓响应，连 Temu 自己的反爬都拦不住。

### 2.4 两阶段串行采集

`background.js` 给采集流程引入 `phase` 概念：

| 阶段 | 接口 | 触发方式 | 采完判定 |
|------|------|---------|---------|
| flow（流量） | `/api/flow/analysis/list` | 打开页面自动发"近一日"，再切"实时" | 计数法：第 2 次命中 = 实时 |
| ads（广告） | `/api/v1/coconut/ad/ads_detail` | 点"商品推广" → 点"刷新" | 翻页：累计 ≥ total 或末页不足 10 条 |

**flow 阶段（计数法）**：
- 第 1 次命中 = 近一日数据 → 丢弃，并触发"切实时"
- 第 2 次命中 = 实时数据 → 回传（`done=true`）

**ads 阶段（翻页）**：
- 点刷新拿第 1 页 → 回传（`done=false`）
- 若 `累计 < total_goods_num` → 点"下一页" → 拿第 2 页 → 回传
- 直到末页 → `done=true`
- 所有页共用一个 `adsCapturedAt` 时间戳（便于看板聚合）

### 2.5 React onClick 模拟点击

页面是 React SPA，普通 `el.click()` 或 `dispatchEvent` 会被 `isTrusted` 检查拦截。解法：用 CDP `Runtime.evaluate` 直接调用 React 组件绑定的 `onClick` handler，并构造 `isTrusted: true` 的合成事件：

```js
chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
  expression: `(() => {
    const el = document.querySelector('[data-testid="beast-core-tab-itemLabel"]');  // "实时"tab
    let node = el;
    for (let i = 0; i < 6 && node; i++) {
      const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
      if (fk) {
        const props = node[fk];
        if (props && typeof props.onClick === 'function') {
          props.onClick({ isTrusted: true, nativeEvent: { isTrusted: true }, ... });
          return 'clicked';
        }
      }
      node = node.parentElement;
    }
  })()`
});
```

用于三处点击：
1. **切实时**（流量页）：`data-testid="beast-core-tab-itemLabel"` 文本"实时"
2. **点"商品推广"**（广告页）：文本"商品推广"的元素
3. **点"刷新"**（广告页）：文本"刷新"的元素
4. **点"下一页"**（广告翻页）：`data-testid="beast-core-pagination-next"`

### 2.6 前台 Tab

`chrome.tabs.create({ active: true })` **前台打开**（非后台）。原因：后台 tab 的 React 事件系统被节流，不发数据请求；只有前台 tab 才能正常触发接口请求。

### 2.7 Service Worker 健壮性

MV3 的 Service Worker 会被 Chrome 随时杀掉，需要保证状态可恢复：

- **状态持久化**：`enabled`、`currentIndex`、`activeTabId` 存 `chrome.storage.local`
- **心跳**：`chrome.alarms` 每分钟唤醒一次，调 `reconcile()` 对账
- **reconcile**：SW 重启后，若 storage 有 `activeTabId` 但内存无（说明 SW 死过），清理残留；否则继续调度
- **看门狗**：每个 tab 60s 超时未回传则强制关闭并跳过（防卡死）

### 2.8 debugger 残留清理

`chrome.debugger` attach 残留会导致 Chrome 不稳定甚至崩溃。防护：

```js
const attachedTabs = new Set();  // 记录所有 attach 的 tab

async function detachAllDebuggers() {  // 统一清理
  for (const tid of [...attachedTabs]) {
    try { await chrome.debugger.detach({ tabId: tid }); } catch (_) {}
  }
  attachedTabs.clear();
}

chrome.runtime.onInstalled.addListener(detachAllDebuggers);  // 扩展重载/更新
chrome.runtime.onSuspend.addListener(detachAllDebuggers);   // SW 休眠前
```

### 2.9 数据接收服务（receiver_server.py）

零依赖 Python 服务，承担三个角色：

1. **数据接收**：`POST /receive` 接收扩展回传，按 `capture.dataType` 分流：
   - `flow` → `insert_record()` 入 `collection` + `product_metric`
   - `ads` → `insert_ad_record()` 入 `ad_metric`（遍历 `result.ads_detail[]`，每个广告一行，`spend`/`transaction_cost` 从 `ad.summary.total.trans_val` 取，`parse_money` 去 `¥` 转浮点）
2. **SQLite 存储**：三张表（见下）
3. **看板 API**：`/api/shops`、`/api/snapshot`、`/api/ad-snapshot`，并直接服务 `dashboard.html`

监听 `0.0.0.0:8000`，局域网可访问；带 CORS 头（扩展 SW 的 fetch 跨域需要）。

#### SQLite 表结构

| 表 | 粒度 | 关键字段 |
|----|------|---------|
| `collection` | 一次采集 | mall_id, captured_at, shop_name, total |
| `product_metric` | 每个商品 | collection_id(FK), product_id, goods_name, 各流量/转化指标 + _link_relative, flow_limit_status, flow_grow_status, site_status |
| `ad_metric` | 每个广告 | mall_id, ad_id, goods_title, goods_image_url, roas_str, budget_str, transaction_cost_total, spend_total |

### 2.10 看板（dashboard.html）

纯前端，30 秒自动刷新 + 页面重新可见时刷新。

- **流量表格**（13 列）：商品（图+名+ID）、曝光/点击/点击率、支付订单/件数、点击/曝光订单转化率、流量限制、流量加速、售卖、站点、采集时间；每列数值下有环比（绿涨红跌）
- **广告表格**（6 列）：店铺/商品（图+名+广告ID）、目标 ROAS、推广日预算、每笔成交花费、总花费、采集时间
- **状态标签**：
  - `flowLimitStatus`：0=正常(绿) / 1=预测下滑(红) / 2=待关注(黄)
  - `flowGrowStatus`：0=未开启(灰) / 1=加速中(蓝)
  - `siteStatus`：0=未售(红) / 1=在售(绿)
- **动态状态统计**：图例显示当前数据各状态的商品数量
- **店铺切换**：下拉选某店铺或"全部店铺（各自最新）"

### 2.11 反爬应对总结

| 反爬手段 | 应对 |
|---------|------|
| `anti-content` 请求签名 | 不伪造请求，拦截页面自身响应，签名由页面 JS 生成 |
| XHR/fetch prototype hook 被绕过 | 改用 `chrome.debugger` CDP 层拦截 |
| `isTrusted` 点击检查 | CDP `Runtime.evaluate` 直调 React `onClick`，构造 `isTrusted:true` 事件 |
| 后台 tab 不发请求 | `active:true` 前台打开 |
| 切店铺破坏登录态 | 多 Profile 部署，每 Profile 一个店铺，不切 cookie |
| SW 被杀状态丢失 | storage 持久化 + alarms 心跳 + reconcile 对账 |

---

## 三、部署与使用

### 3.1 服务器端

```bash
# 在服务器机器（如 192.168.2.22）上
python examples/receiver_server.py
```

开放 8000 端口防火墙。看板地址：`http://192.168.2.22:8000/`

### 3.2 扩展端（每个 Profile）

1. 每个 Chrome Profile 登录一个账号的一个店铺
2. `chrome://extensions/` 开发者模式 → 加载已解压扩展程序 → 选项目目录
3. 打开扩展选项页：
   - 店铺队列：添加该 Profile 当前登录的店铺（填 mallId）
   - 数据接收地址：`http://192.168.2.22:8000/receive`（同机器可用 `127.0.0.1`）
   - 设置轮询间隔、长冷却
4. 打开"调度器"开关

### 3.3 mallId 获取

登录后访问 `agentseller-us.temu.com/main/flux-analysis`，F12 → Network → `userInfo` 接口 → 响应 `result.mallList[].mallId`。

### 3.4 注意事项

- 采集时 tab 会**前台弹出**（流量页 + 广告页各一次），属正常
- `chrome.debugger` 会在被采集 tab 顶部显示"正在调试"提示条，正常现象
- 广告页 `ads.temu.com` 需要单独登录过（同 Profile 登录一次即可）
- seller_temp 等会话 cookie 会过期，过期需重新登录该 Profile

---

## 四、已知限制

1. **前台打扰**：采集时 tab 弹到前台，多 Profile 同时跑会频繁弹窗
2. **单店铺模式**：一个 Profile 只能采一个店铺（切店铺问题未解，靠多 Profile 规避）
3. **会话过期**：seller_temp 等过期后该 Profile 采不到，需重新登录
4. **广告翻页依赖按钮**：若店铺广告少于 10 条无翻页，靠点"刷新"触发第 1 页
5. **配置页 shops 字段不一致**：DEFAULT_CONFIG 用 cookie 字段（历史遗留），options.js 用 uniqueId，实际流程都不读（单店铺模式只用 mallId）
