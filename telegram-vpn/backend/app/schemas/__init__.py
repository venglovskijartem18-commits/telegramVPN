from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.models import (
    DevicePlatform,
    PaymentMethod,
    PaymentStatus,
    ServerStatus,
    SubscriptionPlan,
)


# Auth
class TelegramAuthData(BaseModel):
    id: int
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None
    photo_url: Optional[str] = None
    auth_date: int
    hash: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    totp_code: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    telegram_id: Optional[int]
    username: Optional[str]
    first_name: Optional[str]
    email: Optional[str]
    language: str
    is_active: bool
    is_admin: bool
    referral_code: str
    totp_enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    language: Optional[str] = None
    email: Optional[EmailStr] = None


# Subscription
class SubscriptionResponse(BaseModel):
    id: int
    plan: SubscriptionPlan
    starts_at: datetime
    expires_at: datetime
    auto_renew: bool
    is_active: bool
    traffic_limit_gb: Optional[float]
    traffic_used_bytes: int
    days_remaining: int = 0

    model_config = {"from_attributes": True}


class PurchaseRequest(BaseModel):
    plan: SubscriptionPlan
    method: PaymentMethod
    promo_code: Optional[str] = None


# Server
class ServerResponse(BaseModel):
    id: int
    name: str
    country: str
    city: str
    hostname: str
    status: ServerStatus
    latency_ms: float
    current_clients: int
    is_premium: bool

    model_config = {"from_attributes": True}


class ServerCreate(BaseModel):
    name: str
    country: str = Field(max_length=2)
    city: str
    hostname: str
    ip_address: str
    wg_public_key: str
    wg_port: int = 51820
    ovpn_port: int = 1194
    max_clients: int = 500
    bandwidth_mbps: float = 1000.0
    is_premium: bool = False


class ServerUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[ServerStatus] = None
    max_clients: Optional[int] = None
    is_premium: Optional[bool] = None


# Device
class DeviceCreate(BaseModel):
    name: str
    platform: DevicePlatform
    server_id: Optional[int] = None


class DeviceResponse(BaseModel):
    id: int
    name: str
    platform: DevicePlatform
    wg_ip: str
    is_active: bool
    last_connected_at: Optional[datetime]
    bytes_sent: int
    bytes_received: int
    server: Optional[ServerResponse] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class WireGuardConfig(BaseModel):
    interface_private_key: str
    interface_address: str
    interface_dns: str
    peer_public_key: str
    peer_endpoint: str
    peer_allowed_ips: str = "0.0.0.0/0, ::/0"
    config_text: str


class ConnectionStats(BaseModel):
    connected: bool
    server_name: Optional[str]
    uptime_seconds: int
    bytes_sent: int
    bytes_received: int
    ping_ms: float


# Payment
class PaymentResponse(BaseModel):
    id: int
    amount: int
    currency: str
    method: PaymentMethod
    status: PaymentStatus
    plan: SubscriptionPlan
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class TelegramInvoiceRequest(BaseModel):
    plan: SubscriptionPlan
    use_stars: bool = False
    promo_code: Optional[str] = None


# Promo
class PromoCodeCreate(BaseModel):
    code: str
    discount_percent: int = 0
    bonus_days: int = 0
    max_uses: int = 1
    expires_at: Optional[datetime] = None


class PromoCodeResponse(BaseModel):
    id: int
    code: str
    discount_percent: int
    bonus_days: int
    max_uses: int
    used_count: int
    is_active: bool
    expires_at: Optional[datetime]

    model_config = {"from_attributes": True}


# Admin
class AdminStats(BaseModel):
    total_users: int
    active_subscriptions: int
    total_revenue: int
    online_servers: int
    total_devices: int
    new_users_today: int


class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int]
    action: str
    details: Optional[str]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class SupportTicketCreate(BaseModel):
    subject: str
    message: str


class SupportTicketResponse(BaseModel):
    id: int
    subject: str
    message: str
    status: str
    admin_reply: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class TOTPSetupResponse(BaseModel):
    secret: str
    qr_uri: str
    backup_codes: list[str]
