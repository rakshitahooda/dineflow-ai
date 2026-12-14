from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel

from app.api.routes.assistant import router as assistant_router
from app.api.routes.menu import router as menu_router
from app.api.routes.orders import router as orders_router
from app.api.routes.inventory import router as inventory_router
from app.api.routes.operations import router as operations_router
from app.core.config import settings
from app.core.security import router as auth_router, security_middleware, get_config
from app.db.database import init_db, seed_sample_menu


class RootResponse(BaseModel):
    message: str
    version: str


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan managing database startup tasks."""
    get_config()
    init_db()
    seed_sample_menu()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.middleware("http")(security_middleware)

# Mount API routers
app.include_router(auth_router)
app.include_router(menu_router)
app.include_router(orders_router)
app.include_router(assistant_router)
app.include_router(inventory_router)
app.include_router(operations_router)


@app.get("/", response_model=RootResponse, tags=["General"])
def read_root() -> RootResponse:
    return RootResponse(
        message=f"Welcome to {settings.app_name}",
        version=settings.app_version,
    )


@app.get("/health", response_model=HealthResponse, tags=["General"])
def read_health() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        app=settings.app_name,
        version=settings.app_version,
    )
