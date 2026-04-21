"""
音频上传与分析API。

端点：
- POST /audio/upload: 上传音频进行分析
- POST /audio/analyze: 分析已上传的音频（带面试上下文）
"""

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from typing import Any

from app.services.audio_analysis import analyze_speech_expression, transcribe_with_dashscope
from app.services.dashscope_asr import ASRError

router = APIRouter(prefix="/audio", tags=["audio"])


class AudioAnalyzeResponse(BaseModel):
    """音频分析响应。"""
    # 转写结果
    text: str
    duration_sec: float
    word_count: int
    confidence_avg: float | None = None

    # 语速分析
    speed_cpm: float | None = None
    speed_level: str | None = None
    speed_score: float | None = None
    speed_note: str | None = None

    # 清晰度分析
    clarity_score: float | None = None
    clarity_level: str | None = None
    clarity_note: str | None = None

    # 自信度分析
    confidence_score: float | None = None
    confidence_level: str | None = None
    confidence_note: str | None = None

    # 详细特征
    pitch_stability: float | None = None
    volume_stability: float | None = None
    pause_count: int = 0
    pause_ratio: float | None = None


class AudioUploadResponse(BaseModel):
    """音频上传响应（简化版）。"""
    text: str
    duration_sec: float
    confidence_avg: float | None = None
    meta: dict[str, Any] = {}


@router.post("/upload", response_model=AudioUploadResponse)
async def upload_audio(
    file: UploadFile = File(..., description="音频文件 (webm/wav/mp3/ogg)"),
    role_id: str | None = Form(default=None, description="当前面试岗位ID，用于术语纠错增强"),
):
    """
    上传音频文件进行语音识别。

    返回转写文本和基础元数据，用于面试对话。
    """
    # 验证文件类型
    allowed_types = ["audio/webm", "audio/wav", "audio/mp3", "audio/mpeg",
                     "audio/ogg", "audio/m4a", "audio/x-m4a", ""]

    content_type = file.content_type or ""
    filename = file.filename or ""

    # 读取音频数据
    try:
        audio_bytes = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取音频失败: {e}")

    if len(audio_bytes) < 1000:
        raise HTTPException(status_code=400, detail="音频文件过小或为空")

    # 语音识别（百炼 Qwen-ASR）
    try:
        result = await transcribe_with_dashscope(
            audio_bytes, role_id=role_id, filename=filename or "upload.bin"
        )
    except ASRError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"语音识别失败: {e}") from e

    text = result.get("text", "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="未能识别到语音内容")

    # 构建元数据（用于后续表达分析）
    meta = {
        "input_mode": "voice_upload",
        "speech_duration_sec": result.get("duration_sec"),
        "transcript_char_count": len(text.replace(" ", "")),
        "stt_confidence_avg": result.get("confidence_avg"),
        "word_count": result.get("word_count"),
    }

    return AudioUploadResponse(
        text=text,
        duration_sec=result.get("duration_sec", 0),
        confidence_avg=result.get("confidence_avg"),
        meta=meta,
    )


@router.post("/analyze")
async def analyze_audio(
    file: UploadFile = File(..., description="音频文件"),
    language: str = Form(default="zh", description="语言代码"),
    role_id: str | None = Form(default=None, description="当前面试岗位ID，用于术语纠错增强"),
    include_features: bool = Form(default=True, description="是否包含详细音频特征"),
    fast_features: bool = Form(
        default=False,
        description="为 true 时跳过音高(pyin)分析，显著加快整段分析（云端 ASR 仍会调用）",
    ),
):
    """
    上传音频并进行完整的表达分析。

    包含：语音识别 + 语速分析 + 清晰度分析 + 自信度分析
    """
    # 读取音频数据
    try:
        audio_bytes = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取音频失败: {e}")

    if len(audio_bytes) < 1000:
        raise HTTPException(status_code=400, detail="音频文件过小或为空")

    # 完整分析（fast_features 仅影响特征侧；与 .env AUDIO_SKIP_PITCH 二选一叠加：任一为真则跳过音高）
    try:
        result = await analyze_speech_expression(
            audio_bytes,
            skip_pitch=True if fast_features else None,
            role_id=role_id,
            language=language,
            filename=file.filename or "recording.wav",
        )
    except ASRError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"音频分析失败: {e}") from e

    transcript = result.get("transcript", {})
    audio_features = result.get("audio_features", {})
    speed_analysis = result.get("speed_analysis", {})
    clarity_analysis = result.get("clarity_analysis", {})
    confidence_analysis = result.get("confidence_analysis", {})

    pitch_stats = audio_features.get("pitch_stats", {})
    volume_stats = audio_features.get("volume_stats", {})
    pause_stats = audio_features.get("pause_stats", {})

    # 返回嵌套格式，便于前端解析
    return {
        "transcript": {
            "text": transcript.get("text", ""),
            "duration_sec": transcript.get("duration_sec", 0),
            "word_count": transcript.get("word_count", 0),
            "confidence_avg": transcript.get("confidence_avg"),
        },
        "speed_analysis": speed_analysis,
        "clarity_analysis": clarity_analysis,
        "confidence_analysis": confidence_analysis,
        "audio_features": {
            "pitch_stats": pitch_stats,
            "volume_stats": volume_stats,
            "pause_stats": pause_stats,
        },
    }


@router.post("/quick-transcribe")
async def quick_transcribe(
    file: UploadFile = File(...),
    role_id: str | None = Form(default=None),
):
    """
    快速语音识别（仅返回文本，用于实时对话）。
    """
    try:
        audio_bytes = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取音频失败: {e}")

    try:
        result = await transcribe_with_dashscope(
            audio_bytes, role_id=role_id, filename=file.filename or "recording.wav"
        )
    except ASRError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"语音识别失败: {e}") from e

    return {
        "text": result.get("text", ""),
        "duration_sec": result.get("duration_sec"),
        "confidence_avg": result.get("confidence_avg"),
    }
