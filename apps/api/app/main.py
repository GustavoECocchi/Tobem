from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.device.routes import router as device_router
from app.api.family.routes import router as family_router
from app.core.config import get_settings
from app.core.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings().assert_safe()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Tobem API", version="0.1.0", lifespan=lifespan)
    install_error_handlers(app)
    app.include_router(family_router)
    app.include_router(device_router)

    @app.get("/health", tags=["infra"])
    def health_check():
        return {"status": "ok"}

    return app


app = create_app()
