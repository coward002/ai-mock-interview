from fastapi import APIRouter, HTTPException

from app.services.report_history import get_report, list_reports, stats_series

router = APIRouter(prefix="/interview", tags=["interview-history"])


@router.get("/history")
def history_list(limit: int = 50):
    """已保存的评估报告列表（时间倒序）。"""
    return list_reports(limit=min(limit, 200))


@router.get("/history/{report_id}")
def history_detail(report_id: str):
    data = get_report(report_id)
    if not data:
        raise HTTPException(status_code=404, detail="未找到该报告")
    return data


@router.get("/stats/series")
def stats_series_endpoint():
    """成长曲线数据：按时间升序的各次得分（与 /history 独立，避免路径冲突）。"""
    return stats_series()
