from fastapi import FastAPI
from fastapi.responses import JSONResponse

from services.appeals_service.routes import appeals
from services.appeals_service.services.storage import check_production_key
from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers
from services.shared.middleware import register_middleware, service_health

check_production_settings()
check_production_key()

app = FastAPI(title="appeals-service")
register_error_handlers(app)
register_middleware(app)
app.include_router(appeals.router)


@app.get("/health")
async def health() -> JSONResponse:
    return await service_health("appeals-service")
