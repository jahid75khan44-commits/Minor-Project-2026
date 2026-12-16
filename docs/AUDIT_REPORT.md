# WeatherGPT – Phase 1 Source-Code Audit

Audit date: 2026-12-14. Scope: every file under `backend/`, `web/src/`, `mobile/lib/`, config, tests, Dockerfile.
Method: read all source; installed backend deps; ran `pytest`; ran `npm install`, `tsc --noEmit`, `vite build`.
No source code was modified during this phase.

## What was and was NOT verified

| Check | Result |
|---|---|
| Backend imports / startup | **FAILS** in every launch layout (see C1) |
| Backend tests (`pytest`) | **0 of 11 can run** – `ModuleNotFoundError: backend` |
| Web `tsc --noEmit` | Passes |
| Web `vite build` | Passes (one >500 kB chunk warning) |
| Live Open-Meteo / Geocoding calls | **Not verified** – outbound access to `api.open-meteo.com` is blocked in the audit sandbox (HTTP 403 from proxy). Must be run on your PC. |
| Flutter analyze / build | **Not verified** – Flutter/Dart SDK not installed in the sandbox. Mobile findings are from reading code only. |
| `web/weathergpt_app/` (Reflex) | Read, not run. Appears to be a legacy second frontend (see M6). |

## Architecture as it really is

- **Backend**: FastAPI, 6 routers under `/api/v1` (weather, warnings, chat, language, location, climate). No database. In-memory PIN index loaded from `data/pincode/pincode.csv` (165,627 rows).
- **Chat "AI"**: regex intent classifier → fetch weather → rule engine → keyword RAG over 5 hard-coded strings → optional Gemini/OpenAI call → rule-template fallback → dictionary "translation". **No LangGraph, no memory, no tool-calling, no embeddings.** Ollama is in the README/.env but has no code path.
- **Web**: React 18 + Vite + Tailwind, Context API, 9 tabs. localStorage for settings and saved places.
- **Mobile**: Flutter app, 14 screens, `http` + `flutter_map`, hits `http://10.0.2.2:8000`.
- **README claims vs code**: "Voice interaction", "BHASHINI integration", "IMD alerts", "Climate intelligence", "Flood", "Multilingual 22 languages" are mostly **not backed by working code** (details below).

---

## CRITICAL

### C1. Backend cannot start and no test can run
- Files: `backend/app/main.py` (lines 4–6 use `app.…`), every other module uses `backend.app.…`; no `__init__.py` anywhere in `backend/`.
- Existing: `cd backend; uvicorn app.main:app` (README) → `ModuleNotFoundError: backend`. Repo root with `backend.app.main` (Dockerfile, tests) → `ModuleNotFoundError: app`.
- Fix: one import convention (`from app…` with `backend/` as root), add `__init__.py`, add `pytest.ini` (`pythonpath = backend`), fix Dockerfile CMD and `COPY`. Also `data/` path is relative to CWD – make it absolute from the config file.

### C2. Fake IMD warnings are presented as official
- `backend/app/providers/imd_provider.py`: the endpoint `https://mausam.imd.gov.in/api/district-warning` is unverified (I found no evidence it is a public API, and could not test it from the sandbox); with no key it returns a hard-coded GREEN "No active severe weather warnings" labelled source "IMD". Every user is told "no warnings" regardless of reality.
- `web/src/components/alerts/AlertCenter.tsx` lines 12–30: when no warnings, shows **two invented Orange/Yellow IMD alerts for Kolkata dated 2026-09-02**.
- `web/src/components/map/GISMap.tsx` lines 35–43 and `mobile/lib/features/map/weather_map_screen.dart` line 23: 7 "AWS stations" with fixed temperatures, rain %, and warning statuses.
- `mobile/lib/features/alerts/alerts_screen.dart` ~line 28: hard-coded Kolkata IMD alert.
- Fix: remove all of these. Real alerts require a real source (IMD CAP/RSS feed – needs verification of public availability; fallback is clearly-labelled "Forecast-based risk estimate", never "IMD"). Empty state = "No official warning data available".

### C3. Hard-coded weather values shown to users
- `backend/app/providers/weather_normalizer.py`: `confidence=0.96` (also `chat.py` / `weathergpt_service.py` `confidence=0.96`), label "ECMWF / GFS Operational" and "IMD + Open-Meteo" although IMD is never queried. Missing API fields silently default to 25 °C / 60 % / 1013 hPa / 10 km/h / 15 km/h gust / 20 % cloud — invented values rendered as real.
- `weather_service.py` line 68: `uv_index_max=7.5` hard-coded for every forecast day; hourly `weather_desc="Hourly forecast"`, daily `"Daily forecast"` (WMO descriptions never mapped).
- `weather_normalizer.py` lines 43–47: "current" rain probability and UV are `hourly[0]` – midnight of today, not now.
- `schemas/weather.py`: `visibility=10000.0` default is never fetched, so fog rule 7 (`visibility<=1000`) can never fire; `wind_gusts_10m` is absent from the forecast call.
- `web/src/components/weather/WeatherHero.tsx` lines 36–44: fallbacks 31 °C / 36 °C / "Partly Cloudy with Evening Rain" / 78 % / UV 8 / 1008 hPa shown while data is loading or failed.
- `web/src/context/AppContext.tsx` lines 107–130 (welcome message ships fake `whyDetails` with ORANGE warning) and 300–320 (on any chat error invents "31 °C … 78 %").
- `web/src/components/models/ModelMatrix.tsx` lines 9–12: table comparing ECMWF/GFS/IMD NCUM/ICON with fixed temps and "confidence 94 %/91 %/96 %/85 %". Entirely fabricated. (Open-Meteo can return per-model values, so this can be made real.)
- `mobile/lib/…`: `forecast_screen.dart` line 7, `saved_locations_screen.dart` 7–8, `weather_details_screen.dart` 16/30, `weather_gpt_chat_screen.dart` 32/78/83, `home_screen.dart` 88/347/379 – fixed 31.5 °C / 78 % etc. Contradicts the comment at `api_client.dart` line 6 "No silent fallback to fake data".
- Fix: make fields `Optional`/null when API doesn't supply them; UI shows "—"; compute confidence from real signals or remove it; label estimates.

### C4. Climate analytics are fabricated
- `backend/app/services/climate_service.py`: constant table, "+0.65 °C per decade", "+8.4 % monsoon" are hard-coded and the same for every city, labelled "IMD Historical Climatology & Open-Meteo Archive".
- `web/src/components/climate/ClimateAnalytics.tsx` lines 19–45: charts use their own hard-coded arrays and **never call** `/climate/trend`.
- Fix: use Open-Meteo Historical/Archive API (ERA5) for the user's coordinates, compute monthly normals and yearly anomalies, cache results.

### C5. Wrong location for most users (default and silent fallbacks)
- `location_engine.py`:
  - GPS (lat/lon) branch returns `pincode="700001"`, `district="User Area"`, `state="India"` – **wrong PIN/district for everyone outside Kolkata**, and `weather_service` then passes `state or "West Bengal"`, `district or "Kolkata"` to the warnings provider.
  - Unknown city / geocoder failure → **silently returns Kolkata (700001)** coordinates under the user's typed name (e.g. "Indore" → "Indore" at Kolkata's lat/lon if geocoding is down).
  - Geocoded result is given `pincode="700001"` always.
  - `MAJOR_INDIAN_CITIES` substring match: `"DELHI" in "NEW DELHI"`, and any query that merely contains a city name matches (e.g. "Pune road near Patna").
  - Open-Meteo geocoding URL is built with an unencoded f-string and not restricted to India (`countryCode=IN`).
  - **Indore, Nagpur, Surat, Kanpur, Coimbatore, … are not in the list** so they hit the substring PIN search, which matches "Indore" against any post-office/district text.
- `pincode_service.py`: if a PIN has no lat/lon, falls back to `20.5937, 78.9629` (geographic centre of India) and **mutates the cached record**; `DISTRICT_CENTROIDS` covers only 22 cities; `lat or c_lat` treats 0.0 as missing; `search_by_name` linear-scans 165k rows per call and returns first 10 arbitrary hits (not ranked); the CSV has `NA` coordinates for about 12,000 of 165,627 rows (measured), and PIN→coordinates uses an arbitrary post office rather than the PIN centroid (average of the valid offices).
- `AppContext.tsx` line 64: default location Kolkata; no first-run geolocation. `web/index` and mobile `app_state.dart` lines 7/10 also default to Kolkata/700001.
- Fix: structured resolver (PIN → ranked name search → India-restricted geocoder), explicit `LocationNotFound` (404) instead of silent Kolkata, reverse geocoding for GPS (Open-Meteo/Nominatim) or nearest-PIN lookup by haversine on the CSV, and first-run "detect or enter your location" flow.

---

## HIGH

### H1. Chat engine is not what the project claims
- `services/weathergpt_service.py`: stateless, one request → one answer. Location is `req.location or req.query` – **the entire sentence "Will it rain tomorrow?" is used as the location query** when no location given, which feeds that text to the geocoder. No conversation memory, no session id (the `user_id` field is unused).
- `ai/intent_classifier.py`: first-regex-wins dict order. "Will it rain tomorrow?" → `RAIN_QUERY` (tomorrow ignored), "flight today" → `TRAVEL_ADVISORY` (AVIATION unreachable), "weather today" → matched by `CURRENT_WEATHER`only if nothing earlier does. Hindi/Hinglish: only a handful of romanised words; no Devanagari at all (`बारिश`, `छाता` → GENERAL).
- Every answer uses **current** snapshot only; the forecast is never passed to the LLM, so "tomorrow" questions are answered with today's numbers. This directly violates "must not invent / claim certainty".
- `ai/llm_adapter.py`: model name `gemini-1.5-flash` is retired; **API key is placed in the URL query string** (leaks in logs); `timeout=2.0 s` is far too short for an LLM; `gemini_failed`/`openai_failed` flags are permanent for the process lifetime after one failure (including a transient 429); keys must start with `AIzaSy` / `sk-`; Ollama configured but unimplemented; no system prompt separation, no prompt-injection protection; `rag_context` never sent to the LLM; `context_builder.py` is dead code.
- `ai/rag_knowledge_base.py`: 5 static sentences, substring keyword match (e.g. `"rain"` also matches "train", "strain"). Not RAG. Contains the keyword `bajra` for thunderstorm (bajra is millet; thunder is "bijli/garaj").
- Fix (Phase 4/5): LangGraph state graph with nodes: language-detect → intent/slot extraction → location-resolve (with memory) → tool calls (current, forecast, alerts, AQI) → RAG → answer → safety/grounding check. Deterministic template fallback that uses the *forecast* for tomorrow.

### H2. Translation and voice are largely not working
- `language/bhashini_adapter.py`: for any language without credentials, "translation" appends 1–2 fixed canned sentences to the English text (only for `hi,bn,ta,te,mr`, only when it contains "rain"/"umbrella"/"thunderstorm"); other languages return `"[GU] English text"`. A response in Hindi is therefore **English + one Hindi sentence**.
- The BHASHINI request is incomplete (real pipeline needs a config call to get callback URL + `inferenceApiKey`; header `userPyId`, `authorization` usage is as for the config endpoint only). Untested, almost certainly returns non-200 → silent fallback.
- `schemas/language.py` defines `SpeechToText*` / `TextToSpeech*` but **no endpoint exists**.
- Web: `WeatherGPTChat.tsx` line 74 `recognition.lang = 'en-IN'` hard-coded → **no Hindi speech input**. `AppContext.speakText` creates an utterance without setting `lang`, so Hindi text is spoken with the default (English) voice. No check whether a Hindi voice exists.
- `language_service.py` line 13: Kannada native name is written with Bengali characters (`কನ್ನಡ`), Odia is Bengali (`ওড়িয়া`), Maithili code `"ma"` (should be `mai`).
- Fix: Hindi answers generated directly by the LLM (Gemini handles Hindi/Hinglish), static UI strings translated; Web Speech API with `hi-IN`/`en-IN` and voice-availability detection; honest UI messaging when Hindi voice is unsupported by the browser.

### H3. Risk engine uses wrong inputs and wrong labels
- `alerts/risk_engine.py`: evaluates only *current* hour; rule 1 label `"EVENING_RAIN_LIKELY" if "17:" in timestamp` uses **UTC** `datetime.utcnow()` – i.e. Indian "evening" is 11:30–14:30 UTC; heatwave test is `temp >= 38 or feels_like >= 42`, which is not the IMD definition (plains: Tmax ≥ 40 °C **and** departure ≥ 4.5 °C, or ≥ 45 °C; cold wave thresholds etc.); `HEAVY_RAINFALL` triggers on `rain >= 15` where `rain` is **mm in the last hour/interval**, mixed with the IMD daily-mm categories in RAG; no cold-wave, no flood, no AQI, no forecast-window evaluation.
- Rule IDs in the web (`rain_evening`) vs backend (`EVENING_RAIN_LIKELY`) inconsistent.
- Fix: forecast-window evaluation (next 24–72 h) with sourced thresholds, emitted as `source="Forecast-based estimate (not an official warning)"`.

### H4. Weather service robustness
- `weather_service.get_forecast` resolves location **twice** and calls `get_current_weather`, which resolves location and calls the IMD stub again → 3× work and 2× Open-Meteo calls per forecast. Provider calls are sequential, with no caching, retry or rate-limit handling; `httpx.HTTPError` is not caught → unhandled **500** with a stack trace on any upstream timeout.
- `timezone: auto` is requested but `timestamp` is built from `datetime.utcnow()` (naive UTC, deprecated in 3.12+) instead of API `current.time`.
- `get_forecast` hourly slice is `[:24]` from **00:00 today**, not from the current hour; 7 daily items OK but `forecast_days` is not requested explicitly; AQI, wind gusts, apparent temperature, per-hour UV and daily wind are not requested.
- Daily `uv_index_max` hard-coded (C3).
- `BaseWeatherProvider` is the right seam, but `WeatherService` instantiates concrete providers and `IMDProvider` doesn't implement the base interface.

### H5. Web: failure and loading states
- `refreshWeather` swallows PIN-lookup errors (`catch (e) {}`); state/location may end up inconsistent (location name from one source, coordinates from another).
- No first-run geolocation, no explicit empty state, errors only set `weatherError` which most components do not display; `alert()` used for geolocation errors.
- Chat history is lost on reload (no persistence); a fake welcome message includes fake explainability data.
- `SettingsPanel`/`translations.ts`: ~650 lines of UI strings – verify that Hindi strings are real (not yet checked line by line).
- Weather-condition text uses an incomplete WMO map (`weather_normalizer.WMO_CODE_MAP` lacks codes 56/57/66/67/77/85/86; unknown codes fall back to "Partly cloudy" – wrong).

### H6. Security & configuration
- `.env.example`: `CORS_ORIGINS=["*"]` with `allow_credentials=True` (invalid combination per spec; browsers reject, Starlette echoes origin). Needs explicit origins in production.
- No rate limiting, no input length limits (`ChatRequest.query` unbounded → cost/DoS with LLM keys), no auth, `occupation`/`language` are free strings, `lat/lon` not range-validated (`ge=-90…`).
- API key in Gemini URL (see H1). Keys are read from `.env` only (good) and `.env` is git-ignored (good); `data` / state dirs fine.
- `print()` logging only; no request IDs; exceptions swallowed with `except Exception: pass` in IMD, BHASHINI, geocoding.
- Dependencies unpinned (`>=`), test deps in the runtime requirements, no lock file.
- Dockerfile: runs as root, copies whole repo, wrong module path (C1), no healthcheck.

---

## MEDIUM

- **M1 No database / persistence.** Saved locations, settings, chat history are localStorage only (web) and in-memory (mobile `app_state.dart`). `user_id` accepted but ignored. (PostgreSQL planned for Phase 8 after the above are fixed.)
- **M2 Map** (`GISMap.tsx`): only base tiles (dark / OSM / Esri satellite) + the fake station markers. **No temperature, rain, wind or condition layers** exist. `satellite` tile is not weather satellite. Needs real overlay source (Open-Meteo grid sampling or OpenWeatherMap tiles/RainViewer radar – both have free tiers).
- **M3 AQI** not implemented anywhere though the intent classifier and README mention it (Open-Meteo Air Quality API is free and keyless – recommended).
- **M4 Saved locations** (`AppContext.tsx` lines 98–103) are pre-seeded with four fake entries "Home/Office/Farm/College" for new users.
- **M5 Mobile** (`mobile/lib`):
  - `baseUrl` constant `10.0.2.2` (Android emulator only) – physical device, iOS simulator, web and desktop all fail; no env config.
  - Several screens are static mock UIs (see C3), so there is a mix of real and fake screens.
  - `android/app/src/main/AndroidManifest.xml` – confirm INTERNET permission for release builds (debug manifest has it by default); cleartext HTTP on Android ≥ 9 requires `usesCleartextTraffic`.
  - `package com.example.weathergpt_mobile` is the placeholder; no geolocator/speech/TTS packages in `pubspec.yaml`, so "location permission" and "notification permission" onboarding screens cannot grant anything (UI only).
  - `test/widget_test.dart` not verified (no SDK available).
  - State management is a hand-written `InheritedNotifier` (`app_state_scope.dart`); acceptable, but needs error/loading states.
- **M6 Two web frontends**: `web/src` (React) and `web/weathergpt_app/` (Reflex, `rxconfig.py`, `web/requirements.txt` has `reflex==0.9.9`, `web/reflex.lock/`). README describes only React. Needs your decision: remove or keep (see questions in the final summary).
- **M7 Documentation drift**: README still advertises voice interaction, BHASHINI integration, IMD alerts, climate intelligence as done; `README` line 196 starts backend with a command that fails (C1).
- **M8 Open-Meteo usage** is non-commercial only; the free tier needs attribution (CC-BY 4.0) – not shown in the UI.

## LOW

- `main.py` version `1.0.0` vs web `2.0.0`; `print` banners; `weather_normalizer.imd_warnings: List = []` mutable default; Pydantic v2 `.dict()` deprecated in `context_builder.py`; `datetime.utcnow()` deprecated; `Field` imported unused in several schemas; `backend/app/providers/base.py` imports `WeatherSnapshot` unused.
- Web bundle >500 kB (recharts + leaflet) → code-split per tab.
- Accessibility: icon-only buttons lack `aria-label` in several places (to be checked per component during Phase 11); high-contrast/text-scale settings already exist (keep).
- `docs/WeatherGPT_Project_Documentation.docx` and SIH PDF not reviewed.

## Test inventory (what exists today)

11 backend tests in 5 files. **All 11 fail to collect** (C1). After import repair, 5 of 11 would hit the live Open-Meteo network (`test_weather`, `test_api` current/chat, `test_ai` pipeline), so they are integration tests, not unit tests, and would be flaky/offline-failing. Assertions are weak (`is not None`, `len > 0`). `test_risk_engine` asserts `"HIGH_RAIN_PROBABILITY" in events or "EVENING_RAIN_LIKELY"`, which passes by either branch. There are **no** frontend tests and Flutter has only the template `widget_test.dart`.

---

## Prioritized implementation plan

| Phase | Work | Key files |
|---|---|---|
| **2 – Fix existing** | C1 imports/launch/Docker; remove all fake data (C2, C3, C4 stubs → real or empty states); Optional fields; WMO table; honest labels; error handling (no 500s); first working test suite with mocked HTTP | `backend/app/**`, `web/src/context`, `WeatherHero`, `AlertCenter`, `ModelMatrix`, `GISMap` |
| **3 – Weather & location** | Provider abstraction, caching, retries, rate limit; new location resolver (PIN → name → geocoder, reverse geocode GPS, no silent Kolkata); forecast from current hour; UV/gusts/AQI/sunrise from API; real climate trends from Open-Meteo Archive | `providers/`, `location/`, `services/` |
| **4 – LangGraph agent** | LangGraph graph + tools + session memory; Gemini/Ollama adapter with real timeouts and key in header; deterministic fallback | `ai/` |
| **5 – RAG + personalisation** | Real retrieval (local embeddings or BM25 over a markdown knowledge base with sources), grounded recommendations with explanations | `ai/rag*` |
| **6 – AQI, alerts, maps** | Risk engine on forecast window, official-vs-estimated separation, real map layers | `alerts/`, `GISMap.tsx` |
| **7 – Language & voice** | Hindi/English STT & TTS in browser, honest capability detection, LLM-based translation fallback | `AppContext`, `WeatherGPTChat` |
| **8 – PostgreSQL** | SQLAlchemy + Alembic, 6 tables, optional auth | new `db/` |
| **9 – Flutter** | Configurable base URL, remove mock screens, real flows, build on your machine | `mobile/lib` |
| **10 – Tests, docs, deploy** | Coverage of listed areas, Docker compose, README rewrite | all |

## Decisions I'll default to unless you object

1. Keep `backend/` as the Python root and use `from app…` imports (matches your README); fix tests/Docker accordingly.
2. Remove the Reflex frontend (`web/weathergpt_app`, `rxconfig.py`, `reflex.lock`) only after you confirm; until then it stays untouched.
3. Official alerts: no verified public IMD JSON API exists in the code. Phase 6 will try IMD's public CAP/RSS feeds; if not reachable/parsable they stay "unavailable", never faked.

---

## Phase 2 status (updated 2026-12-14)

Fixed: C1 (imports/launch/Docker/pytest), C2 (fake alerts, fake map stations, fake IMD provider), C3 (hard-coded weather values, confidence, UV, defaults, WMO map; web only), C4 (climate now computed from Open-Meteo ERA5 archive), C5 (no silent Kolkata; real PIN/district from GPS; ranked search), H4 (single provider call, caching, 502 on upstream failure), H5 (loading/error/empty states, global error banner), H6 partly (CORS, input limits, key out of URL), M4 (no seeded saved places), several Low items.
Removed: `ModelMatrix` (entirely fabricated numbers), map "weather layer" buttons and legend (no real overlays existed).
NOT yet fixed: mobile app (Phase 9), forecast-aware chat / LangGraph (Phase 4), real map overlays (Phase 6), risk engine on forecast windows (H3 / Phase 6), Hindi voice (Phase 7), database (Phase 8), Reflex frontend decision (M6).
Verified: 52 backend tests pass (mocked HTTP); web `tsc` and `vite build` pass; UI smoke test in headless Chromium against a local stand-in for Open-Meteo. NOT verified: real Open-Meteo/geocoder calls (sandbox blocked).
