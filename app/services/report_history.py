import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.services.interview_report import infer_overall_score
from app.services.paths import PROJECT_ROOT

REPORTS_DIR = PROJECT_ROOT / "data" / "reports"


def _ensure_dir() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def save_report(
    *,
    role_id: str,
    role_name: str,
    report: dict,
    messages: list[dict[str, str]] | None = None,
) -> tuple[str, str]:
    """写入一条报告，返回 (report_id, iso_time)。"""
    _ensure_dir()
    rid = uuid.uuid4().hex[:16]
    now = datetime.now(timezone.utc).astimezone()
    iso = now.isoformat(timespec="seconds")
    record = {
        "id": rid,
        "created_at": iso,
        "role_id": role_id,
        "role_name": role_name,
        "report": report,
        "message_count": len(messages or []),
    }
    path = REPORTS_DIR / f"{rid}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return rid, iso


def _load_one(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def list_reports(limit: int = 50) -> list[dict]:
    """按时间倒序列出报告摘要。"""
    if not REPORTS_DIR.is_dir():
        return []
    rows: list[dict] = []
    for path in REPORTS_DIR.glob("*.json"):
        data = _load_one(path)
        if not data:
            continue
        rep = data.get("report") or {}
        scores = rep.get("scores") or {}
        if not isinstance(scores, dict):
            scores = {}
        rows.append(
            {
                "id": data.get("id", path.stem),
                "created_at": data.get("created_at", ""),
                "role_id": data.get("role_id", ""),
                "role_name": data.get("role_name", ""),
                "overall": infer_overall_score(scores),
                "technical": scores.get("technical"),
                "communication": scores.get("communication"),
                "logic": scores.get("logic"),
                "summary_preview": (rep.get("summary") or "")[:120],
            }
        )
    rows.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return rows[:limit]


def get_report(report_id: str) -> dict | None:
    path = REPORTS_DIR / f"{report_id}.json"
    if not path.is_file():
        return None
    return _load_one(path)


def stats_series() -> dict:
    """供成长曲线：按时间升序的得分点。"""
    if not REPORTS_DIR.is_dir():
        return {"points": []}
    points: list[dict] = []
    for path in REPORTS_DIR.glob("*.json"):
        data = _load_one(path)
        if not data:
            continue
        rep = data.get("report") or {}
        scores = rep.get("scores") or {}
        if not isinstance(scores, dict):
            scores = {}
        points.append(
            {
                "created_at": data.get("created_at", ""),
                "role_id": data.get("role_id", ""),
                "role_name": data.get("role_name", ""),
                "overall": infer_overall_score(scores),
                "technical": scores.get("technical"),
                "communication": scores.get("communication"),
                "logic": scores.get("logic"),
            }
        )
    points.sort(key=lambda x: x.get("created_at") or "")
    return {"points": points}
