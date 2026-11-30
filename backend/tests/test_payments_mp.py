import hashlib
import hmac
import time

import jwt
import pytest
from cryptography.fernet import Fernet

from backend.services import mercadopago as mp

SECRET = "test-secret-with-at-least-32-bytes-len"
WH_SECRET = "webhook-secret"
ORG = "11111111-1111-1111-1111-111111111111"
DEL = "22222222-2222-2222-2222-222222222222"
OTHER = "33333333-3333-3333-3333-333333333333"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("MP_CLIENT_ID", "cid")
    monkeypatch.setenv("MP_CLIENT_SECRET", "csecret")
    monkeypatch.setenv("MP_REDIRECT_URI", "https://api.example/mercadopago/callback")
    monkeypatch.setenv("MP_WEBHOOK_SECRET", WH_SECRET)
    monkeypatch.setenv("PUBLIC_API_URL", "https://api.example")
    monkeypatch.setenv("FRONTEND_URL", "https://app.example")


def h(sub):
    payload = {"sub": sub, "aud": "authenticated", "exp": int(time.time()) + 3600}
    return {"Authorization": "Bearer " + jwt.encode(payload, SECRET, algorithm="HS256")}


def sign(data_id, request_id="req-1", ts="1700000000", secret=WH_SECRET):
    manifest = f"id:{data_id.lower()};request-id:{request_id};ts:{ts};"
    v1 = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return {"x-signature": f"ts={ts},v1={v1}", "x-request-id": request_id}


def test_verify_signature_unit():
    assert mp.verify_signature(sign("ABC123")["x-signature"], "req-1", "abc123", WH_SECRET)
    assert not mp.verify_signature(sign("abc")["x-signature"], "req-1", "other", WH_SECRET)
    assert not mp.verify_signature(None, "req-1", "abc", WH_SECRET)
    assert not mp.verify_signature("garbage", "req-1", "abc", WH_SECRET)


@pytest.fixture
def scenario(client):
    from backend.models import SessionLocal
    from backend.models.league import Tournament

    lid = client.post("/leagues", json={"name": "Liga Pagos"}, headers=h(ORG)).json()["id"]
    client.get("/leagues", headers=h(DEL))
    team = client.post(f"/leagues/{lid}/teams", json={"name": "Los Pagadores", "delegate_id": DEL},
                       headers=h(ORG)).json()
    tid = client.post(f"/leagues/{lid}/tournaments", json={"name": "Apertura", "registration_fee": 2000},
                      headers=h(ORG)).json()["id"]
    with SessionLocal() as db:
        db.get(Tournament, tid).status = "open"
        db.commit()
    reg = client.post(f"/tournaments/{tid}/registrations/{team['id']}", headers=h(DEL)).json()
    return lid, reg["id"]


def connect_league(client, monkeypatch, lid):
    monkeypatch.setattr(mp, "exchange_code", lambda code: {"user_id": 987, "access_token": "APP_USR-secret-token"})
    url = client.get(f"/leagues/{lid}/mercadopago/connect", headers=h(ORG)).json()["url"]
    state = url.split("state=")[1].split("&")[0]
    return client.get("/mercadopago/callback", params={"code": "c0de", "state": state}, follow_redirects=False)


def test_connect_requires_organizer_and_stores_encrypted_token(client, scenario, monkeypatch):
    from backend.models import SessionLocal
    from backend.models.league import League

    lid, _ = scenario
    assert client.get(f"/leagues/{lid}/mercadopago/connect", headers=h(DEL)).status_code == 403
    assert client.get("/mercadopago/callback", params={"code": "x", "state": "forjado"}).status_code == 400
    r = connect_league(client, monkeypatch, lid)
    assert r.status_code == 303 and r.headers["location"] == f"https://app.example/ligas/{lid}?mp=ok"
    with SessionLocal() as db:
        league = db.get(League, lid)
        assert league.mp_user_id == "987"
        assert "APP_USR" not in league.mp_access_token


def test_checkout_computes_fee_and_requires_connection(client, scenario, monkeypatch):
    lid, reg_id = scenario
    assert client.post(f"/registrations/{reg_id}/checkout", headers=h(DEL)).status_code == 409
    connect_league(client, monkeypatch, lid)
    captured = {}

    def fake_pref(token, **kw):
        captured.update(kw, token=token)
        return {"id": "pref-1", "init_point": "https://mp.example/checkout/pref-1"}

    monkeypatch.setattr(mp, "create_preference", fake_pref)
    assert client.post(f"/registrations/{reg_id}/checkout", headers=h(OTHER)).status_code == 403
    r = client.post(f"/registrations/{reg_id}/checkout", headers=h(DEL))
    assert r.status_code == 200
    assert r.json()["fee"] == 100.0 and r.json()["init_point"].endswith("pref-1")
    assert captured["token"] == "APP_USR-secret-token" and captured["fee"] == 100.0
    assert captured["notification_url"].startswith("https://api.example/webhooks/mercadopago?payment_id=")


def test_webhook_rejects_bad_signature_and_confirms_valid_payment(client, scenario, monkeypatch):
    lid, reg_id = scenario
    connect_league(client, monkeypatch, lid)
    monkeypatch.setattr(mp, "create_preference", lambda token, **kw: {"id": "p", "init_point": "u"})
    pid = client.post(f"/registrations/{reg_id}/checkout", headers=h(DEL)).json()["payment_id"]

    url = f"/webhooks/mercadopago?payment_id={pid}&data.id=555"
    assert client.post(url).status_code == 401
    assert client.post(url, headers=sign("999")).status_code == 401

    # pago por otro monto o referencia: no se acepta
    monkeypatch.setattr(mp, "get_payment", lambda t, i: {
        "id": 555, "status": "approved", "external_reference": str(pid), "transaction_amount": 1.0})
    assert client.post(url, headers=sign("555")).status_code == 422

    monkeypatch.setattr(mp, "get_payment", lambda t, i: {
        "id": 555, "status": "approved", "external_reference": str(pid), "transaction_amount": 2000.0})
    assert client.post(url, headers=sign("555")).json() == {"ok": True}
    assert client.post(url, headers=sign("555")).json() == {"ok": True}  # idempotente

    from backend.models import SessionLocal
    from backend.models.league import Payment, Registration
    with SessionLocal() as db:
        assert db.get(Registration, reg_id).status == "paid"
        pay = db.get(Payment, pid)
        assert pay.status == "approved" and pay.provider_payment_id == "555"
    assert client.post(f"/registrations/{reg_id}/checkout", headers=h(DEL)).status_code == 409
