"""
🧠 Smart Filter — Mejor relación calidad-precio (no solo precio mínimo)
Combina: precio · duración · escalas · horario → Smart Score 0-100
"""

import pandas as pd
import numpy as np
from typing import Dict


class SmartFilter:
    """
    Sistema de puntuación multi-criterio que va más allá del precio mínimo.
    Usa normalización min-max + pesos configurables por el usuario.
    """

    # Horas de salida "premium" (más cómodas para el viajero)
    PREMIUM_HOURS = range(7, 20)  # 7:00 — 19:59
    NIGHTMARE_HOURS = range(0, 5)  # 0:00 — 4:59 (vuelos nocturnos penalizados)

    def apply(
        self,
        df: pd.DataFrame,
        max_stops: int = 2,
        max_duration_h: int = 24,
        weights: Dict[str, int] = None,
    ) -> pd.DataFrame:
        """
        Aplica los filtros hard y calcula el Smart Score.

        Args:
            df: DataFrame con vuelos procesados
            max_stops: filtro duro de escalas
            max_duration_h: filtro duro de duración máxima
            weights: dict con pesos {price, duration, stops, schedule} (0-10)
        """
        if df.empty:
            return df

        weights = weights or {"price": 7, "duration": 5, "stops": 4, "schedule": 3}

        # ── Filtros Hard ──────────────────────────────────────────────────────
        df = df[df["stops"] <= max_stops].copy()
        max_min = max_duration_h * 60
        df = df[df["duration_minutes"] <= max_min].copy()

        if df.empty:
            return df

        # ── Normalización min-max para cada criterio (0=peor, 1=mejor) ───────
        df["score_price"] = self._normalize_inverse(df["price_eur"])
        df["score_duration"] = self._normalize_inverse(df["duration_minutes"])
        df["score_stops"] = self._normalize_inverse(df["stops"])
        df["score_schedule"] = df["departure_hour"].apply(self._schedule_score)

        # ── Cálculo del Smart Score ponderado (0-100) ─────────────────────────
        total_weight = sum(weights.values()) or 1
        df["smart_score"] = (
            df["score_price"] * weights["price"] +
            df["score_duration"] * weights["duration"] +
            df["score_stops"] * weights["stops"] +
            df["score_schedule"] * weights["schedule"]
        ) / total_weight * 100

        df["smart_score"] = df["smart_score"].round(1).clip(0, 100)

        # Reordenar por Smart Score descendente
        df = df.sort_values("smart_score", ascending=False).reset_index(drop=True)
        return df

    @staticmethod
    def _normalize_inverse(series: pd.Series) -> pd.Series:
        """
        Normalización inversa: valor MÁS BAJO → puntuación MÁS ALTA.
        Ideal para precio, duración, escalas.
        """
        min_val = series.min()
        max_val = series.max()
        if max_val == min_val:
            return pd.Series(1.0, index=series.index)
        return 1 - (series - min_val) / (max_val - min_val)

    def _schedule_score(self, hour: float) -> float:
        """
        Califica el horario de salida:
        - Horas premium (7-19): 0.8 - 1.0
        - Madrugada (0-5): 0.0 - 0.3 (vuelos "zombie")
        """
        if pd.isna(hour):
            return 0.5
        h = int(hour)
        if h in self.NIGHTMARE_HOURS:
            return max(0.0, (h / 5) * 0.3)
        elif h in self.PREMIUM_HOURS:
            # Peak: 8-10 y 16-18 son las mejores horas
            if h in range(8, 11) or h in range(16, 19):
                return 1.0
            return 0.8
        else:  # 20-23
            return 0.5 - (h - 20) * 0.1
