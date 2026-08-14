from datetime import datetime, timezone

import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_admin_user, get_current_user
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models import User
from app.schemas import (
    LoginRequest,
    TelegramAuthData,
    TokenResponse,
    TOTPSetupResponse,
    UserResponse,
    UserUpdate,
)
from app.services import UserService, log_action, verify_telegram_auth

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


@router.post("/telegram", response_model=TokenResponse)
async def telegram_login(
    data: TelegramAuthData,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    auth_dict = data.model_dump()
    if not verify_telegram_auth(auth_dict.copy(), settings.telegram_bot_token):
        raise HTTPException(status_code=400, detail="Invalid Telegram auth data")

    if datetime.now(timezone.utc).timestamp() - data.auth_date > 86400:
        raise HTTPException(status_code=400, detail="Auth data expired")

    user = await UserService.get_or_create_telegram_user(db, auth_dict)
    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Account blocked")

    await log_action(db, "telegram_login", user.id, ip=request.client.host if request.client else None)

    tokens = {
        "access_token": create_access_token({"sub": user.id}),
        "refresh_token": create_refresh_token({"sub": user.id}),
    }
    return TokenResponse(**tokens)


@router.post("/login", response_model=TokenResponse)
async def email_login(data: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or not user.password_hash or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if user.totp_enabled:
        if not data.totp_code:
            raise HTTPException(status_code=401, detail="2FA code required")
        totp = pyotp.TOTP(user.totp_secret)
        if not totp.verify(data.totp_code):
            raise HTTPException(status_code=401, detail="Invalid 2FA code")

    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Account blocked")

    await log_action(db, "email_login", user.id, ip=request.client.host if request.client else None)
    return TokenResponse(
        access_token=create_access_token({"sub": user.id}),
        refresh_token=create_refresh_token({"sub": user.id}),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(refresh_token: str, db: AsyncSession = Depends(get_db)):
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    result = await db.execute(select(User).where(User.id == int(payload["sub"])))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found")

    return TokenResponse(
        access_token=create_access_token({"sub": user.id}),
        refresh_token=create_refresh_token({"sub": user.id}),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserResponse)
async def update_me(
    data: UserUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if data.language:
        user.language = data.language
    if data.email:
        user.email = data.email
    await db.flush()
    return user


@router.post("/2fa/setup", response_model=TOTPSetupResponse)
async def setup_2fa(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    secret = pyotp.random_base32()
    user.totp_secret = secret
    await db.flush()
    totp = pyotp.TOTP(secret)
    uri = totp.provisioning_uri(name=user.email or str(user.telegram_id), issuer_name=settings.totp_issuer)
    return TOTPSetupResponse(secret=secret, qr_uri=uri, backup_codes=[])


@router.post("/2fa/enable")
async def enable_2fa(code: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not user.totp_secret:
        raise HTTPException(status_code=400, detail="Setup 2FA first")
    totp = pyotp.TOTP(user.totp_secret)
    if not totp.verify(code):
        raise HTTPException(status_code=400, detail="Invalid code")
    user.totp_enabled = True
    await db.flush()
    return {"status": "enabled"}


@router.post("/admin/init")
async def init_admin(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == settings.admin_email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Admin already exists")

    from app.services import generate_referral_code

    admin = User(
        email=settings.admin_email,
        password_hash=hash_password(settings.admin_password),
        first_name="Admin",
        is_admin=True,
        referral_code=generate_referral_code(),
    )
    db.add(admin)
    await db.flush()
    return {"status": "created", "email": settings.admin_email}
