"""岗位 Markdown 知识库文件读取（全文拼接，供 RAG 回退或非检索模式使用）。"""

from pathlib import Path

from app.services.paths import PROJECT_ROOT

KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"

_KB_FILES = (
    "core_stack.md",
    "common_points.md",
    "answer_examples.md",
)


def load_knowledge_excerpt(role_id: str, max_chars: int = 18000) -> str:
    chunks: list[str] = []
    for fname in _KB_FILES:
        path = KNOWLEDGE_DIR / role_id / fname
        if path.is_file():
            body = path.read_text(encoding="utf-8").strip()
            if body:
                chunks.append(body)
    text = "\n\n---\n\n".join(chunks)
    if len(text) > max_chars:
        return text[: max_chars - 20] + "\n\n…（已截断）"
    return text
