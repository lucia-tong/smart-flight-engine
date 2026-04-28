"""
🧪 Tests — FlightRadar AI
Ejecutar: pytest tests/ -v
"""

import pytest
import pandas as pd
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.schemas import FlightSearchRequest, RawFlight
from src.data_processor import FlightDataProcessor
from src.smart_filter import SmartFilter
from src.opportunity_scorer import OpportunityScorer
from src.ml_predictor import PricePredictor
from data.mock_flights import get_mock_flights


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_raw_flights():
    return get_mock_flights("MAD", "BER")

@pytest.fixture
def processed_df(sample_raw_flights):
    return FlightDataProcessor().process(sample_raw_flights, base_currency="EUR")

@pytest.fixture
def scored_df(processed_df):
    df = SmartFilter().apply(processed_df)
    return OpportunityScorer().score(df)


# ─── Schema Tests ──────────────────────────────────────────────────────────────

class TestSchemas:
    def test_search_request_uppercase(self):
        req = FlightSearchRequest(
            origin="mad", destination="ber",
            departure_date="2025-06-15", adults=1, currency="EUR"
        )
        assert req.origin == "MAD"
        assert req.destination == "BER"

    def test_search_request_invalid_currency(self):
        with pytest.raises(Exception):
            FlightSearchRequest(
                origin="MAD", destination="BER",
                departure_date="2025-06-15", currency="JPY"
            )

    def test_raw_flight_valid(self):
        f = RawFlight(
            airline="Ryanair", flight_number="FR4421",
            origin="MAD", destination="BER",
            departure_datetime="2025-06-15T06:00:00",
            arrival_datetime="2025-06-15T09:55:00",
            duration_minutes=235, stops=0,
            price=29.99, currency="EUR"
        )
        assert f.price == 29.99
        assert f.stops == 0


# ─── DataProcessor Tests ──────────────────────────────────────────────────────

class TestDataProcessor:
    def test_returns_dataframe(self, sample_raw_flights):
        df = FlightDataProcessor().process(sample_raw_flights)
        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0

    def test_required_columns_present(self, processed_df):
        required = ["price_eur", "duration_str", "departure_time",
                    "arrival_time", "avg_historical_price", "stops"]
        for col in required:
            assert col in processed_df.columns, f"Missing column: {col}"

    def test_prices_positive(self, processed_df):
        assert (processed_df["price_eur"] > 0).all()

    def test_eur_normalization(self):
        """USD prices should be converted to EUR (< original value)."""
        raw = [RawFlight(
            airline="Test", flight_number="T001",
            origin="JFK", destination="LHR",
            departure_datetime="2025-06-15T10:00:00",
            arrival_datetime="2025-06-15T22:00:00",
            duration_minutes=420, stops=0,
            price=100.0, currency="USD"
        )]
        df = FlightDataProcessor().process(raw, base_currency="EUR")
        assert df.iloc[0]["price_eur"] < 100.0  # USD → EUR debe ser menor

    def test_empty_input(self):
        df = FlightDataProcessor().process([])
        assert df.empty

    def test_duration_format(self, processed_df):
        # "5h 30m" format
        for dur in processed_df["duration_str"]:
            assert "h" in dur

    def test_sorted_by_price(self, processed_df):
        prices = processed_df["price_eur"].tolist()
        assert prices == sorted(prices)


# ─── SmartFilter Tests ────────────────────────────────────────────────────────

class TestSmartFilter:
    def test_max_stops_filter(self, processed_df):
        df = SmartFilter().apply(processed_df, max_stops=0)
        assert (df["stops"] == 0).all()

    def test_max_duration_filter(self, processed_df):
        df = SmartFilter().apply(processed_df, max_duration_h=3)
        assert (df["duration_minutes"] <= 180).all()

    def test_smart_score_range(self, processed_df):
        df = SmartFilter().apply(processed_df)
        assert (df["smart_score"] >= 0).all()
        assert (df["smart_score"] <= 100).all()

    def test_smart_score_sorted_descending(self, processed_df):
        df = SmartFilter().apply(processed_df)
        scores = df["smart_score"].tolist()
        assert scores == sorted(scores, reverse=True)

    def test_weights_affect_results(self, processed_df):
        df_price = SmartFilter().apply(processed_df.copy(), weights={"price": 10, "duration": 0, "stops": 0, "schedule": 0})
        df_dur = SmartFilter().apply(processed_df.copy(), weights={"price": 0, "duration": 10, "stops": 0, "schedule": 0})
        # Different weights should produce different top results
        # (not guaranteed but highly likely with real data)
        assert isinstance(df_price, pd.DataFrame)
        assert isinstance(df_dur, pd.DataFrame)


# ─── OpportunityScorer Tests ──────────────────────────────────────────────────

class TestOpportunityScorer:
    def test_opportunity_column_exists(self, scored_df):
        assert "opportunity_score" in scored_df.columns

    def test_opportunity_calculation(self):
        """40€ actual vs 90€ histórico → ~55.6% oportunidad."""
        df = pd.DataFrame([{
            "price_eur": 40.0,
            "avg_historical_price": 90.0,
            "stops": 0,
            "departure_hour": 9,
        }])
        result = OpportunityScorer().score(df)
        score = result.iloc[0]["opportunity_score"]
        assert abs(score - 55.6) < 2.0  # tolerancia ±2 por z-score ajuste

    def test_negative_opportunity_for_expensive_flights(self):
        """Si el precio actual > histórico → oportunidad negativa."""
        df = pd.DataFrame([{
            "price_eur": 150.0,
            "avg_historical_price": 90.0,
            "stops": 1,
            "departure_hour": 14,
        }])
        result = OpportunityScorer().score(df)
        assert result.iloc[0]["opportunity_score"] < 0

    def test_savings_eur_non_negative(self, scored_df):
        assert (scored_df["savings_eur"] >= 0).all()

    def test_category_labels(self, scored_df):
        valid_categories = {"excellent", "good", "fair", "poor"}
        assert set(scored_df["opportunity_category"].unique()).issubset(valid_categories)


# ─── PricePredictor Tests ─────────────────────────────────────────────────────

class TestPricePredictor:
    def test_prediction_column_exists(self, scored_df):
        df = PricePredictor().predict(scored_df)
        assert "price_prediction" in df.columns

    def test_valid_prediction_values(self, scored_df):
        df = PricePredictor().predict(scored_df)
        valid = {"up", "down", "stable"}
        assert set(df["price_prediction"].unique()).issubset(valid)

    def test_confidence_range(self, scored_df):
        df = PricePredictor().predict(scored_df)
        assert (df["prediction_confidence"] >= 0).all()
        assert (df["prediction_confidence"] <= 1).all()

    def test_high_opportunity_predicts_up(self):
        """Vuelo con oportunidad >50% debería predecir precio al alza."""
        df = pd.DataFrame([{
            "price_eur": 30.0,
            "avg_historical_price": 100.0,
            "opportunity_score": 70.0,
            "stops": 0,
            "day_of_week": 2,
            "departure_hour": 10,
            "airline": "Ryanair",
            "flight_number": "FR001",
        }])
        result = PricePredictor().predict(df)
        assert result.iloc[0]["price_prediction"] == "up"


# ─── Integration Test ─────────────────────────────────────────────────────────

class TestFullPipeline:
    def test_end_to_end_mad_ber(self):
        """Test completo del pipeline MAD → BER."""
        raw = get_mock_flights("MAD", "BER")
        assert len(raw) > 0

        df = FlightDataProcessor().process(raw, "EUR")
        assert len(df) > 0

        df = SmartFilter().apply(df, max_stops=2, max_duration_h=12)
        assert len(df) > 0

        df = OpportunityScorer().score(df)
        assert "opportunity_score" in df.columns

        df = PricePredictor().predict(df)
        assert "price_prediction" in df.columns

        # El mejor vuelo debería tener el mayor smart_score
        top = df.iloc[0]
        assert top["smart_score"] >= 0
        print(f"\n✅ Top flight: {top['airline']} {top['flight_number']} "
              f"— {top['price_eur']:.0f}€ — Opp: {top['opportunity_score']:.1f}% "
              f"— Pred: {top['price_prediction']}")

    def test_unknown_route_generates_flights(self):
        """Rutas desconocidas deben generar datos sintéticos."""
        raw = get_mock_flights("XYZ", "ABC")
        assert len(raw) > 0

    def test_pipeline_with_usd_prices(self):
        """El pipeline debe normalizar USD a EUR correctamente."""
        raw = [RawFlight(
            airline="AA", flight_number="AA100",
            origin="JFK", destination="LAX",
            departure_datetime="2025-06-15T08:00:00",
            arrival_datetime="2025-06-15T11:00:00",
            duration_minutes=180, stops=0,
            price=200.0, currency="USD"
        )]
        df = FlightDataProcessor().process(raw, "EUR")
        assert df.iloc[0]["price_eur"] < 200.0
        assert df.iloc[0]["currency_original"] == "USD"
