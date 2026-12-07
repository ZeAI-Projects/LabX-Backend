import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from src.controllers.employees_controller import get_employee_detail_by_id, get_employee_details
from database import get_database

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


@router.get("/employee-details")
def employee_details(request: Request, database: Session = Depends(get_database)):
    return get_employee_details(request, database)


@router.get("/employee-details/{employee_id}")
def employee_detail_by_id(employee_id: uuid.UUID, database: Session = Depends(get_database)):
    return get_employee_detail_by_id(employee_id, database)
