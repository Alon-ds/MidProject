import secrets
import uuid

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.auth import create_jwt, get_current_user
from services.shared.config import settings
from services.shared.database import get_session
from services.shared.errors import AppError
from services.shared.models import User
from services.shared.schemas.user import UserOut
from services.user_service.services import oauth

STATE_COOKIE = "oauth_state"
STATE_TTL_SECONDS = 600

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/google")
async def google_login() -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    response = RedirectResponse(oauth.build_consent_url(state))
    response.set_cookie(
        STATE_COOKIE,
        state,
        max_age=STATE_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.ENV != "dev",
    )
    return response


@router.get("/google/callback")
async def google_callback(
    request: Request,
    response: Response,
    code: str,
    state: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    expected = request.cookies.get(STATE_COOKIE)
    if not state or not expected or not secrets.compare_digest(state, expected):
        raise AppError("OAUTH_STATE_INVALID", "Invalid or missing OAuth state", 400)
    profile = await oauth.exchange_code(code)
    stmt = (
        insert(User)
        .values(
            id=uuid.uuid4(),
            google_sub=profile["sub"],
            email=profile["email"],
            roles=["driver"],
            routine_consent=False,
        )
        .on_conflict_do_update(index_elements=[User.google_sub], set_={"email": profile["email"]})
        .returning(User)
    )
    user = (await session.execute(stmt, execution_options={"populate_existing": True})).scalar_one()
    await session.commit()
    response.delete_cookie(STATE_COOKIE)
    return {
        "access_token": create_jwt(user.id, list(user.roles)),
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
