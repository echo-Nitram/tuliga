"""Cliente mínimo de MercadoPago para el modelo Marketplace (OAuth por liga + comisión)."""
from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any, Dict
from urllib.parse import urlencode

import requests

API = "https://api.mercadopago.com"
AUTH = os.getenv("MP_AUTH_URL", "https://auth.mercadopago.com.uy/authorization")


def authorization_url(state: str) -> str:
    params = {
        "client_id": os.environ["MP_CLIENT_ID"],
        "response_type": "code",
        "platform_id": "mp",
        "state": state,
        "redirect_uri": os.environ["MP_REDIRECT_URI"],
    }
    return f"{AUTH}?{urlencode(params)}"


def exchange_code(code: str) -> Dict[str, Any]:
    resp = requests.post(
        f"{API}/oauth/token",
        json={
            "client_id": os.environ["MP_CLIENT_ID"],
            "client_secret": os.environ["MP_CLIENT_SECRET"],
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": os.environ["MP_REDIRECT_URI"],
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def create_preference(token: str, *, title: str, amount: float, currency: str, fee: float,
                      external_reference: str, notification_url: str, back_url: str) -> Dict[str, Any]:
    body = {
        "items": [{"title": title, "quantity": 1, "unit_price": amount, "currency_id": currency}],
        "marketplace_fee": fee,
        "external_reference": external_reference,
        "notification_url": notification_url,
        "back_urls": {"success": back_url, "pending": back_url, "failure": back_url},
        "auto_return": "approved",
    }
    resp = requests.post(f"{API}/checkout/preferences", json=body,
                         headers={"Authorization": f"Bearer {token}"}, timeout=15)
    resp.raise_for_status()
    return resp.json()


def get_payment(token: str, payment_id: str) -> Dict[str, Any]:
    resp = requests.get(f"{API}/v1/payments/{payment_id}",
                        headers={"Authorization": f"Bearer {token}"}, timeout=15)
    resp.raise_for_status()
    return resp.json()


def verify_signature(x_signature: str | None, x_request_id: str | None, data_id: str, secret: str) -> bool:
    """Valida el header ``x-signature`` (``ts=...,v1=...``) según la documentación de MercadoPago."""
    if not x_signature or not secret:
        return False
    parts = dict(p.strip().split("=", 1) for p in x_signature.split(",") if "=" in p)
    ts, v1 = parts.get("ts"), parts.get("v1")
    if not ts or not v1:
        return False
    manifest = f"id:{data_id.lower()};request-id:{x_request_id or ''};ts:{ts};"
    expected = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, v1)
