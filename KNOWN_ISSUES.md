# WeatherGPT — Known Issues & Blockers

**Last Updated:** 2026-12-14 (Post-Phase 0 Audit)

---

## 1. Critical / Blocking Bugs (Existing Codebase)

1. **Backend Import Path Mismatch (`ModuleNotFoundError`)**
   - `backend/app/main.py` imports `from app...`, while `backend/app/api/router.py` and almost all submodules import `from backend.app...`.
   - Running `PYTHONPATH=backend python -m uvicorn app.main:app` (per `README.md`) fails unless repo root is also on `PYTHONPATH`.
2. **Silent Kolkata (`700001`) Location Fallbacks**
   - `backend/app/location/location_engine.py` silently returns Kolkata (`700001`, `22.5726, 88.3639`) when query is empty, geocoding fails, or GPS coords are provided (`pincode="700001"` attached to any GPS coordinate!).
   - `web/src/context/AppContext.tsx` and `mobile/lib/data/app_state.dart` initialize with hardcoded Kolkata GPO (`700001`).
3. **Fabricated / Hardcoded Weather, Forecast, Climate, NWP, and Alert Data**
   - `backend/app/services/weather_service.py`: hardcodes `uv_index_max=7.5` and `weather_desc="Hourly forecast"` / `"Daily forecast"`.
   - `backend/app/providers/weather_normalizer.py`: picks `hourly.*[0]` instead of the current hour; hardcodes `confidence=0.96`; defaults `visibility=10000.0` because `visibility` isn't requested from Open-Meteo.
   - `backend/app/services/climate_service.py`: returns completely hardcoded monthly statistics regardless of location.
   - `backend/app/services/weathergpt_service.py`: hardcodes `confidence=0.96`.
   - `web/src/components/weather/WeatherHero.tsx`, `HourlyForecastTimeline.tsx`, `DailyForecastList.tsx`, `AlertCenter.tsx`, `ClimateAnalytics.tsx`, `ModelMatrix.tsx`, `GISMap.tsx`, `ExplainabilityModal.tsx`, `AppContext.tsx`: render fabricated weather metrics, fake IMD alerts (`2026-09-02`), fake NWP model numbers, and fake station pins when live data is absent.
   - `mobile/lib/features/*`: `ForecastScreen`, `AlertsScreen`, `ClimateScreen`, `SavedLocationsScreen`, `WeatherDetailsScreen`, `WeatherMapScreen`, `WeatherGptChatScreen`, and `HomeDashboardTab` all contain static hardcoded data or fake fallback responses.
4. **Stubbed IMD Official Warnings**
   - `backend/app/providers/imd_provider.py` silently returns a fabricated `"GREEN"` IMD alert even if no IMD API key is configured or if the IMD endpoint fails.
5. **Broken/Fake AI, RAG, Memory & Language Behavior**
   - `weathergpt_service.py` passes `req.query` as `location_query` when `req.location` is None.
   - `LLMAdapter` uses a 2.0s timeout and permanently sets `self.gemini_failed = True` / `self.openai_failed = True` on any single failure; ignores `rag_context`; Ollama is configured in `config.py` but unimplemented.
   - `rag_knowledge_base.py` is a 5-item static list using `if kw in q_lower`.
   - Zero multi-turn memory or session isolation.
   - `bhashini_adapter.py` uses `"userPyId"` header (typo for `"userID"`) and `_offline_translate` does not translate general text.
   - `language_service.py` has Bengali script `"কನ್ನಡ"` instead of Kannada `"ಕನ್ನಡ"` for `kn`.
6. **Unused Legacy Reflex Code in `web/`**
   - `web/weathergpt_app/`, `web/rxconfig.py`, `web/requirements.txt`, `web/reflex.lock/` coexist with the React Vite app.
7. **Security Issues**
   - `CORS_ORIGINS=["*"]` combined with `allow_credentials=True`.
   - No rate limiting, no request validation bounds, no DB persistence.

---

## 2. Environment & External Service Limitations (Host / Sandbox)

1. **Missing Installed Dependencies in Project**
   - `web/node_modules` is not installed (`npm run build` failed with `'tsc' is not recognized`).
   - No Python `.venv` exists in `d:\weathergpt-main`.
2. **Sandbox Restrictions on Python & Network**
   - Standard sandbox cannot access `C:\Users\asus\AppData\Local\Python\pythoncore-3.14-64\python.exe` (`Access is denied`) and blocks outbound network access (required for `pip install`, `npm install`, and live Open-Meteo API checks). Running package installs or live API verification requires elevated (`BypassSandbox`) approval.
3. **Flutter SDK & PostgreSQL Server Not Found on PATH**
   - `flutter` and `psql` commands are not recognized on PATH. Mobile APK building and local PostgreSQL server connection cannot be executed unless installed/provided by the user (architecture will still support PostgreSQL + Alembic cleanly with documented setup instructions and SQLite fallback for local verification).
4. **Optional External Credentials Not Provided**
   - `IMD_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `BHASHINI_USER_ID`, `BHASHINI_API_KEY`, `BHASHINI_PIPELINE_ID` are blank in `.env.example` and no `.env` file exists yet. Features depending on these commercial/govt APIs will document exact configuration and provide honest, grounded fallbacks.
