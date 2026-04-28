"""
🎭 Mock Data — Datos de demostración realistas
Simula respuestas de API con rutas europeas reales y precios variados.
"""

from src.schemas import RawFlight
from typing import List
from datetime import datetime, timedelta
import random

MOCK_FLIGHTS = {
    ("MAD", "BER"): [
        {"airline": "Vueling", "fn": "VY7802", "dep": "07:15", "arr": "11:05", "dur": 230, "stops": 0, "price": 41.99},
        {"airline": "Lufthansa", "fn": "LH1806", "dep": "09:30", "arr": "16:45", "dur": 315, "stops": 1, "price": 68.50},
        {"airline": "Ryanair", "fn": "FR4421", "dep": "06:00", "arr": "09:55", "dur": 235, "stops": 0, "price": 29.99},
        {"airline": "Iberia", "fn": "IB3482", "dep": "14:20", "arr": "18:15", "dur": 235, "stops": 0, "price": 89.00},
        {"airline": "EasyJet", "fn": "U27783", "dep": "16:40", "arr": "20:30", "dur": 230, "stops": 0, "price": 54.00},
        {"airline": "Lufthansa", "fn": "LH1820", "dep": "11:00", "arr": "19:20", "dur": 380, "stops": 1, "price": 112.00},
        {"airline": "Ryanair", "fn": "FR4422", "dep": "22:30", "arr": "02:25", "dur": 235, "stops": 0, "price": 24.99},
        {"airline": "Air Europa", "fn": "UX1401", "dep": "18:55", "arr": "23:00", "dur": 245, "stops": 0, "price": 76.50},
    ],
    ("MAD", "LHR"): [
        {"airline": "Iberia", "fn": "IB3160", "dep": "08:00", "arr": "09:25", "dur": 145, "stops": 0, "price": 55.00},
        {"airline": "British Airways", "fn": "BA0463", "dep": "10:15", "arr": "11:45", "dur": 150, "stops": 0, "price": 82.00},
        {"airline": "Vueling", "fn": "VY7920", "dep": "06:55", "arr": "08:25", "dur": 150, "stops": 0, "price": 39.99},
        {"airline": "EasyJet", "fn": "U21203", "dep": "14:30", "arr": "16:00", "dur": 150, "stops": 0, "price": 49.00},
        {"airline": "Ryanair", "fn": "FR8802", "dep": "07:00", "arr": "08:30", "dur": 150, "stops": 0, "price": 31.99},
    ],
    ("MAD", "CDG"): [
        {"airline": "Air France", "fn": "AF1300", "dep": "09:00", "arr": "11:20", "dur": 140, "stops": 0, "price": 62.00},
        {"airline": "Iberia", "fn": "IB3450", "dep": "07:30", "arr": "09:50", "dur": 140, "stops": 0, "price": 48.50},
        {"airline": "Vueling", "fn": "VY8312", "dep": "16:10", "arr": "18:30", "dur": 140, "stops": 0, "price": 35.99},
        {"airline": "Transavia", "fn": "TO3410", "dep": "06:20", "arr": "08:40", "dur": 140, "stops": 0, "price": 27.99},
        {"airline": "Air France", "fn": "AF1308", "dep": "13:55", "arr": "16:15", "dur": 140, "stops": 0, "price": 95.00},
    ],
    ("BCN", "ROM"): [
        {"airline": "Vueling", "fn": "VY6200", "dep": "08:25", "arr": "10:30", "dur": 125, "stops": 0, "price": 44.99},
        {"airline": "Ryanair", "fn": "FR2241", "dep": "06:30", "arr": "08:35", "dur": 125, "stops": 0, "price": 28.99},
        {"airline": "Alitalia", "fn": "AZ0602", "dep": "12:00", "arr": "14:05", "dur": 125, "stops": 0, "price": 71.00},
        {"airline": "EasyJet", "fn": "U24401", "dep": "15:45", "arr": "17:50", "dur": 125, "stops": 0, "price": 52.50},
    ],
}

# Fallback: generar vuelos genéricos para cualquier ruta
DEFAULT_AIRLINES = ["Ryanair", "EasyJet", "Vueling", "Iberia", "Lufthansa", "Air Europa"]


def get_mock_flights(origin: str, destination: str) -> List[RawFlight]:
    """
    Devuelve vuelos de demo para la ruta dada.
    Si no existe la ruta, genera vuelos sintéticos con precios variados.
    """
    today = datetime(2025, 6, 15)  # fecha de referencia para el demo
    route_key = (origin.upper(), destination.upper())
    reverse_key = (destination.upper(), origin.upper())

    raw_data = (
        MOCK_FLIGHTS.get(route_key)
        or MOCK_FLIGHTS.get(reverse_key)
        or _generate_synthetic(origin, destination)
    )

    flights = []
    for fd in raw_data:
        dep_dt = today.replace(
            hour=int(fd["dep"].split(":")[0]),
            minute=int(fd["dep"].split(":")[1])
        )
        arr_dt = today.replace(
            hour=int(fd["arr"].split(":")[0]),
            minute=int(fd["arr"].split(":")[1])
        )
        # Si la llegada es al día siguiente
        if arr_dt < dep_dt:
            arr_dt += timedelta(days=1)

        flights.append(RawFlight(
            airline=fd["airline"],
            flight_number=fd["fn"],
            origin=origin.upper(),
            destination=destination.upper(),
            departure_datetime=dep_dt.isoformat(),
            arrival_datetime=arr_dt.isoformat(),
            duration_minutes=fd["dur"],
            stops=fd["stops"],
            price=fd["price"],
            currency="EUR",
        ))
    return flights


def _generate_synthetic(origin: str, destination: str) -> list:
    """Genera datos sintéticos para rutas desconocidas."""
    random.seed(abs(hash(f"{origin}{destination}")) % 9999)
    result = []
    base_price = random.randint(30, 200)
    base_duration = random.randint(90, 480)

    departures = ["06:30", "08:15", "10:00", "12:30", "14:45", "17:00", "19:30", "22:00"]

    for i, dep_time in enumerate(departures[:6]):
        dep_h, dep_m = map(int, dep_time.split(":"))
        total_min = dep_h * 60 + dep_m + base_duration + random.randint(-30, 60)
        arr_h = (total_min // 60) % 24
        arr_m = total_min % 60

        result.append({
            "airline": random.choice(DEFAULT_AIRLINES),
            "fn": f"XX{1000 + i}",
            "dep": dep_time,
            "arr": f"{arr_h:02d}:{arr_m:02d}",
            "dur": base_duration + random.randint(-20, 40),
            "stops": random.choice([0, 0, 0, 1, 1, 2]),
            "price": round(base_price * random.uniform(0.7, 1.8), 2),
        })

    return result
