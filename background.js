/* ============================================================
 * background.js - Service Worker (Manifest V3)
 * 职责：
 *   1. URL 队列调度（轮询 + 随机间隔）
 *   2. Tab 生命周期管理（后台打开 + 超时强制关闭）
 *   3. 接收 content.js 转发的拦截数据 -> POST 回传 -> 关页 -> 调度下一个
 *   4. 心跳兜底：SW 被杀后由 chrome.alarms 唤醒并重新对账
 *
 * 说明：Service Worker 无 DOM 环境，不可使用 window/document；
 *      定时器使用 setTimeout（活跃期内有效）+ chrome.alarms（兜底唤醒）。
 * ============================================================ */

// ====== 默认配置 ======
const DEFAULT_CONFIG = {
  // 店铺队列：单店铺模式，每个 Profile 配置页只填当前登录的那一个店铺。
  // 切店铺已弃用（会破坏登录态），改用多 Profile 各采一个店铺。这里仅留示例。
  shops: [
    { name: '店铺1 (Ali Local)', mallId: '634418217808961' },
    { name: '店铺2 (PeaceLoveL)', mallId: '634418219584766' },
    { name: '店铺3 (NiceHeart)', mallId: '634418227131494' },
  ],
  pageUrl: 'https://agentseller-us.temu.com/main/flux-analysis', // 流量分析采集页
  collectAds: true, // 是否在采完流量后接着采广告(ads_detail)
  adsPageUrl: 'https://ads.temu.com/ad-list.html', // 广告列表页
  collectActivity: true, // 是否在采完广告后接着采活动报名记录(enroll/list)
  activityPageUrl: 'https://agentseller.temu.com/activity/marketing-activity/log', // 活动报名记录页
  collectEffective: true, // 采完活动后点"商品生效的活动"采生效活动(semiEffectiveProductList)
  collectProduct: true, // 是否在采完活动后接着采商品详情(product/skc/pageQuery)
  productPageUrl: 'https://agentseller.temu.com/goods/list', // 商品列表页（商品详情）
  intervalSec: 20, // 店铺间轮询间隔（秒），实际 ±25% 随机波动
  roundCooldownSec: 120, // 一轮所有店铺采完后的长冷却（秒），防风控；下一轮开始前等待
  backendApiUrl: 'http://127.0.0.1:8000/receive', // 数据接收接口
  enabled: false, // 调度器开关
};

const TAB_TIMEOUT_MS = 60_000; // 单个 Tab 看门狗超时：60s 未收到实时拦截即强制关闭（留时间给"点击实时"重试）
const HEARTBEAT_ALARM = 'tc-heartbeat';
const NEXT_ALARM = 'tc-next'; // 下一次采集的一次性 alarm（SW 挂起时浏览器也能按时唤醒）

// ====== 运行时内存状态（SW 重启后由 storage + reconcile 重建） ======
const runtime = {
  enabled: false,
  currentIndex: 0,
  activeTabId: null, // 当前等待拦截的 Tab
  activePhase: 'flow', // 当前采集阶段：'flow'(流量) | 'ads'(广告)
  activeShop: null, // 当前正在采集的店铺对象
  adsTotal: 0, // 当前店铺广告总数（total_goods_num）
  adsCollected: 0, // 当前店铺已采广告数（累计）
  adsCapturedAt: 0, // 本次广告采集的统一时间戳（所有页共用，便于看板聚合）
  activityCapturedAt: 0, // 本次活动采集时间戳
  activityTotal: 0, // 活动总数（total）
  activityCollected: 0, // 活动已采数（累计）
  effectiveCapturedAt: 0, // 本次生效活动采集时间戳
  effectiveTotal: 0, // 生效活动总数
  effectiveCollected: 0, // 生效活动已采数（累计）
  productCapturedAt: 0, // 本次商品详情采集时间戳
  productTotal: 0, // 商品总数（result.total）
  productCollected: 0, // 商品已采数（累计 pageItems 个数）
  tabTimer: null, // 看门狗 setTimeout
  nextTimer: null, // 下一轮调度 alarm 标志
  countdownTimer: null, // 倒计时日志 setInterval
  completingTabs: new Set(), // 正在执行完成流程的 Tab，防重入
  lastOfRound: false, // 上一轮最后一个店铺已采完，下次调度用长冷却
};

/* ---------------- 存储读写 ---------------- */
async function loadConfig() {
  const { config } = await chrome.storage.local.get('config');
  return { ...DEFAULT_CONFIG, ...(config || {}) };
}
async function saveConfig(patch) {
  const cur = await loadConfig();
  const next = { ...cur, ...patch };
  await chrome.storage.local.set({ config: next });
  return next;
}
async function loadState() {
  const { state } = await chrome.storage.local.get('state');
  return state || { currentIndex: 0, activeTabId: null };
}
async function saveState(patch) {
  const cur = await loadState();
  const next = { ...cur, ...patch };
  await chrome.storage.local.set({ state: next });
  return next;
}

/* ---------------- 随机间隔：base*0.75 ~ base*1.25（20s → 15~25s） ---------------- */
function randomIntervalMs(baseSec) {
  const base = Math.max(1, baseSec) * 1000;
  const low = base * 0.75;
  const high = base * 1.25;
  return Math.round(low + Math.random() * (high - low));
}

// 单店铺模式：每个 Profile 提前登录好一个店铺，扩展不切店铺 cookie，直接打开采集页即可。
// 多店铺轮询（同一 Profile 下多个店铺）已弃用，因为 Temu 切店铺需改多个会变 cookie 且易触发重登。

/* ---------------- 定时器清理 ---------------- */
function clearNextTimer() {
  if (runtime.nextTimer) {
    chrome.alarms.clear(NEXT_ALARM);
    runtime.nextTimer = null;
  }
  if (runtime.countdownTimer) {
    clearInterval(runtime.countdownTimer);
    runtime.countdownTimer = null;
  }
}

// 倒计时日志：每 10 分钟播报一次"距下一次采集还有 H:MM:SS"（SW 活跃期间生效）。
// 若剩余时间不足 10 分钟（短间隔），先播报一次再进入 10 分钟周期。
function startCountdown(delayMs) {
  if (runtime.countdownTimer) clearInterval(runtime.countdownTimer);
  const deadline = Date.now() + delayMs;
  const pad = (n) => String(n).padStart(2, '0');
  const logRemain = () => {
    const left = deadline - Date.now();
    if (left <= 0) {
      clearInterval(runtime.countdownTimer);
      runtime.countdownTimer = null;
      return;
    }
    const sec = Math.ceil(left / 1000);
    const hh = Math.floor(sec / 3600);
    const mm = Math.floor((sec % 3600) / 60);
    const ss = sec % 60;
    console.log(`[TC] 距下一次采集还有 ${hh}:${pad(mm)}:${pad(ss)}`);
  };
  if (delayMs < 10 * 60 * 1000) logRemain(); // 间隔不足 10 分钟：先播报一次
  runtime.countdownTimer = setInterval(logRemain, 10 * 60 * 1000);
}
function clearTabTimer() {
  if (runtime.tabTimer) {
    clearTimeout(runtime.tabTimer);
    runtime.tabTimer = null;
  }
}

// 翻页踩点时重置看门狗（滑动窗口）：只要还在持续采到数据，就不杀 tab；
// 仅在 60s 内完全无任何目标接口响应时才超时关闭。
function kickWatchdog(tabId) {
  clearTabTimer();
  if (runtime.activeTabId === tabId) {
    runtime.tabTimer = setTimeout(() => onTabTimeout(tabId), TAB_TIMEOUT_MS);
  }
}

/* ---------------- 调度主循环 ---------------- */
async function scheduleNext() {
  clearNextTimer();
  const config = await loadConfig();
  if (!runtime.enabled || !config.shops || config.shops.length === 0) return;
  // 精确间隔（不随机），每次采完一次后等待 intervalSec 秒
  runtime.lastOfRound = false;
  const delay = Math.max(1, config.intervalSec || 60) * 1000;
  const nextAt = new Date(Date.now() + delay);
  const pad = (n) => String(n).padStart(2, '0');
  console.log(`[TC] 下一次采集将在 ${delay}ms 后开始（约 ${pad(nextAt.getHours())}:${pad(nextAt.getMinutes())}:${pad(nextAt.getSeconds())}，共 ${config.shops.length} 店）`);
  startCountdown(delay);
  // 用一次性 alarm 而不是 setTimeout：SW 空闲挂起（Inactive）后 setTimeout 不保证触发，
  // alarm 由浏览器调度，挂起也能按时唤醒。
  chrome.alarms.create(NEXT_ALARM, { when: Date.now() + delay });
  runtime.nextTimer = true;
}

async function processNextUrl() {
  runtime.nextTimer = null;
  try {
    const config = await loadConfig();
    if (!runtime.enabled || !config.shops || config.shops.length === 0) return;

    // 轮询取下一个店铺（round-robin）
    const idx = runtime.currentIndex % config.shops.length;
    const shop = config.shops[idx];
    const isLastOfRound = idx === config.shops.length - 1;
    runtime.currentIndex = (idx + 1) % config.shops.length;
    runtime.lastOfRound = isLastOfRound; // 标记是否采到了本轮最后一个店铺
    await saveState({ currentIndex: runtime.currentIndex, activeTabId: null });

    // 1) 取店铺（单店铺模式下只有一个；多店铺则 round-robin 轮询）
    console.log(`[TC] 采集 [${idx + 1}/${config.shops.length}] ${shop.name || ''} mallId=${shop.mallId}`);

    // 2) 打开采集页（前台：后台 tab React 不发数据请求）
    const url = config.pageUrl;
    console.log(`[TC] 打开采集页(前台): ${url}`);
    const tab = await chrome.tabs.create({ url, active: true });
    runtime.activeTabId = tab.id;
    await saveState({ activeTabId: tab.id });
    // 3) 附加 chrome.debugger 拦截响应
    try {
      await attachDebugger(tab.id);
    } catch (e) {
      console.error('[TC] 附加 debugger 失败', e && e.message);
    }

    // 4) 看门狗：超时未收到拦截通知 -> 强制关闭并跳过
    clearTabTimer();
    runtime.tabTimer = setTimeout(() => onTabTimeout(tab.id), TAB_TIMEOUT_MS);
  } catch (e) {
    console.error('[TC] processNextUrl 异常', e);
    runtime.activeTabId = null;
    await saveState({ activeTabId: null });
    scheduleNext(); // 出错也推进，避免队列卡死
  }
}

async function onTabTimeout(tabId) {
  runtime.tabTimer = null;
  if (runtime.activeTabId !== tabId) return; // 已被完成流程接管
  console.warn(`[TC] Tab ${tabId} 超时未回传，强制关闭并跳过`);
  await safeCloseTab(tabId);
  if (runtime.activeTabId === tabId) {
    runtime.activeTabId = null;
    await saveState({ activeTabId: null });
  }
  scheduleNext();
}

async function safeCloseTab(tabId) {
  // 关页前先分离 debugger，避免遗留附加状态
  await detachDebugger(tabId);
  tabCaptureIndex.delete(tabId);
  try {
    await chrome.tabs.remove(tabId);
  } catch (_) {
    // 可能已被关闭，忽略
  }
}

/* ============================================================
 * chrome.debugger 拦截（CDP 层，页面无法绕过）
 * ------------------------------------------------------------
 * XHR/fetch 的 prototype/构造函数 hook 均被 Temu 绕过
 * （window.XMLHttpRequest 不可重写）。改用 chrome.debugger 附加目标 tab，
 * 通过 Network.responseReceived + Network.getResponseBody 直接读响应 body。
 *
 * 流程：
 *   1) 打开 tab 后 attachDebugger(tabId)
 *   2) CDP 收到 Network.responseReceived，URL 命中目标接口则记下 requestId；
 *      收到 Network.loadingFinished 后取 body
 *   3) 取到 body -> 视为一次命中，走 handleCapturePayload（计数法）：
 *      第 1 次=近一日（通知 content.js 点"实时"），第 2 次=实时（回传+关页）
 * ============================================================ */
const TARGET_API = '/api/flow/analysis/list'; // 流量分析接口
const TARGET_AD_API = '/api/v1/coconut/ad/ads_detail'; // 广告详情接口
const ADS_PAGE_URL = 'https://ads.temu.com/ad-list.html'; // 广告列表页
const TARGET_ACTIVITY_API = '/api/kiana/gamblers/marketing/enroll/list'; // 活动报名记录接口
const TARGET_EFFECTIVE_API = '/api/kiana/gamblers/marketing/enroll/semiEffectiveProductList'; // 商品生效的活动接口
const ACTIVITY_PAGE_URL = 'https://agentseller.temu.com/activity/marketing-activity/log'; // 活动报名记录页
const TARGET_PRODUCT_API = '/visage-agent-seller/product/skc/pageQuery'; // 商品详情接口
const PRODUCT_PAGE_URL = 'https://agentseller.temu.com/goods/list'; // 商品列表页
const pendingBodies = new Map(); // requestId -> {tabId, url, status, method}
const tabCaptureIndex = new Map(); // tabId -> 命中次序

// 等待 tab 跳转到 flux-analysis 并加载完成（认证 URL 会先跳转，跳转完成才能 attach）
function waitTabReady(tabId) {
  return new Promise((resolve) => {
    const startUrl = (config = null) => {};
    let done = false;
    const finish = (ok) => { if (done) return; done = true; chrome.tabs.onUpdated.removeListener(w); resolve(ok); };
    const w = (tid, info, tinfo) => {
      if (tid !== tabId) return;
      const u = info.url || tinfo.url || '';
      // 跳到 flux-analysis 且加载完成
      if (u.includes('flux-analysis') && info.status === 'complete') {
        console.log(`[TC][debugger] tab ${tabId} 已就绪 (${u})，准备 attach`);
        finish(true);
      }
    };
    chrome.tabs.onUpdated.addListener(w);
    // 兜底：15s 内没就绪也返回（看门狗会处理超时）
    setTimeout(() => finish(false), 15000);
  });
}

// 记录所有已 attach 的 tab，用于扩展禁用/重载时统一清理，避免 debugger 残留导致 Chrome 崩溃
const attachedTabs = new Set();

async function attachDebugger(tabId) {
  await chrome.debugger.attach({ tabId }, '1.3');
  await chrome.debugger.sendCommand({ tabId }, 'Network.enable');
  attachedTabs.add(tabId);
  console.log(`[TC][debugger] 已附加 tab=${tabId}`);
}

async function detachDebugger(tabId) {
  try {
    await chrome.debugger.detach({ tabId });
  } catch (_) {}
  attachedTabs.delete(tabId);
}

// 清理所有 attach 的 debugger（扩展禁用/重载/SW 休眠前调用，防止残留崩溃）
async function detachAllDebuggers() {
  const ids = [...attachedTabs];
  attachedTabs.clear();
  for (const tid of ids) {
    try { await chrome.debugger.detach({ tabId: tid }); } catch (_) {}
  }
  if (ids.length) console.log(`[TC][debugger] 清理 ${ids.length} 个残留 attach`);
}


// 递归收集所有含 enrollId / enroll_id 字段的对象（用于解析结构不固定的生效活动响应）
function collectEnrollItems(node, out) {
  if (Array.isArray(node)) {
    for (const item of node) collectEnrollItems(item, out);
    return;
  }
  if (node && typeof node === 'object') {
    if (node.enrollId !== undefined || node.enroll_id !== undefined) {
      out.push(node);
      return; // 找到了就直接取该项，不深入嵌套（同一条目的 skuList 等子结构不再重复收集）
    }
    for (const k of Object.keys(node)) collectEnrollItems(node[k], out);
  }
}

// 查"下一页"按钮状态：enabled=可翻页 / disabled=禁用 / absent=不存在（都是末页）
async function getNextPageState(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        // 取最后一个可见的"下一页"按钮（弹层和列表底部分页器同 data-testid 时，取弹层那个）
        const all = [...document.querySelectorAll('[data-testid="beast-core-pagination-next"]')].filter(n => n.offsetParent !== null);
        const next = all.length ? all[all.length - 1] : document.querySelector('[data-testid="beast-core-pagination-next"]');
        if (!next) return 'absent';
        const cls = (next.className || '') + ' ' + (next.getAttribute('class') || '');
        if (next.getAttribute('aria-disabled') === 'true' || next.hasAttribute('disabled') || /disabled/i.test(cls)) return 'disabled';
        return 'enabled';
      })()`,
      returnByValue: true,
    });
    return (res && res.result && res.result.value) || 'absent';
  } catch (e) { return 'absent'; }
}

// 处理一次命中（计数法：第 2 次=实时才回传）
async function handleCapturePayload(tabId, info) {
  // ---- 商品详情接口(product)：翻页采集，采完所有页才 done ----
  if (info.apiType === 'product') {
    let parsed = info.body;
    try { parsed = JSON.parse(info.body); } catch (_) {}
    const result = (parsed && parsed.result) || {};
    const items = result.pageItems || [];
    const total = result.total || 0;
    if (total) runtime.productTotal = total;
    // 同一页被点击多次触发重复请求（查询按钮可能发两次相同请求）：累计已超过总数时忽略，避免重复入库
    if (runtime.productTotal > 0 && runtime.productCollected + items.length > runtime.productTotal && items.length >= runtime.productTotal && runtime.productTotal <= 100) {
      console.log(`[TC][product] 忽略重复 pageQuery（累计将超总数 ${runtime.productTotal}）`);
      return;
    }
    runtime.productCollected += items.length;
    console.log(`[TC][debugger] 命中 pageQuery tab=${tabId} 本页${items.length}条 累计${runtime.productCollected}/${runtime.productTotal}`);

    // 回传这一页（done=false，不关页）。ts 用统一时间戳
    const payload = {
      type: 'debugger',
      dataType: 'product',
      url: info.url,
      method: info.method || 'POST',
      status: info.status,
      body: parsed,
      done: false,
      ts: runtime.productCapturedAt || Date.now(),
    };
    await handleCapturedData(payload, { tab: { id: tabId, url: '' } });

    // 判断是否采完：以"下一页"按钮状态为准（disabled/absent=末页），条数只是参考
    await new Promise((r) => setTimeout(r, 800)); // 等 DOM 更新
    const nextState = await getNextPageState(tabId);
    const isLastPage = nextState === 'disabled' || nextState === 'absent';
    if (isLastPage) {
      console.log(`[TC][product] 商品详情采集完成（累计${runtime.productCollected}/${runtime.productTotal}），触发 done`);
      await handleCapturedData({ dataType: 'product', done: true, ts: runtime.productCapturedAt || Date.now() }, { tab: { id: tabId, url: '' } });
    } else {
      // 还有下一页，点"下一页"继续采
      kickWatchdog(tabId);
      await new Promise((r) => setTimeout(r, 2000));
      await clickNextPage(tabId);
    }
    return;
  }

  // ---- 活动接口(activity)：翻页采集，采完所有页才 done ----
  if (info.apiType === 'activity') {
    if (runtime.activePhase !== 'activity') {
      // effective 阶段打开同一活动页时页面会默认发 enroll/list，忽略避免重复采
      console.log(`[TC][activity] 忽略非活动阶段命中（当前 ${runtime.activePhase}）`);
      return;
    }
    let parsed = info.body;
    try { parsed = JSON.parse(info.body); } catch (_) {}
    const result = (parsed && parsed.result) || {};
    const list = result.list || [];
    const total = result.total || 0;
    if (total) runtime.activityTotal = total;
    runtime.activityCollected += list.length;
    console.log(`[TC][debugger] 命中 enroll/list tab=${tabId} 本页${list.length}条 累计${runtime.activityCollected}/${runtime.activityTotal}`);

    // 回传这一页（done=false，不关页）。ts 用统一时间戳
    const payload = {
      type: 'debugger',
      dataType: 'activity',
      url: info.url,
      method: info.method || 'POST',
      status: info.status,
      body: parsed,
      done: false,
      ts: runtime.activityCapturedAt || Date.now(),
    };
    await handleCapturedData(payload, { tab: { id: tabId, url: '' } });

    // 判断是否采完：以"下一页"按钮状态为准（disabled/absent=末页）
    await new Promise((r) => setTimeout(r, 800)); // 等 DOM 更新
    const nextState = await getNextPageState(tabId);
    const isLastPage = nextState === 'disabled' || nextState === 'absent';
    if (isLastPage) {
      console.log(`[TC][activity] 活动采集完成（累计${runtime.activityCollected}/${runtime.activityTotal}），触发 done`);
      await handleCapturedData({ dataType: 'activity', done: true, ts: runtime.activityCapturedAt || Date.now() }, { tab: { id: tabId, url: '' } });
    } else {
      // 还有下一页，点"下一页"继续采
      kickWatchdog(tabId);
      await new Promise((r) => setTimeout(r, 2000));
      await clickNextPage(tabId);
    }
    return;
  }

  // ---- 生效活动接口(effective)：翻页采集 enrollId 列表，采完所有页才 done ----
  if (info.apiType === 'effective') {
    if (runtime.activePhase !== 'effective') {
      console.log(`[TC][effective] 忽略非生效活动阶段命中（当前 ${runtime.activePhase}）`);
      return;
    }
    let parsed = info.body;
    try { parsed = JSON.parse(info.body); } catch (_) {}
    const result = (parsed && parsed.result) || {};
    // 响应结构：result.effectiveProductList[] = 每个商品含 effectiveActivityList[](带 enrollId + 申报价)
    const items = result.effectiveProductList || [];
    const total = result.total || 0;
    if (total) runtime.effectiveTotal = total;
    // 同页重复命中（点击方式注入多次触发相同请求）时忽略，避免重复入库
    if (runtime.effectiveTotal > 0 && runtime.effectiveCollected + items.length > runtime.effectiveTotal && items.length >= runtime.effectiveTotal && runtime.effectiveTotal <= 100) {
      console.log(`[TC][effective] 忽略重复 semiEffectiveProductList（累计将超总数 ${runtime.effectiveTotal}）`);
      return;
    }
    runtime.effectiveCollected += items.length;
    console.log(`[TC][debugger] 命中 semiEffectiveProductList tab=${tabId} 本页${items.length}商品 累计${runtime.effectiveCollected}/${runtime.effectiveTotal}`);

    // 回传这一页（done=false，不关页）。ts 用统一时间戳。body 含 effectiveProductList，receiver 按商品×活动入库
    const payload = {
      type: 'debugger',
      dataType: 'effective',
      url: info.url,
      method: info.method || 'POST',
      status: info.status,
      body: parsed,
      done: false,
      ts: runtime.effectiveCapturedAt || Date.now(),
    };
    await handleCapturedData(payload, { tab: { id: tabId, url: '' } });

    // 解析不到任何商品（响应结构未知/字段名变了）：不 done，等下次点击重试
    if (items.length === 0) {
      console.warn(`[TC][effective] 响应里未找到 effectiveProductList，不触发 done（等重试点击）`);
      return;
    }
    // 判断是否采完：累计 >= 总数（末页）。和活动/广告一致，不依赖弹层分页按钮 DOM
    const isLastPage = (runtime.effectiveTotal > 0 && runtime.effectiveCollected >= runtime.effectiveTotal) || items.length < 10;
    if (isLastPage) {
      console.log(`[TC][effective] 生效活动采集完成（累计${runtime.effectiveCollected}/${runtime.effectiveTotal}），触发 done`);
      await handleCapturedData({ dataType: 'effective', done: true, ts: runtime.effectiveCapturedAt || Date.now() }, { tab: { id: tabId, url: '' } });
    } else {
      // 还有下一页，点"下一页"继续采（和活动共用 clickNextPage）
      kickWatchdog(tabId);
      await new Promise((r) => setTimeout(r, 2000));
      await clickNextPage(tabId);
    }
    return;
  }

  // ---- 广告接口(ads)：翻页采集，采完所有页才 done ----
  if (info.apiType === 'ads') {
    let parsed = info.body;
    try { parsed = JSON.parse(info.body); } catch (_) {}
    const result = (parsed && parsed.result) || {};
    const adsList = result.ads_detail || [];
    const total = result.total_goods_num || 0;
    if (total) runtime.adsTotal = total;
    runtime.adsCollected += adsList.length;
    console.log(`[TC][debugger] 命中 ads_detail tab=${tabId} 本页${adsList.length}条 累计${runtime.adsCollected}/${runtime.adsTotal}`);

    // 回传这一页（done=false，不关页）。ts 用本次采集统一时间戳，所有页相同
    const payload = {
      type: 'debugger',
      dataType: 'ads',
      url: info.url,
      method: info.method || 'POST',
      status: info.status,
      body: parsed,
      done: false,
      ts: runtime.adsCapturedAt || Date.now(),
    };
    await handleCapturedData(payload, { tab: { id: tabId, url: '' } });

    // 判断是否采完：以"下一页"按钮状态为准（disabled/absent=末页），条数只是参考
    await new Promise((r) => setTimeout(r, 800)); // 等 DOM 更新
    const nextState = await getNextPageState(tabId);
    const isLastPage = nextState === 'disabled' || nextState === 'absent';
    if (isLastPage) {
      console.log(`[TC][ads] 广告采集完成（累计${runtime.adsCollected}/${runtime.adsTotal}），触发 done`);
      await handleCapturedData({ dataType: 'ads', done: true, ts: Date.now() }, { tab: { id: tabId, url: '' } });
    } else {
      // 还有下一页，点"下一页"继续采
      kickWatchdog(tabId);
      await new Promise((r) => setTimeout(r, 2000));
      await clickNextPage(tabId);
    }
    return;
  }

  // ---- 流量接口(flow)：计数法，第1次近一日(切实时)，第2次实时(回传) ----
  let idx = tabCaptureIndex.get(tabId) || 0;
  idx += 1;
  tabCaptureIndex.set(tabId, idx);
  const isRealtime = idx === 2;
  console.log(`[TC][debugger] 命中 #${idx} tab=${tabId} ${info.url} -> ${isRealtime ? '实时(采集)' : '近一日(触发点实时)'}`);

  if (idx === 1) {
    // 近一日：前台已打开。确保 tab 在前台（effect 才会跑），等页面稳定后调 onClick 切实时。
    try { await chrome.tabs.update(tabId, { active: true }); } catch (_) {}
    await new Promise((r) => setTimeout(r, 1500));
    // 近一日：遍历页面上所有"实时"tab 的 React onClick，逐个调用，看哪个触发 list 请求。
    // 不靠坐标。onClick 调用时构造 isTrusted=true 的合成 event 以绕过反爬检查。
    try {
      const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
        expression: `(() => {
          const labels = document.querySelectorAll('[data-testid="beast-core-tab-itemLabel"]');
          const results = [];
          for (const el of labels) {
            if ((el.textContent||'').trim() !== '实时') continue;
            // 找该 label 向上最多 6 层、带 onClick 的 React props
            let node = el, called = false;
            for (let i = 0; i < 6 && node && !called; i++) {
              const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
              if (fk) {
                const props = node[fk];
                if (props && typeof props.onClick === 'function') {
                  try {
                    // 构造尽量接近真实的事件对象
                    const ev = { 
                      isTrusted: true, nativeEvent: { isTrusted: true },
                      currentTarget: node, target: node,
                      preventDefault(){}, stopPropagation(){}, stopImmediatePropagation(){}
                    };
                    props.onClick(ev);
                    called = true;
                    results.push('called-on:' + (node.getAttribute('data-testid') || node.tagName));
                  } catch(e) { results.push('err:'+e.message); }
                }
              }
              node = node.parentElement;
            }
            if (!called) results.push('no-onClick');
          }
          return JSON.stringify(results);
        })()`,
        returnByValue: true,
      });
      const results = JSON.parse((res && res.result && res.result.value) || '[]');
      console.log(`[TC][debugger] 遍历调用所有"实时"onClick: ${JSON.stringify(results)}`);
    } catch (e) {
      console.warn(`[TC][debugger] 调用 onClick 失败`, e && e.message);
    }
    return; // 近一日不回传
  }

  // 实时数据：构造 payload，直接走回传流程
  let parsed = info.body;
  try {
    parsed = JSON.parse(info.body);
  } catch (_) {}
  const payload = {
    type: 'debugger',
    dataType: 'flow',
    url: info.url,
    method: info.method || 'POST',
    status: info.status,
    body: parsed,
    captureIndex: idx,
    done: true,
    ts: Date.now(),
  };
  // 通知 content.js 实时已采集，停止重试点击
  try { chrome.tabs.sendMessage(info.tabId, { type: 'REALTIME_DONE' }); } catch (_) {}
  await handleCapturedData(payload, { tab: { id: tabId, url: '' } });
}

// CDP 事件分发
chrome.debugger.onEvent.addListener(async (source, method, params) => {
  const tabId = source && source.tabId;
  if (tabId == null) return;
  try {
    if (method === 'Network.responseReceived') {
      const url = (params.response && params.response.url) || '';
      const apiType = url.includes(TARGET_API) ? 'flow'
        : (url.includes(TARGET_AD_API) ? 'ads'
        : (url.includes(TARGET_ACTIVITY_API) ? 'activity'
        : (url.includes(TARGET_EFFECTIVE_API) ? 'effective'
        : (url.includes(TARGET_PRODUCT_API) ? 'product' : null))));
      if (apiType) {
        if (apiType === 'product') {
          let isInSale = false;
          try {
            const pd = await chrome.debugger.sendCommand(
              { tabId },
              'Network.getRequestPostData',
              { requestId: params.requestId }
            );
            const body = (pd && pd.postData) || '';
            let json = null;
            try { json = JSON.parse(body); } catch (_) {}
            isInSale = (json && json.skcTopStatus) === 100;
          } catch (e) {
            console.warn('[TC][debugger] product 请求体校验失败', e && e.message);
          }
          if (!isInSale) {
            console.log('[TC][product] 忽略非置顶请求（非 skcTopStatus:100）', url);
            return;
          }
        }
        pendingBodies.set(params.requestId, {
          tabId,
          url,
          apiType, // 'flow' / 'ads' / 'activity' / 'product'
          status: params.response.status,
          method: params.response.requestMethod,
        });
      }
    } else if (method === 'Network.loadingFinished') {
      const reqId = params.requestId;
      const info = pendingBodies.get(reqId);
      if (info) {
        pendingBodies.delete(reqId);
        let bodyText = null;
        try {
          const res = await chrome.debugger.sendCommand(
            { tabId: info.tabId },
            'Network.getResponseBody',
            { requestId: reqId }
          );
          bodyText = res && res.body;
        } catch (e) {
          console.warn(`[TC][debugger] 取 body 失败`, e && e.message);
        }
        if (bodyText != null) {
          await handleCapturePayload(info.tabId, { ...info, body: bodyText });
        }
      }
    }
  } catch (e) {
    console.warn('[TC][debugger] onEvent 异常', e && e.message);
  }
});

chrome.debugger.onDetach.addListener((source) => {
  const tabId = source && source.tabId;
  if (tabId != null) tabCaptureIndex.delete(tabId);
  console.log(`[TC][debugger] 已分离 tab=${tabId}`);
});

/* ---------------- 拦截数据处理：回传 + 关页 + 调度下一个 ---------------- */
async function handleCapturedData(payload, sender) {
  const tabId = sender.tab && sender.tab.id;
  if (tabId == null) return;
  const config = await loadConfig();
  // 当前正在采集的店铺（用于回传标识）
  const shops = config.shops || [];
  const prevIdx = (runtime.currentIndex - 1 + shops.length) % shops.length;
  const currentShop = shops.length ? shops[prevIdx] : null;
  console.log(
    `[TC] 收到拦截 tab=${tabId} url=${payload && payload.url} done=${payload && payload.done}`
  );

  // 回传到本地/远程数据接收接口
  let ok = false;
  try {
    const resp = await fetch(config.backendApiUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        capturedAt: (payload && payload.ts) || Date.now(),
        sourceTabId: tabId,
        sourceUrl: sender.tab && sender.tab.url,
        shop: currentShop ? { name: currentShop.name, mallId: currentShop.mallId } : null,
        capture: payload, // 拦截到的完整数据
      }),
    });
    ok = resp.ok;
    console.log(`[TC] 回传 status=${resp.status} ok=${ok}`);
  } catch (e) {
    console.error('[TC] 回传失败', e);
  }

  // 仅当数据标记 done 且为当前活动 Tab 时，进入完成流程
  if (
    payload &&
    payload.done &&
    runtime.activeTabId === tabId &&
    !runtime.completingTabs.has(tabId)
  ) {
    runtime.completingTabs.add(tabId);
    clearTabTimer();
    const dataType = payload.dataType || 'flow';

    if (dataType === 'flow' && config.collectAds !== false) {
      // 流量采完：停顿 2s 方便观察，再关 flow tab 进入 ads 阶段
      console.log(`[TC] 流量阶段完成，停顿 2s 后进入广告阶段`);
      await new Promise((r) => setTimeout(r, 2000));
      await safeCloseTab(tabId);
      if (runtime.activeTabId === tabId) {
        runtime.activeTabId = null;
        await saveState({ activeTabId: null });
      }
      runtime.completingTabs.delete(tabId);
      await startAdsPhase(currentShop);
    } else if (dataType === 'ads' && config.collectActivity !== false) {
      // 广告采完：停顿 2s 方便观察，再关 ads tab 进入 activity 阶段
      console.log(`[TC] 广告阶段完成，停顿 2s 后进入活动阶段`);
      await new Promise((r) => setTimeout(r, 2000));
      await safeCloseTab(tabId);
      if (runtime.activeTabId === tabId) {
        runtime.activeTabId = null;
        await saveState({ activeTabId: null });
      }
      runtime.completingTabs.delete(tabId);
      await startActivityPhase(currentShop);
    } else if (dataType === 'activity' && config.collectEffective !== false) {
      // 活动采完：直接在同一 tab 上进入生效活动阶段（活动报名和商品生效活动在同一界面，不关页）
      console.log(`[TC] 活动阶段完成，停顿 2s 后进入生效活动阶段（复用同一 tab）`);
      runtime.completingTabs.delete(tabId);
      await startEffectivePhase(currentShop, tabId);
    } else if (dataType === 'effective' && config.collectProduct !== false) {
      // 生效活动采完：停顿 2s 方便观察，再关 effective tab 进入 product 阶段
      console.log(`[TC] 生效活动阶段完成，停顿 2s 后进入商品详情阶段`);
      await new Promise((r) => setTimeout(r, 2000));
      await safeCloseTab(tabId);
      if (runtime.activeTabId === tabId) {
        runtime.activeTabId = null;
        await saveState({ activeTabId: null });
      }
      runtime.completingTabs.delete(tabId);
      await startProductPhase(currentShop);
    } else if (dataType === 'activity' && config.collectProduct !== false) {
      // 活动采完（未开启生效活动）：停顿 2s 方便观察，再关 activity tab 进入 product 阶段
      console.log(`[TC] 活动阶段完成，停顿 2s 后进入商品详情阶段`);
      await new Promise((r) => setTimeout(r, 2000));
      await safeCloseTab(tabId);
      if (runtime.activeTabId === tabId) {
        runtime.activeTabId = null;
        await saveState({ activeTabId: null });
      }
      runtime.completingTabs.delete(tabId);
      await startProductPhase(currentShop);
    } else {
      // product 采完（或未开启后续阶段）：停顿 2s 方便观察，再关页调度下一个店铺
      console.log(`[TC] 商品详情阶段完成，停顿 2s 后关闭`);
      await new Promise((r) => setTimeout(r, 2000));
      await safeCloseTab(tabId);
      if (runtime.activeTabId === tabId) {
        runtime.activeTabId = null;
        await saveState({ activeTabId: null });
      }
      runtime.completingTabs.delete(tabId);
      scheduleNext();
    }
  }
}

/* ---------------- 广告阶段：开 ads 页 + 点"商品推广" + 拦截 ads_detail ---------------- */
async function startAdsPhase(shop) {
  runtime.activePhase = 'ads';
  runtime.activeShop = shop;
  runtime.adsTotal = 0; // 重置广告采集计数
  runtime.adsCollected = 0;
  runtime.adsCapturedAt = Date.now(); // 本次采集统一时间戳（所有页共用）
  const url = ADS_PAGE_URL;
  console.log(`[TC][ads] 打开广告页(前台): ${url}`);
  try {
    const tab = await chrome.tabs.create({ url, active: true });
    runtime.activeTabId = tab.id;
    await saveState({ activeTabId: tab.id });
    await attachDebugger(tab.id);
    // 等页面加载完成，然后点"商品推广"进列表，再点刷新按钮触发 ads_detail
    waitAdsTabReady(tab.id).then(async (ok) => {
      if (!ok) { console.warn(`[TC][ads] 页面未就绪，跳过点击`); return; }
      await new Promise((r) => setTimeout(r, 2000)); // 等渲染稳定
      // 1) 点"商品推广"进入商品推广列表
      await clickPromoteTab(tab.id);
      // 2) 轮询等"刷新"按钮出现（列表加载完才有），最多 20s
      await waitForRefreshButton(tab.id, 20000);
      // 3) 点刷新后监控是否命中 ads_detail，没命中则重试（最多 4 次）
      for (let i = 0; i < 4; i++) {
        const before = runtime.adsCollected;
        await clickRefreshButton(tab.id);
        await new Promise((r) => setTimeout(r, 8000)); // 等 8s 看是否命中
        if (runtime.adsCollected > before) { console.log(`[TC][ads] 刷新已触发 ads_detail`); break; }
        console.warn(`[TC][ads] 刷新未触发 ads_detail，重试 ${i+2}/4`);
      }
    });
    // 看门狗
    clearTabTimer();
    runtime.tabTimer = setTimeout(() => onTabTimeout(tab.id), TAB_TIMEOUT_MS);
  } catch (e) {
    console.error('[TC][ads] startAdsPhase 异常', e && e.message);
    runtime.activeTabId = null;
    runtime.activePhase = 'flow';
    scheduleNext();
  }
}

// 等广告 tab 加载完成
function waitAdsTabReady(tabId) {
  return new Promise((resolve) => {
    let done = false;
    const finish = (ok) => { if (done) return; done = true; chrome.tabs.onUpdated.removeListener(w); resolve(ok); };
    const w = (tid, info) => {
      if (tid !== tabId) return;
      if (info.status === 'complete') {
        console.log(`[TC][ads] 广告页加载完成，准备点击`);
        finish(true);
      }
    };
    chrome.tabs.onUpdated.addListener(w);
    setTimeout(() => finish(false), 20000);
  });
}

// 点"商品推广"导航项，进入商品推广列表（才会显示数据和翻页按钮）
async function clickPromoteTab(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        const all = document.querySelectorAll('div, span, a, button, li');
        for (const el of all) {
          const t = (el.textContent||'').trim();
          if (t === '商品推广' || (t.length < 20 && t.includes('商品推广'))) {
            let node = el;
            for (let i = 0; i < 6 && node; i++) {
              const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
              if (fk) {
                const props = node[fk];
                if (props && typeof props.onClick === 'function') {
                  try {
                    props.onClick({ isTrusted: true, nativeEvent: { isTrusted: true }, currentTarget: node, target: node, preventDefault(){}, stopPropagation(){} });
                    return 'clicked:' + (node.className || '').slice(0, 30);
                  } catch(e) { return 'err:' + e.message; }
                }
              }
              node = node.parentElement;
            }
            el.click();
            return 'native-click:' + (el.className || '').slice(0, 30);
          }
        }
        return 'notfound';
      })()`,
      returnByValue: true,
    });
    const r = (res && res.result && res.result.value) || 'no-result';
    console.log(`[TC][ads] 点击"商品推广"结果: ${r}`);
  } catch (e) {
    console.warn(`[TC][ads] 点击"商品推广"失败`, e && e.message);
  }
}

// 点"下一页"翻页按钮触发 ads_detail 请求
// ads 页默认第1页不走 ads_detail 接口，翻页才发。点下一页拿第2页数据。
async function clickNextPage(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        // 找"下一页"按钮：取最后一个可见的（弹层和列表底部分页器同 data-testid 时，querySelector 会误取被遮挡的那个；弹层后渲染在 DOM 末尾）
        const all = [...document.querySelectorAll('[data-testid="beast-core-pagination-next"]')].filter(n => n.offsetParent !== null);
        const next = all.length ? all[all.length - 1] : document.querySelector('[data-testid="beast-core-pagination-next"]');
        if (!next) return 'notfound';
        // 找带 onClick 的祖先（React 把 handler 挂在 li 或其父）
        let node = next;
        for (let i = 0; i < 6 && node; i++) {
          const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
          if (fk) {
            const props = node[fk];
            if (props && typeof props.onClick === 'function') {
              try {
                props.onClick({ isTrusted: true, nativeEvent: { isTrusted: true }, currentTarget: node, target: node, preventDefault(){}, stopPropagation(){} });
                return 'clicked:' + (node.getAttribute('data-testid') || node.className || '').slice(0, 30);
              } catch(e) { return 'err:' + e.message; }
            }
          }
          node = node.parentElement;
        }
        // 兜底原生 click
        next.click();
        return 'native-click:' + (next.className || '').slice(0, 30);
      })()`,
      returnByValue: true,
    });
    const r = (res && res.result && res.result.value) || 'no-result';
    console.log(`[TC][ads] 点击"下一页"结果: ${r}`);
  } catch (e) {
    console.warn(`[TC][ads] 点击"下一页"失败`, e && e.message);
  }
}

// 点"刷新"按钮触发 ads_detail 请求（刷新会发 ads_detail，不管有没有第二页）
// 轮询等"刷新"按钮出现（点商品推广后列表加载完才有）
async function waitForRefreshButton(tabId, timeoutMs) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
        expression: `(() => {
          const all = document.querySelectorAll('span, div, button, a, li');
          for (const el of all) {
            const t = (el.textContent||'').trim();
            if (t === '刷新' || (t.length < 10 && t.includes('刷新'))) return true;
          }
          return false;
        })()`,
        returnByValue: true,
      });
      if (res && res.result && res.result.value) { console.log(`[TC][ads] 刷新按钮已出现`); return true; }
    } catch (_) {}
    await new Promise((r) => setTimeout(r, 1500));
  }
  return false;
}

async function clickRefreshButton(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        // 找文字含"刷新"的可点击元素
        const all = document.querySelectorAll('span, div, button, a, li');
        for (const el of all) {
          const t = (el.textContent||'').trim();
          if (t === '刷新' || (t.length < 10 && t.includes('刷新'))) {
            // 找带 onClick 的祖先
            let node = el;
            for (let i = 0; i < 6 && node; i++) {
              const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
              if (fk) {
                const props = node[fk];
                if (props && typeof props.onClick === 'function') {
                  try {
                    props.onClick({ isTrusted: true, nativeEvent: { isTrusted: true }, currentTarget: node, target: node, preventDefault(){}, stopPropagation(){} });
                    return 'clicked:' + (node.className || '').slice(0, 30);
                  } catch(e) { return 'err:' + e.message; }
                }
              }
              node = node.parentElement;
            }
            el.click();
            return 'native-click:' + (el.className || '').slice(0, 30);
          }
        }
        return 'notfound';
      })()`,
      returnByValue: true,
    });
    const r = (res && res.result && res.result.value) || 'no-result';
    console.log(`[TC][ads] 点击"刷新"结果: ${r}`);
  } catch (e) {
    console.warn(`[TC][ads] 点击"刷新"失败`, e && e.message);
  }
}

/* ---------------- 商品详情阶段：开 goods/list 页 + 点"在售中"tab 触发 pageQuery + 翻页采 ---------------- */
async function startProductPhase(shop) {
  runtime.activePhase = 'product';
  runtime.activeShop = shop;
  runtime.productCapturedAt = Date.now();
  runtime.productTotal = 0;
  runtime.productCollected = 0;
  const url = (await loadConfig()).productPageUrl || PRODUCT_PAGE_URL;
  console.log(`[TC][product] 打开商品列表页(前台): ${url}`);
  try {
    const tab = await chrome.tabs.create({ url, active: true });
    runtime.activeTabId = tab.id;
    await saveState({ activeTabId: tab.id });
    await attachDebugger(tab.id);
    // 页面加载完成后点"在售中"tab 才会发 pageQuery；判定点成功：点了之后看 pageQuery 是否命中
    waitProductTabReady(tab.id).then(async (ok) => {
      if (!ok) { console.warn(`[TC][product] 页面未就绪，跳过点击`); return; }
      await new Promise((r) => setTimeout(r, 2000)); // 等渲染稳定
      // 策略：点"在售中"tab → 等页面刷新(10s) → 未命中则检测"在售中"tab 是否激活：
      //   未激活 → 重新点"在售中"（此时点"查询"只会拿到"全部"数据，禁止点）；
      //   已激活但未发请求 → 点"查询"刷新在售中数据。最多 4 轮。
      for (let i = 0; i < 4; i++) {
        const before = runtime.productCollected;
        await clickOnSaleTab(tab.id);
        await new Promise((r) => setTimeout(r, 10000)); // 等页面刷新完成（点击太快页面来不及刷新）
        if (runtime.productCollected > before) { console.log(`[TC][product] "在售中"已触发 pageQuery`); break; }
        // 未命中：检测"在售中"tab 是否处于激活状态（aria-selected / active class）
        const info = await isOnSaleTabActive(tab.id);
        console.log(`[TC][product] "在售中"tab 状态: ${JSON.stringify(info)}`);
        const active = !!(info && info.found && (info.aria === 'true' || /(active|selected|current)/i.test(info.cls || '')));
        if (!active) {
          console.warn(`[TC][product] 未成功点中"在售中"（tab 未激活），重新点击 第${i+2}次`);
          continue;
        }
        // 已激活但请求未发出：点"查询"刷新在售中
        console.log(`[TC][product] "在售中"已激活但未触发请求，点"查询"刷新`);
        await clickQueryButton(tab.id);
        await new Promise((r) => setTimeout(r, 10000));
        if (runtime.productCollected > before) { console.log(`[TC][product] "查询"已触发 pageQuery`); break; }
        console.warn(`[TC][product] 点"查询"也未触发，重试 ${i+2}/4`);
      }
    });
    clearTabTimer();
    // product 阶段点击重试最多 4 次×8s + 页面加载，放宽看门狗到 120s
    runtime.tabTimer = setTimeout(() => onTabTimeout(tab.id), TAB_TIMEOUT_MS * 2);
  } catch (e) {
    console.error('[TC][product] startProductPhase 异常', e && e.message);
    runtime.activeTabId = null;
    runtime.activePhase = 'flow';
    scheduleNext();
  }
}

// 点"在售中"tab（data-testid="beast-core-tab-itemLabel"，文本以"在售中"开头）触发 pageQuery。
// 注：beast-core Tab 的 onClick 签名可能是 (key, ev)，直接注入构造的事件对象会失效（状态不变、不发请求）。
// 因此优先原生 el.click()（走 React 合成事件，组件自己解析 key），再注入多种 onClick 签名兜底。
async function clickOnSaleTab(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        const labels = [...document.querySelectorAll('[data-testid="beast-core-tab-itemLabel"]')];
        const targets = labels.filter(el => (el.textContent||'').trim().startsWith('在售中'));
        const results = [];
        for (const el of targets) {
          const text = (el.textContent||'').trim();
          // 方式1：原生 click，React 合成事件会正确处理（含组件内部 key）
          try { el.click(); results.push('native-click:' + text); } catch(e) { results.push('native-err:' + e.message); }
          // 方式2：注入 React onClick / onMouseDown，尝试 (ev) 和 (key, ev) 两种签名
          let node = el, injected = false;
          for (let i = 0; i < 6 && node; i++) {
            const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
            if (fk) {
              const props = node[fk];
              const ev = { isTrusted: true, nativeEvent: { isTrusted: true }, currentTarget: node, target: node, preventDefault(){}, stopPropagation(){}, stopImmediatePropagation(){} };
              for (const [name, fn] of [['onClick', props && props.onClick], ['onMouseDown', props && props.onMouseDown]]) {
                if (typeof fn !== 'function') continue;
                try { fn(ev); results.push(name + '(ev):' + text); } catch(e) { results.push(name + '-err:' + e.message); }
                try { fn(text, ev); results.push(name + '(text,ev):' + text); } catch(e) {}
              }
              injected = true;
              break;
            }
            node = node.parentElement;
          }
          if (!injected) results.push('no-onClick:' + text);
        }
        if (!targets.length) results.push('no-target');
        return JSON.stringify(results);
      })()`,
      returnByValue: true,
    });
    const r = (res && res.result && res.result.value) || '[]';
    console.log(`[TC][product] 点"在售中"结果: ${r}`);
  } catch (e) {
    console.warn(`[TC][product] 点"在售中"失败`, e && e.message);
  }
}

// 点"查询"按钮（data-testid="beast-core-button"，文本"查询"）：在售中 tab 已选中但未触发 pageQuery 时，
// 点查询可重新拉取当前筛选条件（在售中）的数据，等价于刷新在售中状态。
async function clickQueryButton(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        const btns = [...document.querySelectorAll('[data-testid="beast-core-button"]')];
        const targets = btns.filter(el => (el.textContent||'').trim() === '查询');
        const results = [];
        for (const el of targets) {
          // 方式1：原生 click
          try { el.click(); results.push('native-click:查询'); } catch(e) { results.push('native-err:' + e.message); }
          // 方式2：注入 React onClick / onMouseDown，尝试 (ev) 和 (text, ev) 两种签名
          let node = el, injected = false;
          for (let i = 0; i < 6 && node; i++) {
            const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
            if (fk) {
              const props = node[fk];
              const ev = { isTrusted: true, nativeEvent: { isTrusted: true }, currentTarget: node, target: node, preventDefault(){}, stopPropagation(){}, stopImmediatePropagation(){} };
              for (const [name, fn] of [['onClick', props && props.onClick], ['onMouseDown', props && props.onMouseDown]]) {
                if (typeof fn !== 'function') continue;
                try { fn(ev); results.push(name + '(ev):查询'); } catch(e) { results.push(name + '-err:' + e.message); }
                try { fn('查询', ev); results.push(name + '(text,ev):查询'); } catch(e) {}
              }
              injected = true;
              break;
            }
            node = node.parentElement;
          }
          if (!injected) results.push('no-onClick:查询');
        }
        if (!targets.length) results.push('no-target');
        return JSON.stringify(results);
      })()`,
      returnByValue: true,
    });
    const r = (res && res.result && res.result.value) || '[]';
    console.log(`[TC][product] 点"查询"结果: ${r}`);
  } catch (e) {
    console.warn(`[TC][product] 点"查询"失败`, e && e.message);
  }
}

// 检测"在售中"tab 是否处于激活状态（找 tab 链路上的 aria-selected / active 类名）
async function isOnSaleTabActive(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        const labels = [...document.querySelectorAll('[data-testid="beast-core-tab-itemLabel"]')];
        const el = labels.find(l => (l.textContent||'').trim().startsWith('在售中'));
        if (!el) return JSON.stringify({ found: false });
        let node = el;
        const out = { found: true, text: (el.textContent||'').trim(), aria: null, cls: '' };
        for (let i = 0; i < 8 && node; i++) {
          if (out.aria === null && node.getAttribute && node.getAttribute('aria-selected') !== null) {
            out.aria = node.getAttribute('aria-selected');
          }
          if (!out.cls && node.className && typeof node.className === 'string') {
            const cls = node.className;
            if (/(active|selected|current)/i.test(cls)) out.cls = cls.slice(0, 80);
          }
          node = node.parentElement;
        }
        return JSON.stringify(out);
      })()`,
      returnByValue: true,
    });
    const v = (res && res.result && res.result.value) || '{}';
    return JSON.parse(v);
  } catch (e) {
    return { found: false };
  }
}

function waitProductTabReady(tabId) {
  return new Promise((resolve) => {
    let done = false;
    const finish = (ok) => { if (done) return; done = true; chrome.tabs.onUpdated.removeListener(w); resolve(ok); };
    const w = (tid, info) => {
      if (tid !== tabId) return;
      if (info.status === 'complete') {
        console.log(`[TC][product] 商品列表页加载完成`);
        finish(true);
      }
    };
    chrome.tabs.onUpdated.addListener(w);
    setTimeout(() => finish(false), 20000);
  });
}

/* ---------------- 生效活动阶段：在活动页同一 tab 上点"商品生效的活动" + 拦截 semiEffectiveProductList ---------------- */
async function startEffectivePhase(shop, existingTabId) {
  runtime.activePhase = 'effective';
  runtime.activeShop = shop;
  runtime.effectiveCapturedAt = Date.now();
  runtime.effectiveTotal = 0; // 重置生效活动翻页计数
  runtime.effectiveCollected = 0;
  let tabId = existingTabId;
  if (tabId) {
    // 复用已打开的活动页（debugger 仍附加）：不重新开页，直接在这一页点"商品生效的活动"
    console.log(`[TC][effective] 复用已有活动页 tab=${tabId}，准备点"商品生效的活动"`);
    runtime.activeTabId = tabId;
    await saveState({ activeTabId: tabId });
  } else {
    const url = (await loadConfig()).activityPageUrl || ACTIVITY_PAGE_URL;
    console.log(`[TC][effective] 打开活动页(前台): ${url}`);
    const tab = await chrome.tabs.create({ url, active: true });
    tabId = tab.id;
    runtime.activeTabId = tabId;
    await saveState({ activeTabId: tabId });
    await attachDebugger(tabId);
  }
  try {
    // 复用 tab 时页面早已加载完，不再等 onUpdated.complete 事件；新开页时才等
    const ready = existingTabId ? true : await waitActivityTabReady(tabId);
    if (!ready) { console.warn(`[TC][effective] 页面未就绪，跳过点击`); return; }
    await new Promise((r) => setTimeout(r, 2000));
    // 轮询点"商品生效的活动"直到命中，最多 4 次
    for (let i = 0; i < 4; i++) {
      if (runtime.activeTabId !== tabId) { console.log(`[TC][effective] 阶段已切换/结束，退出重试循环`); break; }
      const before = runtime.effectiveCollected;
      await clickEffectiveActivityButton(tabId);
      await new Promise((r) => setTimeout(r, 8000)); // 等 8s 看是否命中
      if (runtime.effectiveCollected > before) { console.log(`[TC][effective] "商品生效的活动"已触发`); break; }
      console.warn(`[TC][effective] 点"商品生效的活动"未触发，重试 ${i+2}/4`);
    }
    clearTabTimer();
    runtime.tabTimer = setTimeout(() => onTabTimeout(tabId), TAB_TIMEOUT_MS * 2);
  } catch (e) {
    console.error('[TC][effective] startEffectivePhase 异常', e && e.message);
    runtime.activeTabId = null;
    runtime.activePhase = 'flow';
    scheduleNext();
  }
}

// 点"商品生效的活动"按钮（data-testid="beast-core-button-link"，文本"商品生效的活动"）触发 semiEffectiveProductList
async function clickEffectiveActivityButton(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        const links = [...document.querySelectorAll('[data-testid="beast-core-button-link"]')];
        const targets = links.filter(el => (el.textContent||'').trim().includes('商品生效的活动'));
        const results = [];
        for (const el of targets) {
          // 方式1：原生 click（a 链接）
          try { el.click(); results.push('native-click:商品生效的活动'); } catch(e) { results.push('native-err:' + e.message); }
          // 方式2：注入 React onClick / onMouseDown，尝试 (ev) 和 (text, ev) 两种签名
          let node = el, injected = false;
          for (let i = 0; i < 6 && node; i++) {
            const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
            if (fk) {
              const props = node[fk];
              const ev = { isTrusted: true, nativeEvent: { isTrusted: true }, currentTarget: node, target: node, preventDefault(){}, stopPropagation(){}, stopImmediatePropagation(){} };
              for (const [name, fn] of [['onClick', props && props.onClick], ['onMouseDown', props && props.onMouseDown]]) {
                if (typeof fn !== 'function') continue;
                try { fn(ev); results.push(name + '(ev):商品生效的活动'); } catch(e) { results.push(name + '-err:' + e.message); }
                try { fn('商品生效的活动', ev); results.push(name + '(text,ev):商品生效的活动'); } catch(e) {}
              }
              injected = true;
              break;
            }
            node = node.parentElement;
          }
          if (!injected) results.push('no-onClick:商品生效的活动');
        }
        if (!targets.length) results.push('no-target');
        return JSON.stringify(results);
      })()`,
      returnByValue: true,
    });
    const r = (res && res.result && res.result.value) || '[]';
    console.log(`[TC][effective] 点"商品生效的活动"结果: ${r}`);
  } catch (e) {
    console.warn(`[TC][effective] 点"商品生效的活动"失败`, e && e.message);
  }
}

/* ---------------- 活动阶段：开活动页 + 点"报名记录" + 拦截 enroll/list ---------------- */
async function startActivityPhase(shop) {
  runtime.activePhase = 'activity';
  runtime.activeShop = shop;
  runtime.activityCapturedAt = Date.now();
  runtime.activityTotal = 0; // 重置活动翻页计数
  runtime.activityCollected = 0;
  const url = (await loadConfig()).activityPageUrl || ACTIVITY_PAGE_URL;
  console.log(`[TC][activity] 打开活动页(前台): ${url}`);
  try {
    const tab = await chrome.tabs.create({ url, active: true });
    runtime.activeTabId = tab.id;
    await saveState({ activeTabId: tab.id });
    await attachDebugger(tab.id);
    // 等页面加载完成，然后点"报名记录"tab 触发 enroll/list
    waitActivityTabReady(tab.id).then(async (ok) => {
      if (!ok) { console.warn(`[TC][activity] 页面未就绪，跳过点击`); return; }
      await new Promise((r) => setTimeout(r, 2000));
      await clickEnrollTab(tab.id);
    });
    clearTabTimer();
    runtime.tabTimer = setTimeout(() => onTabTimeout(tab.id), TAB_TIMEOUT_MS);
  } catch (e) {
    console.error('[TC][activity] startActivityPhase 异常', e && e.message);
    runtime.activeTabId = null;
    runtime.activePhase = 'flow';
    scheduleNext();
  }
}

function waitActivityTabReady(tabId) {
  return new Promise((resolve) => {
    let done = false;
    const finish = (ok) => { if (done) return; done = true; chrome.tabs.onUpdated.removeListener(w); resolve(ok); };
    const w = (tid, info) => {
      if (tid !== tabId) return;
      if (info.status === 'complete') {
        console.log(`[TC][activity] 活动页加载完成，准备点"报名记录"`);
        finish(true);
      }
    };
    chrome.tabs.onUpdated.addListener(w);
    setTimeout(() => finish(false), 20000);
  });
}

// 点"报名记录"tab 触发 enroll/list 请求（文字匹配"报名记录"）
async function clickEnrollTab(tabId) {
  try {
    const res = await chrome.debugger.sendCommand({ tabId }, 'Runtime.evaluate', {
      expression: `(() => {
        const all = document.querySelectorAll('span, div, button, a, li');
        for (const el of all) {
          const t = (el.textContent||'').trim();
          if (t === '报名记录' || (t.length < 10 && t.includes('报名记录'))) {
            let node = el;
            for (let i = 0; i < 6 && node; i++) {
              const fk = Object.keys(node).find(k => k.startsWith('__reactProps$'));
              if (fk) {
                const props = node[fk];
                if (props && typeof props.onClick === 'function') {
                  try {
                    props.onClick({ isTrusted: true, nativeEvent: { isTrusted: true }, currentTarget: node, target: node, preventDefault(){}, stopPropagation(){} });
                    return 'clicked:' + (node.className || '').slice(0, 30);
                  } catch(e) { return 'err:' + e.message; }
                }
              }
              node = node.parentElement;
            }
            el.click();
            return 'native-click:' + (el.className || '').slice(0, 30);
          }
        }
        return 'notfound';
      })()`,
      returnByValue: true,
    });
    const r = (res && res.result && res.result.value) || 'no-result';
    console.log(`[TC][activity] 点击"报名记录"结果: ${r}`);
  } catch (e) {
    console.warn(`[TC][activity] 点击"报名记录"失败`, e && e.message);
  }
}

/* ---------------- 开关调度器 ---------------- */
async function setSchedulerEnabled(enabled) {
  await saveConfig({ enabled });
  runtime.enabled = !!enabled;

  if (runtime.enabled) {
    console.log('[TC] 调度器开启');
    const config = await loadConfig();
    if (!config.shops || config.shops.length === 0) {
      console.warn('[TC] 店铺队列为空，请先在配置页添加店铺');
    }
    scheduleNext();
  } else {
    console.log('[TC] 调度器关闭');
    clearNextTimer();
    clearTabTimer();
    runtime.lastOfRound = false;
    if (runtime.activeTabId != null) {
      await safeCloseTab(runtime.activeTabId);
      runtime.activeTabId = null;
      await saveState({ activeTabId: null });
    }
  }
  return runtime.enabled;
}

/* ---------------- SW 唤醒后对账（冷启动 / alarm 唤醒） ---------------- */
async function reconcile() {
  try {
    const config = await loadConfig();
    const state = await loadState();
    runtime.enabled = !!config.enabled;
    runtime.currentIndex = state.currentIndex || 0;

    if (!runtime.enabled || !config.shops || config.shops.length === 0) return;

    // 仅当内存里已无活动 tab（说明 SW 重启过、之前的采集中断）才清理 storage 残留记录。
    // 正常采集中 runtime.activeTabId 还在，绝不能关——否则心跳会误杀正在采集的 tab。
    if (state.activeTabId && runtime.activeTabId == null) {
      console.warn(`[TC] 唤醒发现残留 Tab 记录 ${state.activeTabId}（SW 重启遗留），清理`);
      await saveState({ activeTabId: null });
    }
    if (!runtime.nextTimer && runtime.activeTabId == null) {
      scheduleNext();
    }
  } catch (e) {
    console.error('[TC] reconcile 异常', e);
  }
}

/* ---------------- 消息总线 ---------------- */
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => {
    try {
      switch (msg && msg.type) {
        case 'CAPTURED_DATA':
          await handleCapturedData(msg.payload, sender);
          break;
        case 'PAGE_LOADED':
          // 兜底通知，不主动关页（由 done 信号 / 看门狗处理）
          break;
        case 'GET_STATE': {
          const config = await loadConfig();
          sendResponse({
            config,
            runtime: {
              enabled: runtime.enabled,
              currentIndex: runtime.currentIndex,
              activeTabId: runtime.activeTabId,
              urlsCount: config.shops ? config.shops.length : 0,
            },
          });
          return;
        }
        case 'TOGGLE_SCHEDULER': {
          const enabled = await setSchedulerEnabled(!!msg.enabled);
          sendResponse({ enabled });
          return;
        }
        case 'CONFIG_UPDATED': {
          // options.js 已写入 storage，此处仅重排下一轮（不影响进行中的 Tab）
          if (runtime.enabled) {
            clearNextTimer();
            scheduleNext();
          }
          sendResponse({ ok: true });
          return;
        }
      }
    } catch (e) {
      console.error('[TC] onMessage 异常', e);
    }
  })();
  return true; // 异步 sendResponse
});

/* ---------------- 心跳 alarm：SW 被杀后兜底唤醒对账 ---------------- */
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === HEARTBEAT_ALARM) reconcile();
  else if (alarm.name === NEXT_ALARM) processNextUrl();
});

async function ensureHeartbeat() {
  await chrome.alarms.clear(HEARTBEAT_ALARM);
  chrome.alarms.create(HEARTBEAT_ALARM, { periodInMinutes: 1 });
}

/* ---------------- 生命周期 ---------------- */
chrome.runtime.onStartup.addListener(async () => {
  await ensureHeartbeat();
  await reconcile();
});

chrome.runtime.onInstalled.addListener(async () => {
  // 扩展重载/更新时清理可能残留的 debugger attach，避免 Chrome 崩溃
  await detachAllDebuggers();
  const { config } = await chrome.storage.local.get('config');
  if (!config) await chrome.storage.local.set({ config: DEFAULT_CONFIG });
  await ensureHeartbeat();
  await reconcile();
});

// SW 即将被挂起前清理 debugger，防止残留
chrome.runtime.onSuspend.addListener(() => {
  detachAllDebuggers();
});

// SW 模块每次加载（如 reload / 事件唤醒）都对账一次
reconcile();
