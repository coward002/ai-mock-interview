"""
音频分析服务：语音识别 + 音频特征提取

功能：
1. Whisper语音识别：文本转写 + 词级时间戳 + 置信度
2. librosa音频特征：音调(F0)、音量、停顿分析
3. 综合表达分析：语速、清晰度、自信度

依赖：
- openai-whisper: 语音识别
- librosa: 音频特征提取
- soundfile: 音频文件读取
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings


def normalize_cn_script(text: str) -> str:
    """Whisper 对中文偶发繁体或异体字，转为大陆简体，与界面与题库一致。"""
    if not text:
        return ""
    try:
        import zhconv

        return zhconv.convert(str(text), "zh-cn")
    except Exception:
        return str(text)


# 延迟导入，避免启动时加载大模型
_whisper_model = None
_whisper_loaded_name: str | None = None
_librosa = None
_COMMON_TERM_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("spinboodle", "Spring Boot"),
    ("spin boodle", "Spring Boot"),
    ("springboodle", "Spring Boot"),
    ("spring boo", "Spring Boot"),
    ("spring 布的", "Spring Boot"),
    ("spring 不得", "Spring Boot"),
    ("my circle", "MySQL"),
    ("my sequel", "MySQL"),
    ("my sequal", "MySQL"),
    ("my batis", "MyBatis"),
    ("read this", "Redis"),
    ("re this", "Redis"),
    ("redison", "Redis"),
    ("sirco", "SQL"),
    ("g it", "Git"),
    ("j d k", "JDK"),
    ("api", "API"),
    ("http", "HTTP"),
    ("tcp ip", "TCP/IP"),
    ("json", "JSON"),
)

_ROLE_TERM_REPLACEMENTS: dict[str, tuple[tuple[str, str], ...]] = {
    "java_backend": (
        ("spinboot", "Spring Boot"),
        ("spring cloud", "Spring Cloud"),
        ("spring mvc", "Spring MVC"),
        ("my baitis", "MyBatis"),
        ("hash map", "HashMap"),
        ("array list", "ArrayList"),
        ("re entrant lock", "ReentrantLock"),
        ("transactional", "@Transactional"),
        ("kafka", "Kafka"),
        ("rabbit mq", "RabbitMQ"),
        ("nacos", "Nacos"),
    ),
    "web_frontend": (
        ("javascript", "JavaScript"),
        ("types script", "TypeScript"),
        ("view3", "Vue3"),
        ("view2", "Vue2"),
        ("react js", "React"),
        ("node js", "Node.js"),
        ("vite", "Vite"),
        ("webpack", "Webpack"),
        ("cors", "CORS"),
        ("source map", "Source Map"),
    ),
    "python_algorithm": (
        ("none pi", "NumPy"),
        ("panda", "pandas"),
        ("cycle kit learn", "scikit-learn"),
        ("xg boost", "XGBoost"),
        ("light gbm", "LightGBM"),
        ("tensor flow", "TensorFlow"),
        ("py touch", "PyTorch"),
        ("jaccard", "Jaccard"),
    ),
}
_COMMON_CN_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("接口连调", "接口联调"),
    ("迪代", "迭代"),
    ("反存", "缓存"),
    ("硬拼", "应聘"),
    ("技术战", "技术栈"),
    ("技术战士", "技术栈是"),
    ("技术站是", "技术栈是"),
    ("我的技术战士", "我的技术栈是"),
    ("主要技术战士", "主要技术栈是"),
    ("形体", "使用 Git"),
    ("做接手", "自我介绍"),
)
_cached_hotwords_common: tuple[tuple[str, str], ...] | None = None
_cached_hotwords_role: dict[str, tuple[tuple[str, str], ...]] | None = None


def _float_or(d: dict[str, Any], key: str, default: float) -> float:
    """与 dict.get 不同：键存在但值为 None 时仍返回 default。"""
    v = d.get(key)
    return default if v is None else float(v)


def _replace_ignoring_case(text: str, src: str, dst: str) -> str:
    return re.sub(re.escape(src), dst, text, flags=re.IGNORECASE)


def _normalize_pair_rows(rows: Any) -> tuple[tuple[str, str], ...]:
    pairs: list[tuple[str, str]] = []
    if not isinstance(rows, list):
        return ()
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            continue
        src = str(row[0] or "").strip()
        dst = str(row[1] or "").strip()
        if not src or not dst:
            continue
        pairs.append((src, dst))
    return tuple(pairs)


def _load_hotwords_from_dir() -> tuple[tuple[tuple[str, str], ...], dict[str, tuple[tuple[str, str], ...]]]:
    if not settings.stt_terms_enabled:
        return (), {}
    raw_dir = str(settings.stt_terms_dir or "data/stt_hotwords").strip() or "data/stt_hotwords"
    base = Path(raw_dir)
    terms_dir = base if base.is_absolute() else Path.cwd() / base
    common_pairs: tuple[tuple[str, str], ...] = ()
    role_pairs: dict[str, tuple[tuple[str, str], ...]] = {}
    try:
        common_path = terms_dir / "common.json"
        if common_path.is_file():
            payload = json.loads(common_path.read_text(encoding="utf-8"))
            common_pairs = _normalize_pair_rows(payload.get("replacements"))
        for role_id in ("java_backend", "web_frontend", "python_algorithm"):
            role_path = terms_dir / f"{role_id}.json"
            if not role_path.is_file():
                continue
            payload = json.loads(role_path.read_text(encoding="utf-8"))
            role_pairs[role_id] = _normalize_pair_rows(payload.get("replacements"))
    except Exception:
        return (), {}
    return common_pairs, role_pairs


def _get_hotwords() -> tuple[tuple[tuple[str, str], ...], dict[str, tuple[tuple[str, str], ...]]]:
    global _cached_hotwords_common, _cached_hotwords_role
    if _cached_hotwords_common is not None and _cached_hotwords_role is not None:
        return _cached_hotwords_common, _cached_hotwords_role
    loaded_common, loaded_role = _load_hotwords_from_dir()
    _cached_hotwords_common = loaded_common
    _cached_hotwords_role = loaded_role
    return _cached_hotwords_common, _cached_hotwords_role


def _split_audio_by_silence(audio_16k: np.ndarray) -> list[tuple[int, int]]:
    """基于静音切分较长音频，返回 [start_idx, end_idx) 采样点区间。"""
    librosa = _get_librosa()
    intervals = librosa.effects.split(
        audio_16k,
        top_db=int(settings.whisper_vad_top_db),
        frame_length=2048,
        hop_length=512,
    )
    if len(intervals) == 0:
        return [(0, len(audio_16k))]

    min_samples = int(max(1, settings.whisper_vad_min_chunk_ms) * 16)
    merged: list[tuple[int, int]] = []
    cur_start, cur_end = int(intervals[0][0]), int(intervals[0][1])
    for s, e in intervals[1:]:
        s_i, e_i = int(s), int(e)
        # 相邻过近直接并段，减少句子被错误切碎
        if s_i - cur_end <= 3200:
            cur_end = e_i
            continue
        if cur_end - cur_start < min_samples:
            cur_end = e_i
            continue
        merged.append((cur_start, cur_end))
        cur_start, cur_end = s_i, e_i
    merged.append((cur_start, cur_end))
    return merged


def normalize_transcript_terms(text: str, role_id: str | None = None) -> str:
    """识别后术语归一：修正常见误识别，按岗位补充技术词。"""
    out = str(text or "").strip()
    if not out:
        return ""
    custom_common, custom_role = _get_hotwords()
    role_key = (role_id or "").strip()
    for src, dst in _COMMON_TERM_REPLACEMENTS:
        out = _replace_ignoring_case(out, src, dst)
    for src, dst in custom_common:
        out = _replace_ignoring_case(out, src, dst)
    for src, dst in _ROLE_TERM_REPLACEMENTS.get(role_key, ()):
        out = _replace_ignoring_case(out, src, dst)
    for src, dst in custom_role.get(role_key, ()):
        out = _replace_ignoring_case(out, src, dst)
    for src, dst in _COMMON_CN_REPLACEMENTS:
        out = out.replace(src, dst)
    return out


def _get_whisper_model():
    """延迟加载 Whisper；模型名以配置为准（变更后重新 load）。"""
    global _whisper_model, _whisper_loaded_name
    name = (settings.whisper_model or "base").strip()
    if _whisper_model is not None and _whisper_loaded_name == name:
        return _whisper_model
    import whisper

    _whisper_model = whisper.load_model(name)
    _whisper_loaded_name = name
    return _whisper_model


def preload_whisper_model() -> None:
    """在应用启动时调用，可省去首次语音请求的模型加载等待。"""
    _get_whisper_model()


def _get_librosa():
    """延迟导入librosa。"""
    global _librosa
    if _librosa is None:
        import librosa
        _librosa = librosa
    return _librosa


# ============================================================
# 音频预处理
# ============================================================

def load_audio_from_bytes(audio_bytes: bytes, filename: str = "audio.webm") -> tuple[np.ndarray, int]:
    """
    从字节数据加载音频，返回音频数据和采样率。

    支持格式：webm, wav, mp3, ogg, m4a
    """
    librosa = _get_librosa()
    import soundfile as sf
    import tempfile

    # 尝试直接用soundfile加载
    try:
        audio_array, sr = sf.read(io.BytesIO(audio_bytes))
        if len(audio_array.shape) > 1:
            audio_array = audio_array.mean(axis=1)  # 转为单声道
        return audio_array, sr
    except Exception as e:
        print(f"soundfile加载失败: {e}")

    # 如果soundfile失败，尝试用librosa（需要ffmpeg支持webm）
    try:
        audio_array, sr = librosa.load(io.BytesIO(audio_bytes), sr=None, mono=True)
        return audio_array, sr
    except Exception as e:
        print(f"librosa从BytesIO加载失败: {e}")

    # 最后尝试：写入临时文件后加载
    suffix = Path(filename).suffix or ".wav"
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        audio_array, sr = librosa.load(tmp_path, sr=None, mono=True)
        Path(tmp_path).unlink(missing_ok=True)
        return audio_array, sr
    except Exception as e:
        print(f"从临时文件加载失败: {e}")
        if 'tmp_path' in locals():
            Path(tmp_path).unlink(missing_ok=True)
        raise RuntimeError(f"无法加载音频文件: {e}")


# ============================================================
# Whisper语音识别
# ============================================================

def _audio_to_mono_float32(y: np.ndarray) -> np.ndarray:
    a = np.asarray(y, dtype=np.float32)
    if a.ndim > 1:
        a = a.mean(axis=1)
    return a


def _resample_to_16k(audio: np.ndarray, sr: int) -> np.ndarray:
    audio = _audio_to_mono_float32(audio)
    if sr == 16000:
        return audio
    librosa = _get_librosa()
    return librosa.resample(audio, orig_sr=sr, target_sr=16000).astype(np.float32)


def _transcribe_single_chunk(
    model: Any,
    chunk_audio_16k: np.ndarray,
    language: str,
    *,
    with_initial_prompt: bool,
) -> dict[str, Any]:
    import torch

    transcribe_kw: dict[str, Any] = {
        "fp16": torch.cuda.is_available(),
        "verbose": False,
        "beam_size": max(1, int(settings.whisper_beam_size)),
        "temperature": float(settings.whisper_temperature),
        "condition_on_previous_text": bool(settings.whisper_condition_on_previous_text),
    }
    if language:
        transcribe_kw["language"] = language
    if with_initial_prompt and (language or "").lower() in ("zh", "chinese"):
        transcribe_kw.setdefault(
            "initial_prompt",
            "以下为普通话口语，请用规范简体中文书写，专有名词可用常见英文。",
        )
    return model.transcribe(chunk_audio_16k, **transcribe_kw)


def transcribe_with_whisper_array(
    audio: np.ndarray,
    sr: int,
    language: str = "zh",
    role_id: str | None = None,
) -> dict[str, Any]:
    """
    对已加载的波形做 Whisper 转写（整段音频，无 30 秒 pad_or_trim 截断）。
    """
    model = _get_whisper_model()
    duration_sec = float(len(audio)) / float(sr)
    audio_16k = _resample_to_16k(audio, sr)
    use_vad = bool(settings.whisper_vad_enabled) and duration_sec >= float(settings.whisper_vad_min_duration_sec)
    chunks: list[tuple[int, int]]
    if use_vad:
        chunks = _split_audio_by_silence(audio_16k)
    else:
        chunks = [(0, len(audio_16k))]

    raw_text_parts: list[str] = []
    segments_out: list[dict[str, Any]] = []
    logprob_weights: list[tuple[float, float]] = []

    for idx, (s_i, e_i) in enumerate(chunks):
        chunk_audio = audio_16k[s_i:e_i]
        if len(chunk_audio) < 1600:
            continue
        chunk_offset_sec = float(s_i) / 16000.0
        raw = _transcribe_single_chunk(
            model,
            chunk_audio,
            language,
            with_initial_prompt=(idx == 0),
        )
        part = str(raw.get("text") or "").strip()
        if part:
            raw_text_parts.append(part)
        for seg in raw.get("segments") or []:
            if isinstance(seg, dict):
                start = float(seg.get("start", 0)) + chunk_offset_sec
                end = float(seg.get("end", 0)) + chunk_offset_sec
                stext = str(seg.get("text", "")).strip()
                lp = seg.get("avg_logprob")
            else:
                start = float(getattr(seg, "start", 0)) + chunk_offset_sec
                end = float(getattr(seg, "end", 0)) + chunk_offset_sec
                stext = str(getattr(seg, "text", "") or "").strip()
                lp = getattr(seg, "avg_logprob", None)
            segments_out.append(
                {
                    "start": start,
                    "end": end,
                    "text": normalize_transcript_terms(normalize_cn_script(stext), role_id=role_id),
                }
            )
            if lp is not None:
                w = max(0.001, end - start)
                logprob_weights.append((float(lp), w))

    raw_text = " ".join(raw_text_parts).strip()
    text = normalize_transcript_terms(normalize_cn_script(raw_text), role_id=role_id)

    confidence_avg: float | None = None
    if logprob_weights:
        tw = sum(w for _, w in logprob_weights)
        avg_lp = sum(lp * w for lp, w in logprob_weights) / tw
        confidence_avg = float(np.clip(np.exp(avg_lp), 0.0, 1.0))

    return {
        "text": text,
        "segments": segments_out,
        "word_timestamps": [],
        "confidence_avg": confidence_avg,
        "duration_sec": round(duration_sec, 2),
        "word_count": len(text.replace(" ", "")),
    }


def transcribe_with_whisper(
    audio_bytes: bytes,
    language: str = "zh",
    role_id: str | None = None,
) -> dict[str, Any]:
    """
    使用Whisper进行语音识别，返回详细结果。

    返回：
    - text: 完整转写文本
    - segments: 分段信息（含时间戳）
    - word_timestamps: 词级时间戳（如果可用）
    - confidence_avg: 平均置信度（按段时长加权的 avg_logprob 再 exp，并裁剪到 0~1）
    - duration_sec: 音频时长
    """
    audio_array, sr = load_audio_from_bytes(audio_bytes)
    return transcribe_with_whisper_array(audio_array, sr, language=language, role_id=role_id)

def _extract_audio_features_array(
    audio: np.ndarray,
    sr: int,
    *,
    include_pitch: bool = True,
) -> dict[str, Any]:
    """对已有波形提取特征（与 extract_audio_features 逻辑一致，避免重复解码文件）。"""
    librosa = _get_librosa()
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    duration = len(audio) / sr

    # 1. 音调（pyin 很慢）；跳过则清晰度/自信度中音调因子走默认值
    if include_pitch:
        try:
            f0, _, _ = librosa.pyin(audio, sr=sr, fmin=80, fmax=400)
            f0_values = f0[~np.isnan(f0)]
            n_f0_frames = int(len(f0))
            voiced_ratio = float(len(f0_values) / n_f0_frames) if n_f0_frames > 0 else 0.0
        except Exception:
            f0_values = np.array([])
            voiced_ratio = 0.0
    else:
        f0_values = np.array([])
        voiced_ratio = 0.0

    pitch_stats = {
        "mean_hz": float(np.mean(f0_values)) if len(f0_values) > 0 else None,
        "std_hz": float(np.std(f0_values)) if len(f0_values) > 0 else None,
        "min_hz": float(np.min(f0_values)) if len(f0_values) > 0 else None,
        "max_hz": float(np.max(f0_values)) if len(f0_values) > 0 else None,
        "voiced_ratio": voiced_ratio,
    }

    # 音调稳定性（方差越小越稳定）
    if pitch_stats["std_hz"] is not None and pitch_stats["mean_hz"] is not None:
        pitch_stability = 1 - min(pitch_stats["std_hz"] / pitch_stats["mean_hz"], 1)
        pitch_stats["stability"] = round(pitch_stability, 3)
    else:
        pitch_stats["stability"] = None

    # 2. 音量分析（RMS能量）
    rms = librosa.feature.rms(y=audio)[0]
    rms_db = librosa.amplitude_to_db(rms, ref=1.0)

    volume_stats = {
        "mean_db": float(np.mean(rms_db)),
        "std_db": float(np.std(rms_db)),
        "max_db": float(np.max(rms_db)),
        "min_db": float(np.min(rms_db)),
    }

    # 音量稳定性
    if volume_stats["std_db"] > 0:
        volume_stability = 1 - min(volume_stats["std_db"] / 20, 1)  # 20dB作为参考
        volume_stats["stability"] = round(volume_stability, 3)
    else:
        volume_stats["stability"] = 1.0

    # 3. 停顿分析（基于能量阈值）
    # 使用较短帧检测停顿
    frame_length = int(sr * 0.025)  # 25ms帧
    hop_length = int(sr * 0.010)    # 10ms步长

    rms_frames = librosa.feature.rms(y=audio, frame_length=frame_length, hop_length=hop_length)[0]

    # 静音阈值（低于平均能量的20%视为静音）
    silence_threshold = np.mean(rms_frames) * 0.2
    silent_frames = rms_frames < silence_threshold

    # 检测停顿段
    pauses: list[dict] = []
    in_pause = False
    pause_start = 0

    for i, is_silent in enumerate(silent_frames):
        time = i * hop_length / sr
        if is_silent and not in_pause:
            in_pause = True
            pause_start = time
        elif not is_silent and in_pause:
            in_pause = False
            pause_duration = time - pause_start
            if pause_duration > 0.15:  # 只记录超过150ms的停顿
                pauses.append({
                    "start": round(pause_start, 3),
                    "end": round(time, 3),
                    "duration": round(pause_duration, 3),
                })

    pause_durations = [p["duration"] for p in pauses]
    pause_stats = {
        "count": len(pauses),
        "total_duration": round(sum(pause_durations), 2) if pause_durations else 0,
        "avg_duration": round(np.mean(pause_durations), 3) if pause_durations else 0,
        "max_duration": round(max(pause_durations), 3) if pause_durations else 0,
        "pause_ratio": round(sum(pause_durations) / duration, 3) if duration > 0 else 0,
        "pauses": pauses[:20],  # 只保留前20个
    }

    out = {
        "pitch_stats": pitch_stats,
        "volume_stats": volume_stats,
        "pause_stats": pause_stats,
        "duration_sec": round(duration, 2),
    }
    if not include_pitch:
        out["pitch_skipped"] = True
    return out


def extract_audio_features(
    audio_bytes: bytes,
    sr: int | None = None,
) -> dict[str, Any]:
    """
    提取音频特征：音调、音量、停顿。

    返回：
    - pitch_stats: 音调(F0)统计
    - volume_stats: 音量统计
    - pause_stats: 停顿统计
    - energy_profile: 能量轮廓
    """
    del sr  # 保留签名兼容，实际采样率由文件决定
    audio, sr_loaded = load_audio_from_bytes(audio_bytes)
    return _extract_audio_features_array(audio, sr_loaded)


# ============================================================
# 综合表达分析
# ============================================================

def analyze_speech_expression(
    audio_bytes: bytes,
    transcript_result: dict[str, Any] | None = None,
    *,
    skip_pitch: bool | None = None,
    role_id: str | None = None,
) -> dict[str, Any]:
    """
    综合分析语音表达：语速、清晰度、自信度。

    参数：
    - audio_bytes: 音频数据
    - transcript_result: 已有的转写结果（可选，避免重复识别）
    - skip_pitch: 为 True 时跳过 pyin 音高（大幅加速）；None 时读配置 whisper_skip_pitch

    返回：完整的表达分析结果
    """
    audio, sr = load_audio_from_bytes(audio_bytes)
    do_pitch = not (settings.whisper_skip_pitch if skip_pitch is None else skip_pitch)

    # 1. 语音识别（与特征共用一次解码，省 IO/解码）
    if transcript_result is None:
        transcript_result = transcribe_with_whisper_array(audio, sr, role_id=role_id)

    # 2. 音频特征提取
    audio_features = _extract_audio_features_array(audio, sr, include_pitch=do_pitch)

    # 3. 语速分析
    speed_analysis = analyze_speed(transcript_result, audio_features)

    # 4. 清晰度分析（纳入真实语速得分）
    clarity_analysis = analyze_clarity(transcript_result, audio_features, speed_analysis)

    # 5. 自信度分析
    confidence_analysis = analyze_confidence(transcript_result, audio_features)

    return {
        "transcript": transcript_result,
        "audio_features": audio_features,
        "speed_analysis": speed_analysis,
        "clarity_analysis": clarity_analysis,
        "confidence_analysis": confidence_analysis,
    }


def analyze_speed(transcript: dict, audio_features: dict) -> dict[str, Any]:
    """分析语速。"""
    raw_dur = transcript.get("duration_sec")
    duration = float(raw_dur) if raw_dur is not None else 0.0
    word_count = transcript.get("word_count", 0)
    text = transcript.get("text", "")

    # 使用字数计算（中文）
    char_count = len(text.replace(" ", ""))

    if duration <= 0:
        return {"speed_cpm": None, "speed_level": None, "speed_score": None}

    # 计算语速（字/分钟）
    speed_cpm = round(char_count / duration * 60, 1) if duration > 0 else 0

    # 停顿分析
    pause_stats = audio_features.get("pause_stats", {})
    pause_ratio = pause_stats.get("pause_ratio", 0)

    # 语速评估
    if speed_cpm < 120:
        level = "slow"
        score = 60
        note = "语速偏慢，可能影响表达效率"
    elif speed_cpm < 150:
        level = "slow"
        score = 75
        note = "语速略慢，可适当加快节奏"
    elif speed_cpm <= 220:
        level = "normal"
        score = 95
        note = "语速适中，表达节奏良好"
    elif speed_cpm <= 260:
        level = "normal"
        score = 85
        note = "语速略快，注意清晰度"
    else:
        level = "fast"
        score = 70
        note = "语速偏快，可能影响清晰度"

    # 停顿合理性调整
    if pause_ratio > 0.4:
        score = max(score - 10, 50)
        note += "；停顿较多"
    elif pause_ratio < 0.05:
        score = max(score - 5, 60)
        note += "；停顿较少，可适当增加"

    return {
        "speed_cpm": speed_cpm,
        "speed_level": level,
        "speed_score": score,
        "speed_note": note,
        "char_count": char_count,
        "duration_sec": duration,
        "pause_count": pause_stats.get("count", 0),
        "pause_ratio": pause_ratio,
    }


def analyze_clarity(
    transcript: dict,
    audio_features: dict,
    speed_analysis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """分析清晰度。"""
    factors: dict[str, Any] = {}

    # 1. 识别置信度（权重40%）
    confidence_avg = transcript.get("confidence_avg")
    if confidence_avg is not None:
        conf_score = float(confidence_avg) * 100
    else:
        conf_score = 75.0  # 默认值
    factors["recognition_confidence"] = {
        "value": confidence_avg,
        "score": round(conf_score, 1),
        "weight": 0.4,
    }

    # 2. 音调稳定性（权重25%）
    pitch_stats = audio_features.get("pitch_stats", {})
    pitch_stability = pitch_stats.get("stability")
    if pitch_stability is not None:
        pitch_score = float(pitch_stability) * 100
    else:
        pitch_score = 75.0
    factors["pitch_stability"] = {
        "value": pitch_stability,
        "score": round(pitch_score, 1),
        "weight": 0.25,
    }

    # 3. 音量稳定性（权重20%）
    volume_stats = audio_features.get("volume_stats", {})
    volume_stability = _float_or(volume_stats, "stability", 0.7)
    volume_score = volume_stability * 100
    factors["volume_stability"] = {
        "value": volume_stability,
        "score": round(volume_score, 1),
        "weight": 0.2,
    }

    # 4. 语速合理性（权重15%）— 使用 analyze_speed 的 speed_score
    raw_sp = speed_analysis.get("speed_score") if speed_analysis else None
    if raw_sp is not None:
        speed_score = float(raw_sp)
    else:
        speed_score = 80.0
    factors["speed_factor"] = {
        "score": round(speed_score, 1),
        "weight": 0.15,
    }

    # 综合评分
    total_score = (
        conf_score * 0.4 +
        pitch_score * 0.25 +
        volume_score * 0.2 +
        speed_score * 0.15
    )

    # 等级判定
    if total_score >= 85:
        level = "excellent"
        note = "表达清晰流畅，发音标准，音调稳定"
    elif total_score >= 70:
        level = "good"
        note = "表达较为清晰，有少量可改进之处"
    elif total_score >= 55:
        level = "average"
        note = "表达基本清晰，建议加强发音练习"
    else:
        level = "needs_improvement"
        note = "表达清晰度有待提升，建议放慢语速、注意发音"

    return {
        "clarity_score": round(total_score, 1),
        "clarity_level": level,
        "clarity_factors": factors,
        "clarity_note": note,
    }


def analyze_confidence(transcript: dict, audio_features: dict) -> dict[str, Any]:
    """分析自信度。"""
    factors: dict[str, Any] = {}

    # 1. 音调稳定性（权重25%）- 自信时音调更稳定
    pitch_stats = audio_features.get("pitch_stats", {})
    pitch_stability = _float_or(pitch_stats, "stability", 0.7)
    pitch_score = pitch_stability * 100
    factors["pitch_stability"] = {
        "value": pitch_stability,
        "score": round(pitch_score, 1),
        "weight": 0.25,
        "note": "音调稳定体现自信",
    }

    # 2. 音量稳定性（权重20%）- 自信时音量更稳定
    volume_stats = audio_features.get("volume_stats", {})
    volume_stability = _float_or(volume_stats, "stability", 0.7)
    volume_score = volume_stability * 100
    factors["volume_stability"] = {
        "value": volume_stability,
        "score": round(volume_score, 1),
        "weight": 0.2,
        "note": "音量稳定体现自信",
    }

    # 3. 语速稳定性（权重20%）- 用停顿时长变异系数归一化
    pause_stats = audio_features.get("pause_stats", {})
    pauses = pause_stats.get("pauses", [])
    durations = [float(p["duration"]) for p in pauses] if pauses else []
    if len(durations) > 1:
        mean_d = float(np.mean(durations))
        std_d = float(np.std(durations))
        cv = std_d / mean_d if mean_d > 0.05 else 1.0
        speed_stability = max(0.0, 1.0 - min(cv, 1.0))
    elif len(durations) == 1:
        speed_stability = 0.85
    else:
        speed_stability = 0.8
    speed_score = speed_stability * 100
    factors["speed_stability"] = {
        "value": speed_stability,
        "score": round(speed_score, 1),
        "weight": 0.2,
        "note": "语速稳定体现自信",
    }

    # 4. 识别置信度（权重15%）- 发音清晰体现自信
    confidence_avg = transcript.get("confidence_avg")
    if confidence_avg is not None:
        conf_score = confidence_avg * 100
    else:
        conf_score = 75
    factors["recognition_confidence"] = {
        "value": confidence_avg,
        "score": round(conf_score, 1),
        "weight": 0.15,
    }

    # 5. 停顿合理性（权重20%）- 适当的停顿体现思考
    pause_ratio = pause_stats.get("pause_ratio", 0)
    if 0.1 <= pause_ratio <= 0.25:
        pause_score = 95
    elif pause_ratio < 0.1:
        pause_score = 70
    elif pause_ratio <= 0.35:
        pause_score = 80
    else:
        pause_score = 60
    factors["pause_appropriateness"] = {
        "value": pause_ratio,
        "score": pause_score,
        "weight": 0.2,
        "note": "适当停顿体现思考",
    }

    # 综合评分
    total_score = (
        pitch_score * 0.25 +
        volume_score * 0.2 +
        speed_score * 0.2 +
        conf_score * 0.15 +
        pause_score * 0.2
    )

    # 等级判定
    if total_score >= 85:
        level = "high"
        note = "表达自信从容，音调音量稳定，展现专业素养"
    elif total_score >= 70:
        level = "good"
        note = "表达较为自信，整体表现稳定"
    elif total_score >= 55:
        level = "average"
        note = "自信度一般，建议加强知识储备和表达训练"
    else:
        level = "needs_improvement"
        note = "自信度有待提升，建议多练习、保持音调音量稳定"

    return {
        "confidence_score": round(total_score, 1),
        "confidence_level": level,
        "confidence_factors": factors,
        "confidence_note": note,
    }
