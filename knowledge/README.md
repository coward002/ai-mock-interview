# 本地知识库资料说明（提交用）

本目录为 **RAG（检索增强生成）** 的静态知识源，按 `role_id` 分子目录，与 `data/<role_id>.json` 岗位配置一一对应。

## 目录结构

| 子目录 | 对应岗位 | 说明 |
|--------|----------|------|
| `java_backend/` | Java 后端开发工程师 | Spring、并发、DB、缓存消息等 |
| `web_frontend/` | Web 前端开发工程师 | 浏览器、JS/TS、框架、工程化等 |
| `python_algorithm/` | Python 算法工程师（数据/ML 向） | Python、算法、数据分析与 ML 基础 |

每个子目录下固定三类文件（可只存在部分，缺失则拼接时跳过）：

1. **`core_stack.md`** — 核心技术栈（校招一面范围）
2. **`common_points.md`** — 常见面试考点
3. **`answer_examples.md`** — 答题结构与范例（供模型对齐评价口径）

服务端通过 **`app/services/knowledge_retrieval.py`** 的 `retrieve_knowledge_excerpt` 做 **向量检索（默认）**：将各 md 分块后调用百炼兼容接口 `text-embedding-v3` 得到向量，按与「查询文本」的余弦相似度选取片段，注入 **面试官 system 提示** 与 **评估报告**；检索失败或未开启时回退为 `knowledge_store.load_knowledge_excerpt` 全文拼接。向量缓存目录：`data/kb_embed_cache/`（可删，随 md 变更自动失效重建）。

## 与题库的关系

- **题库（样题）**：位于 `data/*.json` 的 `sample_questions`，按「技术基础 / 项目经历 / 场景设计 / 行为面试」分类，经 `build_system_prompt` 写入面试官提示。
- **知识库（本目录）**：偏静态要点与范例，用于扩充考点覆盖与报告对照，**不替代**动态对话。

## 更新方式

新增岗位时：在 `data/` 增加 JSON、在 `prompts/` 增加 `system_*.txt`、在本目录增加同名子目录与上述 md 文件，并在 `role_catalog.PROMPT_FILE_BY_ROLE` 中注册映射。
