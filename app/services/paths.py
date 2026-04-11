from pathlib import Path

# app/services/paths.py → 项目根目录（含 data、prompts）
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
