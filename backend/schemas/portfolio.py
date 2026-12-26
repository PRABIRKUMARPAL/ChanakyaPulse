from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TransactionType(str, Enum):
    BUY = "buy"
    SELL = "sell"


class TransactionBase(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    transaction_type: TransactionType
    shares: int = Field(gt=0)
    price: Decimal = Field(gt=0, allow_inf_nan=False)

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("Stock symbol cannot be empty")
        return value


class TransactionCreate(TransactionBase):
    pass


class TransactionResponse(TransactionBase):
    id: int
    user_id: int
    total_amount: Decimal
    transaction_date: datetime

    model_config = ConfigDict(from_attributes=True)


class PortfolioBase(BaseModel):
    symbol: str
    shares: int
    avg_price: Decimal


class PortfolioCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    shares: int = Field(gt=0)
    price: Decimal = Field(gt=0, allow_inf_nan=False)

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("Stock symbol cannot be empty")
        return value


class PortfolioResponse(PortfolioBase):
    id: int
    user_id: int
    total_invested: Decimal
    current_price: Optional[Decimal] = None
    current_value: Optional[Decimal] = None
    gain_loss: Optional[Decimal] = None
    gain_loss_percent: Optional[Decimal] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PortfolioSummary(BaseModel):
    total_invested: Decimal
    current_value: Decimal
    total_gain_loss: Decimal
    total_gain_loss_percent: Decimal
    holdings: List[PortfolioResponse]
