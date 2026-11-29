from fastapi import FastAPI

from services.ai_service.routes import assistant
from services.shared.config import check_production_settings
from services.shared.errors import register_error_handlers

check_production_settings()

app = FastAPI(title="ai-service")
register_error_handlers(app)
app.include_router(assistant.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "ai-service"}
