from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.services.paths import PROJECT_ROOT


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI模拟面试与能力提升"
    debug: bool = False

    # 阿里云百炼（DashScope）OpenAI 兼容模式，密钥在控制台创建 API-KEY 后填入 .env
    llm_api_base: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_api_key: str = ""
    llm_model: str = "qwen-turbo"

    # 语音识别（百炼 Qwen-ASR，与上方共用 LLM_API_BASE / LLM_API_KEY）
    asr_model: str = "qwen3-asr-flash"
    asr_enable_itn: bool = True
    asr_timeout_sec: float = 120.0
    # 原始音频字节上限（Base64 后约增 33%，需满足百炼单次约 10MB 限制）
    asr_max_upload_bytes: int = 7_000_000

    # 知识库向量检索（百炼 OpenAI 兼容 /v1/embeddings）；失败时自动回退为全文拼接
    rag_enabled: bool = True
    embedding_model: str = "text-embedding-v3"
    rag_chunk_max_chars: int = 480
    rag_max_chars_interviewer: int = 10000
    rag_max_chars_report: int = 7000
    rag_embed_batch_size: int = 8
    rag_cache_version: int = 1

    # 模拟面试：候选人「用户消息」条数上限（达到后本轮 AI 须收尾：含回答反问+总结）。
    interview_max_user_turns: int = 12

    # 完整表达分析时跳过 librosa.pyin 音高（最耗时）；仅影响 /audio/analyze 特征侧
    audio_skip_pitch: bool = Field(
        default=False,
        validation_alias=AliasChoices("AUDIO_SKIP_PITCH", "WHISPER_SKIP_PITCH"),
    )

    # 识别后轻量术语归一（可选 data/stt_hotwords/*.json）
    stt_terms_enabled: bool = True
    stt_terms_dir: str = "data/stt_hotwords"

    # Web 登录（二者均非空时启用；会话 Cookie 需 SESSION_SECRET）
    session_secret: str = "change-me-to-a-long-random-string"
    auth_username: str = ""
    auth_password: str = ""

    def auth_enabled(self) -> bool:
        return bool(str(self.auth_username or "").strip() and str(self.auth_password or "").strip())


settings = Settings()
