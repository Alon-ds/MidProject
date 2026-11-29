from fastapi import FastAPI

from services.public_lots_service.routes import gate, lots
from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers

check_production_settings()

app = FastAPI(title="public-lots-service")
register_error_handlers(app)
app.include_router(lots.router)
app.include_router(gate.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "public-lots-service"}
