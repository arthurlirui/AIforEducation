"""Artilus market API: booth rental, artwork orders, remix publishing and uploads.

All payments are sandboxed local state transitions (no external payment
provider). Uploaded assets are content-checked, stored locally and served only
through a strict filename allowlist.
"""
from __future__ import annotations

from typing import Callable, TypeVar

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import FileResponse

from ..schemas_market import (
    DerivativeCreate,
    InstallationCreate,
    LoginRequest,
    OrderCreate,
    PublicationCreate,
    RegisterRequest,
    ShipRequest,
)
from ..services import market

router = APIRouter(prefix="/api/market", tags=["Artilus Market"])
T = TypeVar("T")


def _run(fn: Callable[[], T]) -> T:
    try:
        return fn()
    except market.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except market.ForbiddenError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except market.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


def current_user(authorization: str | None = Header(default=None)) -> dict:
    user = market.user_for_token(_token(authorization))
    if not user:
        raise HTTPException(status_code=401, detail="请先登录 Artilus 账户")
    return user


def optional_user(authorization: str | None = Header(default=None)) -> dict | None:
    return market.user_for_token(_token(authorization))


# ---------- catalogue ----------

@router.get("/slots")
def slots():
    return _run(market.list_slots)


@router.get("/gallery")
def gallery():
    return _run(market.gallery)


# ---------- accounts ----------

@router.post("/auth/register")
def register(req: RegisterRequest):
    return _run(lambda: market.register(req.email, req.name, req.password))


@router.post("/auth/login")
def login(req: LoginRequest):
    return _run(lambda: market.login(req.email, req.password))


@router.get("/me")
def me_profile(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return {"user": user}


# ---------- booth rental ----------

@router.post("/installations")
def create_installation(req: InstallationCreate, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.create_installation(user, req.model_dump()))


@router.post("/rent-orders/{order_id}/pay")
def pay_rent(order_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.pay_rent(user, order_id))


@router.post("/installations/{installation_id}/withdraw")
def withdraw(installation_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.withdraw_installation(user, installation_id))


@router.get("/me/installations")
def my_installations(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.my_installations(user))


# ---------- artwork purchase & shipping ----------

@router.post("/orders")
def create_order(req: OrderCreate, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.create_order(user, req.model_dump()))


@router.post("/orders/{order_id}/pay")
def pay_order(order_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.pay_order(user, order_id))


@router.post("/orders/{order_id}/ship")
def ship_order(order_id: str, req: ShipRequest, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.ship_order(user, order_id, req.carrier, req.tracking_no))


@router.post("/orders/{order_id}/deliver")
def deliver_order(order_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.deliver_order(user, order_id))


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.cancel_order(user, order_id))


@router.get("/me/orders")
def my_orders(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return _run(lambda: market.my_orders(user))


# ---------- remix derivatives & social publishing records ----------

@router.post("/derivatives")
def create_derivative(req: DerivativeCreate, authorization: str | None = Header(default=None)):
    user = optional_user(authorization)
    return _run(lambda: market.create_derivative(user, req.model_dump()))


@router.get("/derivatives")
def list_derivatives(kind: str | None = None, limit: int = 24):
    return _run(lambda: market.list_derivatives(kind, limit))


@router.post("/derivatives/{derivative_id}/publications")
def publish_derivative(derivative_id: str, req: PublicationCreate):
    return _run(lambda: market.add_publication(derivative_id, req.model_dump()))


# ---------- local uploads ----------

@router.get("/uploads/{filename}")
def uploaded_file(filename: str):
    resolved = market.resolve_upload(filename)
    if not resolved:
        raise HTTPException(status_code=404, detail="file not found")
    path, media_type = resolved
    return FileResponse(path, media_type=media_type)
