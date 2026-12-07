from fastapi import APIRouter

from src.routes.achievements_routes import router as achievements_router

router = APIRouter()
router.include_router(achievements_router)


@router.get("/")
def index():
    return "Congratulations, it's a web app!"


@router.get("/health")
def health():
    return {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }
