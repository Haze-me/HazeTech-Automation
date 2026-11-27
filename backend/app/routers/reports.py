"""Dashboard and Analytics. Everything is calculated from the database on each request."""
from fastapi import APIRouter, Depends
from sqlalchemy import select

from ..deps import DB, current_user
from ..models import ActivityLog, Lead
from ..services import stats
from ..services.timeutils import today

router = APIRouter(dependencies=[Depends(current_user)])


@router.get("/dashboard", tags=["Dashboard"])
def dashboard(db: DB):
    totals = stats.totals(db)
    activities = db.execute(
        select(ActivityLog.id, ActivityLog.action, ActivityLog.description,
               ActivityLog.lead_id, ActivityLog.created_at)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(10)
    ).all()
    return {
        "total_leads": totals["total"],
        "new_leads": totals["new"],
        "contacted_leads": totals["contacted"],
        "interested_prospects": totals["interested"],
        "converted_clients": totals["converted"],
        "followups_due": stats.followups_due(db),
        "recent_activities": [dict(a._mapping) for a in activities],
        "lead_acquisition": stats.acquisition(db, 6),
        "outreach_performance": stats.outreach_performance(db, 6),
        "today": today(),
    }


@router.get("/analytics", tags=["Analytics"])
def analytics(db: DB):
    t = stats.totals(db)
    return {
        "total_prospects": t["total"],
        "contacted": t["contacted"],
        "replied": t["replied"],
        "response_rate": stats.rate(t["replied"], t["contacted"]),
        "interested": t["interested"],
        "proposals_sent": t["proposals"],
        "converted": t["converted"],
        "conversion_rate": stats.rate(t["converted"], t["total"]),
        "by_industry": stats.breakdown(db, Lead.industry),
        "by_state": stats.breakdown(db, Lead.state),
        "by_city": stats.breakdown(db, Lead.city),
        "monthly_outreach": stats.outreach_performance(db, 12),
    }
