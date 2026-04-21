from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI模拟面试与能力提升"
    debug: bool = False

    # 阿里云百炼（DashScope）OpenAI 兼容模式，密钥在控制台创建 API-KEY 后填入 .env
    llm_api_base: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_api_key: str = ""
    llm_model: str = "qwen-turbo"

    # 知识库向量检索（百炼 OpenAI 兼容 /v1/embeddings）；失败时自动回退为全文拼接
    rag_enabled: bool = True
    embedding_model: str = "text-embedding-v3"
    rag_chunk_max_chars: int = 480
    rag_max_chars_interviewer: int = 10000
    rag_max_chars_report: int = 7000
    rag_embed_batch_size: int = 8
    rag_cache_version: int = 1

    # 模拟面试：候选人「用户消息」条数上限（达到后本轮 AI 须收尾：含回答反问+总结）。
    # 校招一面含：自我介绍、多轮专业、反问 1～2 轮及致谢，6 易在反问处截断，默认 12。
    interview_max_user_turns: int = 12

    # 本地 Whisper（openai-whisper）：识别速度与效果权衡
    # tiny < base < small < medium；CPU 上 tiny/base 差距明显，base 更准但更慢。
    whisper_model: str = "base"
    # beam_size=1 接近贪心解码，远快于默认 5；略降准确率，面试场景通常可接受。
    whisper_beam_size: int = 1
    # 固定为 0 可避免多温度重试，加快长音频。
    whisper_temperature: float = 0.0
    # 长音频设为 false 可略减解码开销（段间连贯性略降）。
    whisper_condition_on_previous_text: bool = True
    # True=启动时加载 Whisper（首次语音识别更快，进程常驻占内存）；False=首次请求时再加载（默认）。
    whisper_preload: bool = False
    # 为 true 时完整表达分析跳过 librosa.pyin 音高（最耗时的一步），清晰度/自信度中音调相关用默认代理。
    whisper_skip_pitch: bool = False
    # 为 true 时对较长音频先做静音分段，再逐段转写，降低长句串词。
    whisper_vad_enabled: bool = True
    # 超过该时长（秒）才启用静音分段；短音频直接整段识别。
    whisper_vad_min_duration_sec: float = 8.0
    # librosa.effects.split 的静音阈值（dB），越小越不容易切段。
    whisper_vad_top_db: int = 32
    # 切段后最短保留时长（毫秒），避免过碎短片段。
    whisper_vad_min_chunk_ms: int = 700
    # 语音识别后术语纠错配置：默认读取 data/stt_hotwords/ 下词表（不存在则用内置词表）。
    stt_terms_enabled: bool = True
    stt_terms_dir: str = "data/stt_hotwords"


settings = Settings()
