from pydantic import BaseModel, Field
from typing import Optional,List
from datetime import datetime

class StockResponse(BaseModel):
    symbol: str
    name: str
    price: Optional[float] = Field(default=0.0)
    change: Optional[float] = Field(default=0.0)
    change_percent: Optional[float] = Field(default=0.0)
    volume: Optional[int] = Field(default=0)
    market_cap: Optional[float] = None
    currency: Optional[str] = Field(default="USD")
    
    class Config:
        from_attributes = True

class StockDetailResponse(StockResponse):
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    previous_close: Optional[float] = None
    fifty_two_week_high: Optional[float] = None
    fifty_two_week_low: Optional[float] = None