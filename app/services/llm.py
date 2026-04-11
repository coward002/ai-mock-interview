import httpx

from app.config import settings


class LLMError(Exception):
    """大模型调用失败。"""


async def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.7,
    timeout_sec: float = 120.0,
) -> str:
    """
    调用阿里云百炼 OpenAI 兼容接口：POST .../v1/chat/completions
    messages 示例: [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
    """
    key = (settings.llm_api_key or "").strip()
    if not key:
        raise LLMError("未配置 LLM_API_KEY：请在项目根目录 .env 中填写百炼 API-KEY")

    base = settings.llm_api_base.rstrip("/")
    url = f"{base}/chat/completions"

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": temperature,
    }
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=timeout_sec) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        detail = resp.text[:2000] if resp.text else resp.reason_phrase
        raise LLMError(f"百炼接口错误 HTTP {resp.status_code}: {detail}")

    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        raise LLMError(f"百炼返回无 choices: {data!r:.500}")

    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if content is None or (isinstance(content, str) and not content.strip()):
        raise LLMError(f"百炼返回空内容: {data!r:.500}")

    return content if isinstance(content, str) else str(content)
