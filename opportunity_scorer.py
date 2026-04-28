"""
💡 Opportunity Scorer — El corazón del sistema
Calcula la "Puntuación de Oportunidad" comparando precio actual vs. histórico.

Ejemplo: Vuelo BER a 40€, histórico 90€ → Oportunidad = ((90-40)/90)*100 = 55.6%
"""

import pandas as pd
import numpy as np
from scipy import stats


class OpportunityScorer:
    """
    Calcula cuánto más barato está un vuelo respecto a su precio histórico.
    Usa z-score para detectar anomalías de precio (chollo extremo vs. precio normal).
    """

    # Umbrales de categorización
    EXCELLENT_THRESHOLD = 35   # >35% más barato que histórico → 🔥 Oportunidad
    GOOD_THRESHOLD = 15        # 15-35% más barato → ✅ Buena oferta
    FAIR_THRESHOLD = 0         # 0-15% más barato → ⚡ OK
    # <0% → más caro que histórico → 💤 Caro

    def score(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcula opportunity_score para cada vuelo.

        opportunity_score = ((avg_historical - current) / avg_historical) * 100

        Valores positivos: más barato que histórico (oportunidad)
        Valores negativos: más caro que histórico
        """
        if df.empty:
            return df

        df = df.copy()

        # ── Core: Opportunity Score ────────────────────────────────────────────
        df["opportunity_score"] = (
            (df["avg_historical_price"] - df["price_eur"]) / df["avg_historical_price"] * 100
        ).round(1)

        # ── Z-score dentro del conjunto de búsqueda ────────────────────────────
        # Detecta si el precio es estadísticamente anómalo (muy bueno o muy malo)
        if len(df) >= 3:
            z_scores = stats.zscore(df["price_eur"])
            df["price_zscore"] = z_scores.round(2)
            # Ajuste adicional: si el z-score es muy negativo (precio muy bajo vs
            # competidores), bonificar la puntuación de oportunidad
            df["opportunity_score"] = df.apply(
                lambda row: self._apply_zscore_bonus(
                    row["opportunity_score"], row["price_zscore"]
                ),
                axis=1,
            ).round(1)
        else:
            df["price_zscore"] = 0.0

        # ── Categoría textual ──────────────────────────────────────────────────
        df["opportunity_category"] = df["opportunity_score"].apply(self._categorize)

        # ── Savings Amount ─────────────────────────────────────────────────────
        df["savings_eur"] = (df["avg_historical_price"] - df["price_eur"]).clip(lower=0).round(2)

        return df

    @staticmethod
    def _apply_zscore_bonus(opp_score: float, z_score: float) -> float:
        """
        Si el precio es estadísticamente más bajo que los competidores,
        añade un bonus de hasta 10 puntos extra.
        """
        if z_score < -1.5:  # Muy barato vs competidores
            bonus = min(10, abs(z_score) * 4)
            return opp_score + bonus
        elif z_score > 1.5:  # Muy caro vs competidores
            penalty = min(10, z_score * 3)
            return opp_score - penalty
        return opp_score

    def _categorize(self, score: float) -> str:
        if score >= self.EXCELLENT_THRESHOLD:
            return "excellent"
        elif score >= self.GOOD_THRESHOLD:
            return "good"
        elif score >= self.FAIR_THRESHOLD:
            return "fair"
        else:
            return "poor"
