# Web 前端 — 核心技术栈（校招一面）

## 基础

- **HTML5**：语义化标签（header/nav/main/article）、表单与校验属性、无障碍（`aria-*`、焦点与键盘导航基础）。
- **CSS3**：布局（Flex/Grid）、盒模型（标准盒模型与 `box-sizing`）、BFC（触发条件与常见用途）、层叠与优先级、响应式与媒体查询。
- **JavaScript（ES6+）**：作用域与闭包、`this` 绑定、解构与展开、箭头函数与普通函数差异、Promise/async-await、模块化（ESM vs CJS 概念）。

## TypeScript（若简历涉及）

- **静态类型价值**：接口与类型别名、泛型基础、`unknown`/`any` 取舍。
- **与构建链**：`tsc` 与打包器分工；`strict` 模式大意。

## 浏览器

- **渲染**：HTML 解析、CSSOM、渲染树、布局/绘制、重排与重绘、合成层与 `will-change`（概念）。
- **事件**：捕获/冒泡、委托、`preventDefault`/`stopPropagation`、事件循环（宏任务/微任务）、`requestAnimationFrame` 与 `requestIdleCallback`（了解）。
- **存储**：Cookie（大小/域/HttpOnly）、LocalStorage、SessionStorage、IndexedDB（了解场景）。
- **跨域**：同源策略、CORS、预检 OPTIONS、简单请求 vs 非简单请求、JSONP（历史）。

## 框架（Vue 或 React 二选一为主）

- **组件化**：props/state、单向数据流、受控与非受控（React）、生命周期或 Hooks 大意。
- **路由**：History API、前端路由原理、懒加载与分包、路由守卫（概念）。
- **状态管理**：何时需要 Vuex/Pinia 或 Redux/Zustand；本地状态 vs 服务端状态（了解）。

## 工程与性能

- **构建**：Webpack/Vite/Rollup 作用、入口与 chunk、代码分割、Tree-shaking、环境变量注入。
- **性能**：首屏（FP/FCP/LCP 名词）、图片懒加载与合适格式（WebP/AVIF）、列表虚拟滚动、防抖节流、长任务与主线程。
- **网络**：HTTP/1.1 vs HTTP/2（多路复用概念）、HTTP/3（了解）、缓存策略（强缓存/协商缓存）、Service Worker（PWA 概念）。

## 基础安全

- XSS（反射/存储/DOM）、CSRF、点击劫持；Content-Security-Policy 概念；敏感信息勿放前端明文；依赖漏洞（`npm audit` 意识）。

## Node 与工具链（了解即可）

- **包管理**：npm/pnpm/yarn 差异大意、lock 文件、语义化版本。
- **Node 用途**：本地构建、BFF 轻量层、简单脚本；与浏览器 JS 差异（无 DOM、`fs` 等）。
