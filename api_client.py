"""
🌐 API Clients — Amadeus & Tequila (Kiwi)
Conectores reales con manejo de tokens y rate limiting.
"""

import os
import time
import logging
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime

from .schemas import FlightSearchRequest, RawFlight

logger = logging.getLogger(__name__)


# ─── Base Client ──────────────────────────────────────────────────────────────
class BaseFlightClient:
    """Clase base con retry logic y rate limiting."""

    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "FlightRadarAI/1.0"})

    def _get(self, endpoint: str, params: Dict = None, headers: Dict = None) -> Dict:
        """GET con retry automático (3 intentos con backoff exponencial)."""
        url = f"{self.base_url}{endpoint}"
        for attempt in range(3):
            try:
                resp = self.session.get(url, params=params, headers=headers, timeout=15)
                resp.raise_for_status()
                return resp.json()
            except requests.exceptions.HTTPError as e:
                if resp.status_code == 429:  # Rate limit
                    wait = 2 ** attempt
                    logger.warning(f"Rate limited. Esperando {wait}s...")
                    time.sleep(wait)
                else:
                    raise
            except requests.exceptions.ConnectionError as e:
                logger.error(f"Error de conexión (intento {attempt+1}): {e}")
                if attempt == 2:
                    raise
                time.sleep(1)
        return {}


# ─── Amadeus Client ───────────────────────────────────────────────────────────
class AmadeusClient(BaseFlightClient):
    """
    Cliente para Amadeus Flight Offers Search API (plan test/gratuito).
    Docs: https://developers.amadeus.com/self-service/category/flights
    """

    AUTH_URL = "https://test.api.amadeus.com/v1/security/oauth2/token"
    BASE_URL = "https://test.api.amadeus.com"

    def __init__(self, api_key: str, api_secret: str):
        super().__init__(self.BASE_URL)
        self.api_key = api_key or os.getenv("AMADEUS_API_KEY")
        self.api_secret = api_secret or os.getenv("AMADEUS_API_SECRET")
        self._token: Optional[str] = None
        self._token_expires: float = 0

    def _get_token(self) -> str:
        """Obtiene o refresca el Bearer token OAuth2."""
        if self._token and time.time() < self._token_expires:
            return self._token

        resp = requests.post(
            self.AUTH_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.api_secret,
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        self._token_expires = time.time() + data.get("expires_in", 1799) - 60
        return self._token

    def search_flights(self, req: FlightSearchRequest) -> List[RawFlight]:
        """Busca vuelos usando Amadeus Flight Offers Search v2."""
        token = self._get_token()
        params = {
            "originLocationCode": req.origin,
            "destinationLocationCode": req.destination,
            "departureDate": req.departure_date,
            "adults": req.adults,
            "currencyCode": req.currency,
            "max": 20,
        }
        if req.return_date:
            params["returnDate"] = req.return_date

        data = self._get(
            "/v2/shopping/flight-offers",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
        )

        return self._parse_amadeus_response(data)

    def _parse_amadeus_response(self, data: Dict) -> List[RawFlight]:
        """Parsea la respuesta JSON de Amadeus al schema RawFlight."""
        flights = []
        for offer in data.get("data", []):
            try:
                itinerary = offer["itineraries"][0]
                segments = itinerary["segments"]
                first_seg = segments[0]
                last_seg = segments[-1]

                # Duración ISO 8601 → minutos
                dur_str = itinerary.get("duration", "PT2H")
                duration_min = self._parse_iso_duration(dur_str)

                flights.append(RawFlight(
                    airline=first_seg["carrierCode"],
                    flight_number=f"{first_seg['carrierCode']}{first_seg['number']}",
                    origin=first_seg["departure"]["iataCode"],
                    destination=last_seg["arrival"]["iataCode"],
                    departure_datetime=first_seg["departure"]["at"],
                    arrival_datetime=last_seg["arrival"]["at"],
                    duration_minutes=duration_min,
                    stops=len(segments) - 1,
                    price=float(offer["price"]["grandTotal"]),
                    currency=offer["price"]["currency"],
                ))
            except (KeyError, ValueError) as e:
                logger.warning(f"Error parseando oferta Amadeus: {e}")
                continue
        return flights

    @staticmethod
    def _parse_iso_duration(duration: str) -> int:
        """Convierte PT5H30M → 330 minutos."""
        import re
        hours = int(re.search(r"(\d+)H", duration).group(1)) if "H" in duration else 0
        minutes = int(re.search(r"(\d+)M", duration).group(1)) if "M" in duration else 0
        return hours * 60 + minutes


# ─── Tequila (Kiwi) Client ────────────────────────────────────────────────────
class TequilaClient(BaseFlightClient):
    """
    Cliente para Tequila API de Kiwi.com (gratuito con registro).
    Docs: https://tequila.kiwi.com/portal/docs/tequila-api/search_api
    """

    BASE_URL = "https://api.tequila.kiwi.com"

    def __init__(self, api_key: str):
        super().__init__(self.BASE_URL)
        self.api_key = api_key or os.getenv("TEQUILA_API_KEY")

    def search_flights(self, req: FlightSearchRequest) -> List[RawFlight]:
        """Busca vuelos usando Tequila Search API."""
        params = {
            "fly_from": req.origin,
            "fly_to": req.destination,
            "date_from": req.departure_date,
            "date_to": req.departure_date,
            "adults": req.adults,
            "curr": req.currency,
            "limit": 20,
            "max_stopovers": req.max_stops,
            "sort": "price",
        }

        data = self._get(
            "/v2/search",
            params=params,
            headers={"apikey": self.api_key},
        )
        return self._parse_tequila_response(data)

    def _parse_tequila_response(self, data: Dict) -> List[RawFlight]:
        """Parsea respuesta de Tequila al schema RawFlight."""
        flights = []
        for flight in data.get("data", []):
            try:
                route = flight.get("route", [{}])
                first_seg = route[0] if route else {}
                last_seg = route[-1] if route else {}

                flights.append(RawFlight(
                    airline=first_seg.get("airline", "??"),
                    flight_number=first_seg.get("flight_no", "N/A"),
                    origin=flight.get("flyFrom", ""),
                    destination=flight.get("flyTo", ""),
                    departure_datetime=datetime.utcfromtimestamp(
                        flight.get("dTime", 0)
                    ).isoformat(),
                    arrival_datetime=datetime.utcfromtimestamp(
                        flight.get("aTime", 0)
                    ).isoformat(),
                    duration_minutes=flight.get("fly_duration", "0h 0m"),
                    stops=len(route) - 1,
                    price=float(flight.get("price", 0)),
                    currency=data.get("currency", "EUR"),
                ))
            except (KeyError, ValueError) as e:
                logger.warning(f"Error parseando vuelo Tequila: {e}")
                continue
        return flights
