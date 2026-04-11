import json
import re
from typing import Any

from app.services.expression_signals import (
    build_expression_signal_bundle,
    get_expression_summary_for_report,
)
from app.services.llm import LLMError, chat_completion
from app.config import settings
from app.services.knowledge_retrieval import retrieve_knowledge_excerpt

_REPORT_SYSTEM = """你是面试评估助手。根据给定的岗位名称与面试对话记录（仅候选人与面试官往返），在「面试结束后」输出一份评估报告（以下模块均在同一 JSON 中给出）。

报告须包含三大块（文字向）：
1）多维度得分 scores（含综合分 overall）；
2）表达与互动分析 expression_analysis；
3）个性化提升计划 personalized_plan。
另含综合亮点/可改进、整体评价、通用练习建议等。

输出要求：必须只输出一个 JSON 对象，不要多余说明文字；不要用 markdown 代码块包裹。键与结构如下（所有分数字段为 0～100 的整数）：

{
  "scores": {
    "overall": 整数,
    "technical": 整数,
    "communication": 整数,
    "logic": 整数,
    "structure": 整数,
    "role_fit": 整数
  },
  "expression_analysis": {
    "highlights": ["2-4条字符串，表达上的亮点：如结论先行、举例具体、节奏适中"],
    "issues": ["1-4条字符串，可改进点：如铺垫过长、术语未解释、条理性不足等"],
    "interaction": "一句中文，简评与面试官互动、听题是否到位、追问应对等",
    "multimodal_notes": "2-4句中文：结合【表达侧客观指标】中的 speed_analysis（语速分析）、clarity_analysis（清晰度分析）、confidence_analysis（自信度分析）进行综合评价。必须引用具体的分数和等级，如'语速评分XX分，处于正常范围'。须声明：非声学/面部情感识别，仅为文本+STT元数据的综合推断。"
  },
  "strengths": ["2-4条字符串，综合亮点（可含技术/项目）"],
  "improvements": ["2-4条字符串，综合可改进处"],
  "summary": "一段中文整体评价",
  "practice_suggestions": ["2-3条通用练习建议"],
  "personalized_plan": {
    "focus_areas": ["2-4条：结合本场薄弱点与目标岗位，优先补强的方向"],
    "next_steps": ["2-4条：具体可执行动作，如复盘某类题、补充某知识点、模拟面试频次等"],
    "mock_topics": ["1-3条：若再面试建议重点准备的专题或追问"]
  }
}

说明：
- scores.overall：整场面试「综合得分」，用于长期趋势对比（与下方各维分自洽，略体现权重：技术/岗位相关可略重，但不必公式化）。
- scores.technical：技术/专业回答的正确性、深度与岗位相关度。
- scores.communication：语言清晰度、流畅度。
- scores.logic：条理、因果与应变。
- scores.structure：回答是否结构化（如 STAR、分层论述、先结论后展开）。
- scores.role_fit：经历与叙述是否贴合岗位、项目可信度与匹配感。
- expression_analysis 专门做「表达与互动」细粒度分析，避免与 strengths 完全重复；highlights/issues 宜具体、可执行。
- multimodal_notes 必须引用【表达侧客观指标】中的具体数据（语速评分、清晰度评分、自信度评分等），不得编造不存在的生理情感数据。
- personalized_plan 必须结合对话中实际暴露的薄弱点与岗位名称，避免泛泛而谈；next_steps 要可落地（本周能做什么）。

若提供了岗位知识库摘录，可对照其中核心考点判断覆盖情况（不必逐条点名，融入评价即可）。"""


def _parse_report_json(text: str) -> dict:
    raw = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if m:
        raw = m.group(1).strip()
    return json.loads(raw)


def _dialogue_for_report(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role not in ("user", "assistant"):
            continue
        item: dict[str, Any] = {"role": role, "content": str(m.get("content") or "")}
        if role == "user" and isinstance(m.get("meta"), dict):
            item["meta"] = m["meta"]
        out.append(item)
    return out


def _as_int_0_100(v: Any) -> int | None:
    if v is None:
        return None
    try:
        x = int(float(v))
    except (TypeError, ValueError):
        return None
    return max(0, min(100, x))


def infer_overall_score(scores: dict[str, Any]) -> int | None:
    """综合分：优先用 scores.overall；缺失时用各维度均值（与绘图、旧报告兼容）。"""
    o = _as_int_0_100(scores.get("overall"))
    if o is not None:
        return o
    nums = [
        _as_int_0_100(scores.get(k))
        for k in ("technical", "communication", "logic", "structure", "role_fit")
    ]
    nums = [n for n in nums if n is not None]
    if not nums:
        return None
    return int(round(sum(nums) / len(nums)))


def normalize_report(data: dict[str, Any]) -> dict[str, Any]:
    """补全缺省字段，兼容旧版仅含三维得分的报告。"""
    out = dict(data)
    raw_scores = out.get("scores")
    if not isinstance(raw_scores, dict):
        raw_scores = {}
    scores: dict[str, Any] = {}
    for key in ("technical", "communication", "logic", "structure", "role_fit"):
        scores[key] = _as_int_0_100(raw_scores.get(key))
    scores["overall"] = _as_int_0_100(raw_scores.get("overall"))
    if scores.get("overall") is None:
        scores["overall"] = infer_overall_score(scores)
    out["scores"] = scores

    ea = out.get("expression_analysis")
    if not isinstance(ea, dict):
        ea = {}
    out["expression_analysis"] = {
        "highlights": ea.get("highlights") if isinstance(ea.get("highlights"), list) else [],
        "issues": ea.get("issues") if isinstance(ea.get("issues"), list) else [],
        "interaction": ea.get("interaction") if isinstance(ea.get("interaction"), str) else "",
        "multimodal_notes": ea.get("multimodal_notes") if isinstance(ea.get("multimodal_notes"), str) else "",
    }

    pp = out.get("personalized_plan")
    if not isinstance(pp, dict):
        pp = {}
    out["personalized_plan"] = {
        "focus_areas": pp.get("focus_areas") if isinstance(pp.get("focus_areas"), list) else [],
        "next_steps": pp.get("next_steps") if isinstance(pp.get("next_steps"), list) else [],
        "mock_topics": pp.get("mock_topics") if isinstance(pp.get("mock_topics"), list) else [],
    }

    for list_key in ("strengths", "improvements", "practice_suggestions"):
        v = out.get(list_key)
        if not isinstance(v, list):
            out[list_key] = []
    if not isinstance(out.get("summary"), str):
        out["summary"] = str(out.get("summary") or "")

    return out


def _validate_core_scores(scores: dict[str, Any]) -> None:
    """三维核心分至少要有可用整数（模型常返回）。"""
    core = ("technical", "communication", "logic")
    if all(scores.get(k) is None for k in core):
        raise ValueError("评估结果 scores 缺少 technical / communication / logic 的有效分值")


async def generate_interview_report(
    role_name: str,
    messages: list[dict[str, Any]],
    *,
    role_id: str | None = None,
) -> dict:
    dialogue = _dialogue_for_report(messages)
    if not dialogue:
        raise ValueError("没有可评估的对话内容（至少需要用户与面试官的对话）")

    payload = json.dumps(dialogue, ensure_ascii=False, indent=2)
    signals = build_expression_signal_bundle(messages)
    signals_json = json.dumps(signals, ensure_ascii=False, indent=2)

    # 获取简化摘要，用于报告展示
    expression_summary = get_expression_summary_for_report(messages)

    kb = ""
    if role_id:
        user_lines = [
            str(m.get("content") or "")
            for m in dialogue
            if m.get("role") == "user"
        ]
        tail = "\n".join(user_lines)[-6500:]
        rag_query = f"岗位：{role_name}。根据以下候选人作答摘录，检索最相关的面试考点与答题参考：\n{tail}"
        excerpt = await retrieve_knowledge_excerpt(
            role_id,
            query=rag_query,
            max_chars=settings.rag_max_chars_report,
        )
        if excerpt:
            kb = f"\n\n【岗位知识库摘录（向量检索 RAG，用于对照评价，非对话原文）】\n{excerpt}"
    user = (
        f"岗位：{role_name}\n\n"
        f"【表达侧客观指标（文本统计 + 语音转写元数据，供 multimodal_notes 引用）】\n{signals_json}\n\n"
        f"对话记录（user 消息可含 meta 字段）：\n{payload}{kb}"
    )
    llm_messages = [
        {"role": "system", "content": _REPORT_SYSTEM},
        {"role": "user", "content": user},
    ]
    try:
        text = await chat_completion(llm_messages, temperature=0.35)
    except LLMError:
        raise
    try:
        data = _parse_report_json(text)
    except (json.JSONDecodeError, TypeError) as e:
        raise ValueError(f"模型返回无法解析为 JSON：{e}") from e

    if not isinstance(data, dict):
        raise ValueError("评估结果格式错误")

    data = normalize_report(data)
    scores = data.get("scores") or {}
    if not isinstance(scores, dict):
        raise ValueError("评估结果缺少 scores")
    _validate_core_scores(scores)

    # 将表达分析摘要添加到报告中
    data["expression_metrics"] = expression_summary

    return data
