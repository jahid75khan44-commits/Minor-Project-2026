import re
from datetime import date
from typing import Dict, Any, List, Optional
from app.schemas.chat import ChatRequest, ChatResponse, ExplainabilityDetails
from app.services.weather_service import weather_service
from app.ai.intent_classifier import intent_classifier
from app.alerts.risk_engine import risk_engine
from app.ai.advisory_profiles import advisory_profiles
from app.ai.rag_knowledge_base import rag_knowledge_base
from app.ai.llm_adapter import llm_adapter
from app.language.bhashini_adapter import bhashini_adapter
from app.core.errors import ProviderUnavailable

class WeatherGPTService:
    def __init__(self):
        self._session_locations: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _extract_location(query: str) -> Optional[str]:
        text = re.sub(r"[?!,;:.]+$", "", query.strip())
        patterns = (
            r"\b(?:weather|mausam|temperature|taapman|tapman|rain|barish|baarish|forecast)\s+"
            r"(?:in|for|at|near)\s+([A-Za-z][A-Za-z\s\-]{1,80})",
            r"\b(?:in|for|at|near)\s+([A-Za-z][A-Za-z\s\-]{1,80})",
            r"\b(?:aaj|kal|parson|today|tomorrow)\s+([A-Za-z][A-Za-z\s\-]{1,50})\s+"
            r"(?:mein|me|ka|ke)\s+(?:barish|rain|mausam|weather|temperature|taapman|tapman)",
            r"\b([A-Za-z][A-Za-z\s\-]{1,50})\s+(?:ka|ki|ke)\s+"
            r"(?:mausam|weather|temperature|taapman|tapman|rain|barish|baarish)",
            r"\b([A-Za-z][A-Za-z\s\-]{1,50})\s+(?:mein|me)\s+"
            r"(?:barish|rain|mausam|weather|temperature|taapman|tapman)",
        )
        stop_words = (
            "tomorrow", "today", "tonight", "weekend", "evening", "morning",
            "afternoon", "should", "will", "can", "is", "are", "kya", "hoga",
            "hogi", "rahega", "rahegi", "batao", "bataye", "please", "simple",
            "hindi", "english",
        )
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if not match:
                continue
            candidate = match.group(1).strip(" ,")
            candidate = re.split(
                r"\b(?:"
                + "|".join(stop_words)
                + r")\b",
                candidate,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip(" ,")
            candidate = re.sub(r"\s+", " ", candidate).strip()
            if candidate:
                return candidate
        return None

    @staticmethod
    def _select_forecast_day(query: str, daily):
        q = query.lower()
        if "tomorrow" in q or "kal" in q:
            return daily[1] if len(daily) > 1 else None
        if "weekend" in q:
            for item in daily:
                try:
                    day = date.fromisoformat(item.date)
                    if day.weekday() in (5, 6):
                        return item
                except ValueError:
                    continue
        if "next" in q and "week" in q:
            return daily[6] if len(daily) > 6 else None
        return None

    @staticmethod
    def _forecast_context(query: str, forecast):
        q = query.lower()
        target_day = WeatherGPTService._select_forecast_day(query, forecast.daily)
        if target_day:
            return (
                "forecast",
                target_day.date,
                (
                    f"forecast for {target_day.date}: "
                    f"{target_day.weather_desc or 'condition unavailable'}, "
                    f"temperature {target_day.temp_min}–{target_day.temp_max}°C, "
                    f"rain probability {target_day.rain_probability}%"
                ),
            )

        if "evening" in q or "tonight" in q or "shaam" in q or "raat" in q:
            evening = None
            for item in forecast.hourly:
                try:
                    hour = int(item.time[11:13])
                except (TypeError, ValueError):
                    continue
                if 17 <= hour <= 21:
                    evening = item
                    break
            if evening:
                return (
                    "forecast",
                    evening.time[:10],
                    (
                        f"evening forecast at {evening.time}: "
                        f"{evening.weather_desc or 'condition unavailable'}, "
                        f"temperature {evening.temperature}°C, "
                        f"rain probability {evening.rain_probability}%"
                    ),
                )

        if (
            "7-day" in q
            or "7 day" in q
            or "week" in q
            or "saat din" in q
            or "hafta" in q
        ):
            summaries = [
                (
                    f"{item.date}: {item.weather_desc or 'condition unavailable'}, "
                    f"{item.temp_min}–{item.temp_max}°C, "
                    f"rain {item.rain_probability}%"
                )
                for item in forecast.daily
            ]
            if summaries:
                return "forecast", forecast.daily[-1].date, "7-day forecast: " + "; ".join(summaries)

        return "current_conditions", None, None

    def _session_location(self, req: ChatRequest) -> Dict[str, Any]:
        if req.location or (req.latitude is not None and req.longitude is not None):
            context = {
                "location": req.location,
                "latitude": req.latitude,
                "longitude": req.longitude,
            }
            if req.session_id:
                self._session_locations[req.session_id] = context
            return context
        if req.session_id and req.session_id in self._session_locations:
            return self._session_locations[req.session_id]
        return {"location": None, "latitude": None, "longitude": None}

    async def process_chat_query(
        self,
        req: ChatRequest,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> ChatResponse:
        # Step 1: Classify Intent
        intent = intent_classifier.classify(req.query)

        if not intent_classifier.is_weather_intent(intent):
            raw_answer_en, llm_used = await llm_adapter.generate_general_response(
                req.query,
                conversation_history=conversation_history,
            )
            target_lang = req.language or "en"
            final_answer = await bhashini_adapter.translate(
                raw_answer_en,
                target_lang=target_lang,
            )
            return ChatResponse(
                query=req.query,
                intent=intent,
                language=target_lang,
                location_name=None,
                answer=final_answer,
                weather_snapshot=None,
                detected_events=[],
                recommended_actions=[],
                why_explainability=None,
                llm_used=llm_used,
                answer_basis="general_ai",
                target_date=None,
            )

        # Step 2: Resolve location from request, query text, or session context.
        context = self._session_location(req)
        extracted_location = self._extract_location(req.query)
        location_query = extracted_location or context["location"]
        lat = None if extracted_location else context["latitude"]
        lon = None if extracted_location else context["longitude"]
        try:
            forecast = await weather_service.get_forecast(
                location_query=location_query,
                lat=lat,
                lon=lon,
            )
        except ProviderUnavailable:
            target_lang = req.language or "en"
            fallback = (
                "Live weather data is temporarily unavailable from Open-Meteo. "
                "I cannot provide a verified current or forecast value right now. "
                "Please try again shortly."
            )
            final_answer = await bhashini_adapter.translate(
                fallback,
                target_lang=target_lang,
            )
            return ChatResponse(
                query=req.query,
                intent=intent,
                language=target_lang,
                location_name=location_query or "Requested location",
                answer=final_answer,
                weather_snapshot=None,
                detected_events=[],
                recommended_actions=[],
                why_explainability=None,
                llm_used=False,
                answer_basis="weather_unavailable",
                target_date=None,
            )
        snapshot = forecast.current

        # Step 3: Run Weather Rule & Risk Engine
        events, rule_actions = risk_engine.evaluate_risk(snapshot)

        # Step 4: Run Occupation Advisory Engine
        occupation = req.occupation or "general"
        profile_advisories = advisory_profiles.get_advisory(occupation, events)
        all_actions = sorted(set(rule_actions + profile_advisories))

        # Step 5: Retrieve RAG Meteorological Knowledge
        rag_context = rag_knowledge_base.retrieve(req.query)

        # Step 6: Generate LLM Advisory Response (with safe local rule-engine fallback)
        answer_basis, target_date, forecast_context = self._forecast_context(
            req.query,
            forecast,
        )

        raw_answer_en, llm_used = await llm_adapter.generate_advisory_response(
            query=req.query,
            intent=intent,
            location_name=snapshot.location.name,
            temperature=snapshot.temperature,
            rain_prob=snapshot.rain_probability,
            weather_desc=snapshot.weather_desc,
            occupation=occupation,
            events=events,
            actions=all_actions,
            rag_context=rag_context,
            forecast_context=forecast_context,
            answer_basis=answer_basis,
            conversation_history=conversation_history,
            weather_snapshot=snapshot,
        )

        # Step 7: Translate to target Indian language via BHASHINI Adapter
        target_lang = req.language or "en"
        final_answer = await bhashini_adapter.translate(raw_answer_en, target_lang=target_lang)

        # Step 8: Build Explainable "Why?" Details
        explainability = ExplainabilityDetails(
            temperature=snapshot.temperature,
            rain_probability=snapshot.rain_probability,
            rain_mm=snapshot.rain,
            wind_kmh=snapshot.wind_speed,
            uv_index=snapshot.uv_index,
            weather_code=snapshot.weather_code,
            weather_desc=snapshot.weather_desc,
            data_source=snapshot.source,
            nwp_model=snapshot.model,
            updated_at=snapshot.observed_at,
            active_warnings=snapshot.warnings,
            matched_rules=events
        )

        return ChatResponse(
            query=req.query,
            intent=intent,
            language=target_lang,
            location_name=snapshot.location.name,
            answer=final_answer,
            weather_snapshot=snapshot,
            detected_events=events,
            recommended_actions=all_actions,
            why_explainability=explainability,
            llm_used=llm_used,
            answer_basis=answer_basis,
            target_date=target_date,
        )

weathergpt_service = WeatherGPTService()
