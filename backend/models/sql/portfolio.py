
import enum
from datetime import datetime
from decimal import Decimal
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base

if TYPE_CHECKING:
    from backend.models.sql.user import User


class TransactionType(enum.Enum):
    BUY = "buy"
    SELL = "sell"


class Portfolio(Base):
    __tablename__ = "portfolios"

    __table_args__ = (
        Index(
            "uq_portfolios_user_symbol",
            "user_id",
            "symbol",
            unique=True,
        ),
        CheckConstraint(
            "shares > 0",
            name="ck_portfolios_shares_positive",
        ),
        CheckConstraint(
            "avg_price >= 0",
            name="ck_portfolios_avg_price_nonnegative",
        ),
        CheckConstraint(
            "total_invested >= 0",
            name="ck_portfolios_total_invested_nonnegative",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    symbol: Mapped[str] = mapped_column(
        String,
        nullable=False,
        index=True,
    )

    shares: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    avg_price: Mapped[Decimal] = mapped_column(
        Numeric(20, 8),
        nullable=False,
    )

    total_invested: Mapped[Decimal] = mapped_column(
        Numeric(24, 8),
        nullable=False,
        default=Decimal("0"),
    )

    created_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        onupdate=func.now(),
    )

    user: Mapped["User"] = relationship(
        "User",
        back_populates="portfolios",
    )

    def __repr__(self):
        return (
            f"<Portfolio(symbol='{self.symbol}', "
            f"shares={self.shares})>"
        )


class Transaction(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        Index(
            "ix_transactions_user_date",
            "user_id",
            "transaction_date",
        ),
        CheckConstraint(
            "shares > 0",
            name="ck_transactions_shares_positive",
        ),
        CheckConstraint(
            "price > 0",
            name="ck_transactions_price_positive",
        ),
        CheckConstraint(
            "total_amount > 0",
            name="ck_transactions_total_amount_positive",
        ),
        CheckConstraint(
            "transaction_type IN ('buy', 'sell')",
            name="ck_transactions_type_valid",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    symbol: Mapped[str] = mapped_column(
        String,
        nullable=False,
        index=True,
    )

    transaction_type: Mapped[TransactionType] = mapped_column(
        Enum(
            TransactionType,
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
        ),
        nullable=False,
    )

    shares: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    price: Mapped[Decimal] = mapped_column(
        Numeric(20, 8),
        nullable=False,
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(24, 8),
        nullable=False,
    )

    transaction_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    user: Mapped["User"] = relationship(
        "User",
        back_populates="transactions",
    )

    def __repr__(self):
        return (
            f"<Transaction({self.transaction_type.value} "
            f"{self.symbol} {self.shares} shares)>"
        )
