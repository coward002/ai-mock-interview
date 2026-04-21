"""
表达分析模块：从对话中抽取「表达侧」客观信号。

支持：
1. 文本启发式分析：填充词、迟疑词、结构化信号
2. 语音元数据分析：语速、清晰度、自信度
3. 多模态综合评分

注意：本模块基于文本统计与浏览器STT元数据，非声学/面部情感识别。
"""

from __future__ import annotations

import re
from typing import Any


# ============================================================
# 文本模式定义
# ============================================================

# 常见口语填充词（仅作粗略统计）
_FILLER_PAT = re.compile(
    r"(?:^|[\s，。、])(?:嗯|啊|那个|就是|然后|呃|对吧|怎么说呢|其实|这个|那么|所以说)[，。\s]?",
    re.MULTILINE,
)

# 偏迟疑/模糊表述（启发式「自信度」文本代理）
_HEDGE_PAT = re.compile(
    r"(?:可能|也许|大概|不太确定|好像|应该|我记得|貌似|有点忘了|不太清楚|不确定|大概是|或许是)",
    re.IGNORECASE,
)

# 偏肯定/结构化信号
_ASSERT_PAT = re.compile(
    r"(?:首先|其次|最后|综上|因此|所以|结论是|分为|第一|第二|第三|总结一下|简单来说|具体来说|STAR|背景|任务|行动|结果|一方面|另一方面)",
    re.IGNORECASE,
)

# 专业术语/技术词汇信号（体现专业自信）
_TECH_SIGNAL_PAT = re.compile(
    r"(?:实现了|设计了|优化了|解决了|负责了|主导了|完成了|架构|方案|思路|原理|机制|策略)",
    re.IGNORECASE,
)


# ============================================================
# 语速分析常量
# ============================================================

# 正常语速范围（字/分钟），参考中文口语
SPEED_SLOW = 120      # 偏慢
SPEED_NORMAL_MIN = 150
SPEED_NORMAL_MAX = 220
SPEED_FAST = 260      # 偏快

# STT置信度阈值
STT_CONFIDENCE_HIGH = 0.85
STT_CONFIDENCE_LOW = 0.65


def _safe_str(s: Any) -> str:
    return str(s or "").strip()


def _clamp(value: float, min_val: float = 0.0, max_val: float = 1.0) -> float:
    """限制值在指定范围内。"""
    return max(min_val, min(max_val, value))


# ============================================================
# 文本特征分析
# ============================================================

def analyze_user_texts(texts: list[str]) -> dict[str, Any]:
    """对用户发言做纯文本统计，供报告模型参考。"""
    if not texts:
        return {
            "user_turns": 0,
            "total_chars": 0,
            "avg_chars_per_turn": 0,
            "filler_hits_per_1000chars": 0.0,
            "hedge_hits": 0,
            "assert_hits": 0,
            "tech_signal_hits": 0,
            "filler_count": 0,
            "hedge_ratio": 0.0,
            "structure_ratio": 0.0,
        }
    joined = "\n".join(texts)
    total_chars = max(len(joined), 1)
    fillers = len(_FILLER_PAT.findall(joined))
    hedges = len(_HEDGE_PAT.findall(joined))
    asserts = len(_ASSERT_PAT.findall(joined))
    tech_signals = len(_TECH_SIGNAL_PAT.findall(joined))

    return {
        "user_turns": len(texts),
        "total_chars": len(joined),
        "avg_chars_per_turn": round(len(joined) / len(texts), 1),
        "filler_hits_per_1000chars": round(1000 * fillers / total_chars, 2),
        "hedge_hits": hedges,
        "assert_hits": asserts,
        "tech_signal_hits": tech_signals,
        "filler_count": fillers,
        "hedge_ratio": round(hedges / max(len(texts), 1), 2),  # 每轮平均迟疑次数
        "structure_ratio": round(asserts / max(len(texts), 1), 2),  # 每轮平均结构化信号
    }


# ============================================================
# 语音元数据分析
# ============================================================

def aggregate_speech_meta(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """汇总用户消息的 meta.input_mode / stt 等字段。"""
    confs: list[float] = []
    modes: list[str] = []
    durations: list[float] = []
    char_counts: list[int] = []

    for m in messages:
        if m.get("role") != "user":
            continue
        meta = m.get("meta")
        if not isinstance(meta, dict):
            continue
        im = meta.get("input_mode")
        if isinstance(im, str):
            modes.append(im)

        # STT置信度
        c = meta.get("stt_confidence_avg")
        if isinstance(c, (int, float)) and 0 <= float(c) <= 1:
            confs.append(float(c))

        # 语音时长（秒）
        dur = meta.get("speech_duration_sec")
        if isinstance(dur, (int, float)) and dur > 0:
            durations.append(float(dur))

        # 转写字数
        chars = meta.get("transcript_char_count")
        if isinstance(chars, int) and chars > 0:
            char_counts.append(chars)

    out: dict[str, Any] = {
        "voice_turn_ratio": None,
        "stt_confidence_avg": None,
        "stt_confidence_samples": len(confs),
        "total_speech_duration_sec": None,
        "avg_speech_duration_sec": None,
        "total_transcript_chars": None,
    }

    if modes:
        voice_n = sum(1 for x in modes if x == "voice")
        out["voice_turn_ratio"] = round(voice_n / len(modes), 2)
        out["voice_turn_count"] = voice_n
        out["text_turn_count"] = len(modes) - voice_n

    if confs:
        out["stt_confidence_avg"] = round(sum(confs) / len(confs), 3)
        out["stt_confidence_min"] = round(min(confs), 3)
        out["stt_confidence_max"] = round(max(confs), 3)

    if durations:
        out["total_speech_duration_sec"] = round(sum(durations), 1)
        out["avg_speech_duration_sec"] = round(sum(durations) / len(durations), 1)

    if char_counts:
        out["total_transcript_chars"] = sum(char_counts)
        out["avg_transcript_chars"] = round(sum(char_counts) / len(char_counts), 1)

    return out


# ============================================================
# 语速分析
# ============================================================

def calculate_speech_speed(
    duration_sec: float | None,
    char_count: int | None,
) -> dict[str, Any]:
    """
    计算语速（字/分钟）并评估。

    返回：
    - speed_cpm: 语速（字/分钟）
    - speed_level: 语速等级 (slow/normal/fast)
    - speed_score: 语速评分 (0-100)
    """
    if not duration_sec or duration_sec <= 0 or not char_count or char_count <= 0:
        return {
            "speed_cpm": None,
            "speed_level": None,
            "speed_score": None,
            "speed_note": "无语音数据",
        }

    # 计算语速（字/分钟）
    speed_cpm = round(char_count / duration_sec * 60, 1)

    # 评估语速等级
    if speed_cpm < SPEED_SLOW:
        level = "slow"
        note = "语速偏慢，可能影响表达效率"
        score = 60
    elif speed_cpm < SPEED_NORMAL_MIN:
        level = "slow"
        note = "语速略慢，可适当加快节奏"
        score = 75
    elif speed_cpm <= SPEED_NORMAL_MAX:
        level = "normal"
        note = "语速适中，表达节奏良好"
        score = 95
    elif speed_cpm <= SPEED_FAST:
        level = "normal"
        note = "语速略快，注意清晰度"
        score = 85
    else:
        level = "fast"
        note = "语速偏快，可能影响清晰度"
        score = 70

    return {
        "speed_cpm": speed_cpm,
        "speed_level": level,
        "speed_score": score,
        "speed_note": note,
    }


def analyze_speech_speed_from_meta(speech_meta: dict[str, Any]) -> dict[str, Any]:
    """从语音元数据计算整体语速分析。"""
    total_dur = speech_meta.get("total_speech_duration_sec")
    total_chars = speech_meta.get("total_transcript_chars")

    result = calculate_speech_speed(total_dur, total_chars)
    result["total_speech_duration_sec"] = total_dur
    result["total_transcript_chars"] = total_chars

    return result


# ============================================================
# 清晰度分析
# ============================================================

def calculate_clarity_score(
    stt_confidence_avg: float | None,
    speed_level: str | None,
    filler_ratio: float | None,
) -> dict[str, Any]:
    """
    计算清晰度评分（0-100）。

    因素：
    - STT置信度（权重50%）：反映发音清晰度
    - 语速合理性（权重30%）：过快/过慢影响清晰度
    - 填充词密度（权重20%）：过多填充词影响表达清晰度
    """
    if stt_confidence_avg is None:
        return {
            "clarity_score": None,
            "clarity_level": None,
            "clarity_factors": {},
            "clarity_note": "无语音识别数据，无法评估清晰度",
        }

    factors: dict[str, Any] = {}

    # 1. STT置信度评分（0-100）
    conf_score = stt_confidence_avg * 100
    factors["stt_confidence"] = {
        "value": stt_confidence_avg,
        "score": round(conf_score, 1),
        "weight": 0.5,
    }

    # 2. 语速评分
    speed_score = 80  # 默认值
    if speed_level == "normal":
        speed_score = 95
    elif speed_level == "slow":
        speed_score = 70
    elif speed_level == "fast":
        speed_score = 65
    factors["speed"] = {
        "level": speed_level,
        "score": speed_score,
        "weight": 0.3,
    }

    # 3. 填充词评分
    filler_score = 80
    if filler_ratio is not None:
        if filler_ratio < 1:
            filler_score = 95
        elif filler_ratio < 2:
            filler_score = 85
        elif filler_ratio < 4:
            filler_score = 70
        else:
            filler_score = 55
    factors["filler"] = {
        "ratio": filler_ratio,
        "score": filler_score,
        "weight": 0.2,
    }

    # 综合评分
    total_score = (
        conf_score * 0.5 +
        speed_score * 0.3 +
        filler_score * 0.2
    )
    total_score = round(_clamp(total_score / 100, 0, 1) * 100, 1)

    # 等级
    if total_score >= 85:
        level = "excellent"
        note = "表达清晰流畅，发音标准"
    elif total_score >= 70:
        level = "good"
        note = "表达较为清晰，有少量可改进之处"
    elif total_score >= 55:
        level = "average"
        note = "表达基本清晰，建议加强练习"
    else:
        level = "needs_improvement"
        note = "表达清晰度有待提升，建议放慢语速、减少填充词"

    return {
        "clarity_score": total_score,
        "clarity_level": level,
        "clarity_factors": factors,
        "clarity_note": note,
    }


# ============================================================
# 自信度分析
# ============================================================

def calculate_confidence_score(
    text_features: dict[str, Any],
    speech_meta: dict[str, Any],
    clarity_result: dict[str, Any],
) -> dict[str, Any]:
    """
    计算自信度评分（0-100）。

    因素：
    - 迟疑词使用（权重25%）：越少越自信
    - 结构化信号（权重25%）：越多越自信
    - 专业术语信号（权重20%）：体现专业自信
    - 清晰度（权重15%）：清晰表达体现自信
    - STT置信度（权重15%）：发音坚定度
    """
    factors: dict[str, Any] = {}

    # 1. 迟疑词评分（越少越好）
    hedge_ratio = text_features.get("hedge_ratio", 0) or 0
    hedge_score = max(0, 100 - hedge_ratio * 25)
    factors["hedge"] = {
        "ratio": hedge_ratio,
        "score": round(hedge_score, 1),
        "weight": 0.25,
    }

    # 2. 结构化信号评分
    structure_ratio = text_features.get("structure_ratio", 0) or 0
    structure_score = min(100, structure_ratio * 30 + 60)
    factors["structure"] = {
        "ratio": structure_ratio,
        "score": round(structure_score, 1),
        "weight": 0.25,
    }

    # 3. 专业术语信号
    tech_hits = text_features.get("tech_signal_hits", 0) or 0
    tech_score = min(100, tech_hits * 8 + 70)
    factors["tech_signal"] = {
        "hits": tech_hits,
        "score": round(tech_score, 1),
        "weight": 0.2,
    }

    # 4. 清晰度
    clarity_score = clarity_result.get("clarity_score")
    if clarity_score is None:
        clarity_score = 75  # 默认值
    factors["clarity"] = {
        "score": clarity_score,
        "weight": 0.15,
    }

    # 5. STT置信度
    stt_conf = speech_meta.get("stt_confidence_avg")
    if stt_conf is not None:
        stt_score = stt_conf * 100
    else:
        stt_score = 75  # 默认值
    factors["stt_confidence"] = {
        "value": stt_conf,
        "score": round(stt_score, 1),
        "weight": 0.15,
    }

    # 综合评分
    total_score = (
        hedge_score * 0.25 +
        structure_score * 0.25 +
        tech_score * 0.2 +
        clarity_score * 0.15 +
        stt_score * 0.15
    )
    total_score = round(_clamp(total_score / 100, 0, 1) * 100, 1)

    # 等级
    if total_score >= 85:
        level = "high"
        note = "表达自信从容，条理清晰，展现专业素养"
    elif total_score >= 70:
        level = "good"
        note = "表达较为自信，整体表现稳定"
    elif total_score >= 55:
        level = "average"
        note = "自信度一般，建议加强知识储备和表达训练"
    else:
        level = "needs_improvement"
        note = "自信度有待提升，建议多练习、减少迟疑表述"

    return {
        "confidence_score": total_score,
        "confidence_level": level,
        "confidence_factors": factors,
        "confidence_note": note,
    }


# ============================================================
# 综合表达分析
# ============================================================

def build_expression_signal_bundle(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """
    合并文本统计与语音元数据，生成完整的表达分析报告。
    """
    texts = [_safe_str(m.get("content")) for m in messages if m.get("role") == "user"]
    texts = [t for t in texts if t]

    # 文本特征
    text_features = analyze_user_texts(texts)

    # 语音元数据
    speech_meta = aggregate_speech_meta(messages)

    # 语速分析
    speed_result = analyze_speech_speed_from_meta(speech_meta)

    # 清晰度分析
    filler_per_1000 = text_features.get("filler_hits_per_1000chars", 0) or 0
    filler_ratio = filler_per_1000 / 100  # 转换为每100字的比例
    clarity_result = calculate_clarity_score(
        speech_meta.get("stt_confidence_avg"),
        speed_result.get("speed_level"),
        filler_ratio,
    )

    # 自信度分析
    confidence_result = calculate_confidence_score(
        text_features,
        speech_meta,
        clarity_result,
    )

    return {
        "text_features": text_features,
        "speech_meta_summary": speech_meta,
        "speed_analysis": speed_result,
        "clarity_analysis": clarity_result,
        "confidence_analysis": confidence_result,
        "note": "以上为启发式与浏览器 STT 元数据，非声学情感识别；评估须结合原文语义。",
    }


def get_expression_summary_for_report(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """
    为报告生成简化的表达分析摘要。
    返回可直接用于报告展示的数据。
    """
    bundle = build_expression_signal_bundle(messages)

    return {
        # 核心指标
        "speed_score": bundle["speed_analysis"].get("speed_score"),
        "speed_cpm": bundle["speed_analysis"].get("speed_cpm"),
        "speed_level": bundle["speed_analysis"].get("speed_level"),
        "clarity_score": bundle["clarity_analysis"].get("clarity_score"),
        "clarity_level": bundle["clarity_analysis"].get("clarity_level"),
        "confidence_score": bundle["confidence_analysis"].get("confidence_score"),
        "confidence_level": bundle["confidence_analysis"].get("confidence_level"),

        # 详细数据
        "voice_turn_ratio": bundle["speech_meta_summary"].get("voice_turn_ratio"),
        "stt_confidence_avg": bundle["speech_meta_summary"].get("stt_confidence_avg"),
        "filler_count": bundle["text_features"].get("filler_count"),
        "hedge_count": bundle["text_features"].get("hedge_hits"),
        "structure_signal_count": bundle["text_features"].get("assert_hits"),

        # 说明
        "speed_note": bundle["speed_analysis"].get("speed_note"),
        "clarity_note": bundle["clarity_analysis"].get("clarity_note"),
        "confidence_note": bundle["confidence_analysis"].get("confidence_note"),
    }


def merge_audio_analysis_results(
    messages: list[dict[str, Any]],
    audio_analyses: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    合并消息元数据与服务端音频分析结果。

    当用户使用语音上传模式时，服务端会进行完整的音频分析
    （Qwen-ASR + librosa），包括音调、音量、停顿等特征。

    参数：
    - messages: 对话消息列表
    - audio_analyses: 可选的服务端音频分析结果列表

    返回：增强的表达分析报告
    """
    # 基础分析
    bundle = build_expression_signal_bundle(messages)

    # 如果有服务端音频分析结果，进行增强
    if audio_analyses:
        pitch_stabilities = []
        volume_stabilities = []
        pause_counts = []
        pause_ratios = []

        for analysis in audio_analyses:
            if not isinstance(analysis, dict):
                continue

            # 提取音频特征
            audio_features = analysis.get("audio_features", {})
            pitch_stats = audio_features.get("pitch_stats", {})
            volume_stats = audio_features.get("volume_stats", {})
            pause_stats = audio_features.get("pause_stats", {})

            if pitch_stats.get("stability") is not None:
                pitch_stabilities.append(pitch_stats["stability"])
            if volume_stats.get("stability") is not None:
                volume_stabilities.append(volume_stats["stability"])
            if pause_stats.get("count") is not None:
                pause_counts.append(pause_stats["count"])
            if pause_stats.get("pause_ratio") is not None:
                pause_ratios.append(pause_stats["pause_ratio"])

        # 计算平均值
        if pitch_stabilities:
            bundle["audio_features"] = {
                "avg_pitch_stability": round(sum(pitch_stabilities) / len(pitch_stabilities), 3),
                "avg_volume_stability": round(sum(volume_stabilities) / len(volume_stabilities), 3) if volume_stabilities else None,
                "avg_pause_count": round(sum(pause_counts) / len(pause_counts), 1) if pause_counts else 0,
                "avg_pause_ratio": round(sum(pause_ratios) / len(pause_ratios), 3) if pause_ratios else 0,
            }

            # 更新清晰度分析（加入音频特征）
            clarity = bundle.get("clarity_analysis", {})
            clarity_factors = clarity.get("clarity_factors", {})

            # 添加音调稳定性因素
            avg_pitch = bundle["audio_features"]["avg_pitch_stability"]
            clarity_factors["pitch_stability"] = {
                "value": avg_pitch,
                "score": round(avg_pitch * 100, 1),
                "weight": 0.15,
            }

            # 添加音量稳定性因素
            avg_volume = bundle["audio_features"].get("avg_volume_stability")
            if avg_volume is not None:
                clarity_factors["volume_stability"] = {
                    "value": avg_volume,
                    "score": round(avg_volume * 100, 1),
                    "weight": 0.1,
                }

            # 重新计算清晰度评分
            base_score = clarity.get("clarity_score", 75)
            audio_boost = (avg_pitch * 5 + (avg_volume or 0.7) * 3)
            new_score = min(100, base_score + audio_boost)
            clarity["clarity_score"] = round(new_score, 1)

            # 更新自信度分析
            confidence = bundle.get("confidence_analysis", {})
            conf_factors = confidence.get("confidence_factors", {})

            # 添加音频特征到自信度因素
            conf_factors["pitch_stability"] = {
                "value": avg_pitch,
                "score": round(avg_pitch * 100, 1),
                "weight": 0.15,
            }

            if avg_volume is not None:
                conf_factors["volume_stability"] = {
                    "value": avg_volume,
                    "score": round(avg_volume * 100, 1),
                    "weight": 0.1,
                }

            # 重新计算自信度评分
            base_conf = confidence.get("confidence_score", 75)
            audio_conf_boost = (avg_pitch * 4 + (avg_volume or 0.7) * 3)
            new_conf_score = min(100, base_conf + audio_conf_boost)
            confidence["confidence_score"] = round(new_conf_score, 1)

            # 更新等级
            if new_conf_score >= 85:
                confidence["confidence_level"] = "high"
                confidence["confidence_note"] = "表达自信从容，音调音量稳定，展现专业素养"
            elif new_conf_score >= 70:
                confidence["confidence_level"] = "good"
                confidence["confidence_note"] = "表达较为自信，音调稳定，整体表现良好"

            bundle["clarity_analysis"] = clarity
            bundle["confidence_analysis"] = confidence

            # 更新note
            bundle["note"] = "以上分析结合了服务端音频特征（音调稳定性、音量稳定性、停顿分析）与文本统计。"

    return bundle
