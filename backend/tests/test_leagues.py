import time

import jwt
import pytest

SECRET = "test-secret-with-at-least-32-bytes-len"


@pytest.fixture(autouse=True)
def _auth_env(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)


def token(sub: str, email: str | None = None) -> dict:
    payload = {"sub": sub, "aud": "authenticated", "exp": int(time.time()) + 3600, "email": email}
    return {"Authorization": "Bearer " + jwt.encode(payload, SECRET, algorithm="HS256")}


ORG = "11111111-1111-1111-1111-111111111111"
DEL = "22222222-2222-2222-2222-222222222222"
OTHER = "33333333-3333-3333-3333-333333333333"


def test_requires_auth(client):
    assert client.get("/leagues").status_code == 401
    bad = {"Authorization": "Bearer nope"}
    assert client.get("/leagues", headers=bad).status_code == 401


def test_expired_token_rejected(client):
    payload = {"sub": ORG, "aud": "authenticated", "exp": int(time.time()) - 10}
    h = {"Authorization": "Bearer " + jwt.encode(payload, SECRET, algorithm="HS256")}
    assert client.get("/leagues", headers=h).status_code == 401


def test_full_flow_and_permissions(client):
    r = client.post("/leagues", json={"name": "Liga Barrial Norte"}, headers=token(ORG))
    assert r.status_code == 200
    league = r.json()
    assert league["slug"] == "liga-barrial-norte"
    assert client.post("/leagues", json={"name": "Liga Barrial Norte"}, headers=token(OTHER)).json()["slug"] \
        == "liga-barrial-norte-2"

    lid = league["id"]
    # un usuario ajeno no ve ni crea nada en la liga
    assert client.get(f"/leagues/{lid}/teams", headers=token(OTHER)).status_code == 403
    assert client.post(f"/leagues/{lid}/teams", json={"name": "Peñarol B"}, headers=token(OTHER)).status_code == 403

    # organizador crea equipo con delegado
    client.get("/leagues", headers=token(DEL))  # crea el perfil del delegado
    t = client.post(f"/leagues/{lid}/teams", json={"name": "Los Pumas", "delegate_id": DEL},
                    headers=token(ORG))
    assert t.status_code == 200
    team_id = t.json()["id"]
    dup = client.post(f"/leagues/{lid}/teams", json={"name": "Los Pumas"}, headers=token(ORG))
    assert dup.status_code == 409

    # el delegado no puede crear torneos, el organizador sí (formato configurable)
    body = {
        "name": "Apertura 2026", "registration_fee": 2000,
        "stages": [{"name": "Fase regular", "type": "league", "config": {"legs": 2}},
                   {"name": "Playoffs", "type": "knockout", "config": {"third_place": True}}],
    }
    assert client.post(f"/leagues/{lid}/tournaments", json=body, headers=token(DEL)).status_code == 403
    bad = dict(body, stages=[{"name": "x", "type": "mundial"}])
    assert client.post(f"/leagues/{lid}/tournaments", json=bad, headers=token(ORG)).status_code == 422
    tr = client.post(f"/leagues/{lid}/tournaments", json=body, headers=token(ORG))
    assert tr.status_code == 200
    tid = tr.json()["id"]

    # inscripciones cerradas hasta que el torneo esté "open"
    url = f"/tournaments/{tid}/registrations/{team_id}"
    assert client.post(url, headers=token(DEL)).status_code == 409


def test_registration_by_delegate_only(client):
    from backend.models import SessionLocal
    from backend.models.league import Tournament

    lid = client.post("/leagues", json={"name": "Liga Centro"}, headers=token(ORG)).json()["id"]
    client.get("/leagues", headers=token(DEL))
    team_id = client.post(f"/leagues/{lid}/teams", json={"name": "Defensor Z", "delegate_id": DEL},
                          headers=token(ORG)).json()["id"]
    tid = client.post(f"/leagues/{lid}/tournaments", json={"name": "Clausura", "registration_fee": 500},
                      headers=token(ORG)).json()["id"]
    with SessionLocal() as db:
        db.get(Tournament, tid).status = "open"
        db.commit()
    url = f"/tournaments/{tid}/registrations/{team_id}"
    assert client.post(url, headers=token(OTHER)).status_code == 403
    ok = client.post(url, headers=token(DEL))
    assert ok.status_code == 200 and ok.json()["status"] == "pending"
    assert client.post(url, headers=token(DEL)).status_code == 409
