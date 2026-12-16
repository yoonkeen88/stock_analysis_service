"""
Toss Securities Open API client (READ-ONLY).

Only token issuance, account listing and holdings lookup are implemented.
No order / conditional-order endpoints are called anywhere in this module.

Notes from the official docs:
- Only one access token per client is valid at a time; issuing a new one
  revokes the previous one. So the token is cached at module level and shared.
- Calls must come from an IP registered under "allowed IPs" (else 403).
- Account/holdings calls need the `X-Tossinvest-Account: {accountSeq}` header.
- ACCOUNT group is limited to 1 req/s, so the account seq is cached too.
"""
import asyncio
import time
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings


class TossError(Exception):
    """Raised for configuration or upstream problems. `status_code` maps to HTTP."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def mask_account_no(account_no: str) -> str:
    """Show only the last 3 digits of an account number."""
    if not account_no:
        return ""
    return "*" * max(len(account_no) - 3, 0) + account_no[-3:]


class TossService:
    def __init__(self) -> None:
        self._token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._token_lock = asyncio.Lock()
        self._account: Optional[Dict[str, Any]] = None
        self._holdings_cache: Dict[Optional[str], tuple] = {}

    @property
    def configured(self) -> bool:
        return bool(settings.TOSS_CLIENT_ID and settings.TOSS_CLIENT_SECRET)

    # ---- auth -------------------------------------------------------------

    async def _get_token(self, client: httpx.AsyncClient, force: bool = False) -> str:
        async with self._token_lock:
            if not force and self._token and time.time() < self._token_expires_at - 60:
                return self._token
            resp = await client.post(
                f"{settings.TOSS_BASE_URL}/oauth2/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": settings.TOSS_CLIENT_ID,
                    "client_secret": settings.TOSS_CLIENT_SECRET,
                },
            )
            if resp.status_code != 200:
                raise TossError(self._describe_error(resp, "토큰 발급"), 502)
            body = resp.json()
            self._token = body["access_token"]
            self._token_expires_at = time.time() + int(body.get("expires_in", 3600))
            return self._token

    @staticmethod
    def _describe_error(resp: httpx.Response, what: str) -> str:
        # Never include request bodies / secrets; only status and error code.
        code = ""
        try:
            data = resp.json()
            err = data.get("error")
            code = err.get("code") if isinstance(err, dict) else str(err or "")
        except Exception:
            pass
        hint = ""
        if resp.status_code == 403:
            hint = " (허용 IP에 현재 서버의 공인 IP가 등록되어 있는지 확인하세요)"
        elif resp.status_code == 401:
            hint = " (client_id / client_secret 을 확인하세요)"
        elif resp.status_code == 429:
            hint = " (호출 한도 초과, 잠시 후 다시 시도하세요)"
        return f"토스증권 {what} 실패: HTTP {resp.status_code} {code}{hint}".strip()

    async def _get(
        self,
        client: httpx.AsyncClient,
        path: str,
        params: Optional[dict] = None,
        account_seq: Optional[int] = None,
    ) -> Any:
        for attempt in (0, 1):
            token = await self._get_token(client, force=(attempt == 1))
            headers = {"Authorization": f"Bearer {token}"}
            if account_seq is not None:
                headers["X-Tossinvest-Account"] = str(account_seq)
            resp = await client.get(
                f"{settings.TOSS_BASE_URL}{path}", params=params, headers=headers
            )
            if resp.status_code == 401 and attempt == 0:
                continue  # token revoked/expired: reissue once and retry
            if resp.status_code != 200:
                raise TossError(self._describe_error(resp, path), 502)
            return resp.json().get("result")
        raise TossError("토스증권 인증에 실패했습니다.", 502)

    # ---- public API ---------------------------------------------------------

    async def _resolve_account(self, client: httpx.AsyncClient) -> Dict[str, Any]:
        if self._account:
            return self._account
        accounts = await self._get(client, "/api/v1/accounts") or []
        if settings.TOSS_ACCOUNT_SEQ is not None:
            matches = [a for a in accounts if a.get("accountSeq") == settings.TOSS_ACCOUNT_SEQ]
        else:
            matches = [a for a in accounts if a.get("accountType") == "BROKERAGE"]
        if not matches:
            raise TossError("조회 가능한 종합매매(BROKERAGE) 계좌를 찾지 못했습니다.", 404)
        self._account = matches[0]
        return self._account

    async def get_holdings(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        if not self.configured:
            raise TossError(
                "토스증권 API가 설정되지 않았습니다. .env 에 TOSS_CLIENT_ID / TOSS_CLIENT_SECRET 을 설정하세요.",
                503,
            )

        cached = self._holdings_cache.get(symbol)
        if cached and time.time() - cached[0] < settings.TOSS_CACHE_SECONDS:
            return cached[1]

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                account = await self._resolve_account(client)
                params = {"symbol": symbol} if symbol else None
                overview = await self._get(
                    client, "/api/v1/holdings", params=params, account_seq=account["accountSeq"]
                )
        except httpx.HTTPError as e:
            raise TossError(f"토스증권 서버에 연결하지 못했습니다: {type(e).__name__}", 502)

        data = {
            "account": {
                "accountSeq": account["accountSeq"],
                "accountNo": mask_account_no(str(account.get("accountNo", ""))),
                "accountType": account.get("accountType"),
            },
            "overview": overview,
        }
        self._holdings_cache[symbol] = (time.time(), data)
        return data


toss_service = TossService()
