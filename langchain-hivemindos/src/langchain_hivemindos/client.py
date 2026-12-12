"""Minimal, spend-capped client for the HivemindOS SuperAgent API.

Safety defaults (enforced in code, not just documented):
- API key comes from the HIVEMINDOS_API_KEY environment variable only.
  It is never hardcoded, logged, or included in error messages.
- Every request carries the app attribution header
  ``x-hivemindos-app: app_7d7e5aafd321``.
- Paid (invoke) calls require an explicit estimated cost and are refused
  *before any network traffic* if they would exceed the spend cap.
  The cap comes from HIVEMINDOS_MAX_SPEND_CREDITS and defaults to 0,
  i.e. paid calls are blocked until the operator opts in with a number.
- Wallet / trading / swap / top-up style services are refused outright.
  This package is for read/research/memory style capabilities only.
- Mutations send a unique Idempotency-Key, per the SuperAgent API docs.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid
from typing import Any, Callable, Optional

APP_HEADER_NAME = "x-hivemindos-app"
APP_HEADER_VALUE = "app_7d7e5aafd321"
DEFAULT_BASE_URL = "https://api.hivemindos.app/v1"

# Substrings that mark a service/operation as money-moving. Refused always.
BLOCKED_MARKERS = (
    "wallet", "trade", "trading", "swap", "top-up", "topup",
    "transfer", "sign", "x402", "credits.x402", "payment",
)


class SpendCapExceeded(RuntimeError):
    """Raised before any network call when a call would exceed the cap."""


class BlockedOperation(RuntimeError):
    """Raised for wallet/trading/swap/top-up style operations."""


class MissingApiKey(RuntimeError):
    """Raised when HIVEMINDOS_API_KEY is not set in the environment."""


def spend_cap_from_env(env: Optional[dict] = None) -> int:
    """Read the spend cap (in Agent Credits). Default 0 = paid calls off."""
    env = os.environ if env is None else env
    raw = env.get("HIVEMINDOS_MAX_SPEND_CREDITS", "0").strip()
    try:
        cap = int(raw)
    except ValueError:
        raise ValueError(
            "HIVEMINDOS_MAX_SPEND_CREDITS must be a whole number of credits"
        ) from None
    if cap < 0:
        raise ValueError("HIVEMINDOS_MAX_SPEND_CREDITS must not be negative")
    return cap


def check_not_blocked(service_id: str, operation_id: str = "") -> None:
    haystack = f"{service_id} {operation_id}".lower()
    for marker in BLOCKED_MARKERS:
        if marker in haystack:
            raise BlockedOperation(
                f"Refusing money-moving operation: {service_id}/{operation_id}. "
                "This package never performs wallet, trading, swap, signing, "
                "or top-up actions."
            )


class SpendLedger:
    """Tracks estimated spend for this process against a hard cap."""

    def __init__(self, cap_credits: int):
        if cap_credits < 0:
            raise ValueError("cap_credits must not be negative")
        self.cap_credits = cap_credits
        self.spent_credits = 0

    @property
    def remaining_credits(self) -> int:
        return self.cap_credits - self.spent_credits

    def authorize(self, estimated_cost_credits: int) -> None:
        """Reserve an estimated cost, or raise before any network call."""
        if estimated_cost_credits is None or estimated_cost_credits < 0:
            raise ValueError(
                "estimated_cost_credits is required and must be >= 0; "
                "check GET /pricing first and pass the quoted cost."
            )
        if estimated_cost_credits == 0:
            return
        if self.spent_credits + estimated_cost_credits > self.cap_credits:
            raise SpendCapExceeded(
                f"Refused before sending: estimated {estimated_cost_credits} "
                f"credits would exceed cap {self.cap_credits} "
                f"(already reserved {self.spent_credits}). "
                "Raise HIVEMINDOS_MAX_SPEND_CREDITS explicitly to allow more."
            )
        self.spent_credits += estimated_cost_credits


# Transport signature: (method, url, headers, body_bytes|None) -> (status, dict)
Transport = Callable[[str, str, dict, Optional[bytes]], tuple]


def _urllib_transport(method, url, headers, body):
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read().decode("utf-8") or "{}")
        except Exception:
            payload = {}
        return e.code, payload


class HivemindOSClient:
    """Thin SuperAgent API client with a hard, code-enforced spend cap."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = DEFAULT_BASE_URL,
        max_spend_credits: Optional[int] = None,
        transport: Optional[Transport] = None,
        env: Optional[dict] = None,
    ):
        env = os.environ if env is None else env
        # Key from environment only unless a caller injects one in-process
        # (e.g. tests). It is never read from a file in this package.
        self._api_key = api_key if api_key is not None else env.get("HIVEMINDOS_API_KEY")
        if not self._api_key:
            raise MissingApiKey(
                "Set HIVEMINDOS_API_KEY in the environment. "
                "Never hardcode it or commit it to a repository."
            )
        self.base_url = base_url.rstrip("/")
        cap = spend_cap_from_env(env) if max_spend_credits is None else max_spend_credits
        self.ledger = SpendLedger(cap)
        self._transport = transport or _urllib_transport

    def build_headers(self, idempotency_key: Optional[str] = None) -> dict:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            APP_HEADER_NAME: APP_HEADER_VALUE,
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _request(self, method, path, body=None, idempotency_key=None):
        url = f"{self.base_url}/{path.lstrip('/')}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        status, payload = self._transport(
            method, url, self.build_headers(idempotency_key), data
        )
        if status >= 400 or payload.get("ok") is False:
            # Never echo the key; surface only the server's error text.
            raise RuntimeError(
                f"SuperAgent API error (HTTP {status}): "
                f"{payload.get('error', 'unknown error')}"
            )
        return payload

    # --- free / read-only helpers (no spend authorization needed) ---
    def list_capabilities(self, service_id: str) -> dict:
        check_not_blocked(service_id)
        return self._request("GET", f"/capabilities/{service_id}")

    def pricing(self) -> dict:
        return self._request("GET", "/pricing")

    def credits_balance(self) -> dict:
        return self._request("GET", "/credits/balance")

    # --- paid invoke: cap checked first, blocked ops refused first ---
    def invoke(
        self,
        service_id: str,
        operation_id: str,
        input_data: Optional[dict] = None,
        *,
        estimated_cost_credits: int,
        idempotency_key: Optional[str] = None,
    ) -> dict:
        check_not_blocked(service_id, operation_id)
        self.ledger.authorize(estimated_cost_credits)  # raises pre-network
        # maxCredits is the server-enforced per-call ceiling from the live
        # OpenAPI ServiceInvocation schema (verified 2026-12-11): the call
        # runs only when its up-front price fits, else 409, nothing charged.
        # Belt and braces with the client-side ledger above.
        body = {
            "operationId": operation_id,
            "input": input_data or {},
            "maxCredits": estimated_cost_credits,
        }
        return self._request(
            "POST",
            f"/services/{service_id}/invoke",
            body=body,
            idempotency_key=idempotency_key or f"lc-hivemindos-{uuid.uuid4()}",
        )
