/* ============================================================
 * options.js - 配置页逻辑（单店铺模式）
 *   - 管理店铺队列：每店铺 = { name, mallId }
 *   - 采集目标页面 URL / 数据接收地址 / 间隔 / 长冷却
 *   - 调度器开关
 *   - 实时展示运行状态
 * ============================================================ */

const els = {
  toggle: document.getElementById('toggleEnabled'),
  status: document.getElementById('status'),
  pageUrl: document.getElementById('pageUrl'),
  backendApiUrl: document.getElementById('backendApiUrl'),
  intervalSec: document.getElementById('intervalSec'),
  shopList: document.getElementById('shopList'),
  newShopName: document.getElementById('newShopName'),
  newMallId: document.getElementById('newMallId'),
  addShop: document.getElementById('addShop'),
  save: document.getElementById('save'),
};

let shops = []; // 当前编辑中的店铺列表

/* ---------------- 渲染店铺列表 ---------------- */
function renderShops() {
  els.shopList.innerHTML = '';
  if (shops.length === 0) {
    els.shopList.innerHTML = '<div style="color:#9ca3af;font-size:13px;">店铺队列为空，请添加</div>';
    return;
  }
  shops.forEach((s, i) => {
    const row = document.createElement('div');
    row.className = 'url-item';

    const info = document.createElement('div');
    info.className = 'info';
    info.innerHTML =
      `<b>${i + 1}. ${escapeHtml(s.name || '未命名')}</b><br>` +
      `<span class="mall">mallId: ${escapeHtml(s.mallId || '')}</span>`;

    const btn = document.createElement('button');
    btn.className = 'danger';
    btn.textContent = '删除';
    btn.onclick = () => {
      shops.splice(i, 1);
      renderShops();
    };

    row.appendChild(info);
    row.appendChild(btn);
    els.shopList.appendChild(row);
  });
}

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

/* ---------------- 读取配置与状态 ---------------- */
async function getCfg() {
  const { config } = await chrome.storage.local.get('config');
  return config || {};
}

async function load() {
  try {
    const state = await chrome.runtime.sendMessage({ type: 'GET_STATE' });
    const c = (state && state.config) || {};
    els.pageUrl.value = c.pageUrl || 'https://agentseller-us.temu.com/main/flux-analysis';
    els.backendApiUrl.value = c.backendApiUrl || 'http://127.0.0.1:8000/receive';
    els.intervalSec.value = c.intervalSec || 60;
    shops = Array.isArray(c.shops) ? c.shops.map((s) => ({ ...s })) : [];
    renderShops();
    renderStatus(state);
  } catch (e) {
    els.status.textContent = '读取配置失败，请重试。';
  }
}

function renderStatus(state) {
  const r = (state && state.runtime) || {};
  const c = (state && state.config) || {};
  const enabled = !!r.enabled;
  els.toggle.checked = enabled;
  els.status.innerHTML = `
    <div>状态：<b class="${enabled ? 'on' : 'off'}">${enabled ? '运行中' : '已停止'}</b></div>
    <div>店铺数：<b>${r.urlsCount ?? (c.shops ? c.shops.length : 0)}</b>　当前索引：<b>${r.currentIndex ?? 0}</b></div>
    <div>活动 Tab：<b>${r.activeTabId ?? '无'}</b></div>
  `;
}

/* ---------------- 定时刷新状态 ---------------- */
async function refreshStatus() {
  try {
    const state = await chrome.runtime.sendMessage({ type: 'GET_STATE' });
    renderStatus(state);
  } catch (_) {}
}

/* ---------------- 添加店铺 ---------------- */
els.addShop.onclick = () => {
  const name = els.newShopName.value.trim();
  const mallId = els.newMallId.value.trim();
  if (!mallId) {
    alert('请至少填写 mallId');
    return;
  }
  shops.push({ name: name || `店铺${shops.length + 1}`, mallId });
  els.newShopName.value = '';
  els.newMallId.value = '';
  renderShops();
};

/* ---------------- 保存配置（保留 enabled 原值，由开关管理） ---------------- */
els.save.onclick = async () => {
  const cur = await getCfg();
  const config = {
    ...cur,
    shops,
    pageUrl: els.pageUrl.value.trim() || 'https://agentseller-us.temu.com/main/flux-analysis',
    backendApiUrl: els.backendApiUrl.value.trim() || 'http://127.0.0.1:8000/receive',
    intervalSec: Math.max(1, parseInt(els.intervalSec.value, 10) || 60),
  };
  await chrome.storage.local.set({ config });
  await chrome.runtime.sendMessage({ type: 'CONFIG_UPDATED' });
  const old = els.save.textContent;
  els.save.textContent = '已保存 ✓';
  setTimeout(() => (els.save.textContent = old), 1200);
  refreshStatus();
};

/* ---------------- 调度器开关 ---------------- */
els.toggle.onchange = async () => {
  const enabled = els.toggle.checked;
  try {
    const resp = await chrome.runtime.sendMessage({ type: 'TOGGLE_SCHEDULER', enabled });
    els.toggle.checked = !!(resp && resp.enabled);
  } catch (e) {
    els.toggle.checked = !enabled; // 失败回滚
    alert('切换调度器失败：' + (e && e.message));
  }
  refreshStatus();
};

document.addEventListener('DOMContentLoaded', load);
setInterval(refreshStatus, 1000);
