"""Conexión OAuth de cada liga con MercadoPago, checkout de inscripciones con comisión y webhook."""
from __future__ import annotations

import datetime as dt
import os

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..core import crypto
from ..core.auth import CurrentUser, get_current_user, get_db, require_role
from ..models.league import League, Payment, Registration, Team, Tournament
from ..services import mercadopago as mp

router = APIRouter(tags=["payments"])


def _state_secret() -> str:
    secret = os.getenv("MP_STATE_SECRET") or os.getenv("TOKEN_ENCRYPTION_KEY")
    if not secret:
        raise HTTPException(status_code=500, detail="Pagos no configurados")
    return secret


@router.get("/leagues/{league_id}/mercadopago/connect")
def connect(league_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    require_role(db, league_id, user, ["organizer"])
    state = jwt.encode(
        {"league_id": league_id, "uid": user.id, "exp": dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=15)},
        _state_secret(), algorithm="HS256",
    )
    return {"url": mp.authorization_url(state)}


@router.get("/mercadopago/callback")
def callback(code: str, state: str, db: Session = Depends(get_db)):
    try:
        data = jwt.decode(state, _state_secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=400, detail="Estado OAuth inválido o vencido")
    league = db.get(League, data["league_id"])
    if not league:
        raise HTTPException(status_code=404, detail="Liga no encontrada")
    token = mp.exchange_code(code)
    league.mp_user_id = str(token["user_id"])
    league.mp_access_token = crypto.encrypt(token["access_token"])
    db.commit()
    front = os.getenv("FRONTEND_URL", "").rstrip("/")
    if front:
        return RedirectResponse(f"{front}/ligas/{league.id}?mp=ok", status_code=303)
    return {"connected": True, "league_id": league.id}


@router.post("/registrations/{registration_id}/checkout")
def checkout(registration_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    reg = db.get(Registration, registration_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Inscripción no encontrada")
    tournament = db.get(Tournament, reg.tournament_id)
    team = db.get(Team, reg.team_id)
    league = db.get(League, tournament.league_id)
    if team.delegate_id != user.id:
        require_role(db, league.id, user, ["organizer"])
    if reg.status == "paid":
        raise HTTPException(status_code=409, detail="La inscripción ya está paga")
    if tournament.registration_fee <= 0:
        raise HTTPException(status_code=409, detail="El torneo no tiene costo de inscripción")
    if not league.mp_access_token:
        raise HTTPException(status_code=409, detail="La liga todavía no conectó su cuenta de MercadoPago")

    amount = round(tournament.registration_fee, 2)
    fee = round(amount * league.fee_percent / 100, 2)
    payment = Payment(registration_id=reg.id, amount=amount, fee=fee, status="pending")
    db.add(payment)
    db.flush()
    api = os.getenv("PUBLIC_API_URL", "").rstrip("/")
    front = os.getenv("FRONTEND_URL", "").rstrip("/")
    pref = mp.create_preference(
        crypto.decrypt(league.mp_access_token),
        title=f"Inscripción {tournament.name} - {team.name}",
        amount=amount, currency=tournament.currency, fee=fee,
        external_reference=str(payment.id),
        notification_url=f"{api}/webhooks/mercadopago?payment_id={payment.id}",
        back_url=f"{front}/inscripciones/{reg.id}",
    )
    payment.preference_id = pref["id"]
    db.commit()
    return {"payment_id": payment.id, "init_point": pref["init_point"], "amount": amount, "fee": fee}


@router.post("/webhooks/mercadopago")
def webhook(
    payment_id: int = Query(...),
    data_id: str | None = Query(default=None, alias="data.id"),
    x_signature: str | None = Header(default=None),
    x_request_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """No se confía en el cuerpo: se valida la firma y se consulta el pago a MercadoPago."""
    secret = os.getenv("MP_WEBHOOK_SECRET", "")
    if not data_id or not mp.verify_signature(x_signature, x_request_id, data_id, secret):
        raise HTTPException(status_code=401, detail="Firma inválida")
    payment = db.get(Payment, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Pago no encontrado")
    reg = db.get(Registration, payment.registration_id)
    tournament = db.get(Tournament, reg.tournament_id)
    league = db.get(League, tournament.league_id)
    remote = mp.get_payment(crypto.decrypt(league.mp_access_token), data_id)

    if (str(remote.get("external_reference")) != str(payment.id)
            or abs(float(remote.get("transaction_amount", 0)) - payment.amount) > 0.001):
        raise HTTPException(status_code=422, detail="El pago no coincide con la inscripción")
    status = remote.get("status")
    if status == "approved" and payment.status != "approved":
        payment.status = "approved"
        payment.provider_payment_id = str(remote["id"])
        reg.status = "paid"
    elif status in ("rejected", "cancelled") and payment.status == "pending":
        payment.status = status
    db.commit()
    return {"ok": True}
