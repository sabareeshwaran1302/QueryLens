from fastapi import APIRouter

from app.api.v1 import (
    activity,
    alerts,
    analytics,
    analyzer,
    audit,
    auth,
    connections,
    dashboard,
    indexes,
    queries,
    reports,
    workspaces,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(connections.router)
api_router.include_router(dashboard.router)
api_router.include_router(queries.router)
api_router.include_router(analyzer.router)
api_router.include_router(indexes.router)
api_router.include_router(activity.router)
api_router.include_router(analytics.router)
api_router.include_router(alerts.router)
api_router.include_router(reports.router)
api_router.include_router(audit.router)
