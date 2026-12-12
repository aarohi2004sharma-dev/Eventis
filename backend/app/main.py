from fastapi import FastAPI

from app.routes.auth import router as auth_router
from app.routes.bookings import router as bookings_router
from app.routes.events import router as events_router

app = FastAPI(title="Eventis API")

app.include_router(auth_router)
app.include_router(events_router)
app.include_router(bookings_router)
