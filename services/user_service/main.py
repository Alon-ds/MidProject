from fastapi import FastAPI

from services.shared.errors import register_error_handlers
from services.user_service.routes import auth, routines

app = FastAPI(title="user-service")
register_error_handlers(app)
app.include_router(auth.router)
app.include_router(routines.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "user-service"}
