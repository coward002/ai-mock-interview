# Web 前端 — 常见面试考点（校招）

## JavaScript

- **事件循环**：调用栈、同步/异步、微任务（Promise、`queueMicrotask`）与宏任务（`setTimeout`、I/O）顺序；`async` 函数执行顺序。
- **闭包**：词法作用域、使用场景（封装、柯里化、防抖节流）、可能的内存泄漏点。
- **深拷贝与浅拷贝**：`Object.assign`、展开运算符、递归拷贝、`structuredClone`、JSON 拷贝的局限（函数、`undefined`、循环引用）。
- **原型与继承**：原型链、`class` 语法糖、`extends` 大意。
- **模块化**：ESM 静态分析、动态 `import()` 与懒加载。
- **错误处理**：`try/catch` 与 Promise rejection、全局 `unhandledrejection`（了解）。

## TypeScript

- **接口 vs type**、联合与交叉类型、字面量类型、枚举取舍。
- **类型收窄**：`typeof`、`in`、`instanceof`、可辨识联合。

## Vue（若简历写 Vue）

- **响应式**：2.x `Object.defineProperty` 局限；3 `Proxy` 与 `ref`/`reactive`。
- **编译与渲染**：模板编译大意、静态提升（了解）、`v-if` vs `v-show`。
- **nextTick** 使用场景（DOM 更新后读取）。
- **key 在列表中的作用**（稳定 key、与 diff 相关）。
- **组件通信**：props/emit、`provide/inject`、Pinia 使用场景。

## React（若简历写 React）

- **Hooks 规则**、useEffect 依赖与清理、`useLayoutEffect` 区别（概念）。
- **useMemo/useCallback/useRef** 适用场景与过度优化问题。
- **虚拟 DOM**：协调（reconciliation）、`key`、Fiber 大意（概念级）。
- **状态提升**、Context 适用边界、服务端组件（了解）。

## 浏览器与网络

- **从输入 URL 到页面展示**：DNS、TCP/TLS、HTTP、解析、构建 DOM/CSSOM、渲染、合成（能分步说）。
- **跨域**：为何产生、CORS 如何配、凭证与 `credentials`、开发环境代理原理。
- **强缓存与协商缓存**：`Cache-Control`、`Expires`、`ETag`/`Last-Modified`、刷新行为差异。
- **HTTP 状态码**：2xx/3xx/4xx/5xx 常见含义；`304` 含义。

## 样式与布局

- **Flex 常用属性**（主轴/交叉轴、`flex-grow/shrink`）、Grid 基础。
- **水平垂直居中**：多种写法（flex、grid、`transform` 等）及适用场景。
- **移动端适配**：rem/vw、`viewport`、安全区、`1px` 边框问题（了解）。

## 性能与工程

- **首屏优化**：关键路径、资源优先级（`preload`/`prefetch` 概念）、路由懒加载、SSR/SSG/ISR（名词）。
- **包体积**：分析工具意识、按需引入、拆包策略。
- **CI 意识**：lint/test、构建产物与环境区分。

## 测试与质量（加分）

- **单测**：Jest/Vitest、组件测试（Testing Library 理念：测行为非实现细节）。
- **E2E**：Playwright/Cypress（了解场景）。

## 可访问性与体验

- 语义化、焦点顺序、键盘可操作；加载与错误态、骨架屏（概念）。

## 协作与工程习惯

- **Git**：分支模型（主干/feature）、`merge` vs `rebase`（了解冲突解决）、MR/PR 意识。
- **联调**：Mock 数据、代理、环境区分（dev/test）；与后端约定字段与错误码。
- **Code Review**：可读性、命名、边界与异常分支是否覆盖。

## 高频场景题（简答方向）

- **大量图片列表**：懒加载、`loading="lazy"`、占位与解码策略。
- **大表单**：分步、字段级校验、草稿与防重复提交。
- **权限与路由**：登录态、无权限跳转、路由元信息与守卫。
- **前端监控**：错误上报、PV/性能指标（概念）；Source Map 与线上排错（了解）。
