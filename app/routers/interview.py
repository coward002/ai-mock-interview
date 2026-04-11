from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.services.llm import LLMError, chat_completion
from app.services.role_catalog import build_system_prompt, list_role_summaries

router = APIRouter(prefix="/interview", tags=["interview"])


class RoleSummary(BaseModel):
    role_id: str
    role_name: str
    description: str


class InterviewStartRequest(BaseModel):
    role_id: str = Field(
        ...,
        min_length=1,
        description="岗位 ID：java_backend | web_frontend | python_algorithm",
    )


class InterviewStartResponse(BaseModel):
    role_id: str
    role_name: str
    system_prompt: str = Field(
        ...,
        description="后续 POST /chat 时，messages 第一条用 role=system、content=本字段",
    )
    assistant_message: str = Field(
        ...,
        description="面试官开场与首问，对应 role=assistant",
    )
    max_user_turns: int = Field(
        ...,
        description="候选人最多作答几轮（用户消息条数），与 POST /chat 截止逻辑一致",
    )


@router.get("/roles", response_model=list[RoleSummary])
def get_roles():
    """列出 data/ 下已配置的面试岗位。"""
    return list_role_summaries()


@router.post("/start", response_model=InterviewStartResponse)
async def start_interview(body: InterviewStartRequest):
    """
    选定岗位后调用：返回完整 system 提示词与面试官首轮发言。
    前端/客户端后续多轮对话请使用 POST /chat，messages 顺序建议：
    [system, assistant, user, assistant, user, ...]
    """
    try:
        system_prompt = await build_system_prompt(body.role_id)
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"未知岗位或未找到题库/提示词: {body.role_id}",
        ) from None

    # 从 system 里解析岗位名（避免重复读文件）
    role_name = body.role_id
    for line in system_prompt.splitlines():
        if line.startswith("目标岗位："):
            role_name = line.replace("目标岗位：", "").strip() or role_name
            break

    user_instruction = (
        "候选人已进入面试间。本场为「校招一面」模拟，请从【开场 + 自我介绍】开始："
        "先用两三句话说明本轮流程与大致时长（约三十多分钟）；"
        "然后请候选人做约 1～2 分钟自我介绍（教育背景、项目/实习、擅长方向等）。"
        "本阶段不要提出专业技术大题，只做与经历相关的简短追问（若有）。"
        "自我介绍结束后，再进入下一环节的专业/项目问题。"
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_instruction},
    ]
    try:
        opening = await chat_completion(messages, temperature=0.6)
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    return InterviewStartResponse(
        role_id=body.role_id,
        role_name=role_name,
        system_prompt=system_prompt,
        assistant_message=opening.strip(),
        max_user_turns=max(1, settings.interview_max_user_turns),
    )
