"""
📐 Pydantic Schemas — Validación estricta de datos de vuelos
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal
from datetime import date


class FlightSearchRequest(BaseModel):
    """Schema de validación para la búsqueda de vuelos."""

    origin: str = Field(..., min_length=3, max_length=3, description="Código IATA origen")
    destination: str = Field(..., min_length=3, max_length=3, description="Código IATA destino")
    departure_date: str = Field(..., description="Fecha salida YYYY-MM-DD")
    return_date: Optional[str] = Field(None, description="Fecha vuelta YYYY-MM-DD")
    adults: int = Field(1, ge=1, le=9)
    currency: Literal["EUR", "USD", "GBP"] = "EUR"
    max_stops: int = Field(2, ge=0, le=3)

    @field_validator("origin", "destination")
    @classmethod
    def uppercase_iata(cls, v):
        return v.upper()


class RawFlight(BaseModel):
    """Schema para vuelo crudo proveniente de la API."""

    airline: str
    flight_number: str
    origin: str
    destination: str
    departure_datetime: str
    arrival_datetime: str
    duration_minutes: int
    stops: int
    price: float
    currency: str
    available_seats: Optional[int] = None
    cabin_class: Optional[str] = "ECONOMY"


class ProcessedFlight(BaseModel):
    """Schema para vuelo procesado y normalizado."""

    airline: str
    flight_number: str
    origin: str
    destination: str
    departure_time: str
    arrival_time: str
    duration_minutes: int
    duration_str: str
    stops: int
    price_eur: float
    price_original: float
    currency_original: str
    avg_historical_price: float
    opportunity_score: float = 0.0
    smart_score: float = 0.0
    price_prediction: Literal["up", "down", "stable"] = "stable"
    prediction_confidence: float = 0.5
