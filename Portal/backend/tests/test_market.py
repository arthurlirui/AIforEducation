"""Artilus market: booth rental, artwork orders, shipping and remix publishing."""
from __future__ import annotations

import base64
import threading
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import create_app
from app.services import market as market_service

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
WEBM_BYTES = b"\x1a\x45\xdf\xa3" + b"\x00" * 48


def data_url(payload: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(payload).decode("ascii")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB_PATH", str(tmp_path / "platform.db"))
    monkeypatch.setenv("PORTAL_UPLOAD_DIR", str(tmp_path / "uploads"))
    return TestClient(create_app())


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(client: TestClient, email: str, name: str) -> dict:
    res = client.post("/api/market/auth/register", json={"email": email, "name": name, "password": "artilus-pass-1"})
    assert res.status_code == 200, res.text
    return res.json()


def rent_booth(client: TestClient, token: str, slot_id: str = "booth-01", days: int = 7) -> dict:
    res = client.post(
        "/api/market/installations",
        headers=auth(token),
        json={
            "slot_id": slot_id,
            "title": "晨光练习",
            "description": "一幅关于光线与窗台的原创作品。",
            "price_cents": 128000,
            "days": days,
            "image": data_url(PNG_BYTES),
            "width_cm": 60,
            "height_cm": 80,
        },
    )
    assert res.status_code == 200, res.text
    created = res.json()
    paid = client.post(f"/api/market/rent-orders/{created['rent_order']['id']}/pay", headers=auth(token))
    assert paid.status_code == 200, paid.text
    return paid.json()


def test_slots_are_curated_and_initially_available(client):
    res = client.get("/api/market/slots")
    assert res.status_code == 200
    body = res.json()
    assert len(body["slots"]) == 8
    assert body["payment_mode"] == "sandbox"
    assert all(slot["available"] and slot["rent_cents_per_day"] > 0 for slot in body["slots"])
    assert {slot["id"] for slot in body["slots"]} == {f"booth-{i:02d}" for i in range(1, 9)}
    assert client.get("/api/market/gallery").json() == []


def test_auth_contract_and_validation(client):
    alice = register(client, "Alice@Example.com", "Alice")
    assert alice["user"]["email"] == "alice@example.com"
    assert client.get("/api/market/me", headers=auth(alice["token"])).json()["user"]["name"] == "Alice"
    assert client.get("/api/market/me").status_code == 401
    assert client.post("/api/market/auth/register", json={"email": "alice@example.com", "name": "A2", "password": "artilus-pass-1"}).status_code == 409
    assert client.post("/api/market/auth/register", json={"email": "not-an-email", "name": "A", "password": "artilus-pass-1"}).status_code == 422
    assert client.post("/api/market/auth/register", json={"email": "b@example.com", "name": "B", "password": "short"}).status_code == 422
    assert client.post("/api/market/auth/login", json={"email": "alice@example.com", "password": "wrong-pass"}).status_code == 400
    ok = client.post("/api/market/auth/login", json={"email": "alice@example.com", "password": "artilus-pass-1"})
    assert ok.status_code == 200
    assert ok.json()["token"] != alice["token"]


def test_booth_rental_upload_boundary_and_gallery(client):
    seller = register(client, "seller@example.com", "林间画室")
    assert client.post("/api/market/installations", json={"slot_id": "booth-01", "title": "x", "price_cents": 1, "days": 1, "image": data_url(PNG_BYTES)}).status_code == 401

    # Server-side image checks: type, magic bytes, size.
    bad_type = client.post("/api/market/installations", headers=auth(seller["token"]), json={"slot_id": "booth-01", "title": "x", "price_cents": 100, "days": 7, "image": data_url(PNG_BYTES, "image/gif")})
    assert bad_type.status_code == 400
    bad_magic = client.post("/api/market/installations", headers=auth(seller["token"]), json={"slot_id": "booth-01", "title": "x", "price_cents": 100, "days": 7, "image": data_url(b"not-a-png")})
    assert bad_magic.status_code == 400
    bad_url = client.post("/api/market/installations", headers=auth(seller["token"]), json={"slot_id": "booth-01", "title": "x", "price_cents": 100, "days": 7, "image": "https://example.com/a.png"})
    assert bad_url.status_code == 422

    paid = rent_booth(client, seller["token"], "booth-01", 7)
    assert paid["rent_order"]["status"] == "paid"
    assert paid["rent_order"]["amount_cents"] == 6800 * 7
    assert paid["rent_order"]["payment_ref"].startswith("sandbox_rent_")
    assert paid["installation"]["status"] == "active"

    # Slot is now occupied and a second booking on the same slot conflicts.
    slots = {s["id"]: s for s in client.get("/api/market/slots").json()["slots"]}
    assert not slots["booth-01"]["available"]
    assert slots["booth-01"]["installation"]["title"] == "晨光练习"
    other = register(client, "other@example.com", "Other")
    conflict = client.post("/api/market/installations", headers=auth(other["token"]), json={"slot_id": "booth-01", "title": "Second", "price_cents": 1000, "days": 1, "image": data_url(PNG_BYTES)})
    assert conflict.status_code == 409

    gallery = client.get("/api/market/gallery").json()
    assert len(gallery) == 1
    item = gallery[0]
    assert item["artist_name"] == "林间画室"
    assert item["slot"]["camera"] and item["slot"]["target"]
    uploaded = client.get(item["image_url"])
    assert uploaded.status_code == 200
    assert uploaded.content.startswith(b"\x89PNG")
    assert client.get("/api/market/uploads/../platform.db").status_code == 404

    # Only the owner can pay/withdraw and retry does not double-pay.
    assert client.post(f"/api/market/rent-orders/{paid['rent_order']['id']}/pay", headers=auth(other["token"])).status_code == 403
    assert client.post(f"/api/market/rent-orders/{paid['rent_order']['id']}/pay", headers=auth(seller["token"])).status_code == 409
    withdrawn = client.post(f"/api/market/installations/{paid['installation']['id']}/withdraw", headers=auth(seller["token"]))
    assert withdrawn.status_code == 200
    assert withdrawn.json()["installation"]["status"] == "withdrawn"
    assert client.get("/api/market/gallery").json() == []
    assert {s["id"]: s for s in client.get("/api/market/slots").json()["slots"]}["booth-01"]["available"]


def test_purchase_shipping_and_delivery_state_machine(client):
    seller = register(client, "artist@example.com", "Artist")
    buyer = register(client, "buyer@example.com", "Collector")
    installed = rent_booth(client, seller["token"], "booth-06", 14)["installation"]

    # Seller cannot buy their own work.
    own = client.post("/api/market/orders", headers=auth(seller["token"]), json={"installation_id": installed["id"], "shipping_name": "A", "shipping_address": "Shanghai 100"} )
    assert own.status_code == 409

    created = client.post(
        "/api/market/orders",
        headers=auth(buyer["token"]),
        json={"installation_id": installed["id"], "shipping_name": "Collector", "shipping_phone": "13800000000", "shipping_address": "上海市徐汇区某某路 100 号"},
    )
    assert created.status_code == 200, created.text
    order = created.json()["order"]
    assert order["status"] == "pending_payment"
    assert order["role"] == "buyer" and order["can_pay"] and order["can_cancel"]

    # A second pending order is rejected while the first awaits payment.
    second_buyer = register(client, "buyer2@example.com", "Second")
    blocked = client.post("/api/market/orders", headers=auth(second_buyer["token"]), json={"installation_id": installed["id"], "shipping_name": "B", "shipping_address": "Beijing 200"})
    assert blocked.status_code == 409

    # Seller cannot pay or deliver; buyer must pay first.
    assert client.post(f"/api/market/orders/{order['id']}/pay", headers=auth(seller["token"])).status_code == 403
    assert client.post(f"/api/market/orders/{order['id']}/deliver", headers=auth(buyer["token"])).status_code == 409
    paid = client.post(f"/api/market/orders/{order['id']}/pay", headers=auth(buyer["token"]))
    assert paid.status_code == 200
    assert paid.json()["order"]["status"] == "paid"
    assert paid.json()["order"]["payment_ref"].startswith("sandbox_order_")

    # After payment: cannot buy again, buyer cannot ship.
    again = client.post("/api/market/orders", headers=auth(second_buyer["token"]), json={"installation_id": installed["id"], "shipping_name": "B", "shipping_address": "Beijing 200"})
    assert again.status_code == 409
    assert client.post(f"/api/market/orders/{order['id']}/ship", headers=auth(buyer["token"]), json={"carrier": "SF", "tracking_no": "SF123"}).status_code == 403
    shipped = client.post(f"/api/market/orders/{order['id']}/ship", headers=auth(seller["token"]), json={"carrier": "顺丰速运", "tracking_no": "SF123456789"})
    assert shipped.status_code == 200
    assert shipped.json()["order"]["status"] == "shipped"
    assert shipped.json()["order"]["carrier"] == "顺丰速运"
    assert client.get("/api/market/gallery").json() == []  # shipped work has left the wall

    # Buyer confirms delivery; terminal state rejects further transitions.
    delivered = client.post(f"/api/market/orders/{order['id']}/deliver", headers=auth(buyer["token"]))
    assert delivered.status_code == 200
    assert delivered.json()["order"]["status"] == "delivered"
    assert client.post(f"/api/market/orders/{order['id']}/cancel", headers=auth(buyer["token"])).status_code == 409

    buyer_orders = client.get("/api/market/me/orders", headers=auth(buyer["token"])).json()["orders"]
    seller_orders = client.get("/api/market/me/orders", headers=auth(seller["token"])).json()["orders"]
    assert buyer_orders[0]["role"] == "buyer" and buyer_orders[0]["seller_name"] == "Artist"
    assert seller_orders[0]["role"] == "seller" and seller_orders[0]["can_ship"] is False
    seller_installations = client.get("/api/market/me/installations", headers=auth(seller["token"])).json()["installations"]
    assert seller_installations[0]["sale_order"]["status"] == "delivered"


def test_paid_order_cancellation_returns_work_to_sale(client):
    seller = register(client, "s2@example.com", "Seller2")
    buyer = register(client, "b2@example.com", "Buyer2")
    installed = rent_booth(client, seller["token"], "booth-02", 7)["installation"]
    created = client.post("/api/market/orders", headers=auth(buyer["token"]), json={"installation_id": installed["id"], "shipping_name": "Buyer2", "shipping_address": "Hangzhou 88"}).json()["order"]
    assert client.post(f"/api/market/orders/{created['id']}/pay", headers=auth(buyer["token"])).status_code == 200
    cancelled = client.post(f"/api/market/orders/{created['id']}/cancel", headers=auth(buyer["token"]))
    assert cancelled.status_code == 200
    assert cancelled.json()["order"]["status"] == "cancelled"
    gallery = client.get("/api/market/gallery").json()
    assert len(gallery) == 1 and gallery[0]["status"] == "active"


# ---------- 回归测试：待支付订单 TTL / 并发占用 / sold 展位释放 ----------

def _run_concurrently(count, attempt):
    """真并发：启动 count 个线程，用 Barrier 对齐起跑线后同时执行 attempt(i)，收集各自结果。"""
    barrier = threading.Barrier(count)
    outcomes = [None] * count

    def runner(index):
        barrier.wait()
        try:
            outcomes[index] = attempt(index)
        except Exception as exc:  # pragma: no cover - 出现意外错误时保留类型便于定位
            outcomes[index] = f"unexpected:{type(exc).__name__}:{exc}"

    threads = [threading.Thread(target=runner, args=(index,)) for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return outcomes


def test_stale_pending_orders_expire_and_release_artwork(client, monkeypatch):
    """Bug 1：pending_payment 订单超过 TTL 自动取消，作品重新可被其他买家购买。"""
    seller = register(client, "ttl-seller@example.com", "Seller")
    buyer = register(client, "ttl-buyer@example.com", "Buyer")
    rival = register(client, "ttl-rival@example.com", "Rival")
    installed = rent_booth(client, seller["token"], "booth-04", 7)["installation"]
    shipping = {"installation_id": installed["id"], "shipping_name": "Collector", "shipping_phone": "13800000000", "shipping_address": "上海市徐汇区某某路 100 号"}
    created = client.post("/api/market/orders", headers=auth(buyer["token"]), json=shipping).json()["order"]

    # TTL 内：作品仍被待支付订单占用，其他买家被拒（既有语义不变）。
    assert client.post("/api/market/orders", headers=auth(rival["token"]), json=shipping).status_code == 409

    # 超过 TTL（与展位租金共用 PENDING_TTL_MINUTES）：下一次请求自动取消旧订单并放行新买家。
    real_now = market_service._now
    monkeypatch.setattr(market_service, "_now", lambda: real_now() + timedelta(minutes=market_service.PENDING_TTL_MINUTES + 1))
    fresh = client.post("/api/market/orders", headers=auth(rival["token"]), json=shipping)
    assert fresh.status_code == 200, fresh.text

    # 原买家的订单已被标记为取消（带 cancelled_at），而不是永远卡在待支付。
    mine = client.get("/api/market/me/orders", headers=auth(buyer["token"])).json()["orders"]
    by_id = {order["id"]: order for order in mine}
    assert by_id[created["id"]]["status"] == "cancelled"
    assert by_id[created["id"]]["cancelled_at"]


def test_concurrent_booth_claims_yield_single_installation(client):
    """Bug 2：并发抢租同一展位，只有 1 个请求成功，其余收到 409 语义的 ConflictError。"""
    users = [register(client, f"racer-{index}@example.com", f"Racer {index}")["user"] for index in range(6)]
    payload = {
        "slot_id": "booth-05",
        "title": "并发抢位测试",
        "description": "同一展位的并发下单必须只成功一次。",
        "price_cents": 9900,
        "days": 7,
        "image": data_url(PNG_BYTES),
    }

    def attempt(index):
        try:
            market_service.create_installation(users[index], payload)
            return "created"
        except market_service.ConflictError:
            return "conflict"

    outcomes = _run_concurrently(len(users), attempt)
    assert outcomes.count("created") == 1, outcomes
    assert outcomes.count("conflict") == len(users) - 1, outcomes

    # API 视角：展位被唯一赢家占用（ConflictError 在路由层映射为 409）。
    slots = {slot["id"]: slot for slot in client.get("/api/market/slots").json()["slots"]}
    assert not slots["booth-05"]["available"]
    assert slots["booth-05"]["installation"]["title"] == "并发抢位测试"


def test_concurrent_orders_yield_single_open_order(client):
    """Bug 2：并发购买同一作品，只有 1 笔订单成立，其余收到 409 语义的 ConflictError。"""
    seller = register(client, "speed-seller@example.com", "Seller")
    buyers = [register(client, f"speed-{index}@example.com", f"Speed {index}")["user"] for index in range(6)]
    installed = rent_booth(client, seller["token"], "booth-07", 7)["installation"]

    def attempt(index):
        try:
            market_service.create_order(buyers[index], {
                "installation_id": installed["id"],
                "shipping_name": f"买家 {index}",
                "shipping_phone": "",
                "shipping_address": "北京市朝阳区某某路 8 号",
            })
            return "created"
        except market_service.ConflictError:
            return "conflict"

    outcomes = _run_concurrently(len(buyers), attempt)
    assert outcomes.count("created") == 1, outcomes
    assert outcomes.count("conflict") == len(buyers) - 1, outcomes

    # 卖家视角只有一笔待支付订单，不存在"同作品双订单"。
    seller_orders = client.get("/api/market/me/orders", headers=auth(seller["token"])).json()["orders"]
    assert len(seller_orders) == 1 and seller_orders[0]["status"] == "pending_payment"


def test_delivery_releases_booth_for_new_rental(client):
    """Bug 3：确认收货后 sold 展位释放，展位池不再单调减少，新艺术家可立即租用。"""
    seller = register(client, "deal-seller@example.com", "Seller")
    buyer = register(client, "deal-buyer@example.com", "Buyer")
    installed = rent_booth(client, seller["token"], "booth-03", 7)["installation"]
    order = client.post("/api/market/orders", headers=auth(buyer["token"]), json={"installation_id": installed["id"], "shipping_name": "Collector", "shipping_address": "上海市某某路 100 号"}).json()["order"]
    assert client.post(f"/api/market/orders/{order['id']}/pay", headers=auth(buyer["token"])).status_code == 200

    # 售出但未发货：作品仍"在展"（sold 占用展位，gallery 显示已售标签）——既有语义保留。
    slots = {slot["id"]: slot for slot in client.get("/api/market/slots").json()["slots"]}
    assert not slots["booth-03"]["available"]
    assert slots["booth-03"]["installation"]["status"] == "sold"
    assert [item["status"] for item in client.get("/api/market/gallery").json()] == ["sold"]

    assert client.post(f"/api/market/orders/{order['id']}/ship", headers=auth(seller["token"]), json={"carrier": "顺丰速运", "tracking_no": "SF123456789"}).status_code == 200
    assert client.post(f"/api/market/orders/{order['id']}/deliver", headers=auth(buyer["token"])).status_code == 200

    # 确认收货后：展位回到可租状态，gallery 清空，交易记录保留。
    slots = {slot["id"]: slot for slot in client.get("/api/market/slots").json()["slots"]}
    assert slots["booth-03"]["available"] and slots["booth-03"]["installation"] is None
    assert client.get("/api/market/gallery").json() == []
    mine = client.get("/api/market/me/installations", headers=auth(seller["token"])).json()["installations"]
    assert mine[0]["status"] == "expired" and mine[0]["sale_order"]["status"] == "delivered"

    # 展位被释放后可立即被新艺术家租下。
    newcomer = register(client, "deal-new@example.com", "Newcomer")
    assert rent_booth(client, newcomer["token"], "booth-03", 7)["installation"]["status"] == "active"


def test_sold_booth_released_when_rent_period_ends(client, monkeypatch):
    """Bug 3 兜底：售出后长期未确认收货，租金到期时 sold 展位同样让位（订单履约不受影响）。"""
    seller = register(client, "hold-seller@example.com", "Seller")
    buyer = register(client, "hold-buyer@example.com", "Buyer")
    installed = rent_booth(client, seller["token"], "booth-08", 7)["installation"]
    order = client.post("/api/market/orders", headers=auth(buyer["token"]), json={"installation_id": installed["id"], "shipping_name": "Collector", "shipping_address": "上海市某某路 100 号"}).json()["order"]
    assert client.post(f"/api/market/orders/{order['id']}/pay", headers=auth(buyer["token"])).status_code == 200

    # 租期（7 天）结束后：下一次请求让 sold 展位过期释放。
    real_now = market_service._now
    monkeypatch.setattr(market_service, "_now", lambda: real_now() + timedelta(days=8))
    slots = {slot["id"]: slot for slot in client.get("/api/market/slots").json()["slots"]}
    assert slots["booth-08"]["available"]

    # 订单本身不受展位释放影响：仍是已支付待发货，且可以继续完成发货 / 确认收货。
    orders = client.get("/api/market/me/orders", headers=auth(buyer["token"])).json()["orders"]
    assert orders[0]["status"] == "paid" and orders[0]["can_pay"] is False
    assert client.post(f"/api/market/orders/{order['id']}/ship", headers=auth(seller["token"]), json={"carrier": "顺丰速运", "tracking_no": "SF987654321"}).status_code == 200
    assert client.post(f"/api/market/orders/{order['id']}/deliver", headers=auth(buyer["token"])).status_code == 200


def test_remix_derivatives_and_publication_audit(client):
    teacher = register(client, "teacher@example.com", "Teacher")
    created = client.post(
        "/api/market/derivatives",
        headers=auth(teacher["token"]),
        json={
            "artwork_id": "starry-night",
            "kind": "short_video",
            "title": "星月夜 · 9:16 短片",
            "caption": "把《星月夜》的旋涡节奏带进竖屏短片。",
            "hashtags": ["Artilus", "#名画再创作", ""],
            "style": "kenburns",
            "platform": "xiaohongshu",
            "agency": "algorithmic-local",
            "asset_mime": "video/webm",
            "asset": data_url(WEBM_BYTES, "video/webm"),
        },
    )
    assert created.status_code == 200, created.text
    record = created.json()["derivative"]
    assert record["hashtags"] == ["#Artilus", "#名画再创作"]
    assert record["author_name"] == "Teacher"
    assert record["asset_stored"] is True and record["asset_url"].endswith(".webm")
    asset = client.get(record["asset_url"])
    assert asset.status_code == 200 and asset.headers["content-type"].startswith("video/webm")

    bad_asset = client.post("/api/market/derivatives", json={"kind": "merch", "title": "bad", "asset": data_url(b"plain", "image/png")})
    assert bad_asset.status_code == 400
    bad_kind = client.post("/api/market/derivatives", json={"kind": "audio", "title": "bad"})
    assert bad_kind.status_code == 422

    pub = client.post(f"/api/market/derivatives/{record['id']}/publications", json={"platform": "xiaohongshu", "action": "copied"})
    assert pub.status_code == 200
    assert pub.json()["derivative"]["publications"][0]["action"] == "copied"
    assert client.post("/api/market/derivatives/missing/publications", json={"platform": "xiaohongshu", "action": "copied"}).status_code == 404

    listed = client.get("/api/market/derivatives").json()
    assert listed[0]["id"] == record["id"]
    assert client.get("/api/market/derivatives?kind=merch").json() == []


def test_scan_exhibition_data_and_real_crops(client):
    res = client.get("/api/artilus/scan-exhibits")
    assert res.status_code == 200
    body = res.json()
    assert len(body["exhibits"]) == 7
    assert len(body["guide"]) == 4
    assert "3x Lanczos" in body["source_note_en"]
    total_spots = 0
    frontend_public = Path(config._PORTAL_DIR) / "frontend" / "public"
    for exhibit in body["exhibits"]:
        assert exhibit["source_width"] > 0 and exhibit["source_height"] > 0
        assert exhibit["education"]["points"] and exhibit["education"]["vocab"]
        assert len(exhibit["hotspots"]) == 3
        for spot in exhibit["hotspots"]:
            total_spots += 1
            crop = frontend_public / spot["detail_image"].lstrip("/")
            assert crop.is_file(), spot["detail_image"]
            assert spot["detail_width"] >= spot["detail_height"] or spot["detail_width"] > 0
    assert total_spots == 21
