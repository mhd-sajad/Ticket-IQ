"""
TicketIQ FastAPI Backend Application.
Modularized architecture using routers and services.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.routes import (
    feedback_router,
    health_router,
    insights_router,
    models_router,
    predict_router,
    review_router,
    tickets_router,
)
from app.core.config import ALLOWED_ORIGINS
from app.core.database import init_db
from app.core.rate_limit import limiter
from app.services.inference import load_production_models, models_store


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Initializing SQLite database...", flush=True)
    init_db()

    load_production_models()

    yield

    models_store.clear()


app = FastAPI(
    title="TicketIQ NLP API",
    description="NLP-powered support ticket triage, classification, entity extraction, and analytics.",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
# Added before CORS so that CORS wraps it and the browser can read a 429 response.
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Admin-Token"],
)

# Register routes. They are added directly rather than with include_router(), which in
# this FastAPI version nests them where SlowAPIMiddleware cannot find them, and it then
# silently skips the default limit. tests/test_rate_limit.py guards this.
for router in (
    health_router,
    predict_router,
    insights_router,
    models_router,
    feedback_router,
    review_router,
    tickets_router,
):
    app.router.routes.extend(router.routes)
