---
title: FlightRadar AI
emoji: ✈️
colorFrom: blue
colorTo: purple
sdk: streamlit
sdk_version: 1.35.0
app_file: app.py
pinned: false
license: mit
---

# ✈️ FlightRadar AI

Plataforma inteligente de búsqueda de vuelos baratos con **Puntuación de Oportunidad AI**.

## 🚀 Features

| Feature | Descripción |
|---------|------------|
| 🔍 Multi-API | Amadeus · Tequila (Kiwi) · Mock demo |
| 💡 Opportunity Score | % de ahorro vs. precio histórico |
| 🧠 Smart Filter | Score multi-criterio (precio+duración+horario+escalas) |
| 🤖 ML Predictor | Predicción de tendencia de precios (↑↓→) |
| 💶 FX Normalizer | Normalización automática a EUR |

## 🛠️ Setup Local

```bash
git clone https://github.com/tu-usuario/flightradar-ai
cd flightradar-ai
cp .env.example .env    # Edita con tus API keys
pip install -r requirements.txt
streamlit run app.py
```

## 🐳 Docker

```bash
docker build -t flightradar-ai .
docker run -p 7860:7860 --env-file .env flightradar-ai
```

## 🔑 API Keys (gratuitas)

- **Amadeus**: https://developers.amadeus.com (plan test incluido)
- **Tequila/Kiwi**: https://tequila.kiwi.com (registro gratuito)
- **Demo**: Usa la opción "Demo (mock data)" sin ninguna key

## 🌍 Deploy en Hugging Face Spaces

1. Fork este repositorio en HF Spaces
2. Ve a **Settings > Repository secrets** y añade:
   - `AMADEUS_API_KEY`
   - `AMADEUS_API_SECRET`
   - `TEQUILA_API_KEY`
3. El deploy se activa automáticamente

## 📐 Arquitectura

```
Usuario (Streamlit UI)
    ↓
FlightSearchRequest (Pydantic)
    ↓
API Client (Amadeus/Tequila/Mock)
    ↓ raw JSON
DataProcessor (Pandas)
    ↓ DataFrame normalizado EUR
SmartFilter (Multi-criteria scoring)
    ↓
OpportunityScorer (vs. historical price)
    ↓
PricePredictor (ML heuristic/model)
    ↓
Streamlit Cards + Metrics + Charts
```
