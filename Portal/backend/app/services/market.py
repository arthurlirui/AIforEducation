"""Booth rental, artwork sales and remix publishing for Artilus.

Storage is a local SQLite database (stdlib only) plus files under the configured
upload directory. Payments are explicitly sandboxed: the API records a local
"paid" state and a sandbox reference, never contacting a payment provider.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from .. import config

CURRENCY = "CNY"
PENDING_TTL_MINUTES = 30
SESSION_TTL_DAYS = 30
MAX_IMAGE_BYTES = 6 * 1024 * 1024
MAX_ASSET_BYTES = 12 * 1024 * 1024

IMAGE_MIMES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
ASSET_MIMES = {
    **IMAGE_MIMES,
    "model/gltf-binary": "glb",
    "video/webm": "webm",
    "video/mp4": "mp4",
}
_UPLOAD_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|webp|glb|webm|mp4)$")
_IMAGE_MAGIC = {
    "png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    "jpg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "webp": lambda b: len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WEBP",
    "glb": lambda b: b.startswith(b"glTF"),
    "webm": lambda b: b.startswith(b"\x1a\x45\xdf\xa3"),
    "mp4": lambda b: len(b) >= 12 and b[4:8] == b"ftyp",
}
_MEDIA_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "glb": "model/gltf-binary",
    "webm": "video/webm",
    "mp4": "video/mp4",
}


class MarketError(Exception):
    """Base class for expected business-rule failures."""


class NotFoundError(MarketError):
    pass


class ForbiddenError(MarketError):
    pass


class ConflictError(MarketError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def slots_config() -> dict:
    path = config.data_dir() / "market.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    slots = data.get("slots", [])
    if not slots or len({s["id"] for s in slots}) != len(slots):
        raise RuntimeError("invalid market slot configuration")
    return data


def _slot_map() -> dict[str, dict]:
    return {slot["id"]: slot for slot in slots_config()["slots"]}


@contextmanager
def _db():
    path = config.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        _ensure_schema(conn)
        conn.commit()
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS installations (
            id TEXT PRIMARY KEY,
            slot_id TEXT NOT NULL,
            user_id TEXT NOT NULL REFERENCES users(id),
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            image_file TEXT NOT NULL,
            width_cm REAL,
            height_cm REAL,
            price_cents INTEGER NOT NULL,
            currency TEXT NOT NULL DEFAULT 'CNY',
            status TEXT NOT NULL,
            rent_order_id TEXT,
            starts_at TEXT,
            ends_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS rent_orders (
            id TEXT PRIMARY KEY,
            installation_id TEXT NOT NULL REFERENCES installations(id),
            slot_id TEXT NOT NULL,
            user_id TEXT NOT NULL REFERENCES users(id),
            days INTEGER NOT NULL,
            amount_cents INTEGER NOT NULL,
            currency TEXT NOT NULL DEFAULT 'CNY',
            status TEXT NOT NULL,
            payment_ref TEXT,
            created_at TEXT NOT NULL,
            paid_at TEXT,
            starts_at TEXT,
            ends_at TEXT
        );
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            installation_id TEXT NOT NULL REFERENCES installations(id),
            buyer_id TEXT NOT NULL REFERENCES users(id),
            seller_id TEXT NOT NULL REFERENCES users(id),
            amount_cents INTEGER NOT NULL,
            currency TEXT NOT NULL DEFAULT 'CNY',
            status TEXT NOT NULL,
            shipping_name TEXT NOT NULL,
            shipping_phone TEXT NOT NULL DEFAULT '',
            shipping_address TEXT NOT NULL,
            carrier TEXT,
            tracking_no TEXT,
            payment_ref TEXT,
            created_at TEXT NOT NULL,
            paid_at TEXT,
            shipped_at TEXT,
            delivered_at TEXT,
            cancelled_at TEXT
        );
        CREATE TABLE IF NOT EXISTS derivatives (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            artwork_id TEXT NOT NULL,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            caption TEXT NOT NULL DEFAULT '',
            hashtags TEXT NOT NULL DEFAULT '[]',
            style TEXT NOT NULL DEFAULT '',
            platform TEXT NOT NULL DEFAULT '',
            agency TEXT NOT NULL DEFAULT 'algorithmic-local',
            asset_file TEXT,
            asset_mime TEXT,
            asset_bytes INTEGER,
            asset_stored INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS publications (
            id TEXT PRIMARY KEY,
            derivative_id TEXT NOT NULL REFERENCES derivatives(id) ON DELETE CASCADE,
            platform TEXT NOT NULL,
            action TEXT NOT NULL,
            url TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_installations_slot ON installations(slot_id, status);
        CREATE INDEX IF NOT EXISTS idx_orders_installation ON orders(installation_id, status);
        CREATE INDEX IF NOT EXISTS idx_derivatives_created ON derivatives(created_at);
        -- 并发防护（Bug 2）：FastAPI 同步路由走线程池，"先查后插"在并发下会同时通过检查。
        -- 这里用部分唯一索引在写入层兜底：同一展位最多一条"占用中"记录（待付租金/展出中/已售），
        -- 业务层捕获 IntegrityError 后返回与现有语义一致的 409。
        CREATE UNIQUE INDEX IF NOT EXISTS ux_installations_slot_blocking
            ON installations(slot_id) WHERE status IN ('pending_payment','active','sold');
        -- 同理：同一作品最多一笔"未取消"订单（待支付/已支付/已发货/已收货），
        -- 杜绝并发下同作品双订单、双"支付"。
        CREATE UNIQUE INDEX IF NOT EXISTS ux_orders_installation_open
            ON orders(installation_id) WHERE status != 'cancelled';
        """
    )


# ---------- password hashing / sessions ----------

def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 200_000)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, AttributeError):
        return False


def _user_public(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "email": row["email"], "name": row["name"], "created_at": row["created_at"]}


def _create_session(conn: sqlite3.Connection, user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions(token, user_id, created_at) VALUES(?,?,?)",
        (token, user_id, _iso(_now())),
    )
    return token


def register(email: str, name: str, password: str) -> dict:
    with _db() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if existing:
            raise ConflictError("该邮箱已注册，请直接登录")
        user_id = uuid4().hex
        conn.execute(
            "INSERT INTO users(id, email, name, password_hash, created_at) VALUES(?,?,?,?,?)",
            (user_id, email, name, _hash_password(password), _iso(_now())),
        )
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        token = _create_session(conn, user_id)
        return {"token": token, "user": _user_public(row)}


def login(email: str, password: str) -> dict:
    with _db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not row or not _verify_password(password, row["password_hash"]):
            raise ValueError("邮箱或密码不正确")
        token = _create_session(conn, row["id"])
        return {"token": token, "user": _user_public(row)}


def user_for_token(token: str | None) -> dict | None:
    if not token:
        return None
    with _db() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?", (token,)
        ).fetchone()
        if not row:
            return None
        created = datetime.fromisoformat(row["created_at"])
        if _now() - created > timedelta(days=SESSION_TTL_DAYS):
            conn.execute("DELETE FROM sessions WHERE token=?", (token,))
            return None
        return _user_public(row)


# ---------- data-url uploads ----------

def _decode_data_url(data_url: str, allowed: dict[str, str], max_bytes: int) -> tuple[bytes, str, str]:
    match = re.fullmatch(r"data:([a-z0-9.+/-]+);base64,(.+)", data_url, flags=re.S)
    if not match:
        raise ValueError("文件格式无效，需要 base64 data URL")
    mime, raw = match.group(1), match.group(2)
    if mime not in allowed:
        raise ValueError(f"不支持的文件类型：{mime}")
    try:
        payload = base64.b64decode(re.sub(r"\s+", "", raw), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("文件内容不是有效的 base64 数据") from None
    if not payload:
        raise ValueError("文件内容为空")
    if len(payload) > max_bytes:
        raise ValueError(f"文件超过大小上限（{max_bytes // (1024 * 1024)} MB）")
    ext = allowed[mime]
    if not _IMAGE_MAGIC[ext](payload):
        raise ValueError("文件内容与声明的类型不一致")
    return payload, mime, ext


def _store_upload(payload: bytes, ext: str) -> str:
    directory = config.upload_dir()
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.{ext}"
    (directory / filename).write_bytes(payload)
    return filename


def resolve_upload(filename: str) -> tuple[Path, str] | None:
    if not _UPLOAD_RE.fullmatch(filename):
        return None
    directory = config.upload_dir().resolve()
    path = (directory / filename).resolve()
    if path.parent != directory or not path.is_file():
        return None
    return path, _MEDIA_TYPES[filename.rsplit(".", 1)[1]]


# ---------- shared queries ----------

def _expire_stale(conn: sqlite3.Connection, now: datetime) -> None:
    cutoff = _iso(now - timedelta(minutes=PENDING_TTL_MINUTES))
    stale_pending = conn.execute(
        "SELECT id, rent_order_id FROM installations WHERE status='pending_payment' AND created_at <= ?",
        (cutoff,),
    ).fetchall()
    for row in stale_pending:
        conn.execute(
            "UPDATE installations SET status='expired', updated_at=? WHERE id=?",
            (_iso(now), row["id"]),
        )
        if row["rent_order_id"]:
            conn.execute(
                "UPDATE rent_orders SET status='cancelled' WHERE id=? AND status='pending_payment'",
                (row["rent_order_id"],),
            )
    # Bug 1 修复：作品的待支付订单与展位租金共用同一个 TTL（PENDING_TTL_MINUTES）。
    # 买家创建订单后放弃支付时，超时订单自动取消，作品重新回到可购买状态，
    # 避免 pending_payment 订单永久占住作品。取消后同时释放部分唯一索引的占用位。
    stale_orders = conn.execute(
        "SELECT id FROM orders WHERE status='pending_payment' AND created_at <= ?",
        (cutoff,),
    ).fetchall()
    for row in stale_orders:
        conn.execute(
            "UPDATE orders SET status='cancelled', cancelled_at=? WHERE id=? AND status='pending_payment'",
            (_iso(now), row["id"]),
        )
    # 展出结束（active）让出展位；售出（sold）的作品在租金到期后同样让位
    # （Bug 3 兜底：订单仍继续履约，只是展位回到可租状态，避免 sold 永久占坑）。
    conn.execute(
        "UPDATE installations SET status='expired', updated_at=? "
        "WHERE status IN ('active','sold') AND ends_at IS NOT NULL AND ends_at <= ?",
        (_iso(now), _iso(now)),
    )


def _blocking_installation(conn: sqlite3.Connection, slot_id: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM installations WHERE slot_id=? AND status IN ('pending_payment','active','sold') "
        "ORDER BY created_at DESC LIMIT 1",
        (slot_id,),
    ).fetchone()


def _installation_public(row: sqlite3.Row, conn: sqlite3.Connection) -> dict:
    slot = _slot_map().get(row["slot_id"])
    artist = conn.execute("SELECT name FROM users WHERE id=?", (row["user_id"],)).fetchone()
    item = {
        "id": row["id"],
        "slot_id": row["slot_id"],
        "title": row["title"],
        "description": row["description"],
        "price_cents": row["price_cents"],
        "currency": row["currency"],
        "status": row["status"],
        "width_cm": row["width_cm"],
        "height_cm": row["height_cm"],
        "image_url": f"/api/market/uploads/{row['image_file']}",
        "artist_id": row["user_id"],
        "artist_name": artist["name"] if artist else "Artilus Artist",
        "starts_at": row["starts_at"],
        "ends_at": row["ends_at"],
        "created_at": row["created_at"],
        "slot": slot,
    }
    return item


def _rent_order_public(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "installation_id": row["installation_id"],
        "slot_id": row["slot_id"],
        "days": row["days"],
        "amount_cents": row["amount_cents"],
        "currency": row["currency"],
        "status": row["status"],
        "payment_ref": row["payment_ref"],
        "created_at": row["created_at"],
        "paid_at": row["paid_at"],
        "starts_at": row["starts_at"],
        "ends_at": row["ends_at"],
    }


def _order_public(row: sqlite3.Row, conn: sqlite3.Connection, viewer_id: str | None = None) -> dict:
    installation = conn.execute("SELECT * FROM installations WHERE id=?", (row["installation_id"],)).fetchone()
    buyer = conn.execute("SELECT name FROM users WHERE id=?", (row["buyer_id"],)).fetchone()
    seller = conn.execute("SELECT name FROM users WHERE id=?", (row["seller_id"],)).fetchone()
    slot = _slot_map().get(installation["slot_id"]) if installation else None
    role = None
    if viewer_id:
        role = "buyer" if row["buyer_id"] == viewer_id else "seller" if row["seller_id"] == viewer_id else None
    return {
        "id": row["id"],
        "installation_id": row["installation_id"],
        "installation": {
            "id": installation["id"],
            "title": installation["title"],
            "price_cents": installation["price_cents"],
            "currency": installation["currency"],
            "image_url": f"/api/market/uploads/{installation['image_file']}",
            "slot_id": installation["slot_id"],
            "slot": slot,
        } if installation else None,
        "buyer_id": row["buyer_id"],
        "buyer_name": buyer["name"] if buyer else "",
        "seller_id": row["seller_id"],
        "seller_name": seller["name"] if seller else "",
        "amount_cents": row["amount_cents"],
        "currency": row["currency"],
        "status": row["status"],
        "shipping_name": row["shipping_name"],
        "shipping_phone": row["shipping_phone"],
        "shipping_address": row["shipping_address"],
        "carrier": row["carrier"],
        "tracking_no": row["tracking_no"],
        "payment_ref": row["payment_ref"],
        "created_at": row["created_at"],
        "paid_at": row["paid_at"],
        "shipped_at": row["shipped_at"],
        "delivered_at": row["delivered_at"],
        "cancelled_at": row["cancelled_at"],
        "role": role,
        "can_cancel": role is not None and row["status"] in {"pending_payment", "paid"},
        "can_ship": role == "seller" and row["status"] == "paid",
        "can_deliver": role == "buyer" and row["status"] == "shipped",
        "can_pay": role == "buyer" and row["status"] == "pending_payment",
    }


def _sandbox_ref(prefix: str) -> str:
    return f"sandbox_{prefix}_{uuid4().hex[:12]}"


# ---------- slots & public listings ----------

def list_slots() -> dict:
    cfg = slots_config()
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        result = []
        for slot in cfg["slots"]:
            blocking = _blocking_installation(conn, slot["id"])
            item = dict(slot)
            item["available"] = blocking is None
            item["rent_cents_per_day"] = slot["rent_cents_per_day"]
            item["installation"] = _installation_public(blocking, conn) if blocking else None
            result.append(item)
    return {
        "slots": result,
        "currency": cfg.get("currency", CURRENCY),
        "min_days": cfg.get("min_days", 1),
        "max_days": cfg.get("max_days", 90),
        "days_presets": cfg.get("days_presets", [7, 14, 30]),
        "payment_mode": "sandbox",
    }


def gallery() -> list[dict]:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        rows = conn.execute(
            "SELECT i.* FROM installations i "
            "WHERE i.status IN ('active','sold') AND i.ends_at IS NOT NULL AND i.ends_at > ? "
            "AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.installation_id=i.id AND o.status IN ('shipped','delivered')) "
            "ORDER BY i.created_at DESC",
            (_iso(now),),
        ).fetchall()
        return [_installation_public(row, conn) for row in rows]


# ---------- booth rental ----------

def create_installation(user: dict, payload: dict) -> dict:
    slot = _slot_map().get(payload["slot_id"])
    if not slot:
        raise NotFoundError("展位不存在")
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        if _blocking_installation(conn, slot["id"]):
            raise ConflictError("该展位已被占用，请选择其他展位")
    payload_bytes, _mime, ext = _decode_data_url(payload["image"], IMAGE_MIMES, MAX_IMAGE_BYTES)
    image_file = _store_upload(payload_bytes, ext)
    installation_id = uuid4().hex
    rent_order_id = uuid4().hex
    amount = slot["rent_cents_per_day"] * payload["days"]
    created = _iso(now)
    try:
        with _db() as conn:
            _expire_stale(conn, now)
            if _blocking_installation(conn, slot["id"]):
                raise ConflictError("该展位已被占用，请选择其他展位")
            try:
                conn.execute(
                    "INSERT INTO installations(id, slot_id, user_id, title, description, image_file, width_cm, height_cm, "
                    "price_cents, currency, status, rent_order_id, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        installation_id, slot["id"], user["id"], payload["title"], payload["description"], image_file,
                        payload.get("width_cm"), payload.get("height_cm"), payload["price_cents"], CURRENCY,
                        "pending_payment", rent_order_id, created, created,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                # 并发兜底：检查与写入之间展位被其他请求抢先占用时，
                # 由部分唯一索引 ux_installations_slot_blocking 拦下，返回与上方一致的 409。
                raise ConflictError("该展位已被占用，请选择其他展位") from exc
            conn.execute(
                "INSERT INTO rent_orders(id, installation_id, slot_id, user_id, days, amount_cents, currency, status, created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (rent_order_id, installation_id, slot["id"], user["id"], payload["days"], amount, CURRENCY, "pending_payment", created),
            )
            inst_row = conn.execute("SELECT * FROM installations WHERE id=?", (installation_id,)).fetchone()
            rent_row = conn.execute("SELECT * FROM rent_orders WHERE id=?", (rent_order_id,)).fetchone()
            return {"installation": _installation_public(inst_row, conn), "rent_order": _rent_order_public(rent_row)}
    except Exception:
        (config.upload_dir() / image_file).unlink(missing_ok=True)
        raise


def pay_rent(user: dict, rent_order_id: str) -> dict:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        rent = conn.execute("SELECT * FROM rent_orders WHERE id=?", (rent_order_id,)).fetchone()
        if not rent:
            raise NotFoundError("租金订单不存在")
        if rent["user_id"] != user["id"]:
            raise ForbiddenError("只能支付自己的展位租金")
        if rent["status"] != "pending_payment":
            raise ConflictError("该租金订单当前不可支付")
        starts_at = now
        ends_at = now + timedelta(days=rent["days"])
        ref = _sandbox_ref("rent")
        paid = conn.execute(
            "UPDATE rent_orders SET status='paid', payment_ref=?, paid_at=?, starts_at=?, ends_at=? "
            "WHERE id=? AND status='pending_payment'",
            (ref, _iso(now), _iso(starts_at), _iso(ends_at), rent_order_id),
        )
        # 并发兜底：两个请求同时通过上方检查时，只有第一个 UPDATE 生效，第二个在此返回 409。
        if paid.rowcount != 1:
            raise ConflictError("该租金订单当前不可支付")
        conn.execute(
            "UPDATE installations SET status='active', starts_at=?, ends_at=?, updated_at=? WHERE id=?",
            (_iso(starts_at), _iso(ends_at), _iso(now), rent["installation_id"]),
        )
        rent_row = conn.execute("SELECT * FROM rent_orders WHERE id=?", (rent_order_id,)).fetchone()
        inst_row = conn.execute("SELECT * FROM installations WHERE id=?", (rent["installation_id"],)).fetchone()
        return {"rent_order": _rent_order_public(rent_row), "installation": _installation_public(inst_row, conn)}


def withdraw_installation(user: dict, installation_id: str) -> dict:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        inst = conn.execute("SELECT * FROM installations WHERE id=?", (installation_id,)).fetchone()
        if not inst:
            raise NotFoundError("展位作品不存在")
        if inst["user_id"] != user["id"]:
            raise ForbiddenError("只能撤回自己的展位作品")
        if inst["status"] not in {"pending_payment", "active"}:
            raise ConflictError("当前状态无法撤回")
        conn.execute(
            "UPDATE installations SET status='withdrawn', updated_at=? WHERE id=?",
            (_iso(now), installation_id),
        )
        if inst["rent_order_id"]:
            conn.execute(
                "UPDATE rent_orders SET status='cancelled' WHERE id=? AND status='pending_payment'",
                (inst["rent_order_id"],),
            )
        inst_row = conn.execute("SELECT * FROM installations WHERE id=?", (installation_id,)).fetchone()
        return {"installation": _installation_public(inst_row, conn)}


def my_installations(user: dict) -> dict:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        rows = conn.execute(
            "SELECT * FROM installations WHERE user_id=? ORDER BY created_at DESC", (user["id"],)
        ).fetchall()
        items = []
        for row in rows:
            item = _installation_public(row, conn)
            rent = conn.execute("SELECT * FROM rent_orders WHERE id=?", (row["rent_order_id"],)).fetchone()
            sale = conn.execute(
                "SELECT * FROM orders WHERE installation_id=? AND status != 'cancelled' ORDER BY created_at DESC LIMIT 1",
                (row["id"],),
            ).fetchone()
            item["rent_order"] = _rent_order_public(rent) if rent else None
            item["sale_order"] = _order_public(sale, conn, user["id"]) if sale else None
            items.append(item)
        return {"installations": items}


# ---------- artwork purchase / shipping ----------

def create_order(user: dict, payload: dict) -> dict:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        inst = conn.execute("SELECT * FROM installations WHERE id=?", (payload["installation_id"],)).fetchone()
        if not inst:
            raise NotFoundError("作品不存在")
        if inst["status"] != "active" or not inst["ends_at"] or inst["ends_at"] <= _iso(now):
            raise ConflictError("该作品当前不在售")
        if inst["user_id"] == user["id"]:
            raise ConflictError("不能购买自己展位上的作品")
        pending = conn.execute(
            "SELECT id FROM orders WHERE installation_id=? AND status='pending_payment'", (inst["id"],)
        ).fetchone()
        if pending:
            raise ConflictError("已有买家正在支付该作品，请稍后再试")
        order_id = uuid4().hex
        created = _iso(now)
        try:
            conn.execute(
                "INSERT INTO orders(id, installation_id, buyer_id, seller_id, amount_cents, currency, status, "
                "shipping_name, shipping_phone, shipping_address, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    order_id, inst["id"], user["id"], inst["user_id"], inst["price_cents"], inst["currency"],
                    "pending_payment", payload["shipping_name"], payload["shipping_phone"], payload["shipping_address"], created,
                ),
            )
        except sqlite3.IntegrityError as exc:
            # 并发兜底：检查与写入之间已有其他买家下单时，
            # 由部分唯一索引 ux_orders_installation_open 拦下，返回与上方一致的 409。
            raise ConflictError("已有买家正在支付该作品，请稍后再试") from exc
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        return {"order": _order_public(row, conn, user["id"])}


def pay_order(user: dict, order_id: str) -> dict:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            raise NotFoundError("订单不存在")
        if row["buyer_id"] != user["id"]:
            raise ForbiddenError("只能支付自己的订单")
        if row["status"] != "pending_payment":
            raise ConflictError("该订单当前不可支付")
        ref = _sandbox_ref("order")
        paid = conn.execute(
            "UPDATE orders SET status='paid', payment_ref=?, paid_at=? WHERE id=? AND status='pending_payment'",
            (ref, _iso(now), order_id),
        )
        # 并发兜底：同时到达的两笔支付只有一笔生效，避免同一订单被"双支付"。
        if paid.rowcount != 1:
            raise ConflictError("该订单当前不可支付")
        conn.execute(
            "UPDATE installations SET status='sold', updated_at=? WHERE id=?",
            (_iso(now), row["installation_id"]),
        )
        updated = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        return {"order": _order_public(updated, conn, user["id"])}


def ship_order(user: dict, order_id: str, carrier: str, tracking_no: str) -> dict:
    now = _now()
    with _db() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            raise NotFoundError("订单不存在")
        if row["seller_id"] != user["id"]:
            raise ForbiddenError("只有卖家可以填写发货信息")
        if row["status"] != "paid":
            raise ConflictError("订单尚未付款或已发货")
        shipped = conn.execute(
            "UPDATE orders SET status='shipped', carrier=?, tracking_no=?, shipped_at=? WHERE id=? AND status='paid'",
            (carrier, tracking_no, _iso(now), order_id),
        )
        # 并发兜底：重复发货请求只有第一次生效。
        if shipped.rowcount != 1:
            raise ConflictError("订单尚未付款或已发货")
        updated = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        return {"order": _order_public(updated, conn, user["id"])}


def deliver_order(user: dict, order_id: str) -> dict:
    now = _now()
    with _db() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            raise NotFoundError("订单不存在")
        if row["buyer_id"] != user["id"]:
            raise ForbiddenError("只有买家可以确认收货")
        if row["status"] != "shipped":
            raise ConflictError("卖家尚未发货，无法确认收货")
        delivered = conn.execute(
            "UPDATE orders SET status='delivered', delivered_at=? WHERE id=? AND status='shipped'",
            (_iso(now), order_id),
        )
        # 并发兜底：重复确认收货只有第一次生效。
        if delivered.rowcount != 1:
            raise ConflictError("卖家尚未发货，无法确认收货")
        # Bug 3 修复：交易闭环后释放展位。产品语义是"已发货作品即离墙"
        # （gallery 在 shipped/delivered 后不再展示），确认收货意味着交易彻底结束，
        # sold 展位没有任何继续占用的理由——让展位回到可租状态，展位池不再单调减少。
        conn.execute(
            "UPDATE installations SET status='expired', updated_at=? WHERE id=? AND status='sold'",
            (_iso(now), row["installation_id"]),
        )
        updated = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        return {"order": _order_public(updated, conn, user["id"])}


def cancel_order(user: dict, order_id: str) -> dict:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            raise NotFoundError("订单不存在")
        if user["id"] not in {row["buyer_id"], row["seller_id"]}:
            raise ForbiddenError("无权取消该订单")
        if row["status"] not in {"pending_payment", "paid"}:
            raise ConflictError("订单已发货或已结束，无法取消")
        was_paid = row["status"] == "paid"
        cancelled = conn.execute(
            "UPDATE orders SET status='cancelled', cancelled_at=? WHERE id=? AND status IN ('pending_payment','paid')",
            (_iso(now), order_id),
        )
        # 并发兜底：与支付并发时只有一方的状态迁移生效。
        if cancelled.rowcount != 1:
            raise ConflictError("订单已发货或已结束，无法取消")
        if was_paid:
            inst = conn.execute("SELECT * FROM installations WHERE id=?", (row["installation_id"],)).fetchone()
            next_status = "active" if inst and inst["ends_at"] and inst["ends_at"] > _iso(now) else "expired"
            conn.execute(
                "UPDATE installations SET status=?, updated_at=? WHERE id=?",
                (next_status, _iso(now), row["installation_id"]),
            )
        updated = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        return {"order": _order_public(updated, conn, user["id"])}


def my_orders(user: dict) -> dict:
    now = _now()
    with _db() as conn:
        _expire_stale(conn, now)
        rows = conn.execute(
            "SELECT * FROM orders WHERE buyer_id=? OR seller_id=? ORDER BY created_at DESC",
            (user["id"], user["id"]),
        ).fetchall()
        return {"orders": [_order_public(row, conn, user["id"]) for row in rows]}


# ---------- remix derivatives & publication records ----------

def _derivative_public(row: sqlite3.Row, conn: sqlite3.Connection) -> dict:
    author = conn.execute("SELECT name FROM users WHERE id=?", (row["user_id"],)).fetchone() if row["user_id"] else None
    pubs = conn.execute(
        "SELECT * FROM publications WHERE derivative_id=? ORDER BY created_at DESC", (row["id"],)
    ).fetchall()
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "author_name": author["name"] if author else "Artilus Studio",
        "artwork_id": row["artwork_id"],
        "kind": row["kind"],
        "title": row["title"],
        "caption": row["caption"],
        "hashtags": json.loads(row["hashtags"] or "[]"),
        "style": row["style"],
        "platform": row["platform"],
        "agency": row["agency"],
        "asset_stored": bool(row["asset_stored"]),
        "asset_url": f"/api/market/uploads/{row['asset_file']}" if row["asset_file"] else None,
        "asset_mime": row["asset_mime"],
        "asset_bytes": row["asset_bytes"],
        "created_at": row["created_at"],
        "publications": [
            {"id": p["id"], "platform": p["platform"], "action": p["action"], "url": p["url"], "created_at": p["created_at"]}
            for p in pubs
        ],
    }


def create_derivative(user: dict | None, payload: dict) -> dict:
    asset_file = None
    asset_mime = payload.get("asset_mime")
    asset_bytes = None
    stored = 0
    if payload.get("asset"):
        data, mime, ext = _decode_data_url(payload["asset"], ASSET_MIMES, MAX_ASSET_BYTES)
        asset_file = _store_upload(data, ext)
        asset_mime = mime
        asset_bytes = len(data)
        stored = 1
    derivative_id = uuid4().hex
    try:
        with _db() as conn:
            conn.execute(
                "INSERT INTO derivatives(id, user_id, artwork_id, kind, title, caption, hashtags, style, platform, agency, "
                "asset_file, asset_mime, asset_bytes, asset_stored, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    derivative_id, user["id"] if user else None, payload["artwork_id"], payload["kind"], payload["title"],
                    payload["caption"], json.dumps(payload.get("hashtags", []), ensure_ascii=False),
                    payload.get("style", ""), payload.get("platform", ""), payload.get("agency", "algorithmic-local"),
                    asset_file, asset_mime, asset_bytes, stored, _iso(_now()),
                ),
            )
            row = conn.execute("SELECT * FROM derivatives WHERE id=?", (derivative_id,)).fetchone()
            return {"derivative": _derivative_public(row, conn)}
    except Exception:
        if asset_file:
            (config.upload_dir() / asset_file).unlink(missing_ok=True)
        raise


def list_derivatives(kind: str | None = None, limit: int = 24) -> list[dict]:
    limit = max(1, min(limit, 50))
    with _db() as conn:
        if kind:
            rows = conn.execute(
                "SELECT * FROM derivatives WHERE kind=? ORDER BY created_at DESC LIMIT ?", (kind, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM derivatives ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [_derivative_public(row, conn) for row in rows]


def add_publication(derivative_id: str, payload: dict) -> dict:
    with _db() as conn:
        row = conn.execute("SELECT * FROM derivatives WHERE id=?", (derivative_id,)).fetchone()
        if not row:
            raise NotFoundError("再创作作品不存在")
        pub_id = uuid4().hex
        conn.execute(
            "INSERT INTO publications(id, derivative_id, platform, action, url, created_at) VALUES(?,?,?,?,?,?)",
            (pub_id, derivative_id, payload["platform"], payload["action"], payload.get("url"), _iso(_now())),
        )
        updated = conn.execute("SELECT * FROM derivatives WHERE id=?", (derivative_id,)).fetchone()
        return {"derivative": _derivative_public(updated, conn)}
