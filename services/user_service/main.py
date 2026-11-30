from fastapi import FastAPI

from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers
from services.shared.middleware import check_db, register_middleware
from services.user_service.routes import auth, routines

check_production_settings()

app = FastAPI(title="user-service")
register_error_handlers(app)
register_middleware(app)
app.include_router(auth.router)
app.include_router(routines.router)


@app.get("/health")
async def health() -> dict[str, str]:
    db_ok = await check_db()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "user-service",
        "db": "up" if db_ok else "down",
    }
