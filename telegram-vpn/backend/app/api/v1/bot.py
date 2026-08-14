from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Device, DevicePlatform, PaymentMethod, PaymentStatus, Subscription, SubscriptionPlan, SupportTicket, User
from app.services import PaymentService, SubscriptionService, WireGuardService, ServerService, generate_referral_code, log_action

router = APIRouter(prefix="/bot", tags=["bot"])


class BotAuthRequest(BaseModel):
    telegram_id: int
    first_name: str
    username: str | None = None


class BotPaymentRequest(BaseModel):
    telegram_id: int
    plan: str
    method: str
    telegram_payment_id: str
    amount: int


class BotDeviceRequest(BaseModel):
    telegram_id: int
    name: str
    platform: str


class BotSupportRequest(BaseModel):
    telegram_id: int
    subject: str
    message: str


async def get_or_create_user(db: AsyncSession, telegram_id: int, **kwargs) -> User:
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            telegram_id=telegram_id,
            first_name=kwargs.get("first_name"),
            username=kwargs.get("username"),
            referral_code=generate_referral_code(),
        )
        db.add(user)
        await db.flush()
    return user


@router.post("/auth/telegram/bot")
async def bot_auth(data: BotAuthRequest, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_user(db, data.telegram_id, first_name=data.first_name, username=data.username)
    from app.core.security import create_access_token, create_refresh_token
    return {
        "access_token": create_access_token({"sub": user.id}),
        "refresh_token": create_refresh_token({"sub": user.id}),
    }


@router.get("/subscription/{telegram_id}")
async def bot_subscription(telegram_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        return {"is_active": False}
    sub = await SubscriptionService.get_active(db, user.id)
    if not sub:
        return {"is_active": False}
    return {
        "is_active": True,
        "plan": sub.plan.value,
        "expires_at": sub.expires_at.isoformat(),
        "traffic_used_bytes": sub.traffic_used_bytes,
        "auto_renew": sub.auto_renew,
    }


@router.post("/payment/complete")
async def bot_payment_complete(data: BotPaymentRequest, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_user(db, data.telegram_id)
    plan = SubscriptionPlan(data.plan)
    method = PaymentMethod.TELEGRAM_STARS if data.method == "stars" else PaymentMethod.TELEGRAM_PAYMENTS

    payment = await PaymentService.create_payment(db, user.id, plan, method)
    payment.telegram_payment_id = data.telegram_payment_id
    payment.amount = data.amount
    payment.status = PaymentStatus.COMPLETED
    payment.completed_at = datetime.now(timezone.utc)
    await db.flush()

    sub = await SubscriptionService.activate(db, user.id, plan)
    await log_action(db, "bot_payment", user.id, f"plan={plan.value}")

    return {"expires_at": sub.expires_at.isoformat(), "plan": sub.plan.value}


@router.get("/devices/{telegram_id}")
async def bot_devices(telegram_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        return []
    dev_result = await db.execute(
        select(Device).where(Device.user_id == user.id, Device.is_active == True)
    )
    devices = dev_result.scalars().all()
    return [{"id": d.id, "name": d.name, "platform": d.platform.value, "is_active": d.is_active} for d in devices]


@router.post("/devices")
async def bot_create_device(data: BotDeviceRequest, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_user(db, data.telegram_id)
    sub = await SubscriptionService.get_active(db, user.id)
    if not sub:
        return {"error": "no subscription"}

    server = await ServerService.get_fastest(db)
    if not server:
        return {"error": "no server"}

    private_key, public_key = WireGuardService.generate_keypair()
    wg_ip = await WireGuardService.allocate_ip(db)

    device = Device(
        user_id=user.id,
        server_id=server.id,
        name=data.name,
        platform=DevicePlatform(data.platform),
        wg_public_key=public_key,
        wg_private_key=private_key,
        wg_ip=wg_ip,
    )
    db.add(device)
    server.current_clients += 1
    await WireGuardService.add_peer(device, server)
    await db.flush()
    return {"id": device.id, "name": device.name}


@router.get("/devices/{telegram_id}/{device_id}/config")
async def bot_device_config(telegram_id: int, device_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        return {}
    dev_result = await db.execute(
        select(Device).options(selectinload(Device.server)).where(
            Device.id == device_id, Device.user_id == user.id
        )
    )
    device = dev_result.scalar_one_or_none()
    if not device or not device.server:
        return {}
    config_text = WireGuardService.build_config(device, device.server, device.wg_private_key)
    return {"config_text": config_text}


@router.delete("/devices/{telegram_id}/{device_id}")
async def bot_delete_device(telegram_id: int, device_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        return {"status": "not found"}
    dev_result = await db.execute(
        select(Device).where(Device.id == device_id, Device.user_id == user.id)
    )
    device = dev_result.scalar_one_or_none()
    if device:
        await WireGuardService.remove_peer(device.wg_public_key)
        device.is_active = False
    return {"status": "deleted"}


@router.get("/referral/{telegram_id}")
async def bot_referral(telegram_id: int, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_user(db, telegram_id)
    return {"referral_code": user.referral_code}


@router.post("/support")
async def bot_support(data: BotSupportRequest, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_user(db, data.telegram_id)
    ticket = SupportTicket(user_id=user.id, subject=data.subject, message=data.message)
    db.add(ticket)
    await db.flush()
    return {"status": "created", "id": ticket.id}


@router.get("/expiring")
async def bot_expiring(db: AsyncSession = Depends(get_db)):
    subs = await SubscriptionService.check_expiring(db, days_before=3)
    return [
        {"telegram_id": s.user.telegram_id, "expires_at": s.expires_at.isoformat()}
        for s in subs if s.user.telegram_id
    ]
