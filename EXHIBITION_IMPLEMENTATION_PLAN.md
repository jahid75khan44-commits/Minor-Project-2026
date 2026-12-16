# WeatherGPT Exhibition Implementation Plan

**Audit date:** 2026-12-14  
**Scope:** Existing WeatherGPT repository, with no source changes made during this audit.  
**Target:** Stable exhibition-ready web application for 17 December.

## 1. Audit Result

The repository contains a useful FastAPI + React foundation, but it is not currently exhibition-ready. The current code has several blocking issues and the existing older audit/progress documents do not match the current source state.

### 1.1 What Already Works

- FastAPI application starts and serves `/`, `/health`, `/docs`, and the existing weather/location/chat routes.
- Open-Meteo forecast integration exists and returns current, hourly, and 7-day normalized data.
- India Post PIN-code CSV loading is implemented.
- Location resolution supports exact PIN codes, district names, geocoding, and coordinates.
- Weather normalization maps WMO weather codes and exposes optional fields without substituting fake values.
- The React/Vite dashboard has a professional layout, location search, geolocation, weather cards, hourly/daily forecast, map, alerts, chat, climate, saved-locations, and settings screens.
- Frontend API errors are surfaced with readable messages.
- WeatherGPT chat currently uses real current weather values and a deterministic local fallback.
- Official warning status is deliberately honest: when no warning source is configured it returns `not_configured`.
- The repository contains SQLAlchemy models and an Alembic initial migration for users, preferences, saved locations, conversations, messages, notifications, cache, and sessions.
- The repository contains backend pytest tests and a populated PIN-code dataset.

### 1.2 What Is Incomplete or Broken

#### Critical startup/data issues

1. **PIN-code dataset is not loaded in the current runtime.**
   - `.env` contains `PINCODE_DATA_PATH=data/pincode/pincode.csv`.
   - The application runs from `backend/`, so that relative path resolves to `backend/data/pincode/pincode.csv`, which does not exist.
   - Verified `/health`: `"pincode_index_loaded": true, "pincodes": 0`.
   - This breaks PIN-code lookup and most location tests.

2. **The existing backend test suite is not green.**
   - Result: **26 failed, 38 passed**.
   - Most failures are caused by the zero-entry PIN-code index.
   - Additional failures identify outdated response expectations and location behavior.

3. **The web build is currently broken.**
   - `npm run build` fails with:
     - `src/components/models/ModelMatrix.tsx(6,30): error TS2339`
     - `Property 'formatTemp' does not exist on type 'AppContextType'.`

4. **Database code is present but not usable.**
   - `Settings` has no `DATABASE_URL`, `LOG_LEVEL`, or `HTTP_MAX_RETRIES`.
   - Importing `app.db.base` fails because `core/logging.py` expects `settings.LOG_LEVEL`.
   - `app.db.base` also expects `settings.DATABASE_URL`.
   - Database models, repository, migration, and `DATABASE_URL` are not wired into the running API.

5. **Weather intelligence/AQI code is not exposed and does not currently import.**
   - `weather_intelligence_service.py` is not included in the API router.
   - Importing it fails because `core/logging.py` expects missing `LOG_LEVEL`.
   - The service calls `OpenMeteoProvider.get_air_quality()`, but `OpenMeteoProvider` currently has no such method.
   - The `HTTP_MAX_RETRIES` setting used by `core/http_client.py` is missing.

#### Weather dashboard and forecast

- Current weather and 7-day forecast are wired and use real Open-Meteo data.
- The frontend has no dedicated AQI or weather-risk section.
- The dashboard has no temperature chart despite Recharts being installed.
- Wind direction is available in the backend but not clearly displayed.
- The frontend does not expose a true 5-day/7-day forecast chart.
- `SavedLocations` uses browser localStorage only and silently substitutes Kolkata coordinates for a PIN code with missing coordinates.

#### AI assistant

- Chat only fetches a current weather snapshot. It cannot answer tomorrow/weekend/date-based questions with forecast data.
- The assistant does not extract city names from the natural-language query; location must come from the request fields.
- It does not maintain conversational context or `session_id`.
- Intent classification is first-match keyword regex only.
- The Gemini model is configured as `gemini-1.5-flash`, but the prompt requires model verification before relying on it.
- `LLMAdapter` has broad exception handling and prints errors, while the fallback is a deterministic local response.
- The current chat flow has no API endpoint for conversation history or persistence.

#### Alerts, AQI, map, and multilingual behavior

- Alert UI only shows official warnings returned by the backend.
- No verified official warning source is configured, so the current build correctly shows "not connected".
- AQI service code exists but is not routed and is currently broken.
- Map is a base map with a selected-location marker only. Weather overlays are explicitly unavailable.
- The UI language selector offers many languages, but backend translation fallback is partial and not a full translator.
- Hindi Alerts label/translation correctness must be verified during implementation.

#### Authentication and database

- No signup, login, logout, JWT, password hashing, or protected frontend routes exist.
- No authentication API exists.
- Database models/migration are not wired to the application.
- Existing repository methods use a user ID supplied by the caller; they do not provide authentication or user isolation.

#### Flutter

- Flutter SDK is not available on the current PATH, so Flutter analysis/build cannot be run.
- The mobile app has an API client and typed models, but several screens contain static/fake functionality.
- Mobile work is secondary and should begin only after the web application is stable.

### 1.3 Verified Test/Build Status

| Check | Actual Result |
|---|---|
| Backend pytest | **26 failed, 38 passed** |
| Web production build | **Failed**: `formatTemp` missing from `AppContextType` |
| Flutter analyze | **Not run**: `flutter` is not recognized on PATH |
| Backend health endpoint | **HTTP 200**, but PIN-code index count is **0** |
| Database import | **Failed**: missing `LOG_LEVEL` |
| Weather intelligence import | **Failed**: missing `LOG_LEVEL` |

## 2. Development Constraints

1. Do not rebuild from scratch.
2. Preserve existing working weather, location, and dashboard behavior.
3. Do not delete the legacy Reflex folder without separate approval.
4. Do not claim a feature works unless it has been executed and verified.
5. Do not fabricate weather, AQI, alerts, or map layers.
6. Do not expose real secrets or overwrite existing `.env` values.
7. Prioritize the web application.
8. Keep PostgreSQL as the permanent database; use SQLite only as a clearly documented local fallback if PostgreSQL is unavailable.
9. The first implementation phase may begin only after explicit approval of this plan.

## 3. Required Dependencies

### Backend

- Existing FastAPI, Uvicorn, Pydantic, Pydantic Settings, HTTPX, and Python dotenv requirements.
- Add only if needed after implementation:
  - `SQLAlchemy>=2.0`
  - `Alembic`
  - `psycopg[binary]` or `psycopg2-binary`
  - `python-jose` or another maintained JWT library
  - `passlib[bcrypt]` or another maintained password-hashing library
  - `email-validator`

### Frontend

- Existing React, Vite, TypeScript, Tailwind, Leaflet, React Leaflet, Recharts, and Lucide dependencies.
- No new UI framework is required.

### Database

- PostgreSQL 15+ is preferred for the exhibition environment.
- If PostgreSQL is unavailable, use a temporary SQLite fallback only for local verification, clearly documented as non-production.

## 4. Files Expected to Change

The exact file list will be confirmed during implementation, but the following current files are directly relevant.

### Backend configuration and startup

- `backend/app/core/config.py`
- `backend/app/core/logging.py`
- `backend/app/core/http_client.py`
- `backend/app/main.py`
- `backend/app/api/router.py`
- `backend/requirements.txt`
- `backend/requirements-dev.txt`
- `.env.example`

### Location, weather, and alerts

- `backend/app/location/pincode_service.py`
- `backend/app/location/location_engine.py`
- `backend/app/providers/open_meteo_provider.py`
- `backend/app/providers/weather_normalizer.py`
- `backend/app/services/weather_service.py`
- `backend/app/api/v1/weather.py`
- `backend/app/api/v1/warnings.py`
- `backend/app/alerts/risk_engine.py`
- `backend/app/providers/imd_provider.py`

### AI assistant

- `backend/app/services/weathergpt_service.py`
- `backend/app/api/v1/chat.py`
- `backend/app/schemas/chat.py`
- `backend/app/ai/intent_classifier.py`
- `backend/app/ai/llm_adapter.py`
- `backend/app/ai/rag_knowledge_base.py`
- `backend/app/language/bhashini_adapter.py`

### AQI and weather intelligence

- `backend/app/services/weather_intelligence_service.py`
- `backend/app/api/v1/weather.py` or a focused new API module
- `backend/app/providers/open_meteo_provider.py`
- `backend/app/schemas/weather.py`

### Database and authentication

- `backend/app/db/base.py`
- `backend/app/db/models.py`
- `backend/app/db/repository.py`
- `backend/alembic/env.py`
- `backend/alembic/versions/0001_initial_schema.py`
- New auth schemas, security helpers, and auth API modules

### Frontend

- `web/src/context/AppContext.tsx`
- `web/src/services/api.ts`
- `web/src/types/index.ts`
- `web/src/App.tsx`
- `web/src/components/layout/AppShell.tsx`
- `web/src/components/weather/WeatherHero.tsx`
- `web/src/components/weather/HourlyForecastTimeline.tsx`
- `web/src/components/weather/DailyForecastList.tsx`
- `web/src/components/chat/WeatherGPTChat.tsx`
- `web/src/components/map/GISMap.tsx`
- `web/src/components/alerts/AlertCenter.tsx`
- `web/src/components/locations/SavedLocations.tsx`
- `web/src/components/settings/SettingsPanel.tsx`
- `web/src/localization/translations.ts`
- New login/signup/auth route components and AQI/risk components

### Tests and documentation

- `backend/tests/*`
- `EXHIBITION_IMPLEMENTATION_PLAN.md`
- `IMPLEMENTATION_PROGRESS.md`
- `EXHIBITION_GUIDE.md`
- `README.md` where directly affected

## 5. Implementation Phases

### Phase 0 — Audit and Approval Gate

Status: **Completed in this document.**

- Inspect current backend, web, mobile, data, tests, and configuration.
- Record verified build/test/runtime evidence.
- Create this plan.
- Do not modify source code.

**Approval required before Phase 1.**

### Phase 1 — Stabilize Critical Bugs

Goals:

- Correct the relative PIN-code path or make it repository-root aware.
- Restore the PIN-code index and verify known PIN codes.
- Add missing settings (`LOG_LEVEL`, `HTTP_MAX_RETRIES`, `DATABASE_URL`, JWT configuration, frontend URL).
- Make database and weather-intelligence modules import cleanly.
- Fix the web build (`formatTemp` or equivalent).
- Ensure backend tests are deterministic and offline.
- Verify `/health`, `/docs`, weather, forecast, location, warnings, and chat startup.

Exit criteria:

- Backend tests pass or any remaining failures are explicitly documented.
- Web `npm run build` succeeds.
- `/health` reports a non-zero PIN-code count.
- No source-code import error remains.

### Phase 2 — Complete Weather Dashboard

Goals:

- Preserve existing current-weather and forecast behavior.
- Display temperature, feels-like, humidity, wind speed/direction, pressure, visibility, sunrise/sunset, condition, and rain probability.
- Add an honest temperature/rain chart using real forecast data.
- Improve loading, error, and empty states.
- Add proper saved-city behavior with no fake coordinate fallback.
- Keep responsive layout and existing branding.

Exit criteria:

- Search and geolocation produce real weather data.
- Current, hourly, and 7-day data display without fake values.
- Missing provider fields remain visibly unavailable.

### Phase 3 — Implement the AI Weather Assistant

Goals:

- Fetch forecast data for tomorrow, weekend, and upcoming date questions.
- Identify location from request fields and, where practical, from natural-language text.
- Use real current/hourly/daily data in answer generation.
- Clearly distinguish current conditions from forecasts.
- Support English, Hindi, and Hinglish with honest fallback behavior.
- Add simple conversational context (`session_id`) without a complex agent framework.
- Never invent weather values or pretend that unavailable data is live.
- Verify the configured Gemini model against Google's supported model list before relying on it.

Exit criteria:

- The exhibition prompt `"Will it rain tomorrow, and should I carry an umbrella?"` produces a real-data answer.
- The response includes source/basis information and explainability.
- Provider failure produces an honest error/fallback, not fake weather.

### Phase 4 — Weather Intelligence, Risk, and AQI

Goals:

- Add AQI API integration using Open-Meteo Air Quality.
- Display US AQI, category, PM2.5, PM10, and health guidance when available.
- Show unavailable status when AQI fails.
- Add rain, heat, cold, thunderstorm, heavy-rainfall, wind, and visibility risk indicators.
- Use documented thresholds and explain the reason for each risk level.
- Keep estimated risks separate from official warnings.

Exit criteria:

- AQI and risk values come from real provider data or are shown unavailable.
- Thresholds and source basis are documented.
- No fake alert or AQI value is rendered.

### Phase 5 — Map and Alerts

Goals:

- Keep the existing Leaflet base map and selected-location marker.
- Add current-location and selected-city markers.
- Add a clear legend and loading/error states.
- Add only supported weather overlays; remove unsupported layer buttons.
- Improve alert presentation and official-warning status.
- Keep official warnings separate from estimated risks.

Exit criteria:

- The map does not claim unsupported live radar or weather overlays.
- Alert status clearly distinguishes `ok`, `not_configured`, and `unavailable`.

### Phase 6 — PostgreSQL and Authentication

Goals:

- Configure PostgreSQL through `DATABASE_URL`.
- Wire SQLAlchemy 2.0 and Alembic to the application.
- Add signup, login, logout, password hashing, JWT, and protected endpoints.
- Add basic profile data.
- Keep credentials out of source control.
- Provide exact Windows PostgreSQL setup instructions.

Exit criteria:

- Alembic upgrade succeeds against PostgreSQL.
- Duplicate email registration is rejected.
- Passwords are hashed.
- Protected routes reject unauthenticated requests.
- JWT secret is environment-based.

### Phase 7 — Saved Locations, Chat History, and Preferences

Goals:

- Connect saved locations, conversations, messages, and preferences to PostgreSQL.
- Enforce user-specific data isolation.
- Add conversation list, new conversation, reopen, and delete operations.
- Persist selected language, occupation, theme, and recent searches.
- Provide a local fallback only if explicitly documented and not used for authenticated persistence.

Exit criteria:

- User A cannot read or delete User B's data.
- Chat history survives page refresh and backend restart.
- Saved locations are associated with the authenticated user.

### Phase 8 — Multilingual and UI Polish

Goals:

- Complete English, Hindi, and Hinglish behavior for the exhibition flow.
- Correct the Hindi Alerts label.
- Preserve selected language preference.
- Improve loading/error/empty states and accessibility.
- Remove misleading buttons and unsupported claims.

Exit criteria:

- The demo works in English and Hindi/Hinglish without incorrect technical translation.
- The selected language persists.

### Phase 9 — Testing and Exhibition Preparation

Goals:

- Run backend tests, web build, targeted API checks, and browser walkthrough.
- Test login/signup, weather search, forecast, chat, AQI/risk, map, alerts, saved locations, and chat history.
- Create `EXHIBITION_GUIDE.md`.
- Create `IMPLEMENTATION_PROGRESS.md` with actual test results.
- Document known limitations honestly.

Exit criteria:

- A stable demonstration sequence is executed.
- Any untested feature is explicitly listed.
- No test/build result is reported as passed unless actually executed.

### Phase 10 — Flutter Only After Web Stability

Goals:

- Fix major startup issues.
- Connect the main weather screen to the backend if feasible.
- Remove misleading fake functionality.
- Do not spend exhibition time rebuilding the mobile app.

Exit criteria:

- Flutter analysis/build status is documented.
- The mobile app does not falsely claim unsupported features.

## 6. Exhibition Demonstration Sequence

1. Open WeatherGPT.
2. Login or register.
3. Search Indore weather.
4. Show current conditions.
5. Show hourly and 7-day forecast.
6. Ask: `"Will it rain tomorrow, and should I carry an umbrella?"`
7. Show the actual-data-based response and explainability.
8. Show AQI and risk indicators.
9. Open the interactive map.
10. Show alert status.
11. Save a city.
12. Reopen saved chat history.

## 7. Approval Decision

This document completes the audit and planning gate. Source code is unchanged.

**Implementation should begin only after explicit approval of this plan.**

The requested first implementation phase is **Phase 1 — Stabilize Critical Bugs**.
