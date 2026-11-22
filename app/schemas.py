"""Pydantic-моделі запитів: валідація вхідних даних до звернення в БД."""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Money = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
Version = Annotated[int, Field(ge=1)]


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")


def _check_range(start, end, msg):
    if start is not None and end is not None and end < start:
        raise ValueError(msg)


class TravelPlanCreate(_Base):
    title: Title
    description: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    budget: Optional[Money] = None
    currency: Currency = "USD"
    is_public: bool = False

    @model_validator(mode="after")
    def _dates(self):
        _check_range(self.start_date, self.end_date, "end_date must be >= start_date")
        return self


class TravelPlanUpdate(_Base):
    # Усі поля необов'язкові (часткове оновлення), але version - обов'язкова
    title: Optional[Title] = None
    description: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    budget: Optional[Money] = None
    currency: Optional[Currency] = None
    is_public: Optional[bool] = None
    version: Version

    @model_validator(mode="after")
    def _dates(self):
        _check_range(self.start_date, self.end_date, "end_date must be >= start_date")
        return self


class LocationCreate(_Base):
    name: Title
    address: Optional[str] = None
    latitude: Optional[Latitude] = None
    longitude: Optional[Longitude] = None
    arrival_date: Optional[datetime] = None
    departure_date: Optional[datetime] = None
    budget: Optional[Money] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def _dates(self):
        _check_range(self.arrival_date, self.departure_date,
                     "departure_date must be >= arrival_date")
        return self


class LocationUpdate(_Base):
    name: Optional[Title] = None
    address: Optional[str] = None
    latitude: Optional[Latitude] = None
    longitude: Optional[Longitude] = None
    arrival_date: Optional[datetime] = None
    departure_date: Optional[datetime] = None
    budget: Optional[Money] = None
    notes: Optional[str] = None
    visit_order: Optional[Annotated[int, Field(ge=1)]] = None
    version: Version  # optimistic locking для локацій

    @model_validator(mode="after")
    def _dates(self):
        _check_range(self.arrival_date, self.departure_date,
                     "departure_date must be >= arrival_date")
        return self
