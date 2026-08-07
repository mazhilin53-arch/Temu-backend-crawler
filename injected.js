/* ============================================================
 * injected.js - 运行于 Main World（页面主上下文）
 *
 * 当前版本：响应拦截已改由 background.js 的 chrome.debugger（CDP 层）完成，
 *   本脚本不再承担拦截职责（XHR/fetch 的 prototype/构造 hook 均被 Temu 绕过，
 *   XMLHttpRequest 全局属性也不可重写）。保留本文件仅作为 Main World 占位，
 *   如未来需要在页面主上下文执行轻量逻辑可在此扩展。
 *
 * 注意：Main World 脚本无法使用 chrome.* API，只能用 window.postMessage
 *      与 Isolated World 的 content.js 通信。
 * ============================================================ */
(() => {
  'use strict';

  // 避免重复注入
  if (window.__TEMU_CRAWLER_HOOKED__) return;
  window.__TEMU_CRAWLER_HOOKED__ = true;

  // 拦截由 chrome.debugger 完成，此处无需 hook。
})();
