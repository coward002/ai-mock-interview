"""
阿里云百炼 Qwen-ASR：通过 OpenAI 兼容 /v1/chat/completions 上传音频（Base64 Data URL）。

文档：https://help.aliyun.com/zh/model-studio/qwen-asr-api-reference
与聊天共用 LLM_API_BASE、LLM_API_KEY。
"""

from __future__ import annotations

import base64

import httpx

from app.config import settings


class ASRError(Exception):
    """语音识别调用失败。"""


async def transcribe_bytes(
    audio_bytes: bytes,
    *,
    mime_type: str = "audio/wav",
    language: str = "zh",
) -> str:
    key = (settings.llm_api_key or "").strip()
    if not key:
        raise ASRError("未配置 LLM_API_KEY：语音识别与聊天共用百炼 API-KEY")

    max_raw = max(1024, int(settings.asr_max_upload_bytes))
    if len(audio_bytes) > max_raw:
        raise ASRError(f"音频过大（>{max_raw} 字节），请缩短录音；Base64 后需满足百炼单请求限制")

    b64 = base64.b64encode(audio_bytes).decode("ascii")
    data_uri = f"data:{mime_type};base64,{b64}"

    base = settings.llm_api_base.rstrip("/")
    url = f"{base}/chat/completions"

    payload: dict = {
        "model": (settings.asr_model or "qwen3-asr-flash").strip(),
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_audio",
                        "input_audio": {"data": data_uri},
                    }
                ],
            }
        ],
        "stream": False,
        "asr_options": {
            "language": language,
            "enable_itn": bool(settings.asr_enable_itn),
        },
    }

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=float(settings.asr_timeout_sec)) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        detail = resp.text[:2000] if resp.text else resp.reason_phrase
        raise ASRError(f"百炼语音识别失败 HTTP {resp.status_code}: {detail}")

    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        raise ASRError(f"百炼语音识别无 choices: {data!r:.500}")

    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if content is None or not str(content).strip():
        raise ASRError("百炼语音识别返回空文本")

    return str(content).strip()
