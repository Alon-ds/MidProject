from fastapi import FastAPI

from services.appeals_service.routes import appeals
from services.appeals_service.services.storage import check_production_key
from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers

check_production_settings()
check_production_key()

app = FastAPI(title="appeals-service")
register_error_handlers(app)
app.include_router(appeals.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "appeals-service"}
