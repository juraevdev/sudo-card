import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import access, admin, auth, cards, enroll
from .schemas import HealthResponse
from .seed import seed_demo

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    if not get_settings().seed_demo:
        return
    db = SessionLocal()
    try:
        seed_demo(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        from .face import FaceEngine

        app.state.face_engine = FaceEngine(get_settings().models_dir)
        logger.info("Face engine ready")
    except Exception:
        logger.exception("Face engine failed to start — enroll endpoints will be unavailable")
        app.state.face_engine = None
    yield


settings = get_settings()

app = FastAPI(
    title="UzNext E-Card Access API",
    description=(
        "Multi-organization access control with face enrollment, "
        "device activation, and short-lived QR tokens."
    ),
    version="0.3.0",
    lifespan=lifespan,
)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Scanner-Key", "X-Admin-Key"],
    )

app.include_router(auth.router)
app.include_router(cards.router)
app.include_router(access.router)
app.include_router(admin.router)
app.include_router(enroll.router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="uznext-ecard")
