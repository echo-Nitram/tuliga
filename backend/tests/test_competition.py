import time

import jwt
import pytest

from backend.services.scheduling import knockout_bracket, league_rounds, split_groups
from backend.services.standings import build_standings

SECRET = "test-secret-with-at-least-32-bytes-len"
ORG = "11111111-1111-1111-1111-111111111111"
REF = "44444444-4444-4444-4444-444444444444"
OTHER = "33333333-3333-3333-3333-333333333333"


@pytest.fixture(autouse=True)
def _auth_env(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)


def h(sub):
    payload = {"sub": sub, "aud": "authenticated", "exp": int(time.time()) + 3600}
    return {"Authorization": "Bearer " + jwt.encode(payload, SECRET, algorithm="HS256")}


# ---- funciones puras -------------------------------------------------------

def test_league_rounds_two_legs_swap_home_away():
    rounds = league_rounds([1, 2, 3, 4], legs=2)
    assert len(rounds) == 6 and sum(len(r) for r in rounds) == 12
    assert {(a, b) for r in rounds[:3] for a, b in r} == {(b, a) for r in rounds[3:] for a, b in r}


def test_odd_teams_have_byes_but_everyone_plays_everyone():
    rounds = league_rounds([1, 2, 3, 4, 5])
    pairs = {frozenset(m) for r in rounds for m in r}
    assert len(pairs) == 10


def test_split_groups_snake():
    assert split_groups([1, 2, 3, 4, 5, 6, 7, 8], 2) == [[1, 4, 5, 8], [2, 3, 6, 7]]
    with pytest.raises(ValueError):
        split_groups([1, 2], 3)


def test_knockout_bracket_byes_go_to_top_seeds():
    rounds = knockout_bracket([1, 2, 3, 4, 5, 6])
    assert [len(r) for r in rounds] == [4, 2, 1]
    byes = [m for m in rounds[0] if None in m]
    assert {t for m in byes for t in m if t} == {1, 2}


def test_standings_custom_points_and_tiebreakers():
    results = [
        {"home": 1, "away": 2, "home_goals": 2, "away_goals": 0},
        {"home": 3, "away": 1, "home_goals": 0, "away_goals": 0},
    ]
    t = build_standings([1, 2, 3, 4], results)
    assert [r["team_id"] for r in t] == [1, 3, 4, 2] and t[0]["points"] == 4
    t2 = build_standings([1, 2, 3, 4], results, {"points_win": 2, "tiebreakers": ["wins", "points"]})
    assert t2[0]["team_id"] == 1 and t2[0]["points"] == 3


# ---- flujo completo --------------------------------------------------------

def setup_tournament(client, n_teams, stages):
    from backend.models import SessionLocal
    from backend.models.league import Tournament

    lid = client.post("/leagues", json={"name": "Liga Test"}, headers=h(ORG)).json()["id"]
    tid = client.post(f"/leagues/{lid}/tournaments", json={"name": "Torneo", "stages": stages},
                      headers=h(ORG)).json()["id"]
    with SessionLocal() as db:
        db.get(Tournament, tid).status = "open"
        db.commit()
    for i in range(n_teams):
        team = client.post(f"/leagues/{lid}/teams", json={"name": f"Equipo {i + 1}"}, headers=h(ORG)).json()
        assert client.post(f"/tournaments/{tid}/registrations/{team['id']}", headers=h(ORG)).status_code == 200
    from backend.models.league import Stage
    with SessionLocal() as db:
        stage_ids = [s.id for s in db.query(Stage).filter_by(tournament_id=tid).order_by(Stage.position)]
    return lid, tid, stage_ids


def test_league_flow_results_referee_and_table(client):
    lid, tid, (sid,) = setup_tournament(client, 4, [{"name": "Liga", "type": "league", "config": {"legs": 2}}])
    assert client.post(f"/stages/{sid}/generate", headers=h(OTHER)).status_code == 403
    r = client.post(f"/stages/{sid}/generate", headers=h(ORG))
    assert r.status_code == 200 and len(r.json()) == 12
    assert client.post(f"/stages/{sid}/generate", headers=h(ORG)).status_code == 409

    fx = r.json()[0]
    # árbitro: sólo si está asignado
    client.get("/leagues", headers=h(REF))
    from backend.models import SessionLocal
    from backend.models.league import LeagueMember
    with SessionLocal() as db:
        db.add(LeagueMember(league_id=lid, user_id=REF, role="referee"))
        db.commit()
    body = {"home_goals": 3, "away_goals": 1}
    assert client.put(f"/fixtures/{fx['id']}/result", json=body, headers=h(REF)).status_code == 403
    assert client.put(f"/fixtures/{fx['id']}/referee", json={"referee_id": REF}, headers=h(ORG)).status_code == 200
    assert client.put(f"/fixtures/{fx['id']}/referee", json={"referee_id": OTHER}, headers=h(ORG)).status_code == 422
    assert client.put(f"/fixtures/{fx['id']}/result", json=body, headers=h(REF)).status_code == 200

    table = client.get(f"/stages/{sid}/standings", headers=h(ORG)).json()["-"]
    assert table[0]["team_id"] == fx["home_team_id"] and table[0]["points"] == 3
    assert len(table) == 4


def test_knockout_advances_winners_and_rejects_draws(client):
    _, _, (sid,) = setup_tournament(client, 5, [{"name": "Copa", "type": "knockout"}])
    fixtures = client.post(f"/stages/{sid}/generate", headers=h(ORG)).json()
    r1 = [f for f in fixtures if f["round"] == 1]
    byes = [f for f in r1 if f["status"] == "bye"]
    assert len(r1) == 4 and len(byes) == 3
    play = next(f for f in r1 if f["status"] == "scheduled")
    url = f"/fixtures/{play['id']}/result"
    assert client.put(url, json={"home_goals": 1, "away_goals": 1}, headers=h(ORG)).status_code == 422
    ok = client.put(url, json={"home_goals": 1, "away_goals": 1, "home_pens": 3, "away_pens": 5}, headers=h(ORG))
    assert ok.status_code == 200
    nxt = next(f for f in client.get(f"/stages/{sid}/fixtures", headers=h(ORG)).json()
               if f["round"] == 2 and f["slot"] == play["slot"] // 2)
    assert play["away_team_id"] in (nxt["home_team_id"], nxt["away_team_id"])
    assert client.get(f"/stages/{sid}/standings", headers=h(ORG)).status_code == 422


def test_groups_then_knockout_takes_qualified_teams(client):
    _, _, (g, k) = setup_tournament(client, 4, [
        {"name": "Grupos", "type": "groups", "config": {"groups": 2, "advance": 1}},
        {"name": "Final", "type": "knockout"},
    ])
    fixtures = client.post(f"/stages/{g}/generate", headers=h(ORG)).json()
    assert {f["group_name"] for f in fixtures} == {"A", "B"} and len(fixtures) == 2
    for f in fixtures:
        client.put(f"/fixtures/{f['id']}/result", json={"home_goals": 2, "away_goals": 0}, headers=h(ORG))
    final = client.post(f"/stages/{k}/generate", headers=h(ORG)).json()
    winners = {f["home_team_id"] for f in fixtures}
    assert len(final) == 1 and {final[0]["home_team_id"], final[0]["away_team_id"]} == winners


def test_unpaid_teams_are_excluded_until_marked_paid(client):
    from backend.models import SessionLocal
    from backend.models.league import Registration, Tournament

    lid, tid, (sid,) = setup_tournament(client, 3, [{"name": "Liga", "type": "league"}])
    with SessionLocal() as db:
        db.get(Tournament, tid).registration_fee = 100
        regs = db.query(Registration).order_by(Registration.id).all()
        regs[2].status = "pending"
        pending_id = regs[2].id
        db.commit()
    assert len(client.post(f"/stages/{sid}/generate", headers=h(ORG)).json()) == 1
    assert client.patch(f"/registrations/{pending_id}/mark-paid", headers=h(OTHER)).status_code == 403
    assert client.patch(f"/registrations/{pending_id}/mark-paid", headers=h(ORG)).json()["status"] == "paid"
