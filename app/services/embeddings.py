"""调用百炼 OpenAI 兼容接口获取文本向量。"""

import httpx

from app.config import settings


class EmbeddingError(Exception):
    """Embedding 调用失败。"""


async def embed_texts(texts: list[str], *, timeout_sec: float = 60.0) -> list[list[float]]:
    """
    批量 embedding，顺序与输入一致。
    空列表返回 []。
    """
    if not texts:
        return []
    # 百炼对单条长度有限制，截断避免 400
    texts = [t[:6000] if isinstance(t, str) and len(t) > 6000 else t for t in texts]
    key = (settings.llm_api_key or "").strip()
    if not key:
        raise EmbeddingError("未配置 LLM_API_KEY，无法使用向量检索")

    base = settings.llm_api_base.rstrip("/")
    url = f"{base}/embeddings"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": settings.embedding_model,
        "input": texts,
    }

    async with httpx.AsyncClient(timeout=timeout_sec) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        detail = resp.text[:2000] if resp.text else resp.reason_phrase
        raise EmbeddingError(f"Embedding 接口 HTTP {resp.status_code}: {detail}")

    data = resp.json()
    rows = data.get("data") or []
    if len(rows) != len(texts):
        raise EmbeddingError(f"Embedding 返回条数与输入不一致: {len(rows)} != {len(texts)}")

    # OpenAI 格式：按 index 排序
    by_idx: dict[int, list[float]] = {}
    for item in rows:
        idx = item.get("index", 0)
        emb = item.get("embedding")
        if not isinstance(emb, list):
            raise EmbeddingError("Embedding 返回格式异常")
        by_idx[int(idx)] = [float(x) for x in emb]

    out: list[list[float]] = []
    for i in range(len(texts)):
        if i not in by_idx:
            raise EmbeddingError(f"Embedding 缺少 index={i}")
        out.append(by_idx[i])
    return out
