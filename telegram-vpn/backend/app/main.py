import structlog
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import select

from app.api.v1 import admin, auth, bot, payments, vpn
from app.core.config import get_settings
from app.database import Base, async_session, engine
from app.models import User, VPNServer
from app.core.security import hash_password
from app.services import generate_referral_code

settings = get_settings()
logger = structlog.get_logger()
limiter = Limiter(key_func=get_remote_address, default_limits=[f"{settings.rate_limit_per_minute}/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        result = await db.execute(select(User).where(User.email == settings.admin_email))
        if not result.scalar_one_or_none():
            admin_user = User(
                email=settings.admin_email,
                password_hash=hash_password(settings.admin_password),
                first_name="Admin",
                is_admin=True,
                referral_code=generate_referral_code(),
            )
            db.add(admin_user)
            await db.commit()
            logger.info("admin_user_created", email=settings.admin_email)

        result = await db.execute(select(VPNServer).limit(1))
        if not result.scalars().first():
            db.add(VPNServer(
                name="Ukraine - Kyiv",
                country="UA",
                city="Kyiv",
                hostname="ua1.vpn.local",
                ip_address="10.0.0.1",
                wg_public_key=settings.wg_server_public_key or "placeholder_key",
                wg_port=settings.wg_port,
                latency_ms=15.0,
            ))
            db.add(VPNServer(
                name="Germany - Frankfurt",
                country="DE",
                city="Frankfurt",
                hostname="de1.vpn.local",
                ip_address="10.0.0.2",
                wg_public_key=settings.wg_server_public_key or "placeholder_key",
                wg_port=settings.wg_port,
                latency_ms=35.0,
            ))
            await db.commit()
            logger.info("default_servers_created")

    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_url, "http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_errors(request: Request, call_next):
    try:
        response = await call_next(request)
        return response
    except Exception as e:
        logger.error("request_error", path=request.url.path, error=str(e))
        raise


app.include_router(bot.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(vpn.router, prefix="/api/v1")
app.include_router(payments.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok", "service": settings.app_name}
