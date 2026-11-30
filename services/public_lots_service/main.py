from fastapi import FastAPI

from services.public_lots_service.routes import gate, lots
from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers
from services.shared.middleware import check_db, register_middleware

check_production_settings()

app = FastAPI(title="public-lots-service")
register_error_handlers(app)
register_middleware(app)
app.include_router(lots.router)
app.include_router(gate.router)


@app.get("/health")
async def health() -> dict[str, str]:
    db_ok = await check_db()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "public-lots-service",
        "db": "up" if db_ok else "down",
    }
