# Java 后端 — 核心技术栈（校招一面）

## 语言与基础

- **Java 基础**：面向对象、集合（List/Map/Set 选型）、异常体系、泛型与擦除、`equals`/`hashCode` 契约、`String` 不可变性。
- **JDK8+**：Lambda、方法引用、Stream（中间操作与终端操作）、`Optional` 使用场景、接口默认方法。
- **新特性（了解）**：`record`、`sealed`、模式匹配（能说出「见过」即可）。
- **HashMap**：数组+链表+红黑树、扩容与负载因子、`ConcurrentHashMap` 与 Hashtable 区别（概念级）。
- **并发**：线程池参数、工作队列选型、`synchronized`/`volatile`、JUC（`ReentrantLock`、`CountDownLatch`、`Semaphore` 场景名词）。

## JVM（概念级）

- **内存区域**：堆/栈/方法区（元空间）大意；对象创建与引用。
- **GC**：分代思想、Minor GC/Full GC 名词；常见收集器（Serial、Parallel、G1）听说过即可。
- **类加载**：双亲委派、何时加载（了解）。

## 框架

- **Spring Boot**：自动配置、`@SpringBootApplication`、Starter、配置文件与 Profile、Actuator（了解）。
- **Spring MVC**：请求映射、参数绑定与校验（`@Valid`）、统一异常与统一返回、`@RestControllerAdvice`。
- **Spring 核心**：IoC、DI、`@Autowired` 注入方式、Bean 作用域、**循环依赖**与三级缓存（概念）。
- **持久层**：**MyBatis / MyBatis-Plus**：XML 映射、`#{}` 与 `${}`、动态 SQL、分页插件、与 Spring 整合。
- **事务**：`@Transactional`、传播行为（常用几种）、**失效场景**（自调用、异常类型、`rollbackFor`）、只读事务。

## 数据与中间件

- **MySQL**：索引（B+树直观理解）、最左前缀、覆盖索引、回表；事务与隔离级别、MVCC 大意；慢 SQL 排查（`EXPLAIN`）。
- **Redis**：数据结构（String/Hash/ZSet 等）、过期策略与内存淘汰；缓存穿透/击穿/雪崩；分布式锁（`SET NX` + 过期）思路与局限。
- **消息队列**：RocketMQ/Kafka/RabbitMQ 任选了解；异步解耦、削峰、顺序与重复消息（概念）。

## 工程与协议

- **HTTP/REST**：状态码、幂等、常见 Header；**HTTPS** 大致握手与证书作用。
- **安全**：SQL 注入、XSS；鉴权（Session、JWT、OAuth2 概念）；敏感信息脱敏与日志规范。
- **部署**：Docker 概念、健康检查、日志与监控（Prometheus/Grafana 名词）。

## 分布式基础（概念）

- **CAP** 名词、BASE；**分布式 ID**（雪花算法了解）；**分布式事务**（2PC、TCC、最终一致）听说过即可。
