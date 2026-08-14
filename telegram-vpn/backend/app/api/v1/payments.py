from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database import get_db
from app.models import PLAN_DAYS, PLAN_PRICES_STARS, PLAN_PRICES_UAH, PaymentMethod, PromoCode, SubscriptionPlan
from app.schemas import PaymentResponse, PurchaseRequest, SubscriptionResponse
from app.services import PaymentService, SubscriptionService, log_action

router = APIRouter(prefix="/payments", tags=["payments"])


def _subscription_response(sub) -> SubscriptionResponse:
    from datetime import datetime, timezone
    days = max(0, (sub.expires_at - datetime.now(timezone.utc)).days)
    resp = SubscriptionResponse.model_validate(sub)
    resp.days_remaining = days
    return resp


@router.get("/subscription", response_model=SubscriptionResponse | None)
async def get_subscription(user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    sub = await SubscriptionService.get_active(db, user.id)
    if not sub:
        return None
    return _subscription_response(sub)


@router.get("/plans")
async def get_plans():
    return {
        plan.value: {
            "days": PLAN_DAYS[plan],
            "price_uah": PLAN_PRICES_UAH[plan],
            "price_stars": PLAN_PRICES_STARS[plan],
        }
        for plan in SubscriptionPlan
    }


@router.post("/purchase", response_model=PaymentResponse)
async def create_purchase(
    data: PurchaseRequest,
    request: Request,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    promo = None
    if data.promo_code:
        result = await db.execute(
            select(PromoCode).where(
                PromoCode.code == data.promo_code.upper(),
                PromoCode.is_active == True,
            )
        )
        promo = result.scalar_one_or_none()
        if not promo or promo.used_count >= promo.max_uses:
            raise HTTPException(status_code=400, detail="Invalid promo code")

    payment = await PaymentService.create_payment(db, user.id, data.plan, data.method, promo)
    await log_action(db, "payment_created", user.id, f"plan={data.plan.value}", request.client.host if request.client else None)
    return payment


@router.get("/history", response_model=list[PaymentResponse])
async def payment_history(user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Payment).where(Payment.user_id == user.id).order_by(Payment.created_at.desc()).limit(50)
    )
    return result.scalars().all()


@router.post("/promo/{code}/validate")
async def validate_promo(code: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(PromoCode).where(PromoCode.code == code.upper(), PromoCode.is_active == True)
    )
    promo = result.scalar_one_or_none()
    if not promo or promo.used_count >= promo.max_uses:
        raise HTTPException(status_code=404, detail="Promo code not found")
    return {
        "code": promo.code,
        "discount_percent": promo.discount_percent,
        "bonus_days": promo.bonus_days,
    }


from app.models import Payment
