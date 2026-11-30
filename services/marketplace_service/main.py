from fastapi import FastAPI

from services.marketplace_service.routes import bookings, listings
from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers
from services.shared.middleware import check_db, register_middleware

check_production_settings()

app = FastAPI(title="marketplace-service")
register_error_handlers(app)
register_middleware(app)
app.include_router(listings.router)
app.include_router(bookings.quotes_router)
app.include_router(bookings.router)


@app.get("/health")
async def health() -> dict[str, str]:
    db_ok = await check_db()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "marketplace-service",
        "db": "up" if db_ok else "down",
    }
