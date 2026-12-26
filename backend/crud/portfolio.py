
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy.orm import Session

from backend.models.sql.portfolio import (
    Portfolio,
    Transaction,
    TransactionType,
)
from backend.models.sql.user import User
from backend.schemas.portfolio import TransactionCreate


class PortfolioCRUD:

    @staticmethod
    def _decimal(value: Any) -> Decimal:
        return Decimal(str(value))

    @staticmethod
    def _lock_user(db: Session, user_id: int) -> None:
        db.query(User.id).filter(User.id == user_id).with_for_update().one()

    def get_user_portfolio(
        self,
        db: Session,
        user_id: int
    ) -> List[Portfolio]:
        return (
            db.query(Portfolio)
            .filter(Portfolio.user_id == user_id)
            .all()
        )

    def get_user_holdings(
        self,
        db: Session,
        user_id: int,
        symbol: str
    ) -> Optional[Portfolio]:
        return (
            db.query(Portfolio)
            .filter(
                Portfolio.user_id == user_id,
                Portfolio.symbol == symbol
            )
            .first()
        )

    def add_transaction(
        self,
        db: Session,
        user_id: int,
        transaction_in: TransactionCreate
    ) -> Any:

        try:
            # Acquire SQLite write lock before reading portfolio state.
            if db.get_bind().dialect.name == "sqlite":
                db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            else:
                self._lock_user(db, user_id)

            symbol = transaction_in.symbol.strip().upper()
            shares = transaction_in.shares
            price = self._decimal(transaction_in.price)
            total_amount = price * shares

            # Read holding only after acquiring the write lock.
            holding = self.get_user_holdings(
                db,
                user_id,
                symbol
            )

            transaction_type = transaction_in.transaction_type.value
            response: Any = None

            # BUY TRANSACTION
            if transaction_type == "buy":

                if holding:
                    old_shares = holding.shares
                    old_invested = self._decimal(
                        holding.total_invested
                    )

                    total_shares = old_shares + shares
                    new_total_invested = old_invested + total_amount

                    new_avg_price = (
                        new_total_invested / Decimal(total_shares)
                    )

                    holding.shares = total_shares
                    holding.total_invested = new_total_invested
                    holding.avg_price = new_avg_price

                else:
                    holding = Portfolio(
                        user_id=user_id,
                        symbol=symbol,
                        shares=shares,
                        avg_price=price,
                        total_invested=total_amount
                    )
                    db.add(holding)

            # SELL TRANSACTION
            elif transaction_type == "sell":

                if not holding:
                    raise ValueError("No portfolio holding found")

                current_shares = holding.shares

                if current_shares < shares:
                    raise ValueError("Insufficient shares to sell")

                remaining_shares = current_shares - shares

                if remaining_shares == 0:
                    response = {
                        "id": holding.id,
                        "user_id": holding.user_id,
                        "symbol": holding.symbol,
                        "shares": 0,
                        "avg_price": self._decimal(holding.avg_price),
                        "total_invested": Decimal("0"),
                        "current_price": None,
                        "current_value": None,
                        "gain_loss": None,
                        "gain_loss_percent": None,
                        "created_at": holding.created_at,
                        "updated_at": holding.updated_at
                    }

                    db.delete(holding)
                    holding = None

                else:
                    avg_price = self._decimal(holding.avg_price)
                    new_total_invested = (
                        Decimal(remaining_shares) * avg_price
                    )

                    holding.shares = remaining_shares
                    holding.total_invested = new_total_invested

            else:
                raise ValueError("Invalid transaction type")

            # CREATE TRANSACTION RECORD
            transaction = Transaction(
                user_id=user_id,
                symbol=symbol,
                transaction_type=TransactionType(transaction_type),
                shares=shares,
                price=price,
                total_amount=total_amount
            )

            db.add(transaction)
            db.flush()

            if holding is not None:
                db.refresh(holding)
                response = holding

            db.commit()
            return response

        except Exception:
            db.rollback()
            raise

    def get_user_transactions(
        self,
        db: Session,
        user_id: int,
        limit: int = 100
    ) -> List[Transaction]:
        return (
            db.query(Transaction)
            .filter(Transaction.user_id == user_id)
            .order_by(Transaction.transaction_date.desc())
            .limit(limit)
            .all()
        )

    def delete_portfolio_item(
        self,
        db: Session,
        user_id: int,
        symbol: str
    ) -> bool:
        try:
            # Serialize SQLite writes before reading the holding.
            if db.get_bind().dialect.name == "sqlite":
                db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            else:
                self._lock_user(db, user_id)

            holding = self.get_user_holdings(
                db,
                user_id,
                symbol.strip().upper()
            )

            if holding:
                db.delete(holding)
                db.commit()
                return True

            db.rollback()
            return False

        except Exception:
            db.rollback()
            raise


portfolio_crud = PortfolioCRUD()
