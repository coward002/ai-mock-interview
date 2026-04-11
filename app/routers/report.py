from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.interview_report import generate_interview_report
from app.services.llm import LLMError
from app.services.report_history import save_report

router = APIRouter(prefix="/interview", tags=["interview-report"])


class ReportRequest(BaseModel):
    role_id: str = Field(..., min_length=1)
    role_name: str = Field(default="", description="展示用岗位名，空则仅用 role_id")
    messages: list[dict] = Field(..., min_length=1)
    persist: bool = Field(default=True, description="是否保存到本地 data/reports")


@router.post("/report")
async def post_report(body: ReportRequest):
    """
    根据完整对话（含 system 亦可，服务端只取 user/assistant）生成多维度评估 JSON。
    """
    msgs = []
    for m in body.messages:
        role = m.get("role")
        content = m.get("content")
        if isinstance(role, str) and isinstance(content, str):
            entry: dict = {"role": role, "content": content}
            if isinstance(m.get("meta"), dict):
                entry["meta"] = m["meta"]
            msgs.append(entry)

    name = (body.role_name or "").strip() or body.role_id
    try:
        data = await generate_interview_report(name, msgs, role_id=body.role_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except LLMError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    out = dict(data)
    if body.persist:
        rid, iso = save_report(
            role_id=body.role_id,
            role_name=name,
            report=data,
            messages=msgs,
        )
        out["report_id"] = rid
        out["saved_at"] = iso
    return out
