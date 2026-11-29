import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from services.marketplace_service.services import bookings as booking_svc
from services.marketplace_service.services import quotes as quote_svc
from services.shared.auth import get_current_user
from services.shared.database import get_session
from services.shared.models import User
from services.shared.schemas.booking import (
    BookingCreate,
    BookingOut,
    QuoteCreate,
    QuoteOut,
)

quotes_router = APIRouter(prefix="/v1/quotes", tags=["quotes"])
router = APIRouter(prefix="/v1/bookings", tags=["bookings"])


@quotes_router.post("", response_model=QuoteOut, status_code=201)
async def create_quote(
    body: QuoteCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> QuoteOut:
    quote = await quote_svc.create_quote(
        session, user.id, body.listing_id, body.start_at, body.end_at
    )
    return QuoteOut(
        id=quote.id,
        listing_id=quote.listing_id,
        start_at=quote.start_at,
        end_at=quote.end_at,
        total=quote.total,
        expires_at=quote.expires_at,
    )


@router.post("", response_model=BookingOut, status_code=201)
async def create_booking(
    body: BookingCreate,
    response: Response,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BookingOut:
    """201 for a new booking; 200 when an idempotent retry returns the existing one."""
    booking, created = await booking_svc.create_booking(
        session, user.id, body.quote_id, body.idempotency_key
    )
    if not created:
        response.status_code = 200
    return booking


@router.post("/{booking_id}/cancel", response_model=BookingOut)
async def cancel_booking(
    booking_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BookingOut:
    return await booking_svc.cancel_booking(session, user.id, booking_id)
