import hashlib
import hmac
import ipaddress
import secrets
import string
import subprocess
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models import (
    PLAN_DAYS,
    PLAN_PRICES_STARS,
    PLAN_PRICES_UAH,
    AuditLog,
    Device,
    DevicePlatform,
    Payment,
    PaymentMethod,
    PaymentStatus,
    PromoCode,
    Referral,
    ServerStatus,
    Subscription,
    SubscriptionPlan,
    User,
    VPNServer,
)

settings = get_settings()


def generate_referral_code(length: int = 8) -> str:
    chars = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(chars) for _ in range(length))


def verify_telegram_auth(data: dict, bot_token: str) -> bool:
    check_hash = data.pop("hash", None)
    if not check_hash:
        return False
    data_check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret_key = hashlib.sha256(bot_token.encode()).digest()
    computed = hmac.new(secret_key, data_check.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, check_hash)


async def log_action(
    db: AsyncSession,
    action: str,
    user_id: int | None = None,
    details: str | None = None,
    ip: str | None = None,
) -> None:
    db.add(AuditLog(user_id=user_id, action=action, details=details, ip_address=ip))
    await db.flush()


class UserService:
    @staticmethod
    async def get_or_create_telegram_user(db: AsyncSession, tg_data: dict) -> User:
        result = await db.execute(select(User).where(User.telegram_id == tg_data["id"]))
        user = result.scalar_one_or_none()
        if user:
            user.username = tg_data.get("username")
            user.first_name = tg_data.get("first_name")
            user.last_name = tg_data.get("last_name")
            return user

        user = User(
            telegram_id=tg_data["id"],
            username=tg_data.get("username"),
            first_name=tg_data.get("first_name"),
            last_name=tg_data.get("last_name"),
            referral_code=generate_referral_code(),
            is_admin=tg_data["id"] in settings.admin_ids,
        )
        db.add(user)
        await db.flush()
        return user

    @staticmethod
    async def apply_referral(db: AsyncSession, user: User, referral_code: str) -> bool:
        result = await db.execute(select(User).where(User.referral_code == referral_code.upper()))
        referrer = result.scalar_one_or_none()
        if not referrer or referrer.id == user.id:
            return False
        user.referred_by_id = referrer.id
        db.add(Referral(referrer_id=referrer.id, referred_id=user.id))
        await db.flush()
        return True


class SubscriptionService:
    @staticmethod
    async def get_active(db: AsyncSession, user_id: int) -> Subscription | None:
        result = await db.execute(
            select(Subscription).where(
                Subscription.user_id == user_id,
                Subscription.is_active == True,
                Subscription.expires_at > datetime.now(timezone.utc),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def activate(
        db: AsyncSession,
        user_id: int,
        plan: SubscriptionPlan,
        bonus_days: int = 0,
    ) -> Subscription:
        days = PLAN_DAYS[plan] + bonus_days
        now = datetime.now(timezone.utc)

        result = await db.execute(select(Subscription).where(Subscription.user_id == user_id))
        sub = result.scalar_one_or_none()

        if sub and sub.expires_at > now:
            sub.expires_at = sub.expires_at + timedelta(days=days)
            sub.plan = plan
            sub.is_active = True
        else:
            sub = Subscription(
                user_id=user_id,
                plan=plan,
                starts_at=now,
                expires_at=now + timedelta(days=days),
                is_active=True,
            )
            db.add(sub)

        await db.flush()
        return sub

    @staticmethod
    async def check_expiring(db: AsyncSession, days_before: int = 3) -> list[Subscription]:
        threshold = datetime.now(timezone.utc) + timedelta(days=days_before)
        result = await db.execute(
            select(Subscription)
            .options(selectinload(Subscription.user))
            .where(
                Subscription.is_active == True,
                Subscription.expires_at <= threshold,
                Subscription.expires_at > datetime.now(timezone.utc),
            )
        )
        return list(result.scalars().all())


class WireGuardService:
    @staticmethod
    def generate_keypair() -> tuple[str, str]:
        private = subprocess.run(
            ["wg", "genkey"], capture_output=True, text=True, check=True
        ).stdout.strip()
        public = subprocess.run(
            ["wg", "pubkey"], input=private, capture_output=True, text=True, check=True
        ).stdout.strip()
        return private, public

    @staticmethod
    async def allocate_ip(db: AsyncSession) -> str:
        network = ipaddress.ip_network(settings.wg_network)
        result = await db.execute(select(Device.wg_ip))
        used = {row[0] for row in result.all()}
        for host in network.hosts():
            ip = str(host)
            if ip not in used and not ip.endswith(".1"):
                return ip
        raise RuntimeError("No available IP addresses in WireGuard network")

    @staticmethod
    def build_config(
        device: Device,
        server: VPNServer,
        private_key: str,
    ) -> str:
        dns = settings.wg_dns
        endpoint = f"{server.hostname}:{server.wg_port}"
        return f"""[Interface]
PrivateKey = {private_key}
Address = {device.wg_ip}/32
DNS = {dns}

[Peer]
PublicKey = {server.wg_public_key}
Endpoint = {endpoint}
AllowedIPs = 0.0.0.0/0, ::/0
PersistentKeepalive = 25
"""

    @staticmethod
    async def add_peer(device: Device, server: VPNServer) -> None:
        try:
            subprocess.run(
                [
                    "wg", "set", settings.wg_interface,
                    "peer", device.wg_public_key,
                    "allowed-ips", f"{device.wg_ip}/32",
                ],
                check=True,
                capture_output=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass

    @staticmethod
    async def remove_peer(public_key: str) -> None:
        try:
            subprocess.run(
                ["wg", "set", settings.wg_interface, "peer", public_key, "remove"],
                check=True,
                capture_output=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass


class ServerService:
    @staticmethod
    async def get_fastest(db: AsyncSession, premium: bool = False) -> VPNServer | None:
        query = select(VPNServer).where(VPNServer.status == ServerStatus.ONLINE)
        if not premium:
            query = query.where(VPNServer.is_premium == False)
        query = query.order_by(
            VPNServer.latency_ms.asc(),
            (VPNServer.current_clients / VPNServer.max_clients).asc(),
        )
        result = await db.execute(query.limit(1))
        return result.scalar_one_or_none()

    @staticmethod
    async def update_latency(db: AsyncSession, server_id: int, latency: float) -> None:
        result = await db.execute(select(VPNServer).where(VPNServer.id == server_id))
        server = result.scalar_one_or_none()
        if server:
            server.latency_ms = latency
            await db.flush()


class PaymentService:
    @staticmethod
    def calculate_price(plan: SubscriptionPlan, promo: PromoCode | None = None) -> int:
        price = PLAN_PRICES_UAH[plan]
        if promo and promo.discount_percent:
            price = int(price * (100 - promo.discount_percent) / 100)
        return price

    @staticmethod
    async def create_payment(
        db: AsyncSession,
        user_id: int,
        plan: SubscriptionPlan,
        method: PaymentMethod,
        promo: PromoCode | None = None,
    ) -> Payment:
        amount = PaymentService.calculate_price(plan, promo)
        if method == PaymentMethod.TELEGRAM_STARS:
            amount = PLAN_PRICES_STARS[plan]

        payment = Payment(
            user_id=user_id,
            amount=amount,
            currency="XTR" if method == PaymentMethod.TELEGRAM_STARS else "UAH",
            method=method,
            plan=plan,
            promo_code_id=promo.id if promo else None,
        )
        db.add(payment)
        await db.flush()
        return payment

    @staticmethod
    async def complete_payment(db: AsyncSession, payment_id: int) -> Subscription | None:
        result = await db.execute(select(Payment).where(Payment.id == payment_id))
        payment = result.scalar_one_or_none()
        if not payment or payment.status == PaymentStatus.COMPLETED:
            return None

        payment.status = PaymentStatus.COMPLETED
        payment.completed_at = datetime.now(timezone.utc)

        bonus_days = 0
        if payment.promo_code_id:
            promo_result = await db.execute(
                select(PromoCode).where(PromoCode.id == payment.promo_code_id)
            )
            promo = promo_result.scalar_one_or_none()
            if promo:
                promo.used_count += 1
                bonus_days = promo.bonus_days

        sub = await SubscriptionService.activate(
            db, payment.user_id, payment.plan, bonus_days=bonus_days
        )

        user_result = await db.execute(select(User).where(User.id == payment.user_id))
        user = user_result.scalar_one()
        if user.referred_by_id:
            ref_result = await db.execute(
                select(Referral).where(
                    Referral.referred_id == user.id,
                    Referral.is_rewarded == False,
                )
            )
            referral = ref_result.scalar_one_or_none()
            if referral:
                referral.is_rewarded = True
                await SubscriptionService.activate(
                    db, referral.referrer_id, SubscriptionPlan.MONTH_1, bonus_days=7
                )

        await db.flush()
        return sub


class AdminService:
    @staticmethod
    async def get_stats(db: AsyncSession) -> dict:
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        users = await db.scalar(select(func.count(User.id)))
        active_subs = await db.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.is_active == True,
                Subscription.expires_at > datetime.now(timezone.utc),
            )
        )
        revenue = await db.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == PaymentStatus.COMPLETED
            )
        )
        online = await db.scalar(
            select(func.count(VPNServer.id)).where(VPNServer.status == ServerStatus.ONLINE)
        )
        devices = await db.scalar(select(func.count(Device.id)))
        new_today = await db.scalar(
            select(func.count(User.id)).where(User.created_at >= today)
        )
        return {
            "total_users": users or 0,
            "active_subscriptions": active_subs or 0,
            "total_revenue": revenue or 0,
            "online_servers": online or 0,
            "total_devices": devices or 0,
            "new_users_today": new_today or 0,
        }
