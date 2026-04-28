"""
✈️ FlightRadar AI — Plataforma de Búsqueda Inteligente de Vuelos
"""

import streamlit as st
import pandas as pd
import json
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

from src.api_client import AmadeusClient, TequilaClient
from src.data_processor import FlightDataProcessor
from src.smart_filter import SmartFilter
from src.opportunity_scorer import OpportunityScorer
from src.ml_predictor import PricePredictor
from src.schemas import FlightSearchRequest, ProcessedFlight

load_dotenv()

# ─── Page Config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="FlightRadar AI",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS Styling ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Space Grotesk', sans-serif;
}

.main { background: #0a0e1a; }

.stApp {
    background: linear-gradient(135deg, #0a0e1a 0%, #0d1b2e 50%, #0a1628 100%);
    color: #e2e8f0;
}

/* Hero header */
.hero-header {
    text-align: center;
    padding: 2rem 0 1rem;
}
.hero-title {
    font-size: 3rem;
    font-weight: 700;
    background: linear-gradient(135deg, #38bdf8, #818cf8, #a78bfa);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    letter-spacing: -2px;
}
.hero-sub {
    color: #64748b;
    font-size: 1.1rem;
    margin-top: 0.5rem;
}

/* Flight cards */
.flight-card {
    background: rgba(15, 23, 42, 0.8);
    border: 1px solid rgba(56, 189, 248, 0.15);
    border-radius: 16px;
    padding: 1.5rem;
    margin: 0.75rem 0;
    backdrop-filter: blur(10px);
    transition: all 0.3s ease;
    position: relative;
    overflow: hidden;
}
.flight-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: linear-gradient(90deg, transparent, #38bdf8, transparent);
    opacity: 0.5;
}
.flight-card:hover {
    border-color: rgba(56, 189, 248, 0.4);
    transform: translateY(-2px);
    box-shadow: 0 8px 32px rgba(56, 189, 248, 0.1);
}

/* Opportunity badge */
.opp-badge-excellent {
    background: linear-gradient(135deg, #10b981, #059669);
    color: white;
    padding: 6px 14px;
    border-radius: 20px;
    font-weight: 700;
    font-size: 0.85rem;
    display: inline-block;
    animation: pulse-green 2s infinite;
}
.opp-badge-good {
    background: linear-gradient(135deg, #3b82f6, #2563eb);
    color: white;
    padding: 6px 14px;
    border-radius: 20px;
    font-weight: 700;
    font-size: 0.85rem;
    display: inline-block;
}
.opp-badge-fair {
    background: linear-gradient(135deg, #f59e0b, #d97706);
    color: #0a0e1a;
    padding: 6px 14px;
    border-radius: 20px;
    font-weight: 700;
    font-size: 0.85rem;
    display: inline-block;
}
.opp-badge-poor {
    background: rgba(100, 116, 139, 0.3);
    color: #94a3b8;
    padding: 6px 14px;
    border-radius: 20px;
    font-weight: 600;
    font-size: 0.85rem;
    display: inline-block;
}

@keyframes pulse-green {
    0%, 100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.4); }
    50% { box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
}

/* Price display */
.price-main {
    font-family: 'JetBrains Mono', monospace;
    font-size: 2rem;
    font-weight: 700;
    color: #38bdf8;
}
.price-avg {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    color: #64748b;
    text-decoration: line-through;
}

/* Prediction pill */
.pred-up {
    background: rgba(239, 68, 68, 0.15);
    color: #f87171;
    border: 1px solid rgba(239, 68, 68, 0.3);
    padding: 4px 10px;
    border-radius: 12px;
    font-size: 0.78rem;
    font-weight: 600;
}
.pred-down {
    background: rgba(16, 185, 129, 0.15);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.3);
    padding: 4px 10px;
    border-radius: 12px;
    font-size: 0.78rem;
    font-weight: 600;
}
.pred-stable {
    background: rgba(148, 163, 184, 0.15);
    color: #94a3b8;
    border: 1px solid rgba(148, 163, 184, 0.2);
    padding: 4px 10px;
    border-radius: 12px;
    font-size: 0.78rem;
    font-weight: 600;
}

/* Metric cards */
.metric-card {
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid rgba(56, 189, 248, 0.1);
    border-radius: 12px;
    padding: 1rem 1.5rem;
    text-align: center;
}
.metric-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.8rem;
    font-weight: 700;
    color: #38bdf8;
}
.metric-label {
    font-size: 0.75rem;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 1px;
}

/* Stops indicator */
.stops-direct { color: #10b981; font-weight: 600; font-size: 0.8rem; }
.stops-one { color: #f59e0b; font-weight: 600; font-size: 0.8rem; }
.stops-multi { color: #ef4444; font-weight: 600; font-size: 0.8rem; }

/* Sidebar */
[data-testid="stSidebar"] {
    background: rgba(10, 14, 26, 0.95);
    border-right: 1px solid rgba(56, 189, 248, 0.1);
}

/* Buttons */
.stButton > button {
    background: linear-gradient(135deg, #38bdf8, #818cf8);
    color: #0a0e1a;
    border: none;
    border-radius: 10px;
    font-weight: 700;
    font-size: 1rem;
    padding: 0.6rem 2rem;
    width: 100%;
    transition: all 0.3s;
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(56, 189, 248, 0.3);
}

/* Score bar */
.score-bar-container {
    background: rgba(15, 23, 42, 0.5);
    border-radius: 6px;
    height: 8px;
    overflow: hidden;
    margin-top: 4px;
}
.score-bar-fill {
    height: 100%;
    border-radius: 6px;
    transition: width 0.5s ease;
}

/* Divider */
hr { border-color: rgba(56, 189, 248, 0.1); }

/* Selectbox, inputs */
.stSelectbox label, .stDateInput label, .stTextInput label {
    color: #94a3b8 !important;
    font-size: 0.85rem !important;
    font-weight: 500 !important;
}
</style>
""", unsafe_allow_html=True)


# ─── Initialize Services ──────────────────────────────────────────────────────
@st.cache_resource
def get_services():
    processor = FlightDataProcessor()
    smart_filter = SmartFilter()
    scorer = OpportunityScorer()
    predictor = PricePredictor()
    return processor, smart_filter, scorer, predictor


processor, smart_filter, scorer, predictor = get_services()


# ─── Header ───────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero-header">
    <div class="hero-title">✈ FlightRadar AI</div>
    <div class="hero-sub">Búsqueda inteligente · Puntuación de Oportunidad · Predicción de precios</div>
</div>
""", unsafe_allow_html=True)

st.markdown("---")

# ─── Sidebar — Search Form ────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🔍 Búsqueda de vuelos")

    api_source = st.selectbox("Fuente de datos", ["Demo (mock data)", "Amadeus API", "Tequila (Kiwi) API"])

    col_a, col_b = st.columns(2)
    with col_a:
        origin = st.text_input("Origen (IATA)", value="MAD", max_chars=3).upper()
    with col_b:
        destination = st.text_input("Destino (IATA)", value="BER", max_chars=3).upper()

    travel_date = st.date_input("Fecha de salida", value=datetime.now() + timedelta(days=30))
    return_date = st.date_input("Fecha de vuelta (opcional)", value=None)

    col_c, col_d = st.columns(2)
    with col_c:
        adults = st.number_input("Adultos", min_value=1, max_value=9, value=1)
    with col_d:
        currency = st.selectbox("Moneda", ["EUR", "USD", "GBP"])

    st.markdown("### ⚙️ Smart Filter")
    max_stops = st.select_slider("Escalas máx.", options=[0, 1, 2], value=2)
    max_duration_h = st.slider("Duración máxima (h)", 2, 24, 12)
    weight_price = st.slider("Peso: Precio", 0, 10, 7)
    weight_duration = st.slider("Peso: Duración", 0, 10, 5)
    weight_stops = st.slider("Peso: Escalas", 0, 10, 4)
    weight_schedule = st.slider("Peso: Horario", 0, 10, 3)

    search_btn = st.button("🚀 Buscar vuelos", use_container_width=True)

# ─── Main Logic ───────────────────────────────────────────────────────────────
if search_btn or "flights_df" in st.session_state:

    if search_btn:
        with st.spinner("Buscando vuelos y calculando oportunidades..."):
            # Build request schema
            req = FlightSearchRequest(
                origin=origin,
                destination=destination,
                departure_date=travel_date.strftime("%Y-%m-%d"),
                return_date=return_date.strftime("%Y-%m-%d") if return_date else None,
                adults=adults,
                currency=currency,
                max_stops=max_stops,
            )

            # Fetch data
            if api_source == "Amadeus API":
                client = AmadeusClient(
                    api_key=os.getenv("AMADEUS_API_KEY"),
                    api_secret=os.getenv("AMADEUS_API_SECRET"),
                )
                raw_flights = client.search_flights(req)
            elif api_source == "Tequila (Kiwi) API":
                client = TequilaClient(api_key=os.getenv("TEQUILA_API_KEY"))
                raw_flights = client.search_flights(req)
            else:
                # Load mock demo data
                from data.mock_flights import get_mock_flights
                raw_flights = get_mock_flights(origin, destination)

            # Process & normalize
            flights_df = processor.process(raw_flights, base_currency=currency)

            # Smart Filter scoring
            weights = {
                "price": weight_price,
                "duration": weight_duration,
                "stops": weight_stops,
                "schedule": weight_schedule,
            }
            flights_df = smart_filter.apply(flights_df, max_stops=max_stops,
                                             max_duration_h=max_duration_h, weights=weights)

            # Opportunity Score
            flights_df = scorer.score(flights_df)

            # ML Price Prediction
            flights_df = predictor.predict(flights_df)

            st.session_state["flights_df"] = flights_df
            st.session_state["origin"] = origin
            st.session_state["destination"] = destination

    df = st.session_state["flights_df"]
    orig = st.session_state.get("origin", origin)
    dest = st.session_state.get("destination", destination)

    # ─── Summary Metrics ──────────────────────────────────────────────────────
    best = df.iloc[0] if len(df) > 0 else None

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{len(df)}</div>
            <div class="metric-label">Vuelos encontrados</div>
        </div>""", unsafe_allow_html=True)
    with col2:
        min_price = df["price_eur"].min() if len(df) > 0 else 0
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{min_price:.0f}€</div>
            <div class="metric-label">Precio mínimo</div>
        </div>""", unsafe_allow_html=True)
    with col3:
        avg_opp = df["opportunity_score"].mean() if len(df) > 0 else 0
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{avg_opp:.0f}%</div>
            <div class="metric-label">Oportunidad media</div>
        </div>""", unsafe_allow_html=True)
    with col4:
        direct_count = len(df[df["stops"] == 0])
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{direct_count}</div>
            <div class="metric-label">Vuelos directos</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("---")

    # ─── Tabs: Tarjetas / Tabla / Análisis ────────────────────────────────────
    tab1, tab2, tab3 = st.tabs(["✈️ Resultados", "📊 Tabla comparativa", "🤖 Análisis ML"])

    with tab1:
        st.markdown(f"### Vuelos {orig} → {dest} · {len(df)} resultados")

        for _, row in df.head(10).iterrows():
            opp = row["opportunity_score"]
            if opp >= 40:
                badge_cls = "opp-badge-excellent"
                badge_text = f"🔥 Oportunidad {opp:.0f}%"
            elif opp >= 20:
                badge_cls = "opp-badge-good"
                badge_text = f"✅ Buena oferta {opp:.0f}%"
            elif opp >= 0:
                badge_cls = "opp-badge-fair"
                badge_text = f"⚡ OK {opp:.0f}%"
            else:
                badge_cls = "opp-badge-poor"
                badge_text = f"💤 Caro {opp:.0f}%"

            stops_val = int(row["stops"])
            if stops_val == 0:
                stops_html = '<span class="stops-direct">✦ Directo</span>'
            elif stops_val == 1:
                stops_html = '<span class="stops-one">● 1 escala</span>'
            else:
                stops_html = f'<span class="stops-multi">● {stops_val} escalas</span>'

            pred = row.get("price_prediction", "stable")
            if pred == "up":
                pred_html = '<span class="pred-up">↑ Precio subirá</span>'
            elif pred == "down":
                pred_html = '<span class="pred-down">↓ Precio bajará</span>'
            else:
                pred_html = '<span class="pred-stable">→ Estable</span>'

            avg_p = row.get("avg_historical_price", row["price_eur"] * 1.3)
            smart_score = row.get("smart_score", 50)
            bar_color = "#10b981" if opp >= 40 else "#3b82f6" if opp >= 20 else "#f59e0b"

            st.markdown(f"""
            <div class="flight-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:1rem;">
                    <div>
                        <div style="font-size:1.4rem; font-weight:700; color:#e2e8f0; letter-spacing:-0.5px;">
                            {row['airline']} · {row['flight_number']}
                        </div>
                        <div style="color:#64748b; margin-top:4px; font-size:0.9rem;">
                            {row['departure_time']} → {row['arrival_time']} &nbsp;·&nbsp; {row['duration_str']} &nbsp;·&nbsp; {stops_html}
                        </div>
                        <div style="margin-top:10px; display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
                            <span class="{badge_cls}">{badge_text}</span>
                            {pred_html}
                        </div>
                    </div>
                    <div style="text-align:right;">
                        <div class="price-main">{row['price_eur']:.0f}€</div>
                        <div class="price-avg">Histórico: {avg_p:.0f}€</div>
                    </div>
                </div>
                <div style="margin-top:12px;">
                    <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                        <span style="font-size:0.75rem; color:#64748b;">Puntuación inteligente</span>
                        <span style="font-size:0.75rem; color:#94a3b8; font-family:'JetBrains Mono',monospace;">{smart_score:.0f}/100</span>
                    </div>
                    <div class="score-bar-container">
                        <div class="score-bar-fill" style="width:{smart_score}%; background: linear-gradient(90deg, {bar_color}, {bar_color}88);"></div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

    with tab2:
        display_cols = ["airline", "flight_number", "departure_time", "arrival_time",
                        "duration_str", "stops", "price_eur", "opportunity_score",
                        "smart_score", "price_prediction"]
        display_cols = [c for c in display_cols if c in df.columns]
        st.dataframe(
            df[display_cols].rename(columns={
                "airline": "Aerolínea", "flight_number": "Vuelo",
                "departure_time": "Salida", "arrival_time": "Llegada",
                "duration_str": "Duración", "stops": "Escalas",
                "price_eur": "Precio (€)", "opportunity_score": "Oportunidad %",
                "smart_score": "Score Smart", "price_prediction": "Predicción",
            }),
            use_container_width=True,
            hide_index=True,
        )

        # Price distribution chart
        st.markdown("#### 📈 Distribución de precios")
        chart_df = df[["price_eur", "opportunity_score"]].copy()
        chart_df.columns = ["Precio (€)", "Oportunidad (%)"]
        st.scatter_chart(chart_df, x="Precio (€)", y="Oportunidad (%)")

    with tab3:
        st.markdown("### 🤖 Análisis de Machine Learning")
        st.markdown("""
        El modelo **PricePredictor** usa un pipeline de features para estimar la tendencia de precios
        en los próximos 7 días para cada ruta. Basado en:
        - Historial sintético de precios de la ruta
        - Día de la semana / antelación de compra
        - Estacionalidad y demanda estimada
        - Z-score del precio actual vs. media histórica
        """)

        if len(df) > 0:
            pred_summary = df["price_prediction"].value_counts()
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                n_up = pred_summary.get("up", 0)
                st.metric("↑ Subirán", f"{n_up} vuelos", delta="Compra pronto")
            with col_b:
                n_down = pred_summary.get("down", 0)
                st.metric("↓ Bajarán", f"{n_down} vuelos", delta="Espera un poco")
            with col_c:
                n_stable = pred_summary.get("stable", 0)
                st.metric("→ Estables", f"{n_stable} vuelos")

            # Best opportunity ranked
            st.markdown("#### 🏆 Top 5 Oportunidades de la búsqueda")
            top5 = df.nlargest(5, "opportunity_score")[
                ["airline", "flight_number", "price_eur", "opportunity_score", "price_prediction"]
            ].copy()
            top5.columns = ["Aerolínea", "Vuelo", "Precio €", "Oportunidad %", "Predicción ML"]
            st.dataframe(top5, use_container_width=True, hide_index=True)

else:
    # Landing state
    st.markdown("""
    <div style="text-align:center; padding:4rem 2rem; color:#334155;">
        <div style="font-size:5rem; margin-bottom:1rem;">✈️</div>
        <div style="font-size:1.5rem; font-weight:600; color:#475569;">Introduce tu búsqueda en el panel izquierdo</div>
        <div style="font-size:1rem; margin-top:0.5rem; color:#334155;">
            Usa <strong style="color:#38bdf8">Demo (mock data)</strong> para probar sin API keys
        </div>
    </div>
    """, unsafe_allow_html=True)

# ─── Footer ───────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("""
<div style="text-align:center; color:#334155; font-size:0.8rem; padding:1rem 0;">
    FlightRadar AI · Built with Streamlit · Data Science meets UX ·
    <a href="https://github.com" style="color:#38bdf8; text-decoration:none;">GitHub</a>
</div>
""", unsafe_allow_html=True)
