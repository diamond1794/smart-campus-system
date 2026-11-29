from fastapi import APIRouter

from app.api.routes import (
    administrators,
    analytics,
    announcements,
    appointments,
    auth,
    chatbot,
    courses,
    departments,
    documents,
    lecturers,
    notifications,
    programmes,
    students,
)

api_router = APIRouter()
for route_module in (
    auth, students, lecturers, administrators, departments, programmes, courses,
    documents, chatbot, announcements, appointments, notifications, analytics,
):
    api_router.include_router(route_module.router)
