"""
Portfolio endpoint - read-only holdings from Toss Securities Open API

Access is protected because this data is personal:
- If PORTFOLIO_ACCESS_TOKEN is set, requests must send it in `X-Portfolio-Token`.
- If it is not set, only direct loopback requests are allowed (a request that
  carries proxy headers is rejected, so putting this behind a reverse proxy
  without a token does not silently expose it).
"""
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.core.config import settings
from app.services.toss_service import TossError, toss_service

router = APIRouter()

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}
_PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "forwarded", "x-real-ip")


async def require_portfolio_access(
    request: Request,
    x_portfolio_token: Optional[str] = Header(default=None),
) -> None:
    expected = settings.PORTFOLIO_ACCESS_TOKEN
    if expected:
        if not x_portfolio_token or not secrets.compare_digest(
            x_portfolio_token.encode(), expected.encode()
        ):
            raise HTTPException(status_code=401, detail="접근 토큰이 필요하거나 올바르지 않습니다.")
        return

    client_host = request.client.host if request.client else None
    via_proxy = any(h in request.headers for h in _PROXY_HEADERS)
    if client_host not in _LOOPBACK or via_proxy:
        raise HTTPException(
            status_code=403,
            detail="외부 접속에는 PORTFOLIO_ACCESS_TOKEN 설정이 필요합니다.",
        )


@router.get("/status")
async def portfolio_status():
    """Whether Toss credentials are set and whether a token is required (never returns secrets)."""
    return {
        "configured": toss_service.configured,
        "tokenRequired": bool(settings.PORTFOLIO_ACCESS_TOKEN),
    }


@router.get("/holdings", dependencies=[Depends(require_portfolio_access)])
async def get_holdings(symbol: Optional[str] = None):
    """
    Current holdings (KR + US) with valuation and profit/loss.

    - **symbol**: optional, filter to a single symbol
    Read-only: this service never places or modifies orders.
    """
    try:
        return await toss_service.get_holdings(symbol)
    except TossError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
