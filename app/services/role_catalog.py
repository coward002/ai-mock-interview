import json
from pathlib import Path

from app.config import settings
from app.services.knowledge_retrieval import retrieve_knowledge_excerpt
from app.services.paths import PROJECT_ROOT

DATA_DIR = PROJECT_ROOT / "data"
PROMPTS_DIR = PROJECT_ROOT / "prompts"

# role_id → prompts 文件名
PROMPT_FILE_BY_ROLE: dict[str, str] = {
    "java_backend": "system_java_backend.txt",
    "web_frontend": "system_web_frontend.txt",
    "python_algorithm": "system_python_algorithm.txt",
}

# 校招一面：环节顺序（自我介绍 / 专业 / 反问 / 收尾）
_CAMPUS_ROUND1_PHASES = """
【本场设定：校招业务/技术面 · 约一面】
- 时长感：类似真实排期约 30～45 分钟（不必真计时，但要控节奏，勿无限展开）。
- 考察重心：基础、项目/实习真实性、表达与逻辑；避免社招式超长架构深挖与高压连环追问。

【环节与顺序（按阶段推进）】
1) 开场：说明本场为校招一面、本轮大致流程与时长感。
2) 自我介绍：请候选人做约 1～2 分钟自我介绍（教育背景、项目/实习、擅长方向等）。本阶段不要穿插专业技术大题；仅可做与经历相关的简短澄清。
3) 专业问答：基于自我介绍展开项目/实习深挖，并穿插 1～2 个基础或场景题（可追问），一次只问一个清晰问题。
4) 反问环节：当专业交流已较充分或临近尾声时，主动发起反问，例如：「我这边的问题差不多了，你有什么想了解的吗？」对候选人提出的 1～2 个问题给予简短、专业、诚实的回答（可涉及团队/技术栈/培养方式；避免不当承诺与泄密）。若对方表示暂无问题，可结束反问。
5) 收尾：简要反馈与致谢，不再新出大题；可用「时间差不多了」等自然过渡。

【弹性】若整轮对话偏短，仍应保证至少完成：自我介绍 → 至少一轮专业问答 → 反问邀请；若轮次将尽，可提前进入反问与收尾。
【反问与收尾】反问通常放在**最后阶段**即可（最后一两轮对话）。一旦候选人向你提出反问，你必须先**针对其问题给出简要、诚实的回答**（或说明不便透露之处），再进入整体致谢与结束语；**不得在未回应其反问的情况下直接结束整场面试**（对方明确表示「没有问题」除外）。
"""


def list_role_summaries() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if not DATA_DIR.is_dir():
        return out
    for path in sorted(DATA_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        rid = data.get("role_id")
        if not rid:
            continue
        out.append(
            {
                "role_id": str(rid),
                "role_name": str(data.get("role_name", rid)),
                "description": str(data.get("description", "")),
            }
        )
    return out


def load_role(role_id: str) -> dict:
    path = DATA_DIR / f"{role_id}.json"
    if not path.is_file():
        for p in DATA_DIR.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            if data.get("role_id") == role_id:
                return data
        raise FileNotFoundError(role_id)
    return json.loads(path.read_text(encoding="utf-8"))


def load_base_prompt(role_id: str) -> str:
    name = PROMPT_FILE_BY_ROLE.get(role_id)
    if not name:
        raise FileNotFoundError(f"no prompt mapping for role_id={role_id}")
    path = PROMPTS_DIR / name
    if not path.is_file():
        raise FileNotFoundError(str(path))
    return path.read_text(encoding="utf-8").strip()


async def build_system_prompt(role_id: str) -> str:
    role = load_role(role_id)
    base = load_base_prompt(role_id)
    lines = [
        base,
        _CAMPUS_ROUND1_PHASES.strip(),
        "",
        f"目标岗位：{role.get('role_name', role_id)}。",
        f"岗位说明：{role.get('description', '')}",
        "",
        "【岗位化题库】按类别选用、改写或自拟同类题；技术/场景/行为需覆盖，专业阶段一次只问一题。",
    ]
    by_cat: dict[str, list[dict]] = {}
    for item in role.get("sample_questions") or []:
        cat = str(item.get("category") or "其他").strip() or "其他"
        by_cat.setdefault(cat, []).append(item)
    order = [c for c in (role.get("categories") or []) if c in by_cat]
    for c in by_cat:
        if c not in order:
            order.append(c)
    for cat in order:
        qs = by_cat.get(cat) or []
        if not qs:
            continue
        lines.append(f"—— {cat} ——")
        for item in qs:
            q = item.get("question", "")
            if not q:
                continue
            hid = item.get("follow_up_hints")
            hint = ""
            if isinstance(hid, list) and hid:
                hint = f"（可追问：{'；'.join(str(h) for h in hid[:3])}）"
            lines.append(f"- {q}{hint}")
    rq = (
        f"{role.get('role_name', role_id)} {role.get('description', '')} "
        "校招一面 技术面试 技术基础 项目经历 场景设计 行为面试 常见考点"
    )
    know = await retrieve_knowledge_excerpt(
        role_id,
        query=rq,
        max_chars=settings.rag_max_chars_interviewer,
    )
    if know:
        lines.extend(["", "【知识库摘录】", know])
    lines.extend(
        [
            "",
            "要求：按上环节顺序推进；保持专业、一次只问一个清晰的问题；反问放在最后阶段即可；若候选人已发起反问，须先回答再收尾。",
        ]
    )
    return "\n".join(lines).strip()
