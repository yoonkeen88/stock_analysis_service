"""
Portfolio endpoint - read-only holdings from Toss Securities Open API
"""
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.services.toss_service import TossError, toss_service

router = APIRouter()


@router.get("/status")
async def portfolio_status():
    """Whether Toss credentials are configured (never returns the keys)."""
    return {"configured": toss_service.configured}


@router.get("/holdings")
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
