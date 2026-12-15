"""Central router composition; each feature owns its route declarations."""

from fastapi import APIRouter

from src.routes.filters import router as filters_router
from src.routes.leaderboard import router as leaderboard_router
from src.routes.legacy import router as legacy_router
from src.routes.passports import router as passports_router
from src.routes.profiles import router as profiles_router

router = APIRouter()
router.include_router(legacy_router)
router.include_router(profiles_router, prefix="/api/v1")
router.include_router(passports_router, prefix="/api/v1")
router.include_router(leaderboard_router, prefix="/api/v1")
router.include_router(filters_router, prefix="/api/v1")
