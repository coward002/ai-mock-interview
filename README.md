# AI 模拟面试与能力提升

面向计算机相关专业学生的 **校招技术面模拟** Web 应用：选岗、多轮对话（文字/语音）、结构化评估报告、历史与成长曲线。大模型负责面试官与报告；本地 **Whisper** 做语音转写，**librosa** 做声学特征并与表达分析结合；知识库支持 **向量检索 RAG**（可回退全文拼接）。

---

## 比赛 / 提交材料对应（PPT 与演示视频请自备）

| 材料 | 仓库中的位置 |
|------|----------------|
| 项目概要介绍 | `docs/项目概要介绍.md` |
| 项目详细方案 | `docs/项目详细方案.md` |
| **本地知识库资料** | 目录 **`knowledge/`**（说明见 `knowledge/README.md`） |
| 题库配置 | `data/*.json` |
| 环境变量模板 | `.env.example`（复制为 `.env` 后填写，**勿提交含密钥的 `.env`**） |

---

## 环境要求

- **Python**：建议 **3.10 或 3.11**（与当前依赖兼容为宜）。
- **操作系统**：Windows / macOS / Linux 均可；语音若录 **webm**，建议安装 **FFmpeg** 以便服务端解码（未装时部分环境仍可能通过临时文件 + librosa 成功，以实测为准）。
- **网络**：需能访问 **大模型 API**（默认配置为阿里云百炼兼容 OpenAI 接口）；首次使用 **Whisper** 会自动下载模型权重到本机缓存（体积随 `WHISPER_MODEL` 变化）。
- **浏览器**：语音与 TTS 建议 **Chrome** 或 **Edge**；使用 **`http://127.0.0.1:8000/ui` 或 `http://localhost:8000/ui`**，勿用 `file://` 打开页面。

---

## 快速启动（本机演示 / 评委复现）

在项目根目录执行（Windows PowerShell 示例）：

```powershell
cd <项目根目录>
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

编辑 **`.env`**：至少填写 **`LLM_API_KEY=`**（百炼控制台创建的 API-KEY），其余可保持默认。

启动服务：

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

浏览器访问：**http://127.0.0.1:8000/ui**  
API 文档：**http://127.0.0.1:8000/docs**

### 这些命令在干什么？（新手向）

- **`python -m venv .venv`**  
  - **venv** = Python 自带的「虚拟环境」工具。会在项目里建一个名为 `.venv` 的文件夹，里面有一套 **只属于本项目** 的 Python 和 `pip`。  
  - **为什么要做**：全局安装的包版本容易和别的项目冲突；虚拟环境把依赖 **隔离** 在本文件夹里，换电脑或交作业时也方便用 `requirements.txt` 一键重装同样版本。

- **`.\.venv\Scripts\Activate.ps1`**（PowerShell）  
  - **Activate** = **激活** 这个虚拟环境。激活后，你在终端里输入的 `python`、`pip` 都会指向 **`.venv` 里的那一套**，而不是系统里别的 Python。  
  - **Scripts** 是 Windows 下 venv 里放可执行文件（如 `python.exe`、`pip.exe`）的目录；**`.ps1`** 是 PowerShell 脚本。若提示「无法加载脚本」，可先执行：`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`（需自行评估安全策略），或改用 **`.\.venv\Scripts\activate.bat`**（CMD）也可激活。

- **`pip install -r requirements.txt`**  
  按清单把本项目需要的第三方库（FastAPI、Whisper 等）装进 **当前已激活的** `.venv`，不会污染系统 Python。

- **`python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`**  
  - **Uvicorn**：一个 **ASGI 服务器**，专门用来 **运行 FastAPI 这类 Web 应用**（负责监听端口、接收浏览器请求、把请求交给你的 `app`）。  
  - **`app.main:app`**：表示「在包 **`app`** 里的模块 **`main.py`** 中，名为 **`app`** 的那个 FastAPI 实例」。也就是启动 **你们项目里写好的后端**。  
  - **`--reload`**：开发时改代码会自动重启，方便调试；正式演示可去掉。  
  - **`--host 127.0.0.1`**：只在本机网卡上监听（本机浏览器访问）；若需局域网别的设备访问可改为 `0.0.0.0`（注意安全）。  
  - **`--port 8000`**：使用 **8000 端口**，所以浏览器地址里是 `:8000`。

可选：在 `.env` 中设置 **`WHISPER_PRELOAD=true`**，可在进程启动时预加载 Whisper，减少「第一次点击语音」的等待（占用内存）。

---

## 功能摘要

- **岗位**：Java 后端、Web 前端、Python 算法（数据/ML 向），题库 + 分岗 system 提示词 + `knowledge/<role_id>/` 知识库。
- **对话**：`POST /chat`，支持用户消息可选 **`meta`**（语音轮次含 `audio_analysis` 等）。
- **语音**：前端 **MediaRecorder** 录音 → **`POST /audio/analyze`**（Whisper 转写 + 语速/清晰度/自信度等）→ 文本进入聊天；转写结果经 **`zhconv`** 统一为**简体**（需已安装依赖）。
- **术语纠错**：识别后自动执行「内置技术词库 + 可配置词表」纠错，按岗位（Java 后端 / Web 前端 / Python 算法）增强技术词准确率；可在 `data/stt_hotwords/*.json` 持续扩展。
- **追问与节奏**：`followup_hints` 按岗位关键词向 system 注入追问与轮次提示（需请求带 **`role_id`**）。
- **报告**：`POST /interview/report`；历史与曲线读写 **`data/reports/`**。

---

## 常用配置（`.env`）

| 变量 | 含义 |
|------|------|
| `LLM_API_BASE` / `LLM_API_KEY` / `LLM_MODEL` | 大模型兼容接口与密钥、模型名 |
| `RAG_ENABLED` | 是否启用向量检索（失败或未配密钥时回退全文） |
| `INTERVIEW_MAX_USER_TURNS` | 用户消息条数上限，达到后引导收尾 |
| `WHISPER_MODEL` | `tiny` / `base` / `small` 等，默认 `base` |
| `WHISPER_BEAM_SIZE` / `WHISPER_TEMPERATURE` | 识别速度与质量权衡 |
| `WHISPER_PRELOAD` | `true` 启动即加载模型；`false` 首次语音时再加载（默认） |
| `WHISPER_SKIP_PITCH` | 为 `true` 时跳过音高分析以加速完整分析 |
| `STT_TERMS_ENABLED` | 是否启用识别后术语纠错（默认开启） |
| `STT_TERMS_DIR` | 术语词表目录（默认 `data/stt_hotwords`） |

详见 `.env.example` 注释。

---

## 目录结构（核心）

```
├── app/                 # FastAPI 应用（路由、配置、服务）
├── static/              # 前端页面与资源
├── data/                # 题库 JSON、报告与 RAG 缓存等
├── knowledge/           # 本地知识库（提交材料 ⑤）
├── prompts/             # 分岗位面试官 system 提示词
├── docs/                # 概要、详细方案、符合性汇总
├── requirements.txt
├── .env.example
└── README.md            # 本文件
```

---

## 常见问题

1. **页面语音按钮不可用**  
   需 **HTTPS 或 localhost**；并允许浏览器 **麦克风** 权限。

2. **大模型或 RAG 报错**  
   检查 `.env` 中 **`LLM_API_KEY`** 是否填写；关闭 RAG 可设 **`RAG_ENABLED=false`** 使用全文回退。

3. **Whisper 第一次很慢**  
   正在下载模型；或 CPU 推理较慢。可改 **`WHISPER_MODEL=tiny`** 或开启 **`WHISPER_PRELOAD=true`**。

4. **`zhconv` 相关报错**  
   执行 `pip install -r requirements.txt` 确保安装 **`zhconv`**。

---

## 许可证与声明

本项目用于课程/比赛提交与学习演示；第三方模型与 API 的使用请遵守各自服务条款。
