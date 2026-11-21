from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PriceAlertTarget(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    direction: Literal["above", "below"]
    target_price: float = Field(ge=0.01, le=1_000_000_000, multiple_of=0.01, strict=True)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class StockPriceAlert(PriceAlertTarget):
    id: str
    symbol: str
    created_at: datetime
    triggered_price: float | None = None
    triggered_at: datetime | None = None
    seen: bool = False

    @field_validator("created_at", "triggered_at")
    @classmethod
    def use_utc(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class PriceAlertsResponse(BaseModel):
    alerts: list[StockPriceAlert] = Field(default_factory=list)
