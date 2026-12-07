from fastapi import APIRouter

router = APIRouter()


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
