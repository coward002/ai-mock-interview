from copy import deepcopy

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.services.followup_hints import (
    append_to_system_message,
    build_followup_rhythm_block,
    last_user_content,
)
from app.services.llm import LLMError, chat_completion

router = APIRouter(prefix="/chat", tags=["chat"])

_CLOSING_SUFFIX = (
    "\n\n【系统指令】候选人本轮用户发言已达系统允许的上限，本条须作为「面试收束回复」。"
    "若候选人本条是在**反问**（询问团队/业务/培养等）：请先**简要、诚实回答**其关心点，"
    "再给出整体面试小结：肯定亮点、可改进处（语气友好），致谢并明确**本次面试结束**。"
    "若本条不是反问而是专业作答的收尾：则直接小结与致谢结束。"
    "不要再提出新的技术大题或继续追问。"
)


def _with_closing_system(msgs: list[dict[str, str]]) -> list[dict[str, str]]:
    out = deepcopy(msgs)
    for i, m in enumerate(out):
        if m.get("role") == "system":
            out[i] = {
                **m,
                "content": (m.get("content") or "") + _CLOSING_SUFFIX,
            }
            return out
    return msgs


class ChatMessageIn(BaseModel):
    role: str = Field(..., description="system | user | assistant")
    content: str = Field(..., min_length=1)
    meta: dict | None = Field(
        default=None,
        description="可选：input_mode、stt_confidence_avg 等；调大模型时剥离；用于前端会话及生成报告时的表达侧分析",
    )


class ChatRequest(BaseModel):
    messages: list[ChatMessageIn] = Field(..., min_length=1)
    temperature: float | None = Field(default=0.7, ge=0, le=2)
    role_id: str | None = Field(
        default=None,
        description="面试岗位 ID（如 java_backend），用于服务端关键词追问与节奏提示；不传则仅走原 system 提示",
    )


class ChatResponse(BaseModel):
    content: str
    interview_ended: bool = Field(
        False,
        description="为 True 表示本轮为规定轮次内的收尾回复，不应再继续出题",
    )
    user_turns: int = Field(0, description="当前对话中用户消息条数（作答轮数）")
    max_user_turns: int = Field(
        0,
        description="配置的最大作答轮数，与 settings.interview_max_user_turns 一致",
    )


@router.post("", response_model=ChatResponse)
async def chat(body: ChatRequest):
    """
    使用 .env 中的百炼配置，按 OpenAI 格式多轮对话。
    当用户消息条数达到 interview_max_user_turns 时，自动注入收尾指令，返回 interview_ended=true。
    超过该条数则 400。
    """
    msgs = [{"role": m.role, "content": m.content} for m in body.messages]
    max_turns = max(1, settings.interview_max_user_turns)
    user_n = sum(1 for m in body.messages if m.role == "user")

    if user_n > max_turns:
        raise HTTPException(
            status_code=400,
            detail=(
                f"已达到最大作答轮次（{max_turns}）。"
                "请点击「结束并重选」或在本机 .env 中增大 INTERVIEW_MAX_USER_TURNS 后重启服务。"
            ),
        )

    closing = user_n >= max_turns
    if not closing and body.role_id:
        hint = build_followup_rhythm_block(
            body.role_id.strip() or None,
            last_user_content(msgs),
            user_turns=user_n,
            max_turns=max_turns,
        )
        msgs = append_to_system_message(msgs, hint)

    to_send = _with_closing_system(msgs) if closing else msgs

    try:
        text = await chat_completion(to_send, temperature=body.temperature or 0.7)
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    return ChatResponse(
        content=text,
        interview_ended=closing,
        user_turns=user_n,
        max_user_turns=max_turns,
    )
