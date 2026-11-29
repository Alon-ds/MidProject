from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.shared.auth import create_jwt, get_current_user
from services.shared.database import get_session
from services.shared.models import User
from services.shared.schemas.user import UserOut
from services.user_service.services import oauth

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/google")
async def google_login() -> RedirectResponse:
    return RedirectResponse(oauth.build_consent_url())


@router.get("/google/callback")
async def google_callback(
    code: str, session: AsyncSession = Depends(get_session)
) -> dict[str, str]:
    profile = await oauth.exchange_code(code)
    user = (
        await session.execute(select(User).where(User.google_sub == profile["sub"]))
    ).scalar_one_or_none()
    if user is None:
        user = User(google_sub=profile["sub"], email=profile["email"])
        session.add(user)
    else:
        user.email = profile["email"]
    await session.commit()
    return {
        "access_token": create_jwt(user.id, list(user.roles)),
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
