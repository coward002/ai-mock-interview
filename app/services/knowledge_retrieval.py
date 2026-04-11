"""
岗位知识库向量检索：分块 → embedding → 余弦相似度 Top 相关片段。
缓存于 data/kb_embed_cache/，源码变更 rag_cache_version 可失效重建。
失败或未开启 RAG 时回退 knowledge_store.load_knowledge_excerpt。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings
from app.services.embeddings import EmbeddingError, embed_texts
from app.services.paths import PROJECT_ROOT
from app.services.knowledge_store import KNOWLEDGE_DIR, _KB_FILES, load_knowledge_excerpt

_CACHE_DIR = PROJECT_ROOT / "data" / "kb_embed_cache"


def _chunk_markdown(body: str, source: str, max_len: int) -> list[dict[str, str]]:
    body = body.strip()
    if not body:
        return []
    parts = [p.strip() for p in re.split(r"\n\s*\n+", body) if p.strip()]
    chunks: list[dict[str, str]] = []
    buf: list[str] = []
    buf_len = 0

    def flush() -> None:
        nonlocal buf, buf_len
        if buf:
            text = "\n\n".join(buf).strip()
            if text:
                chunks.append({"text": text, "source": source})
            buf = []
            buf_len = 0

    for part in parts:
        while len(part) > max_len:
            chunks.append({"text": part[:max_len].strip(), "source": source})
            part = part[max_len:].strip()
        if not part:
            continue
        extra = 2 if buf else 0
        if buf_len + len(part) + extra <= max_len:
            buf.append(part)
            buf_len += len(part) + extra
        else:
            flush()
            buf = [part]
            buf_len = len(part)
    flush()
    return chunks


def _load_chunks_for_role(role_id: str) -> list[dict[str, str]]:
    max_len = max(200, settings.rag_chunk_max_chars)
    all_chunks: list[dict[str, str]] = []
    for fname in _KB_FILES:
        path = KNOWLEDGE_DIR / role_id / fname
        if not path.is_file():
            continue
        body = path.read_text(encoding="utf-8").strip()
        if not body:
            continue
        all_chunks.extend(_chunk_markdown(body, fname, max_len))
    return all_chunks


def _cache_path(role_id: str) -> Path:
    return _CACHE_DIR / f"{role_id}.json"


def _file_mtimes(role_id: str) -> dict[str, float]:
    mt: dict[str, float] = {}
    for fname in _KB_FILES:
        path = KNOWLEDGE_DIR / role_id / fname
        if path.is_file():
            mt[fname] = path.stat().st_mtime
    return mt


def _try_load_cache(
    role_id: str, chunks: list[dict[str, str]]
) -> list[list[float]] | None:
    path = _cache_path(role_id)
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if raw.get("version") != settings.rag_cache_version:
        return None
    if raw.get("model") != settings.embedding_model:
        return None
    disk_m = raw.get("mtimes") or {}
    cur_m = _file_mtimes(role_id)
    if disk_m != cur_m:
        return None
    saved_chunks = raw.get("chunks")
    embs = raw.get("embeddings")
    if not isinstance(saved_chunks, list) or not isinstance(embs, list):
        return None
    if len(saved_chunks) != len(embs) or len(saved_chunks) != len(chunks):
        return None
    for a, b in zip(saved_chunks, chunks):
        if not isinstance(a, dict) or a.get("text") != b.get("text") or a.get("source") != b.get("source"):
            return None
    out: list[list[float]] = []
    for row in embs:
        if not isinstance(row, list):
            return None
        out.append([float(x) for x in row])
    return out


def _save_cache(
    role_id: str,
    chunks: list[dict[str, str]],
    embeddings: list[list[float]],
) -> None:
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(role_id)
    payload = {
        "version": settings.rag_cache_version,
        "model": settings.embedding_model,
        "mtimes": _file_mtimes(role_id),
        "chunks": chunks,
        "embeddings": embeddings,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _cosine_sim_matrix(query_vec: np.ndarray, doc_matrix: np.ndarray) -> np.ndarray:
    """query_vec (d,), doc_matrix (n, d) -> (n,)"""
    q = query_vec.astype(np.float64)
    d = doc_matrix.astype(np.float64)
    qn = np.linalg.norm(q)
    dn = np.linalg.norm(d, axis=1, keepdims=True)
    dn = np.where(dn == 0, 1e-12, dn)
    if qn == 0:
        return np.zeros(d.shape[0])
    return (d @ q) / (dn.flatten() * qn)


async def _embed_all_chunks(role_id: str, chunks: list[dict[str, str]]) -> list[list[float]]:
    cached = _try_load_cache(role_id, chunks)
    if cached is not None:
        return cached
    texts = [c["text"] for c in chunks]
    batch = max(1, settings.rag_embed_batch_size)
    all_emb: list[list[float]] = []
    for i in range(0, len(texts), batch):
        part = texts[i : i + batch]
        all_emb.extend(await embed_texts(part))
    _save_cache(role_id, chunks, all_emb)
    return all_emb


def _select_by_similarity(
    chunks: list[dict[str, str]],
    embeddings: list[list[float]],
    query_embedding: list[float],
    max_chars: int,
) -> str:
    if not chunks:
        return ""
    q = np.array(query_embedding, dtype=np.float64)
    mat = np.array(embeddings, dtype=np.float64)
    sims = _cosine_sim_matrix(q, mat)
    order = np.argsort(-sims)
    blocks: list[str] = []
    sep = "\n\n---\n\n"
    header = "（以下片段由向量检索按与当前语境的相关性选取，非知识库全文）"
    used = len(header)

    for idx in order:
        ch = chunks[int(idx)]
        block = f"【{ch['source']} · 相关度片段】\n{ch['text']}"
        add = (sep if blocks else "\n\n") + block
        if used + len(add) > max_chars:
            continue
        blocks.append(block)
        used += len(add)
        if used >= max_chars * 0.96:
            break

    if not blocks:
        return ""
    return header + sep + sep.join(blocks)


async def retrieve_knowledge_excerpt(
    role_id: str,
    *,
    query: str,
    max_chars: int | None = None,
) -> str:
    """
    按 query 语义检索知识库片段；失败或未开启 RAG 时回退全文拼接。
    """
    q = (query or "").strip()
    if not q:
        q = f"{role_id} 校招面试 技术基础"

    if not settings.rag_enabled:
        return load_knowledge_excerpt(role_id, max_chars=max_chars or 18000)

    chunks = _load_chunks_for_role(role_id)
    if not chunks:
        return load_knowledge_excerpt(role_id, max_chars=max_chars or 18000)

    limit = max_chars if max_chars is not None else 8000

    try:
        doc_embs = await _embed_all_chunks(role_id, chunks)
        q_embs = await embed_texts([q[:8000]])
        body = _select_by_similarity(chunks, doc_embs, q_embs[0], limit)
        if not body.strip():
            return load_knowledge_excerpt(role_id, max_chars=limit)
        return body
    except (EmbeddingError, OSError, ValueError, TypeError):
        return load_knowledge_excerpt(role_id, max_chars=limit)
