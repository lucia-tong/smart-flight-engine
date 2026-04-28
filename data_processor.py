"""
🧹 Data Processor — Limpieza, normalización y enriquecimiento con Pandas
Convierte RawFlight[] → DataFrame normalizado en EUR
"""

import pandas as pd
import numpy as np
from typing import List, Dict
from datetime import datetime

from .schemas import RawFlight

# Tasas de cambio de referencia (en producción: usar API forex)
FX_RATES: Dict[str, float] = {
    "EUR": 1.0,
    "USD": 0.92,
    "GBP": 1.17,
    "GBP": 1.17,
    "CHF": 1.04,
    "SEK": 0.087,
    "NOK": 0.086,
    "DKK": 0.134,
}


class FlightDataProcessor:
    """
    Pipeline de procesamiento de datos de vuelos:
    1. Deserialización de objetos RawFlight
    2. Normalización de precios a EUR
    3. Extracción de features temporales
    4. Cálculo de precio histórico sintético (en prod: BD real)
    5. Deduplicación y limpieza
    """

    def process(self, raw_flights: List[RawFlight], base_currency: str = "EUR") -> pd.DataFrame:
        """Procesa una lista de RawFlight y devuelve un DataFrame limpio."""

        if not raw_flights:
            return pd.DataFrame()

        # 1. Convertir a DataFrame
        records = [f.model_dump() for f in raw_flights]
        df = pd.DataFrame(records)

        # 2. Parsear datetimes
        df["departure_dt"] = pd.to_datetime(df["departure_datetime"], errors="coerce")
        df["arrival_dt"] = pd.to_datetime(df["arrival_datetime"], errors="coerce")

        # 3. Extraer features temporales
        df["departure_time"] = df["departure_dt"].dt.strftime("%H:%M")
        df["arrival_time"] = df["arrival_dt"].dt.strftime("%H:%M")
        df["departure_hour"] = df["departure_dt"].dt.hour
        df["day_of_week"] = df["departure_dt"].dt.dayofweek  # 0=Mon, 6=Sun

        # 4. Normalizar precio a EUR
        df["price_original"] = df["price"].astype(float)
        df["currency_original"] = df["currency"].str.upper()
        df["price_eur"] = df.apply(self._to_eur, axis=1)

        # 5. Calcular duración formateada
        df["duration_minutes"] = pd.to_numeric(df["duration_minutes"], errors="coerce").fillna(120)
        df["duration_str"] = df["duration_minutes"].apply(self._format_duration)

        # 6. Precio histórico sintético (simula BD histórica)
        #    En producción: JOIN con tabla de precios históricos reales
        df["avg_historical_price"] = df.apply(self._synthetic_historical_price, axis=1)

        # 7. Limpieza: eliminar filas inválidas
        df = df.dropna(subset=["price_eur", "departure_dt"])
        df = df[df["price_eur"] > 0]

        # 8. Deduplicar por flight_number + departure_datetime
        df = df.drop_duplicates(subset=["flight_number", "departure_datetime"])

        # 9. Ordenar por precio ascendente
        df = df.sort_values("price_eur").reset_index(drop=True)

        return df

    @staticmethod
    def _to_eur(row: pd.Series) -> float:
        """Convierte precio a EUR usando tabla de tasas de cambio."""
        currency = str(row["currency_original"]).upper()
        rate = FX_RATES.get(currency, 1.0)
        return round(float(row["price_original"]) * rate, 2)

    @staticmethod
    def _format_duration(minutes: float) -> str:
        """330 → '5h 30m'"""
        if pd.isna(minutes) or minutes <= 0:
            return "N/A"
        h = int(minutes) // 60
        m = int(minutes) % 60
        return f"{h}h {m:02d}m"

    @staticmethod
    def _synthetic_historical_price(row: pd.Series) -> float:
        """
        Genera un precio histórico promedio sintético basado en:
        - Ruta (origen/destino hash)
        - Estacionalidad simulada
        En producción: consulta a DB/cache con datos reales de los últimos 90 días.
        """
        route_hash = abs(hash(f"{row.get('origin','X')}{row.get('destination','Y')}")) % 100
        base = float(row["price_eur"])

        # Simula que el precio actual es ±40% del precio histórico
        np.random.seed(route_hash)
        multiplier = np.random.uniform(1.05, 1.60)  # histórico siempre >= actual en el demo
        return round(base * multiplier, 2)
