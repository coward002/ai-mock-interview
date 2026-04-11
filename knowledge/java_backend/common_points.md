# Java 后端 — 常见面试考点（校招）

## 集合与并发

- **HashMap**：JDK8+ 数组+链表+红黑树、扩容与负载因子、高并发下为何不安全、`ConcurrentHashMap` 选用场景与 JDK1.7/1.8 差异（概念）。
- **ArrayList vs LinkedList**：随机访问、迭代、扩容。
- **String**：不可变性、字符串常量池、`StringBuilder`/`StringBuffer`。
- **线程池**：核心参数、队列（`ArrayBlockingQueue`/`LinkedBlockingQueue`/`SynchronousQueue`）选型、拒绝策略、自定义线程工厂（了解）。
- **锁**：`synchronized` 与 `ReentrantLock` 对比、`volatile`、CAS 大意、死锁条件与排查思路。

## Spring

- **IoC / DI**：Bean 生命周期（概念）、作用域、`@Configuration` 与 `@Bean`。
- **AOP**：切面、切点、通知类型；动态代理（JDK 动态代理 vs Cglib 概念）。
- **事务**：传播行为、隔离级别（名词）、`rollbackFor`、只读事务、事务失效常见原因。
- **Spring MVC 流程**：DispatcherServlet、HandlerMapping、参数解析、返回值处理、拦截器 vs Filter（概念）。
- **Spring Boot**：自动配置原理（`@Conditional` 大意）、Starter 作用。

## 数据库

- **索引**：何时加、联合索引顺序、覆盖索引、索引下推（了解）。
- **SQL 优化**：`EXPLAIN` 看 type、key、rows；避免 `SELECT *`、大分页优化思路。
- **锁**：表锁行锁、间隙锁（了解）、死锁排查与死锁日志。
- **事务**：ACID、隔离级别与幻读/不可重复读（名词能对上）。
- **分库分表**：何时考虑、水平拆分与垂直拆分、分片键选择（概念）。

## 缓存与消息

- **Redis 与 DB 一致性**：Cache Aside、先删缓存还是先写 DB 等方案对比与权衡（了解）。
- **Redis 实战**：热点 key、大 key、持久化 RDB/AOF（概念）、主从切换（了解）。
- **MQ**：消息丢失（生产/存储/消费）、重复消费与幂等、顺序消息与延迟消息（概念）。

## JVM 与排错

- **OOM**：堆溢出、Metaspace、GC overhead；常见排查思路（堆 dump、MAT 了解）。
- **CPU 飙高**：线程栈、死循环、锁竞争（概念）。

## 工程与场景

- **如何介绍项目**：背景、职责、技术栈、难点、结果（STAR）。
- **接口设计**：幂等、分页、错误码、版本管理、防重放（概念）。
- **限流熔断**：为何需要、令牌桶/漏桶（名词）、Sentinel/Hystrix（了解）。
- **日志与链路**：`traceId`、结构化日志与脱敏（意识）。

## 网络与协议

- **TCP vs UDP**、三次握手、TIME_WAIT（了解）；**HTTP/1.1** 与 **HTTP/2**（多路复用概念）、**HTTPS** 作用。

## Spring Boot 与配置

- **配置文件**：`application.yml`、多环境 `spring.profiles.active`、敏感配置外置。
- **参数校验**：`@Valid`、`@NotNull` 等与统一异常返回结合。
- **过滤器与拦截器**：顺序、典型用途（鉴权、日志、耗时）。
- **定时任务**：`@Scheduled`、分布式下重复执行问题（了解）。

## 协作与工程习惯

- **Git**：分支策略、冲突解决、Cherry-pick（了解）。
- **接口文档**：Swagger/OpenAPI、版本与兼容性意识。
- **Code Review**：事务边界、N+1 查询、异常是否吞掉。

## 高频场景题（简答方向）

- **秒杀/抢购**：库存扣减、防超卖、限流与排队（概念）。
- **导出大量数据**：分页导出、异步任务与下载链接（了解）。
- **多租户 / 数据权限**：行级权限、SQL 拼接与注入风险（意识）。
- **服务拆分后调用**：超时、重试、熔断与降级（名词）。
