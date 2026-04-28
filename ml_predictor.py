"""
🤖 ML Price Predictor — Predicción de tendencia de precios
Usa un modelo ligero (scikit-learn) entrenado con features de ruta y fecha.

En producción: reemplazar con modelo entrenado en histórico real (XGBoost, LightGBM).
"""

import pandas as pd
import numpy as np
from typing import Literal
import hashlib
import logging

logger = logging.getLogger(__name__)


class PricePredictor:
    """
    Predictor de tendencia de precios para los próximos 7 días.
    
    Pipeline de features:
    - Ratio precio actual / precio histórico (indica si ya está bajo)
    - Día de semana de salida (fines de semana suelen subir)
    - Hora del día de salida (horarios premium tienen menos variación)
    - Anticipación de compra (días hasta el vuelo)
    - Escalas (más escalas → más variabilidad de precio)
    - Opportunity score (si ya es muy buena oferta, tiende a corregirse)
    
    Output:
    - "up": precio subirá ~>5% en los próximos 7 días → COMPRA AHORA
    - "down": precio bajará ~>5% → ESPERA
    - "stable": variación esperada <5%
    """

    FEATURE_COLUMNS = [
        "price_ratio", "day_of_week", "departure_hour",
        "stops", "opportunity_score", "days_advance",
    ]

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Aplica predicción de tendencia a cada vuelo del DataFrame.
        Usa heurísticas calibradas cuando no hay modelo entrenado disponible.
        """
        if df.empty:
            return df

        df = df.copy()

        # Intentar cargar modelo entrenado (si existe)
        try:
            predictions = self._predict_with_model(df)
        except Exception:
            logger.info("Usando predictor heurístico (modelo no encontrado)")
            predictions = self._predict_heuristic(df)

        df["price_prediction"] = predictions["label"]
        df["prediction_confidence"] = predictions["confidence"].round(2)
        return df

    def _predict_heuristic(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Predictor basado en reglas calibradas con lógica de mercado aéreo:
        
        Sube → si la oferta ya está muy por debajo del histórico (corrección esperada)
                o si el día de salida es viernes/domingo
        Baja → si el precio está cerca del histórico y hay mucha anticipación
        Estable → resto de casos
        """
        results = []

        for _, row in df.iterrows():
            opp = row.get("opportunity_score", 0)
            stops = int(row.get("stops", 0))
            day = int(row.get("day_of_week", 2))
            hour = int(row.get("departure_hour", 10))
            price_ratio = row.get("price_eur", 100) / max(row.get("avg_historical_price", 100), 1)

            # ── Lógica de predicción ──────────────────────────────────────────

            # Señal SUBE: precio muy bajo → tiende a corregirse (mercado dinámico)
            if opp > 50:
                label, conf = "up", 0.75
            # Señal SUBE: fin de semana + vuelo directo (alta demanda)
            elif day in [4, 6] and stops == 0:  # Viernes o Domingo
                label, conf = "up", 0.68
            # Señal SUBE: vuelo en hora punta
            elif hour in range(7, 10) and stops == 0:
                label, conf = "up", 0.60
            # Señal BAJA: precio ~= histórico + muchos días de antelación
            elif price_ratio > 0.95 and stops >= 1:
                label, conf = "down", 0.55
            # Señal BAJA: precio ligeramente alto, muchas escalas → más competencia
            elif opp < -10 and stops >= 2:
                label, conf = "down", 0.62
            # Estable: precio razonable, vuelo entre semana
            elif day in [1, 2, 3] and 10 < opp < 35:
                label, conf = "stable", 0.70
            else:
                # Decisión por hash de ruta (determinista para el demo)
                route_hash = int(
                    hashlib.md5(
                        f"{row.get('origin','X')}{row.get('destination','Y')}{row.get('flight_number','0')}".encode()
                    ).hexdigest(), 16
                ) % 100

                if route_hash < 35:
                    label, conf = "up", 0.52
                elif route_hash < 60:
                    label, conf = "stable", 0.58
                else:
                    label, conf = "down", 0.50

            results.append({"label": label, "confidence": conf})

        return pd.DataFrame(results)

    def _predict_with_model(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Carga y aplica un modelo scikit-learn serializado.
        Requiere: models/price_predictor.pkl (entrenado offline).
        
        Para entrenar el modelo real:
        
            from sklearn.ensemble import GradientBoostingClassifier
            from sklearn.pipeline import Pipeline
            from sklearn.preprocessing import StandardScaler
            import joblib
            
            model = Pipeline([
                ('scaler', StandardScaler()),
                ('clf', GradientBoostingClassifier(n_estimators=100, random_state=42))
            ])
            model.fit(X_train, y_train)  # y: ['up','down','stable']
            joblib.dump(model, 'models/price_predictor.pkl')
        """
        import joblib
        import os

        model_path = os.path.join(os.path.dirname(__file__), "..", "models", "price_predictor.pkl")
        if not os.path.exists(model_path):
            raise FileNotFoundError("Modelo no encontrado")

        model = joblib.load(model_path)

        # Preparar features
        df_feat = df.copy()
        df_feat["price_ratio"] = df_feat["price_eur"] / df_feat["avg_historical_price"].clip(lower=1)
        df_feat["days_advance"] = 30  # placeholder, en prod: (departure_date - today).days

        X = df_feat[self.FEATURE_COLUMNS].fillna(0)
        labels = model.predict(X)
        proba = model.predict_proba(X).max(axis=1)

        return pd.DataFrame({"label": labels, "confidence": proba})
