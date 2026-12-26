
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from typing import Any, List, cast

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.dependencies import get_current_user
from backend.models.sql.user import User
from backend.schemas.portfolio import (
    PortfolioResponse,
    PortfolioSummary,
    TransactionCreate,
    TransactionResponse,
)
from backend.crud.portfolio import portfolio_crud
from backend.services.stock_service import StockService


router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("/", response_model=PortfolioSummary)
def get_portfolio_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the current user's portfolio with market values."""

    user_id = cast(int, current_user.id)
    holdings = portfolio_crud.get_user_portfolio(db, user_id)

    # Fetch market data concurrently with a bounded worker pool.
    symbols = [holding.symbol for holding in holdings]
    if symbols:
        with ThreadPoolExecutor(max_workers=min(5, len(symbols))) as executor:
            stock_results = list(executor.map(StockService.get_stock_data, symbols))
        stock_data_by_symbol = dict(zip(symbols, stock_results))
    else:
        stock_data_by_symbol = {}

    total_invested = Decimal("0")
    current_value = Decimal("0")
    holdings_response: List[Any] = []

    for holding in holdings:
        symbol = cast(str, holding.symbol)
        shares = cast(int, holding.shares)
        avg_price = Decimal(str(holding.avg_price))
        invested = Decimal(str(holding.total_invested))

        total_invested += invested

        try:
            stock_data = stock_data_by_symbol[symbol]
            current_price = Decimal(str(stock_data.get("current_price", stock_data.get("price"))))

            if not current_price.is_finite() or current_price <= 0:
                raise ValueError("Invalid market price")

            holding_value = Decimal(shares) * current_price
            gain_loss = holding_value - invested

            gain_loss_percent = (
                (gain_loss / invested) * Decimal("100")
                if invested > 0
                else Decimal("0")
            )

        except Exception:
            current_price = None
            holding_value = invested
            gain_loss = Decimal("0")
            gain_loss_percent = Decimal("0")

        current_value += holding_value

        holdings_response.append({
            "id": holding.id,
            "user_id": holding.user_id,
            "symbol": symbol,
            "shares": shares,
            "avg_price": avg_price,
            "total_invested": invested,
            "current_price": current_price,
            "current_value": holding_value,
            "gain_loss": gain_loss,
            "gain_loss_percent": gain_loss_percent,
            "created_at": holding.created_at,
            "updated_at": holding.updated_at,
        })

    total_gain_loss = current_value - total_invested

    total_gain_loss_percent = (
        (total_gain_loss / total_invested) * Decimal("100")
        if total_invested > 0
        else Decimal("0")
    )

    return PortfolioSummary(
        total_invested=total_invested,
        current_value=current_value,
        total_gain_loss=total_gain_loss,
        total_gain_loss_percent=total_gain_loss_percent,
        holdings=holdings_response,
    )


@router.post("/transactions", response_model=PortfolioResponse)
def add_transaction(
    transaction: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a BUY or SELL transaction."""

    symbol = transaction.symbol.strip().upper()
    user_id = cast(int, current_user.id)

    if transaction.transaction_type.value == "buy":
        try:
            StockService.get_stock_data(symbol)
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid stock symbol",
            )

    # SELL validation happens inside CRUD after acquiring
    # the SQLite write lock. Do not pre-check holdings here.

    try:
        return portfolio_crud.add_transaction(
            db,
            user_id,
            transaction,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


@router.get(
    "/transactions",
    response_model=List[TransactionResponse],
)
def get_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=100),
):
    """Get the current user's transaction history."""

    return portfolio_crud.get_user_transactions(
        db,
        cast(int, current_user.id),
        limit,
    )


@router.delete("/{symbol}")
def remove_holding(
    symbol: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a stock from the portfolio."""

    success = portfolio_crud.delete_portfolio_item(
        db,
        cast(int, current_user.id),
        symbol.strip().upper(),
    )

    if not success:
        raise HTTPException(
            status_code=404,
            detail="Holding not found",
        )

    return {
        "message": f"Removed {symbol.upper()} from portfolio"
    }
