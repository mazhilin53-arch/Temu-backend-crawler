# Temu Backend Crawler

Chrome 扩展（Manifest V3），自动化采集 Temu 卖家后台的**流量分析**与**广告数据**，回传至本地服务器并通过网页看板实时展示。

> 📖 完整项目文档见 [PROJECT.md](PROJECT.md)（项目介绍 + 技术介绍 + 部署使用）。

## 工作方式

复用浏览器已登录会话，用 `chrome.debugger`（CDP）在浏览器网络层拦截页面自身发出的接口响应，绕过 `anti-content` 反爬签名。每个店铺串行采集：

1. **流量**：打开 `agentseller-us.temu.com/main/flux-analysis` -> 拦截"近一日" -> 自动点"实时"tab -> 拦截"实时"数据
2. **广告**：打开 `ads.temu.com/ad-list.html` -> 点"商品推广" -> 点"刷新" -> 拦截 `ads_detail` -> 翻页采全部

## 部署架构

**多 Profile 并行**：每个账号/店铺一个独立 Chrome 用户（Profile），提前登录好，各装一份扩展，独立轮询自己那一个店铺。所有 Profile 回传到同一台服务器（SQLite + 看板）。

> 切店铺会破坏登录态（seller_temp 等会随登录变化），故采用一 Profile 一店铺，扩展不切店铺。

## 目录结构

```
Temu-backend-crawler/
├── manifest.json              # MV3 清单
├── background.js              # Service Worker：调度 + debugger 拦截 + 两阶段采集
├── content.js                 # Isolated World，极简
├── injected.js                # Main World 空壳（拦截已由 debugger 接管）
├── options.html / options.js  # 配置页
├── PROJECT.md                 # 完整项目文档
└── examples/
    ├── receiver_server.py     # 本地接收服务 + SQLite + 看板 API
    ├── dashboard.html         # 网页看板
    └── FIELDS.md              # 字段说明
```

## 快速开始

### 1. 启动服务器（一台机器）

```bash
python examples/receiver_server.py
```
监听 `0.0.0.0:8000`，局域网可访问。看板地址：`http://<服务器IP>:8000/`

开放防火墙 8000 端口。

### 2. 安装扩展（每个 Profile）

1. 每个 Chrome Profile 登录一个账号的一个店铺
2. `chrome://extensions/` 开发者模式 -> 加载已解压扩展程序 -> 选项目目录
3. 扩展选项页：
   - 店铺队列：添加该 Profile 当前登录的店铺（填 mallId）
   - 数据接收地址：`http://<服务器IP>:8000/receive`
   - 设置轮询间隔、长冷却
4. 打开"调度器"开关

### 3. 看板

浏览器开 `http://<服务器IP>:8000/`，30 秒自动刷新，可切店铺、看流量+广告数据。

## 关键技术点

- **chrome.debugger 拦截**：XHR/fetch hook 被 Temu 绕过，改用 CDP 层直接读响应 body
- **React onClick 模拟点击**：CDP `Runtime.evaluate` 直调组件 onClick，构造 `isTrusted:true` 事件绕反爬（用于切实时、点商品推广、点刷新、翻页）
- **前台 tab**：`active:true` 打开，后台 tab React 不发请求
- **SW 健壮性**：storage 持久化 + alarms 心跳 + reconcile 对账
- **debugger 清理**：onInstalled/onSuspend 时 detach 所有残留，防 Chrome 崩溃

详见 [PROJECT.md](PROJECT.md)。

## 免责声明

本插件仅用于授权范围内的自动化数据采集与接口调试。请确保在合法合规、拥有相应数据访问权限的前提下使用，遵守目标平台的服务条款。
