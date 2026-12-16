# WeatherGPT Exhibition Guide

## 1. Project Introduction

WeatherGPT is an AI-powered conversational weather intelligence platform for India. It combines real weather data, a professional React dashboard, a grounded weather assistant, AQI and risk indicators, location search, alerts, saved places, authentication, and user-specific persistence.

## 2. Problem Statement

Weather information is often fragmented across raw forecasts, maps, warnings, and technical terminology. Citizens need clear answers in Indian languages, practical recommendations, and an understandable explanation of where the weather information came from.

## 3. Proposed Solution

WeatherGPT provides one interface for:

- Current weather and 7-day forecast
- Hourly forecast and 5-day temperature chart
- Natural-language weather questions
- Tomorrow/weekend forecast-grounded answers
- Air quality and estimated weather risks
- Interactive Leaflet map
- Official warning status
- English, Hindi, and Hinglish UI/answers
- Secure signup/login
- Saved locations, preferences, and chat history

## 4. Main Features

- PIN-code, city, and GPS location resolution
- Current conditions: temperature, feels-like, humidity, wind, pressure, visibility, sunrise/sunset
- Hourly and daily forecasts
- AI assistant with explainability and source basis
- AQI with US AQI, PM2.5, PM10, and health guidance
- Rain, heat, cold, thunderstorm, wind, and visibility risk indicators
- Leaflet map with selected-city and current-device markers
- Honest official-warning status
- Authentication with bcrypt password hashing and JWT
- User-isolated saved locations, conversations, messages, and preferences

## 5. Technology Stack

- Backend: Python, FastAPI, Pydantic, HTTPX
- Database: SQLAlchemy 2.0, Alembic, PostgreSQL; SQLite local fallback
- Authentication: bcrypt, python-jose JWT
- Weather: Open-Meteo forecast and air-quality APIs
- Location: India Post PIN-code dataset and Open-Meteo geocoder
- Frontend: React, TypeScript, Vite, Tailwind CSS
- Map: Leaflet / React Leaflet
- Charts: Recharts
- Mobile: Flutter scaffold (secondary priority)

## 6. System Architecture

```text
React Web App
  -> FastAPI /api/v1
     -> Location Engine / India Post PIN data
     -> Open-Meteo Forecast + Air Quality
     -> WeatherGPT Assistant
     -> Risk Engine
     -> SQLAlchemy / PostgreSQL
     -> JWT Authentication
```

## 7. Database Design

The database contains:

- `users`
- `user_preferences`
- `saved_locations`
- `conversations`
- `messages`
- `notifications`
- `weather_cache`
- `user_sessions`

All user-owned records are isolated by authenticated `user_id`. PostgreSQL is the permanent database. SQLite is only a temporary local fallback.

## 8. AI Integration

The assistant:

1. Classifies the weather intent.
2. Resolves a location from request fields, query text, or session context.
3. Fetches current and forecast weather.
4. Selects tomorrow/weekend data when requested.
5. Runs rule-based risk/advisory logic.
6. Uses optional Gemini/OpenAI if configured.
7. Falls back to a deterministic local response.
8. Returns source/basis and explainability details.

The assistant never invents weather values. If provider data is unavailable, it reports an error or unavailable status.

## 9. Weather Data Sources

- Open-Meteo forecast data
- Open-Meteo air-quality API (Copernicus CAMS model)
- India Post PIN-code CSV
- Open-Meteo geocoding
- Official warnings only when a verified source is configured

No fake government warnings are generated.

## 10. How to Run

From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt

Set-Location backend
python -m uvicorn app.main:app --reload --port 8000
```

In another terminal:

```powershell
Set-Location web
npm install
npm run dev
```

Open:

- Web: http://localhost:3000
- API docs: http://localhost:8000/docs

For PostgreSQL, set `DATABASE_URL` in `.env` to a PostgreSQL URL and run:

```powershell
Set-Location backend
alembic upgrade head
```

Set a strong `JWT_SECRET_KEY` in `.env`.

## 11. Demonstration Workflow

1. Open WeatherGPT.
2. Create an account or login.
3. Search `Indore` or `452001`.
4. Show current temperature, humidity, wind, pressure, visibility, sunrise/sunset.
5. Show the 24-hour timeline and 5-day temperature chart.
6. Ask: `Will it rain tomorrow, and should I carry an umbrella?`
7. Show the forecast-grounded answer and "Why?" explainability.
8. Show AQI and risk indicators.
9. Open the GIS map and locate the selected city/current device location.
10. Show the honest alert/warning status.
11. Save a city.
12. Open conversation history and reopen a previous conversation.

## 12. Known Limitations

- The official IMD CAP/RSS feed is configured and live-verified. It currently reports no active alerts.
- Gemini/OpenAI credentials are optional and must be configured separately.
- PostgreSQL 17 is installed, migrated to revision `0002_auth_password_hash`, and live-verified.
- The map uses base map tiles only; unsupported live radar/weather overlays are not claimed.
- Flutter SDK is installed in the session workspace and `flutter analyze --no-fatal-infos` completed with no errors or warnings.
- Android SDK 36 and build tools are installed; a debug APK was built successfully.
- Visual Studio is not installed, so native Windows desktop build is unavailable.
- Gemini live API call was not executed because no Gemini API key is configured.
- Some non-English translation is a limited offline fallback rather than full professional translation.

## 13. Future Scope

- Verified official IMD/CAP warning integration
- Full LangGraph-style tool orchestration
- Advanced vector RAG citations
- Production PostgreSQL deployment
- Native Flutter API integration and build verification
- More weather overlays where a supported provider is available
