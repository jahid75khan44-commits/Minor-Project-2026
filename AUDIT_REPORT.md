# WeatherGPT — Complete Project Audit Report (Phase Zero)

**Audit Date:** 2026-12-14
**Workspace:** `d:\weathergpt-main`
**Scope:** Full inspection of Backend (FastAPI/Python), Frontend (React/TypeScript/Vite + legacy Reflex folder), AI/NLP/RAG/Risk Engine, Data & Persistence, Mobile (Flutter/Dart), Testing, Security, and Deployment readiness.

---

## 1. Executive Summary

WeatherGPT is a multi-platform weather intelligence project for India consisting of:
1. **Backend (`backend/`)**: FastAPI REST API integrating Open-Meteo forecasts, an India Post PIN-code CSV (`data/pincode/pincode.csv`, 165,627 rows), a stubbed IMD warning adapter, a keyword-based intent classifier, a static-list RAG lookup, a rule-based risk engine, and an optional Gemini/OpenAI HTTP LLM adapter with a template fallback.
2. **Web Frontend (`web/`)**: React 18 + TypeScript + Vite + Tailwind CSS + Leaflet + Recharts SPA (`web/src/`), plus a leftover unused Python Reflex app (`web/weathergpt_app/`, `web/rxconfig.py`, `web/requirements.txt`, `web/reflex.lock/`).
3. **Mobile App (`mobile/`)**: Flutter (Dart) Android/iOS/Desktop scaffold with `http`, `flutter_map`, and `latlong2`, containing a mix of API-wired screens and hardcoded mock screens.
4. **Data (`data/`)**: `data/pincode/pincode.csv` (India Post directory). No relational database (PostgreSQL/SQLite) or vector database (FAISS/Chroma) exists.

**Overall Assessment:** While the UI layout and core FastAPI + Open-Meteo + PIN-code skeleton are well structured, the application currently has **blocking import errors in the backend**, **widespread hardcoded/fabricated weather, alert, climate, and NWP model data across backend, web, and mobile**, **silently defaulted Kolkata fallbacks**, **no real LangGraph agent, multi-turn memory, or vector RAG**, **no persistent database**, and **missing dependencies/runtime tooling in the local sandbox**.

---

## 2. Detailed Area-by-Area Audit

### 2.1 Backend (`backend/`)

| Component | File(s) | Status | Observations |
|---|---|---|---|
| **Entrypoint** | `backend/app/main.py` | Broken (Import mismatch) | Imports `from app.core.config import settings`, `from app.location.pincode_service import ...`, `from app.api.router import api_router`. However, `router.py` and every module under `api/v1/`, `services/`, `ai/`, `alerts/`, `location/`, `providers/`, `language/`, `schemas/` import `from backend.app...`. Running `PYTHONPATH=backend uvicorn app.main:app` as documented in `README.md` will fail with `ModuleNotFoundError: No module named 'backend'` unless the repo root is also on `PYTHONPATH`. |
| **Config** | `backend/app/core/config.py` | Working (Incomplete) | Uses `pydantic_settings.BaseSettings` reading `.env`. Missing DB URL, Redis/cache TTL, LangGraph/LLM timeout config, AQI/map provider settings, and rate-limit settings. |
| **Weather API** | `backend/app/api/v1/weather.py`, `backend/app/services/weather_service.py` | Buggy / Incomplete | 1. `/weather/pincode/{pin}` passes `location_query=pin` to `get_current_weather(location_query=..., lat=..., lon=...)` — parameter name in `weather_service.get_current_weather` is `location_query`, which matches, though `/current` calls it positionally. 2. `get_forecast()` resolves location twice and calls `open_meteo.get_current_weather` redundantly after already fetching `open_meteo.get_forecast` (which already includes `current`). 3. `weather_service.py` hardcodes `uv_index_max=7.5` instead of reading `daily_raw["uv_index_max"][i]`, and hardcodes `weather_desc="Hourly forecast"` / `"Daily forecast"` instead of mapping `WMO_CODE_MAP`. 4. Visibility is never requested from Open-Meteo (`visibility` not in `current` params), so `WeatherNormalizer` falls back to default `10000.0` m. |
| **Normalizer** | `backend/app/providers/weather_normalizer.py` | Inaccurate / Buggy | 1. Extracts `hourly.get("precipitation_probability", [0])[0]` and `hourly.get("uv_index", [0.0])[0]` (index 0 = midnight UTC/local of day 0, NOT the current hour!). 2. Hardcodes `confidence=0.96`, `source="IMD + Open-Meteo"` even when IMD is not configured, and `model="ECMWF / GFS Operational"`. 3. Uses deprecated `datetime.utcnow()`. |
| **IMD Warnings** | `backend/app/providers/imd_provider.py`, `backend/app/alerts/warning_parser.py` | Stubbed | Calls `https://mausam.imd.gov.in/api/district-warning` only if `IMD_API_KEY` is set; swallows all exceptions silently; always returns a fabricated `"GREEN"` warning claiming `source: "IMD (India Meteorological Department)"` with empty `issued_at`. |
| **Location & PIN Code** | `backend/app/location/location_engine.py`, `backend/app/location/pincode_service.py` | Problematic Fallbacks | 1. Empty query defaults to **Kolkata (700001)**. 2. Unknown query falls back to **Kolkata (22.5726, 88.3639, pincode 700001)**! 3. GPS coordinates `(lat, lon)` are labeled `pincode="700001", district="User Area", state="India"` — falsely attaching Kolkata PIN `700001` to any GPS location! 4. Open-Meteo Geocoding fallback also hardcodes `pincode="700001"`. 5. `pincode_service.get_by_pincode` returns `20.5937, 78.9629` (center of India) silently when coordinates are `NA`, without indicating centroid approximation. 6. `MAJOR_INDIAN_CITIES` uses substring match `if city_key in q_upper` (risk of false matches) and lacks cities like Indore, Ujjain, Surat, Nagpur, Kochi, etc. |
| **Climate API** | `backend/app/api/v1/climate.py`, `backend/app/services/climate_service.py` | Fabricated Data | Endpoint defaults `location="Kolkata"` and `ClimateService.get_historical_trends()` returns a **completely hardcoded** 12-month array (`Jan`–`Dec`), hardcoded `+0.65°C per decade (1990-2025)`, and `+8.4%` monsoon departure regardless of location! |
| **Language / BHASHINI** | `backend/app/language/language_service.py`, `backend/app/language/bhashini_adapter.py` | Partial / Broken Fallback | `INDIAN_LANGUAGES` maps 23 languages (note: `"ma"` for Maithili has `"mai"` BHASHINI code; `"kn"` native string has Bengali font `"কನ್ನಡ"` instead of `"ಕನ್ನಡ"` in `language_service.py` line 12!). `BhashiniAdapter._offline_translate` only appends a parenthetical Hindi/Bengali/Tamil/Telugu/Marathi tip if `"rain"`/`"umbrella"`/`"thunderstorm"` appears in English text, and otherwise returns `"[HI] <English text>"`. Also uses wrong header `"userPyId"` instead of `"userID"` for Dhruva/BHASHINI API. |

### 2.2 AI System (`backend/app/ai/`, `backend/app/alerts/risk_engine.py`)

| Component | File(s) | Status | Observations |
|---|---|---|---|
| **Orchestration** | `backend/app/services/weathergpt_service.py` | Linear Pipeline (No Agent) | Linear 8-step script: `intent_classifier` -> `get_current_weather` -> `risk_engine` -> `advisory_profiles` -> `rag_knowledge_base` -> `llm_adapter` -> `bhashini_adapter`. No LangGraph, no tool calling, no multi-turn state, no forecast/hourly/historical/AQI tools, hardcoded `confidence=0.96`. Passes full `req.query` as `location_query` when `req.location` is None (causing arbitrary questions like `"Will it rain tomorrow?"` to go through geocoding and fall back to Kolkata!). |
| **Intent Classifier** | `backend/app/ai/intent_classifier.py` | Keyword Regex Only | Simple first-match regex dict (`INTENT_PATTERNS`). Cannot handle compound queries, Hindi Devanagari script, Hinglish nuances, follow-ups, or comparative queries (`"Compare today with yesterday"`). |
| **LLM Adapter** | `backend/app/ai/llm_adapter.py` | Fragile / Incomplete | Direct `httpx` calls with `timeout=2.0` (too short for LLMs; causes frequent timeouts and permanently sets `self.gemini_failed = True` / `self.openai_failed = True` on any single non-200 error, never recovering until server restart!). Does NOT implement Ollama despite config existing. Ignores `rag_context` completely in `_call_gemini`, `_call_openai`, and `_rule_engine_synthesizer`! Hardcodes `gemini-1.5-flash` in `.env.example`. |
| **RAG System** | `backend/app/ai/rag_knowledge_base.py` | Fake / Static List | 5 hardcoded dicts in `METEOROLOGICAL_KNOWLEDGE` searched via `if kw in q_lower`. No document ingestion, no chunking, no embeddings, no vector database (FAISS/Chroma), no citations. |
| **Memory** | — | Missing | Zero conversation history, zero `session_id` / `thread_id`, zero user isolation. |
| **Risk Engine** | `backend/app/alerts/risk_engine.py` | Rule-only | Evaluates current snapshot only (misses forecast-based risks, cold waves, AQI, flood accumulation, and conflates estimated risks with official warnings). |

### 2.3 Frontend (`web/`)

| Component | File(s) | Status | Observations |
|---|---|---|---|
| **Legacy Reflex App** | `web/weathergpt_app/`, `web/rxconfig.py`, `web/requirements.txt`, `web/reflex.lock/` | Dead / Conflicting Code | An entire older Python Reflex frontend sits inside `web/` alongside the React/Vite app. |
| **App State** | `web/src/context/AppContext.tsx` | Hardcoded Fallbacks | 1. Defaults initial location to `Kolkata GPO, West Bengal (700001)`. 2. Initial welcome message includes fabricated `whyDetails` (`31.5°C`, `78%` rain, `ORANGE` Thunderstorm warning). 3. `sendChatQuery` `catch` block fabricates fake weather values (`31°C`, `78%`) instead of showing an honest error state. 4. `savedLocations` defaults to 4 hardcoded Indian places. 5. No `session_id` / multi-conversation management, no temperature unit (°C/°F) toggle in web state. |
| **Weather & Forecast UI** | `WeatherHero.tsx`, `HourlyForecastTimeline.tsx`, `DailyForecastList.tsx` | Fabricated Fallbacks | When `weather` or `forecast` is loading/unavailable, components silently render hardcoded fake numbers (`31°C`, `78%`, `05:22 AM`, 8 fake hours, 7 fake days) instead of skeleton/empty/error states. |
| **Alerts UI** | `AlertCenter.tsx` | Fabricated Alerts | When `weather.warnings` is empty, renders 2 hardcoded fake IMD Orange/Yellow alerts dated `2026-09-02` for Kolkata! |
| **Map UI** | `GISMap.tsx` | Fake Stations & Non-functional Layers | 1. Hardcodes 7 `weatherStations` with static fake temperatures and warnings. 2. The layer toggle (`Rainfall Overlay`, `Temperature`, `Wind Speed`) only changes the legend text—it renders **no real weather overlay** on the map! 3. Popup text uses `text-slate-100` inside Leaflet's light-mode white popup wrapper (poor contrast in light mode). |
| **Climate & Models UI** | `ClimateAnalytics.tsx`, `ModelMatrix.tsx`, `ExplainabilityModal.tsx` | Completely Hardcoded | 1. `ClimateAnalytics.tsx` never calls `/api/v1/climate/trend`; charts plot static arrays. 2. `ModelMatrix.tsx` displays 4 hardcoded NWP models with static numbers and fake `96%` confidence. 3. `ExplainabilityModal.tsx` hardcodes `Confidence: 96%`. |
| **Voice & i18n** | `WeatherGPTChat.tsx`, `AppContext.tsx`, `translations.ts` | Incomplete | `SpeechRecognition` hardcodes `recognition.lang = 'en-IN'` regardless of selected language. `speakText` does not set `utterance.lang` or configurable speed, and lacks stop control. `translations.ts` covers 10 of the 12 dropdown languages (missing `or` Odia and `pa` Punjabi, falling back silently to English). |

### 2.4 Data & Database

- **Existing Database**: None. No SQLAlchemy, Alembic, PostgreSQL, or SQLite models exist.
- **PIN Code Dataset**: `data/pincode/pincode.csv` (165,627 rows, ~22MB) is real India Post data with `circlename, regionname, divisionname, officename, pincode, officetype, delivery, district, statename, latitude, longitude`. Many rows have `NA` for lat/lon.
- **Caching**: None (every frontend refresh hits Open-Meteo twice).

### 2.5 Mobile Application (`mobile/`)

- **Working / Partial**: `ApiClient` (`mobile/lib/data/api_client.dart`) has typed models and HTTP calls pointing to `http://10.0.2.2:8000/api/v1`. `AppState` manages theme, high contrast, text scale, language, occupation, and fetches current/forecast/warnings.
- **Broken / Hardcoded**:
  - `AppState` defaults silently to Kolkata (`700001`).
  - `HomeDashboardTab` renders hardcoded `IMD ORANGE ALERT`, hardcoded `Agromet Advisory`, hardcoded 24h fallback, and hardcoded `22.5726, 88.3639` fallback on PIN error.
  - `ForecastScreen`, `AlertsScreen`, `ClimateScreen`, `SavedLocationsScreen`, `WeatherDetailsScreen` are **100% static/hardcoded** and do not read `AppState` or call `ApiClient`.
  - `WeatherGptChatScreen` fakes voice recognition (`Future.delayed(3s)` sending `"Will it rain this evening near Kolkata GPO?"`), has non-functional "Read Aloud" button, and falls back to hardcoded Kolkata rain text on API error.
  - `WeatherMapScreen` has hardcoded static AWS station markers and fake `"IMD INSAT-3D Live Feed"` label.
  - `LocationPermissionScreen` does not actually request GPS or apply the entered PIN code.

### 2.6 Testing, Deployment & Environment

- **Existing Tests (`backend/tests/`)**: 5 test files (`test_api.py`, `test_ai.py`, `test_weather.py`, `test_pincode.py`, `test_language.py`).
  - **Problems**: All tests import `from backend.app...`, and `test_api.py` / `test_weather.py` / `test_ai.py` make **live external HTTP calls** to Open-Meteo during unit tests (no mocking/offline tests), and assert `pincode == "700001"`. No tests exist for RAG, memory, error handling, climate, or frontend (`web/` has no test runner configured).
- **Deployment**: `backend/Dockerfile` runs `uvicorn backend.app.main:app` (conflicts with `main.py`'s `from app...` unless `PYTHONPATH` includes both root and `backend`). No `docker-compose.yml` or frontend Dockerfile exists.
- **Security**:
  - `CORS_ORIGINS=["*"]` with `allow_credentials=True` (invalid/insecure CORS combination per spec).
  - No rate limiting, no auth/session isolation, no input length/coordinate bounds validation, raw exception leakage risk.
- **Local Environment Findings**:
  - Node.js `v25.2.1` and npm `11.6.2` are available (`web/node_modules` not yet installed).
  - `python` / `py` on default PATH resolve to WindowsApps aliases which fail in sandbox; Python 3.14.7 exists on the host (`C:\Users\asus\AppData\Local\Python\pythoncore-3.14-64\python.exe`), inaccessible inside Standard Sandbox without approval or workspace venv setup.
  - `flutter` and `psql` are not found in PATH.

---

## 3. Summary of Critical Gaps vs Target Platform

1. **Broken imports** (`app.*` vs `backend.app.*`) prevent clean startup.
2. **Fabricated/hardcoded data** across backend, web, and mobile violates scientific & production integrity.
3. **Silent Kolkata defaults** overwrite user intent and invalid locations.
4. **No LangGraph agent, no real tool calling, no multi-turn memory, no vector RAG**.
5. **No AQI, no real historical climate comparison, no ML/calibrated weather risk breakdown**.
6. **No PostgreSQL / SQLAlchemy / Alembic persistence**.
7. **No real weather map layers** (temperature, rain, wind, alerts).
8. **Voice input/output** in web is English-only and broken/simulated in mobile.
