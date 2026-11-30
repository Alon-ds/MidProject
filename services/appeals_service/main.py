from fastapi import FastAPI

from services.appeals_service.routes import appeals
from services.appeals_service.services.storage import check_production_key
from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers
from services.shared.middleware import check_db, register_middleware

check_production_settings()
check_production_key()

app = FastAPI(title="appeals-service")
register_error_handlers(app)
register_middleware(app)
app.include_router(appeals.router)


@app.get("/health")
async def health() -> dict[str, str]:
    db_ok = await check_db()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "appeals-service",
        "db": "up" if db_ok else "down",
    }
