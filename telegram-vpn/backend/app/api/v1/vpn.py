from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.database import get_db
from app.models import Device, DevicePlatform, User, VPNServer
from app.schemas import (
    ConnectionStats,
    DeviceCreate,
    DeviceResponse,
    ServerResponse,
    WireGuardConfig,
)
from app.services import ServerService, SubscriptionService, WireGuardService, log_action

router = APIRouter(prefix="/vpn", tags=["vpn"])


@router.get("/servers", response_model=list[ServerResponse])
async def list_servers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(VPNServer).where(VPNServer.status != "offline").order_by(VPNServer.latency_ms)
    )
    return result.scalars().all()


@router.get("/servers/fastest", response_model=ServerResponse)
async def get_fastest_server(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sub = await SubscriptionService.get_active(db, user.id)
    server = await ServerService.get_fastest(db, premium=bool(sub and sub.plan.value.endswith("12_months")))
    if not server:
        raise HTTPException(status_code=503, detail="No servers available")
    return server


@router.get("/devices", response_model=list[DeviceResponse])
async def list_devices(user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Device)
        .options(selectinload(Device.server))
        .where(Device.user_id == user.id, Device.is_active == True)
    )
    return result.scalars().all()


@router.post("/devices", response_model=DeviceResponse)
async def create_device(
    data: DeviceCreate,
    request: Request,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sub = await SubscriptionService.get_active(db, user.id)
    if not sub:
        raise HTTPException(status_code=403, detail="Active subscription required")

    device_count = await db.scalar(
        select(func.count(Device.id)).where(Device.user_id == user.id, Device.is_active == True)
    )
    if device_count >= 5:
        raise HTTPException(status_code=400, detail="Maximum 5 devices allowed")

    if data.server_id:
        result = await db.execute(select(VPNServer).where(VPNServer.id == data.server_id))
        server = result.scalar_one_or_none()
    else:
        server = await ServerService.get_fastest(db)

    if not server:
        raise HTTPException(status_code=503, detail="No servers available")

    private_key, public_key = WireGuardService.generate_keypair()
    wg_ip = await WireGuardService.allocate_ip(db)

    device = Device(
        user_id=user.id,
        server_id=server.id,
        name=data.name,
        platform=data.platform,
        wg_public_key=public_key,
        wg_private_key=private_key,
        wg_ip=wg_ip,
    )
    db.add(device)
    server.current_clients += 1
    await WireGuardService.add_peer(device, server)
    await log_action(db, "device_created", user.id, f"device={data.name}", request.client.host if request.client else None)
    await db.flush()

    result = await db.execute(
        select(Device).options(selectinload(Device.server)).where(Device.id == device.id)
    )
    return result.scalar_one()


@router.get("/devices/{device_id}/config", response_model=WireGuardConfig)
async def get_device_config(device_id: int, user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Device)
        .options(selectinload(Device.server))
        .where(Device.id == device_id, Device.user_id == user.id)
    )
    device = result.scalar_one_or_none()
    if not device or not device.server:
        raise HTTPException(status_code=404, detail="Device not found")

    config_text = WireGuardService.build_config(device, device.server, device.wg_private_key)
    from app.core.config import get_settings
    settings = get_settings()

    return WireGuardConfig(
        interface_private_key=device.wg_private_key,
        interface_address=f"{device.wg_ip}/32",
        interface_dns=settings.wg_dns,
        peer_public_key=device.server.wg_public_key,
        peer_endpoint=f"{device.server.hostname}:{device.server.wg_port}",
        config_text=config_text,
    )


@router.delete("/devices/{device_id}")
async def delete_device(
    device_id: int,
    request: Request,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Device).where(Device.id == device_id, Device.user_id == user.id)
    )
    device = result.scalar_one_or_none()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    await WireGuardService.remove_peer(device.wg_public_key)
    device.is_active = False
    if device.server_id:
        srv = await db.get(VPNServer, device.server_id)
        if srv and srv.current_clients > 0:
            srv.current_clients -= 1

    await log_action(db, "device_deleted", user.id, f"device_id={device_id}", request.client.host if request.client else None)
    return {"status": "deleted"}


@router.get("/stats", response_model=ConnectionStats)
async def get_connection_stats(user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Device)
        .options(selectinload(Device.server))
        .where(Device.user_id == user.id, Device.is_active == True)
        .order_by(Device.last_connected_at.desc().nullslast())
        .limit(1)
    )
    device = result.scalar_one_or_none()
    if not device:
        return ConnectionStats(
            connected=False, server_name=None, uptime_seconds=0,
            bytes_sent=0, bytes_received=0, ping_ms=0,
        )

    uptime = 0
    if device.last_connected_at:
        uptime = int((datetime.now(timezone.utc) - device.last_connected_at).total_seconds())

    return ConnectionStats(
        connected=device.last_connected_at is not None,
        server_name=device.server.name if device.server else None,
        uptime_seconds=uptime,
        bytes_sent=device.bytes_sent,
        bytes_received=device.bytes_received,
        ping_ms=device.server.latency_ms if device.server else 0,
    )

