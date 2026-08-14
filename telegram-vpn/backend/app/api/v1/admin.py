from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_admin_user
from app.database import get_db
from app.models import AuditLog, PromoCode, SupportTicket, User, VPNServer
from app.schemas import (
    AdminStats,
    AuditLogResponse,
    PromoCodeCreate,
    PromoCodeResponse,
    ServerCreate,
    ServerResponse,
    ServerUpdate,
    SupportTicketResponse,
    UserResponse,
)
from app.services import AdminService, log_action

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats", response_model=AdminStats)
async def get_stats(admin=Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    stats = await AdminService.get_stats(db)
    return AdminStats(**stats)


@router.get("/users", response_model=list[UserResponse])
async def list_users(
    skip: int = 0,
    limit: int = 50,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).offset(skip).limit(limit).order_by(User.created_at.desc()))
    return result.scalars().all()


@router.post("/users/{user_id}/block")
async def block_user(
    user_id: int,
    request: Request,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_blocked = True
    await log_action(db, "user_blocked", admin.id, f"target={user_id}", request.client.host if request.client else None)
    return {"status": "blocked"}


@router.post("/users/{user_id}/unblock")
async def unblock_user(
    user_id: int,
    request: Request,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_blocked = False
    await log_action(db, "user_unblocked", admin.id, f"target={user_id}", request.client.host if request.client else None)
    return {"status": "unblocked"}


@router.get("/servers", response_model=list[ServerResponse])
async def admin_list_servers(admin=Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VPNServer).order_by(VPNServer.country))
    return result.scalars().all()


@router.post("/servers", response_model=ServerResponse)
async def create_server(
    data: ServerCreate,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    server = VPNServer(**data.model_dump())
    db.add(server)
    await db.flush()
    return server


@router.patch("/servers/{server_id}", response_model=ServerResponse)
async def update_server(
    server_id: int,
    data: ServerUpdate,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    server = await db.get(VPNServer, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(server, key, value)
    await db.flush()
    return server


@router.delete("/servers/{server_id}")
async def delete_server(server_id: int, admin=Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    server = await db.get(VPNServer, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    await db.delete(server)
    return {"status": "deleted"}


@router.get("/promo", response_model=list[PromoCodeResponse])
async def list_promo_codes(admin=Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(PromoCode).order_by(PromoCode.created_at.desc()))
    return result.scalars().all()


@router.post("/promo", response_model=PromoCodeResponse)
async def create_promo_code(
    data: PromoCodeCreate,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    promo = PromoCode(**data.model_dump(), code=data.code.upper())
    db.add(promo)
    await db.flush()
    return promo


@router.get("/audit", response_model=list[AuditLogResponse])
async def get_audit_logs(
    skip: int = 0,
    limit: int = 100,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.get("/support", response_model=list[SupportTicketResponse])
async def list_support_tickets(admin=Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SupportTicket).order_by(SupportTicket.created_at.desc()).limit(100)
    )
    return result.scalars().all()


@router.post("/support/{ticket_id}/reply")
async def reply_support_ticket(
    ticket_id: int,
    reply: str,
    admin=Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    ticket = await db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    ticket.admin_reply = reply
    ticket.status = "resolved"
    await db.flush()
    return {"status": "replied"}
