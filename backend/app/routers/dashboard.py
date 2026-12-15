"""Dashboard, daily plan and analytics endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Query

from ..deps import Db
from ..services import analytics, planner

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(conn: Db, minutes: int = Query(30, ge=5, le=480)) -> dict:
    return planner.dashboard(conn, minutes=minutes)


@router.get("/projects/{project_id}/plan")
def project_plan(conn: Db, project_id: int, minutes: int = Query(30, ge=5, le=480)) -> dict:
    return planner.today_plan(conn, project_id=project_id, minutes=minutes)


@router.get("/analytics/overview")
def analytics_overview(conn: Db) -> dict:
    return analytics.global_overview(conn)


@router.get("/projects/{project_id}/analytics")
def project_analytics(conn: Db, project_id: int) -> dict:
    return analytics.project_analytics(conn, project_id)
