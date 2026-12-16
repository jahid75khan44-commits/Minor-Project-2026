# WeatherGPT — Phased Implementation Plan

This plan upgrades `d:\weathergpt-main` into a production-quality AI-powered Conversational Weather Intelligence Platform while preserving existing UI identity and working structure.

---

## Phase 0 — Complete Project Audit (Completed)
- Inspect backend, frontend (`web/`), mobile (`mobile/`), data (`data/`), tests, and deployment files.
- Produce `AUDIT_REPORT.md`, `IMPLEMENTATION_PLAN.md`, `PROGRESS.md`, and `KNOWN_ISSUES.md`.

## Phase 1 — Fix & Stabilize Core Application
1. **Unify Backend Imports & Startup**:
   - Standardize all backend imports to `app.*` (so `PYTHONPATH=backend uvicorn app.main:app` and `pytest` with `pythonpath = backend` work cleanly).
   - Add structured logging (`logging` with JSON/key-value formatting, secret redaction), proper HTTP exception handlers, timeouts, and retries (`httpx` with retry helper).
2. **Fix Location Engine & PIN Code System**:
   - Remove all silent Kolkata (`700001`) fallbacks when query is missing, unknown, or GPS is used.
   - Support city names, 6-digit PIN codes, `"lat,lon"` strings, and GPS coordinates with reverse geocoding (Open-Meteo / Nominatim) so GPS resolves to actual place/district/state without attaching `700001`.
   - Return clear HTTP 400/404 when a location cannot be resolved or PIN code is invalid.
   - Expand city coordinates or rely on Open-Meteo Geocoding API (biased to India when ambiguous, supporting global fallback too).
   - Mark centroid fallback explicitly if a PIN code lacks exact coordinates.
3. **Fix Real-Time Weather, Forecast & Alerts**:
   - Request full Open-Meteo current, hourly (48–72h), and 7-day daily fields: `temperature_2m`, `apparent_temperature`, `relative_humidity_2m`, `surface_pressure`, `visibility`, `cloud_cover`, `precipitation`, `rain`, `wind_speed_10m`, `wind_direction_10m`, `wind_gusts_10m`, `weather_code`, `uv_index`, `precipitation_probability`, `sunrise`, `sunset`.
   - Fix hourly index lookup (match current timestamp index instead of index `0`).
   - Use actual `daily.uv_index_max[i]` and `WMO_CODE_MAP` descriptions for daily & hourly items.
   - Eliminate duplicate Open-Meteo call in `get_forecast()`.
   - Remove fabricated `confidence=0.96` and misleading `IMD` claims when IMD key is absent: clearly distinguish `official_warnings` (empty + `imd_status: "unavailable" | "active"`) from `estimated_risks`.
4. **Fix Frontend Fake Data & Location Handling**:
   - Remove hardcoded Kolkata defaults, fake welcome `whyDetails`, fake chat catch fallback, fake `AlertCenter` alerts, fake `HourlyForecastTimeline`/`DailyForecastList` arrays, fake `WeatherHero` numbers, fake `ModelMatrix` stats, and fake `ClimateAnalytics` charts.
   - Show clear empty/prompt/error/loading states instead of fabricated numbers.
   - Support explicit location selection prompt or browser geolocation (with graceful error handling) and display exact active location metadata.
5. **Verify Core App**:
   - Set up Python `.venv` and `web/node_modules`, run backend & frontend, verify all Phase 1 endpoints and UI flows.

## Phase 2 — LangGraph Conversational AI Agent
- Build modular LangGraph `StateGraph` in `backend/app/ai/agent/`:
  - Nodes: `understand_query` (language detection EN/HI/Hinglish + intent + entity/location/timeframe extraction) -> `resolve_context` (session location & history) -> `tool_planner` / `execute_tools` -> `retrieve_knowledge` (RAG) -> `analyze_risk` -> `generate_response` -> `validate_grounding`.
  - Real tool suite (`backend/app/ai/tools.py`): `get_current_weather`, `get_forecast`, `get_hourly_forecast`, `get_air_quality`, `get_weather_alerts`, `get_location`, `get_historical_weather`, `calculate_weather_risk`, `compare_locations`.
  - Support Gemini, OpenAI, Ollama, and a grounded deterministic multilingual rule synthesizer (EN / HI / Hinglish) when external LLM credentials are absent.
  - Grounding validator: verify cited numeric metrics match retrieved tool outputs and inject clear source attribution.

## Phase 3 — Conversational Memory
- Implement session-scoped multi-turn memory (`session_id` + `user_id` isolation).
- Use LangGraph checkpointer backed by SQLAlchemy/PostgreSQL (with SQLite/in-memory fallback when Postgres is unavailable) plus persistent `conversations` & `messages` tables.
- Track active location across turns (`"What is the weather in Indore?"` -> `"Will it rain tomorrow?"` -> `"What about Ujjain?"`).
- Add conversation management endpoints (`GET/POST/DELETE /api/v1/conversations`) and sidebar/drawer UI in React chat.

## Phase 4 — Real RAG Knowledge System
- Create curated meteorological & safety knowledge corpus (`backend/app/ai/knowledge_docs/`): IMD warning color codes, rainfall categories, heatwave & coldwave NDMA guidelines, flood safety, thunderstorm/lightning safety, agricultural crop-weather advisories, AQI health bands, and weather terminology.
- Implement ingestion, cleaning, chunking, embeddings (local deterministic/TF-IDF or sentence-transformers/OpenAI/Gemini embeddings when configured), and **FAISS** (or Chroma/NumPy-cosine if native binary unavailable) persistent vector index.
- Expose source titles, chunk IDs, and relevance scores in API responses and UI citations.

## Phase 5 — Advanced Weather Intelligence & AQI
- Integrate **Open-Meteo Air Quality API** (`air-quality-api.open-meteo.com/v1/air-quality`) for real PM2.5, PM10, NO2, SO2, O3, CO, European/US AQI, and honest unavailable handling.
- Integrate **Open-Meteo Archive API** (`archive-api.open-meteo.com/v1/archive`) for real historical weather comparisons (`yesterday vs today`, multi-year monthly trends, anomalies) replacing the hardcoded `ClimateService`.
- Implement **Multi-Model NWP Comparison** using Open-Meteo `models=ecmwf_ifs025,gfs_seamless,icon_seamless` for real `ModelMatrix` data.
- Implement comprehensive **Risk Engine** (heavy rain, flood risk, heatwave, extreme temp, thunderstorm, high wind, cold wave, poor AQI) + an optional calibrated scikit-learn risk classifier/regressor trained on documented Open-Meteo historical data (if feasible & honestly documented with metrics and limitations, clearly separated from official IMD warnings).
- Personalized recommendations by user profile (`student`, `traveller`/`driver`, `farmer`, `outdoor_worker`/`delivery_worker`, `fisherman`, `senior_citizen`, `general`).

## Phase 6 — Interactive Weather Maps
- Upgrade `GISMap.tsx` with real weather tile overlays where legitimately supported (e.g., RainViewer public radar tiles + Open-Meteo grid/city live sampling endpoints via backend `/api/v1/weather/map-stations` for Temperature, Rainfall, Wind, and Alert markers—NO hardcoded fake station readings!).
- Add map search bar, click-to-inspect coordinates weather popup, zoom/recenter controls, and proper light/dark popup contrast.

## Phase 7 — Voice & Multilingual Support
- Web Voice Input: Browser `SpeechRecognition` using dynamic `lang` (`en-IN`, `hi-IN`, etc.) with mic permission & error states.
- Web Voice Output: `window.speechSynthesis` with Hindi/English voice selection, configurable playback speed (`0.75x`–`1.5x`), Play/Stop controls.
- Complete UI translations (`translations.ts`) including `or` (Odia), `pa` (Punjabi), `en`, `hi`, `bn`, `ta`, `te`, `mr`, `gu`, `kn`, `ml`, `ur`, plus Hinglish comprehension in backend AI & language detection.

## Phase 8 — Database & Persistence (PostgreSQL + SQLAlchemy + Alembic)
- Design SQLAlchemy 2.0 models: `users`, `user_preferences`, `saved_locations`, `conversations`, `messages`, `notifications`, `weather_cache`, `user_sessions`.
- Configure Alembic migrations (`backend/alembic/`).
- Support `DATABASE_URL` (PostgreSQL primary; SQLite async/sync fallback if PostgreSQL server is not installed/running on Windows, clearly documented).
- Provide complete Windows PostgreSQL installation & migration instructions.

## Phase 9 — Personalization & UX Polish
- Persist user preferences (temperature unit °C/°F, language, occupation, voice speed, notification preferences), saved locations, recent searches, and conversation history via API + local fallback.
- Ensure consistent responsive layouts, empty/loading/error states, and accessibility controls across desktop, tablet, and mobile viewports.

## Phase 10 — Notifications & Alerts
- Implement backend alert evaluation & notification history service (`/api/v1/notifications`) with severity, timestamps, category filters, duplicate-alert suppression (dedup window + hash), and user preference filtering.
- Only generate notifications from real weather risk thresholds or verified official alerts.

## Phase 11 — Flutter Mobile App Enhancement & Audit
- Update `mobile/` (`api_client.dart`, `app_state.dart`, and all feature screens) to consume real backend APIs: Forecast, Alerts, Climate, Saved Locations, Weather Details, Chat (with session history + real voice/text fallback honesty), Map (live stations from backend), and Settings (°C/°F, language, preferences).
- Remove all hardcoded fake Kolkata/static lists.
- Attempt Flutter analysis/build if SDK is available; otherwise document exact verification status and Windows build commands.

## Phase 12 — Security & Performance
- Fix CORS configuration (explicit origins when credentials enabled).
- Add rate limiting middleware, strict Pydantic validation (coords range, query length, PIN regex), safe error responses (no stack traces to client), secret-safe logging, and `weather_cache` TTL caching to minimize upstream API calls.

## Phase 13 — Complete Testing
- **Backend & AI Tests (Pytest)**: unit tests (mocked providers), LangGraph agent tests (EN/HI/Hinglish, multi-turn memory, location switch, tool calling, missing data, RAG retrieval, hallucination guard), DB CRUD & isolation tests, security/validation tests.
- **Frontend Tests (Vitest + React Testing Library)**: component rendering, empty/error states, chat interaction, unit toggle, responsive/a11y checks, TypeScript `tsc` & Vite production build.
- **End-to-End Integration Test**: FastAPI TestClient / live local server verifying full flow from API -> LangGraph -> Tools/RAG -> DB -> response.

## Phase 14 — Deployment & Documentation
- Create/update `README.md`, `ARCHITECTURE.md`, `API_DOCUMENTATION.md`, `SETUP_GUIDE.md`, `DEPLOYMENT_GUIDE.md`, `.env.example`, `backend/Dockerfile`, `web/Dockerfile`, and `docker-compose.yml`.
- Include exact copy-paste Windows PowerShell commands for everything.
