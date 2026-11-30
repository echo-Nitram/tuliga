import time

import jwt
import pytest

SECRET = "test-secret-with-at-least-32-bytes-len"
ORG = "11111111-1111-1111-1111-111111111111"
DEL = "22222222-2222-2222-2222-222222222222"
OTHER = "33333333-3333-3333-3333-333333333333"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)


def h(sub, email=None):
    payload = {"sub": sub, "aud": "authenticated", "exp": int(time.time()) + 3600, "email": email}
    return {"Authorization": "Bearer " + jwt.encode(payload, SECRET, algorithm="HS256")}


def test_me_and_league_detail_with_roles(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers=h(ORG, "org@x.uy")).json() == {"id": ORG, "email": "org@x.uy"}
    lid = client.post("/leagues", json={"name": "Liga Vista"}, headers=h(ORG)).json()["id"]
    d = client.get(f"/leagues/{lid}", headers=h(ORG)).json()
    assert d["roles"] == ["organizer"] and d["mp_connected"] is False and d["fee_percent"] == 5.0
    assert client.get(f"/leagues/{lid}", headers=h(OTHER)).status_code == 403


def test_tournament_detail_list_and_status(client):
    lid = client.post("/leagues", json={"name": "Liga Torneos"}, headers=h(ORG)).json()["id"]
    client.get("/me", headers=h(DEL))
    team = client.post(f"/leagues/{lid}/teams", json={"name": "Equipo Uno", "delegate_id": DEL},
                       headers=h(ORG)).json()
    body = {"name": "Apertura", "registration_fee": 1500,
            "stages": [{"name": "Liga", "type": "league", "config": {"legs": 2}}]}
    tid = client.post(f"/leagues/{lid}/tournaments", json=body, headers=h(ORG)).json()["id"]

    assert [t["id"] for t in client.get(f"/leagues/{lid}/tournaments", headers=h(DEL)).json()] == [tid]
    assert client.get(f"/leagues/{lid}/tournaments", headers=h(OTHER)).status_code == 403

    assert client.patch(f"/tournaments/{tid}/status", json={"status": "open"}, headers=h(DEL)).status_code == 403
    assert client.patch(f"/tournaments/{tid}/status", json={"status": "nope"}, headers=h(ORG)).status_code == 422
    opened = client.patch(f"/tournaments/{tid}/status", json={"status": "open"}, headers=h(ORG))
    assert opened.json()["status"] == "open"

    assert client.post(f"/tournaments/{tid}/registrations/{team['id']}", headers=h(DEL)).status_code == 200
    d = client.get(f"/tournaments/{tid}", headers=h(DEL)).json()
    assert d["stages"][0]["config"] == {"legs": 2}
    assert d["registrations"][0]["team_name"] == "Equipo Uno" and d["registrations"][0]["delegate_id"] == DEL
    assert client.get(f"/tournaments/{tid}", headers=h(OTHER)).status_code == 403
    assert client.get("/tournaments/9999", headers=h(ORG)).status_code == 404


def test_cors_allows_only_configured_origin(client):
    ok = client.options("/leagues", headers={"Origin": "http://localhost:3000",
                                             "Access-Control-Request-Method": "GET",
                                             "Access-Control-Request-Headers": "authorization"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    bad = client.options("/leagues", headers={"Origin": "https://evil.example",
                                              "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers


def test_team_delegate_by_email(client):
    lid = client.post("/leagues", json={"name": "Liga Email"}, headers=h(ORG)).json()["id"]
    unknown = client.post(f"/leagues/{lid}/teams", json={"name": "Sin Cuenta", "delegate_email": "nadie@x.uy"},
                          headers=h(ORG))
    assert unknown.status_code == 404
    client.get("/me", headers=h(DEL, "Delegado@X.uy"))
    ok = client.post(f"/leagues/{lid}/teams", json={"name": "Con Cuenta", "delegate_email": "delegado@x.uy"},
                     headers=h(ORG))
    assert ok.status_code == 200 and ok.json()["delegate_id"] == DEL
    assert client.get(f"/leagues/{lid}", headers=h(DEL)).json()["roles"] == ["delegate"]
