"""
根据岗位与候选人上一轮 user 发言，生成追问线索与节奏提示，追加到 system 末尾（规则引擎 + 仍依赖 LLM 执行）。
"""

from __future__ import annotations

# 岗位关键词表：命中则提示面试官「可从中选 1 点追问」
ROLE_KEYWORDS: dict[str, list[str]] = {
    "java_backend": [
        "Spring",
        "SpringBoot",
        "Spring Cloud",
        "MyBatis",
        "Redis",
        "MySQL",
        "Kafka",
        "RocketMQ",
        "Elasticsearch",
        "线程池",
        "并发",
        "锁",
        "事务",
        "分布式",
        "限流",
        "熔断",
        "JVM",
        "GC",
        "HashMap",
        "索引",
        "慢SQL",
        "MQ",
        "消息队列",
        "微服务",
        "Docker",
        "K8s",
        "Kubernetes",
    ],
    "web_frontend": [
        "Vue",
        "React",
        "TypeScript",
        "Webpack",
        "Vite",
        "跨域",
        "CORS",
        "Promise",
        "async",
        "虚拟列表",
        "首屏",
        "SSR",
        "性能优化",
        "防抖",
        "节流",
        "Flex",
        "Grid",
        "WebSocket",
        "HTTPS",
        "Cookie",
        "LocalStorage",
        "组件",
        "Hooks",
        "Pinia",
        "Redux",
    ],
    "python_algorithm": [
        "pandas",
        "numpy",
        "sklearn",
        "scikit-learn",
        "PyTorch",
        "TensorFlow",
        "过拟合",
        "欠拟合",
        "交叉验证",
        "特征工程",
        "正则化",
        "梯度",
        "损失函数",
        "召回率",
        "精确率",
        "F1",
        "AUC",
        "ROC",
        "SQL",
        "Spark",
        "ETL",
        "模型",
        "训练集",
        "验证集",
    ],
}


def _term_in_text(text: str, term: str) -> bool:
    t = term.strip()
    if not t:
        return False
    if any("\u4e00" <= c <= "\u9fff" for c in t):
        return t in text
    return t.lower() in text.lower()


def detect_followup_keywords(role_id: str | None, user_text: str, *, max_terms: int = 8) -> list[str]:
    text = (user_text or "").strip()
    if not text:
        return []
    terms = ROLE_KEYWORDS.get((role_id or "").strip(), [])
    if not terms:
        merged: list[str] = []
        seen: set[str] = set()
        for lst in ROLE_KEYWORDS.values():
            for x in lst:
                k = x.lower() if x.isascii() else x
                if k not in seen:
                    seen.add(k)
                    merged.append(x)
        terms = merged
    found: list[str] = []
    seen_hit: set[str] = set()
    for term in terms:
        if _term_in_text(text, term):
            key = term.lower() if term.isascii() else term
            if key not in seen_hit:
                seen_hit.add(key)
                found.append(term)
        if len(found) >= max_terms:
            break
    return found


def build_followup_rhythm_block(
    role_id: str | None,
    last_user_text: str,
    *,
    user_turns: int,
    max_turns: int,
) -> str:
    """生成追加到 system 的纯文本块；空则调用方不追加。"""
    parts: list[str] = []
    kws = detect_followup_keywords(role_id, last_user_text)
    if kws:
        parts.append(
            "规则引擎从候选人**上一轮回答**中匹配到可深挖线索：" + "、".join(kws) + "。"
        )
        parts.append(
            "请你**只选其中 1 点**做简短追问（原理、取舍、踩坑或数据量级之一即可），"
            "不要同时新开多个无关考点；若线索与当前题无关可忽略本列表。"
        )

    mt = max(1, max_turns)
    if user_turns <= 2:
        parts.append(
            "节奏：作答轮次尚少，优先经历澄清与由浅入深，避免突然抛出大而全的架构题。"
        )
    elif user_turns <= 5:
        parts.append(
            "节奏：同一小点追问建议不超过 **2 轮**，然后切换考点或结合项目展开，避免单点死磕。"
        )
    elif user_turns >= mt - 2:
        parts.append(
            "节奏：作答轮次已接近上限，若专业点已较充分，请适时引导**反问环节**或温和收束，勿再新开大题。"
        )

    return "\n".join(parts) if parts else ""


def last_user_content(messages: list[dict[str, str]]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return str(m.get("content") or "")
    return ""


def append_to_system_message(msgs: list[dict[str, str]], suffix: str) -> list[dict[str, str]]:
    suffix = (suffix or "").strip()
    if not suffix:
        return msgs
    block = "\n\n【本轮追问与节奏 · 服务端规则注入】\n" + suffix
    out = []
    patched = False
    for m in msgs:
        if not patched and m.get("role") == "system":
            out.append(
                {
                    **m,
                    "content": (m.get("content") or "") + block,
                }
            )
            patched = True
        else:
            out.append(dict(m))
    return out if patched else msgs
