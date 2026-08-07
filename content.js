/* ============================================================
 * content.js - 运行于 Isolated World（扩展沙箱）
 * 职责：监听 background 的状态消息（实时采集完成 -> 停止重试）。
 *      主要的"点击实时"逻辑由 background 通过 CDP 完成，本脚本不再负责点击。
 * ============================================================ */
(() => {
  'use strict';

  // 实时数据是否已采集（background 通知），用于停止任何残留的重试
  let realtimeTriggered = false;

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg && msg.type === 'REALTIME_DONE') {
      realtimeTriggered = true;
    }
  });

  // 页面 load 兜底通知（保留，无副作用）
  window.addEventListener('load', () => {
    try {
      chrome.runtime.sendMessage({ type: 'PAGE_LOADED', url: location.href });
    } catch (_) {}
  });
})();
