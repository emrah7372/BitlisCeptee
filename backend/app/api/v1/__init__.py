from fastapi import APIRouter

from app.api.v1.admin_users import router as admin_users_router
from app.api.v1.announcements import router as announcements_router
from app.api.v1.auth import router as auth_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.devices import device_router, router as devices_router
from app.api.v1.external_news import router as external_news_router
from app.api.v1.lines import router as lines_router
from app.api.v1.profile import router as profile_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.push import router as push_router
from app.api.v1.routes import router as route_router
from app.api.v1.schedules import router as schedules_router
from app.api.v1.stops import router as stops_router
from app.api.v1.translate import router as translate_router
from app.api.v1.uploads import router as uploads_router
from app.api.v1.smtp import router as smtp_router
from app.api.v1.vehicles import router as vehicles_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(profile_router)
api_v1_router.include_router(lines_router)
api_v1_router.include_router(stops_router)
api_v1_router.include_router(schedules_router)
api_v1_router.include_router(vehicles_router)
api_v1_router.include_router(announcements_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(admin_users_router)
api_v1_router.include_router(push_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(route_router)
api_v1_router.include_router(external_news_router)
api_v1_router.include_router(uploads_router)
api_v1_router.include_router(translate_router)
api_v1_router.include_router(devices_router)
api_v1_router.include_router(device_router)
api_v1_router.include_router(smtp_router)
