import logging
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings
from app.schemas.weather import WeatherSnapshot

logger = logging.getLogger(__name__)

_LIVE_WEATHER_DISCLAIMER = re.compile(
    r"\b(?:cannot|can't|unable to|do not|don't|lack(?:s)?)\b"
    r".{0,120}\b(?:fetch\w*|access\w*|retrieve\w*|provide\w*|see|browse\w*|"
    r"internet|live|real[- ]time|capabilit\w*)\b",
    re.IGNORECASE | re.DOTALL,
)
_MEASURED_VALUE = re.compile(
    r"(?P<value>-?\d+(?:\.\d+)?)\s*"
    r"(?P<unit>°\s*[CF]\b|(?<!\w)[CF]\b|degrees?(?:\s*(?:Celsius|Fahrenheit))?\b|"
    r"Celsius\b|Fahrenheit\b|%|percent\b|mm\b|millimeters?\b|"
    r"km/?h\b|km\s+per\s+hour\b|kph\b|m/s\b|mph\b|"
    r"hpa\b|mbar\b|km\b|meters?\b|m\b)",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"(?<!\w)-?\d+(?:\.\d+)?(?!\w)")


class LLMAdapter:
    def __init__(self):
        self.provider = settings.DEFAULT_LLM_PROVIDER.lower()
        self.gemini_key = settings.GEMINI_API_KEY
        self.openai_key = settings.OPENAI_API_KEY

    @staticmethod
    def _gemini_model() -> str:
        model = (settings.GEMINI_MODEL or "gemini-3.5-flash-lite").strip()
        if model in ("gemini-1.5-flash", "gemini-2.0-flash"):
            return "gemini-3.5-flash-lite"
        return model

    async def generate_general_response(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> tuple:
        if self.provider == "local":
            return "General AI answers are disabled because the local provider is selected.", False

        if self.provider == "gemini":
            gemini_key = (settings.GEMINI_API_KEY or self.gemini_key).strip()
            if not gemini_key:
                return "Gemini API key is not configured.", False
            try:
                response = await self._call_gemini_general(
                    query,
                    gemini_key,
                    conversation_history,
                )
                if response:
                    return response, True
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                logger.warning("Gemini general response failed: %s", exc)
            return "Gemini is temporarily unavailable. Check the API key, quota, and billing.", False

        if self.provider == "openai":
            openai_key = (settings.OPENAI_API_KEY or self.openai_key).strip()
            if openai_key:
                try:
                    response = await self._call_openai_general(
                        query,
                        openai_key,
                        conversation_history,
                    )
                    if response:
                        return response, True
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    logger.warning("OpenAI general response failed: %s", exc)
            return "OpenAI API key is unavailable or the provider is temporarily unreachable.", False

        if self.provider == "ollama":
            try:
                response = await self._call_ollama_general(query, conversation_history)
                if response:
                    return response, True
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                logger.warning("Ollama general response failed: %s", exc)
            return "Ollama is unavailable. Check that it is running and the configured model exists.", False

        return "The configured AI provider is not supported.", False

    async def translate_text(
        self,
        text: str,
        target_lang: str,
        source_lang: str = "en",
    ) -> Optional[str]:
        if target_lang.lower() == source_lang.lower():
            return text
        gemini_key = (settings.GEMINI_API_KEY or self.gemini_key).strip()
        if not gemini_key:
            return None
        try:
            return await self._call_gemini_translation(
                text,
                target_lang,
                source_lang,
                gemini_key,
            )
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Gemini translation failed: %s", exc)
            return None

    async def generate_advisory_response(
        self,
        query: str,
        intent: str,
        location_name: str,
        temperature: Optional[float],
        rain_prob: Optional[float],
        weather_desc: str,
        occupation: str,
        events: List[str],
        actions: List[str],
        rag_context: List[str],
        forecast_context: Optional[str] = None,
        answer_basis: str = "current_conditions",
        conversation_history: Optional[List[Dict[str, Any]]] = None,
        weather_snapshot: Optional[WeatherSnapshot] = None,
    ) -> tuple:
        """
        Generate an advisory with provider-specific configuration and a deterministic
        rule-engine fallback.
        """
        if self.provider == "local":
            return self._rule_engine_synthesizer(
                query,
                location_name,
                temperature,
                rain_prob,
                weather_desc,
                occupation,
                events,
                actions,
                rag_context,
                forecast_context,
                answer_basis,
                weather_snapshot,
            ), False

        prompt_context = list(rag_context)
        if weather_snapshot is not None:
            prompt_context.append(self._format_weather_snapshot(weather_snapshot))

        provider_order = {
            "gemini": ("gemini", "openai"),
            "openai": ("openai", "gemini"),
            "ollama": ("ollama",),
        }.get(self.provider)
        if provider_order is None:
            logger.warning("Unknown LLM provider %s; using local fallback", self.provider)
            provider_order = ()

        for provider in provider_order:
            try:
                if provider == "gemini":
                    gemini_key = (settings.GEMINI_API_KEY or self.gemini_key).strip()
                    if not gemini_key:
                        continue
                    response = await self._call_gemini(
                        query,
                        intent,
                        location_name,
                        temperature,
                        rain_prob,
                        weather_desc,
                        occupation,
                        events,
                        actions,
                        prompt_context,
                        gemini_key,
                        forecast_context,
                        answer_basis,
                        conversation_history,
                    )
                elif provider == "openai":
                    openai_key = (settings.OPENAI_API_KEY or self.openai_key).strip()
                    if not openai_key:
                        continue
                    response = await self._call_openai(
                        query,
                        intent,
                        location_name,
                        temperature,
                        rain_prob,
                        weather_desc,
                        occupation,
                        events,
                        actions,
                        prompt_context,
                        openai_key,
                        forecast_context,
                        answer_basis,
                        conversation_history,
                    )
                else:
                    response = await self._call_ollama(
                        query,
                        intent,
                        location_name,
                        temperature,
                        rain_prob,
                        weather_desc,
                        occupation,
                        events,
                        actions,
                        prompt_context,
                        forecast_context,
                        answer_basis,
                        conversation_history,
                    )

                if response:
                    if weather_snapshot and self._weather_response_is_ungrounded(
                        response,
                        weather_snapshot,
                        forecast_context,
                        rag_context,
                    ):
                        logger.warning(
                            "%s response was not grounded in fetched weather data; "
                            "using the local weather summary.",
                            provider.capitalize(),
                        )
                        return self._rule_engine_synthesizer(
                            query,
                            location_name,
                            temperature,
                            rain_prob,
                            weather_desc,
                            occupation,
                            events,
                            actions,
                            rag_context,
                            forecast_context,
                            answer_basis,
                            weather_snapshot,
                        ), False
                    return response, True
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                logger.warning("%s API call failed: %s", provider.capitalize(), exc)

        return self._rule_engine_synthesizer(
            query,
            location_name,
            temperature,
            rain_prob,
            weather_desc,
            occupation,
            events,
            actions,
            rag_context,
            forecast_context,
            answer_basis,
            weather_snapshot,
        ), False

    @staticmethod
    def _format_weather_snapshot(snapshot: WeatherSnapshot) -> str:
        lines = [
            "Verified live weather snapshot fetched for this request "
            f"(source: {snapshot.source}; location: {snapshot.location.name})."
        ]
        if snapshot.observed_at:
            lines.append(f"Observation time: {snapshot.observed_at}")

        measurements = (
            ("Temperature", snapshot.temperature, "°C"),
            ("Feels-like temperature", snapshot.feels_like, "°C"),
            ("Humidity", snapshot.humidity, "%"),
            ("Pressure", snapshot.pressure, "hPa"),
            ("Wind speed", snapshot.wind_speed, "km/h"),
            ("Wind direction", snapshot.wind_direction, "°"),
            ("Wind gust", snapshot.wind_gust, "km/h"),
            ("Visibility", snapshot.visibility, "m"),
            ("Cloud cover", snapshot.cloud_cover, "%"),
            ("Rainfall", snapshot.rain, "mm"),
            ("Rain probability", snapshot.rain_probability, "%"),
            ("UV index", snapshot.uv_index, ""),
        )
        for label, value, unit in measurements:
            if value is None:
                continue
            formatted_unit = (
                unit
                if unit.startswith(("°", "%")) or not unit
                else f" {unit}"
            )
            lines.append(f"{label}: {value:g}{formatted_unit}")
        if snapshot.weather_desc:
            lines.append(f"Weather condition: {snapshot.weather_desc}")
        if snapshot.warnings:
            lines.append(
                "Warnings: "
                + "; ".join(
                    f"{warning.level}: {warning.headline or warning.description}"
                    for warning in snapshot.warnings
                )
            )
        return "\n".join(lines)

    @classmethod
    def _weather_response_is_ungrounded(
        cls,
        response: str,
        snapshot: WeatherSnapshot,
        forecast_context: Optional[str],
        rag_context: List[str],
    ) -> bool:
        if _LIVE_WEATHER_DISCLAIMER.search(response):
            return True

        evidence = "\n".join(
            (
                cls._format_weather_snapshot(snapshot),
                forecast_context or "",
                *rag_context,
            )
        )
        evidence_numbers = {
            cls._normalize_number(match.group())
            for match in _NUMBER.finditer(evidence)
        }
        if any(
            cls._normalize_number(match.group()) not in evidence_numbers
            for match in _NUMBER.finditer(response)
        ):
            return True

        evidence_values: Dict[str, set[Decimal]] = {}
        for match in _MEASURED_VALUE.finditer(evidence):
            number = cls._normalize_number(match.group("value"))
            kind = cls._measurement_kind(match.group("unit"))
            if number is not None and kind:
                evidence_values.setdefault(kind, set()).add(number)
        for match in _MEASURED_VALUE.finditer(response):
            number = cls._normalize_number(match.group("value"))
            kind = cls._measurement_kind(match.group("unit"))
            if number is None or kind not in evidence_values or number not in evidence_values[kind]:
                return True
        return False

    @staticmethod
    def _measurement_kind(unit: str) -> Optional[str]:
        normalized = re.sub(r"\s+", "", unit.lower())
        if normalized in ("°f", "f", "fahrenheit", "degreefahrenheit", "degreesfahrenheit"):
            return "temperature_f"
        if normalized in ("°c", "c", "celsius", "degree", "degrees", "degreecelsius", "degreescelsius"):
            return "temperature_c"
        if normalized in ("%", "percent"):
            return "percentage"
        if normalized in ("mm", "millimeter", "millimeters"):
            return "precipitation"
        if normalized in ("km/h", "kmh", "kph", "kmperhour"):
            return "wind_speed_kmh"
        if normalized == "m/s":
            return "wind_speed_mps"
        if normalized == "mph":
            return "wind_speed_mph"
        if normalized == "hpa":
            return "pressure_hpa"
        if normalized == "mbar":
            return "pressure_mbar"
        if normalized == "km":
            return "distance_km"
        if normalized in ("m", "meter", "meters"):
            return "distance_m"
        return None

    @staticmethod
    def _normalize_number(value: str) -> Optional[Decimal]:
        try:
            return Decimal(value).normalize()
        except InvalidOperation:
            return None

    def _rule_engine_synthesizer(
        self,
        query: str,
        location: str,
        temp: Optional[float],
        rain_prob: Optional[float],
        weather_desc: str,
        occupation: str,
        events: List[str],
        actions: List[str],
        rag_context: List[str],
        forecast_context: Optional[str] = None,
        answer_basis: str = "current_conditions",
        weather_snapshot: Optional[WeatherSnapshot] = None,
    ) -> str:
        if temp is None and not weather_desc and not forecast_context:
            answer = f"Current weather data for {location} is unavailable right now."
        elif answer_basis != "current_conditions" and forecast_context:
            action_text = ""
            if actions:
                action_text = " Recommended: " + "; ".join(
                    action.replace("_", " ") for action in actions
                ) + "."
            answer = f"In {location}, {forecast_context}.{action_text}"
        else:
            parts = [f"In {location}, current conditions"]
            if weather_desc:
                parts.append(f": {weather_desc.lower()}")
            if temp is not None:
                parts.append(f", {temp}°C")
            intro = "".join(parts) + "."
            if rain_prob is None:
                rain_msg = " Rain probability is not available."
            elif rain_prob >= 70:
                rain_msg = f" High chance of rain ({rain_prob:.0f}% this hour)."
            elif rain_prob >= 40:
                rain_msg = f" Rain is possible ({rain_prob:.0f}% this hour)."
            else:
                rain_msg = f" Low chance of rain ({rain_prob:.0f}% this hour)."

            action_str = ""
            if actions:
                clean_actions = [action.replace("_", " ") for action in actions]
                action_str = (
                    f" Recommended actions for {occupation}s: "
                    + "; ".join(clean_actions)
                    + "."
                )
            answer = f"{intro}{rain_msg}{action_str}"

        if weather_snapshot and answer_basis == "current_conditions":
            observed_measurements = (
                ("Humidity", weather_snapshot.humidity, "%"),
                ("Wind speed", weather_snapshot.wind_speed, " km/h"),
                ("Wind gust", weather_snapshot.wind_gust, " km/h"),
                ("Pressure", weather_snapshot.pressure, " hPa"),
            )
            available_measurements = [
                f"{label}: {value:g}{unit}"
                for label, value, unit in observed_measurements
                if value is not None
            ]
            if available_measurements:
                answer += " " + "; ".join(available_measurements) + "."

        knowledge = " ".join(rag_context).strip()
        if knowledge:
            answer += f" Related guidance: {knowledge[:280].rstrip()}."
        return answer

    @staticmethod
    def _build_prompt(
        query: str,
        intent: str,
        location: str,
        temp: Optional[float],
        rain_prob: Optional[float],
        weather_desc: str,
        occupation: str,
        events: List[str],
        actions: List[str],
        rag_context: List[str],
        forecast_context: Optional[str],
        answer_basis: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        history_lines = []
        for message in conversation_history or []:
            role = str(message.get("role", "user")).strip().lower()
            content = str(message.get("content", "")).strip()
            if content:
                history_lines.append(f"{role}: {content}")

        history = "\n".join(history_lines) or "No prior messages."
        knowledge = "\n".join(rag_context) or "No additional meteorological guidance."
        return (
            "You are WeatherGPT, an authoritative Indian weather intelligence assistant.\n"
            "When a verified live weather snapshot is supplied, live weather data has "
            "already been fetched for this request and you must use these facts to answer. "
            "Never claim that you cannot access live weather data, browse the internet, "
            "or fetch current conditions. Use only supplied verified weather facts and "
            "meteorological guidance. Do not invent, estimate, convert, or alter weather "
            "values or official alerts; if a requested value is absent, say it is unavailable.\n"
            "For follow-up questions, resolve omitted subjects, locations, or dates from "
            "conversation history. Do not repeat the previous answer verbatim; acknowledge "
            "the prior context and provide a concise, distinct response.\n"
            f"Intent: {intent}\n"
            f"Answer basis: {answer_basis}\n"
            f"Location: {location}\n"
            f"Temperature: {temp}°C, Weather: {weather_desc}, "
            f"Rain Probability: {rain_prob}%\n"
            f"User Occupation: {occupation}\n"
            f"Detected Events: {events}\n"
            f"Recommended Actions: {actions}\n"
            f"Forecast Context: {forecast_context or 'Not requested'}\n"
            f"Weather Knowledge:\n{knowledge}\n"
            f"Conversation History:\n{history}\n"
            f"User Question: {query}\n"
            "Respond in 2-3 concise sentences, personalized to the user and grounded in "
            "the supplied facts."
        )

    async def _call_gemini(
        self,
        query: str,
        intent: str,
        location: str,
        temp: Optional[float],
        rain_prob: Optional[float],
        weather_desc: str,
        occupation: str,
        events: List[str],
        actions: List[str],
        rag_context: List[str],
        api_key: str,
        forecast_context: Optional[str],
        answer_basis: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        model = self._gemini_model()
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        prompt = self._build_prompt(
            query,
            intent,
            location,
            temp,
            rain_prob,
            weather_desc,
            occupation,
            events,
            actions,
            rag_context,
            forecast_context,
            answer_basis,
            conversation_history,
        )
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"x-goog-api-key": api_key},
            )
            if response.status_code == 200:
                data = response.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        text = parts[0].get("text", "").strip()
                        if text:
                            return text
            else:
                logger.warning("Gemini HTTP %s", response.status_code)
        return None

    async def _call_gemini_general(
        self,
        query: str,
        api_key: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        history_lines = []
        for message in conversation_history or []:
            role = str(message.get("role", "user")).strip().lower()
            content = str(message.get("content", "")).strip()
            if content:
                history_lines.append(f"{role}: {content}")
        history = "\n".join(history_lines) or "No prior messages."
        prompt = (
            "You are WeatherGPT, a helpful general-purpose AI assistant for India. "
            "Answer the user's question directly and accurately. "
            "Do not claim to use live weather data unless the question is about weather. "
            "Keep the answer concise and useful.\n"
            f"Conversation History:\n{history}\n"
            f"User Question: {query}\n"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 350},
        }
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._gemini_model()}:generateContent"
        )
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"x-goog-api-key": api_key},
            )
            if response.status_code == 200:
                candidates = response.json().get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        text = parts[0].get("text", "").strip()
                        if text:
                            return text
            else:
                logger.warning("Gemini general HTTP %s", response.status_code)
        return None

    async def _call_gemini_translation(
        self,
        text: str,
        target_lang: str,
        source_lang: str,
        api_key: str,
    ) -> Optional[str]:
        prompt = (
            f"Translate the following text from {source_lang} to {target_lang}. "
            "Preserve names, numbers, units, and formatting. Return only the translation.\n"
            f"Text:\n{text}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 350},
        }
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._gemini_model()}:generateContent"
        )
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"x-goog-api-key": api_key},
            )
            if response.status_code == 200:
                candidates = response.json().get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        text = parts[0].get("text", "").strip()
                        if text:
                            return text
            else:
                logger.warning("Gemini translation HTTP %s", response.status_code)
        return None

    async def _call_openai_general(
        self,
        query: str,
        api_key: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        history = "\n".join(
            f"{message.get('role', 'user')}: {message.get('content', '')}"
            for message in conversation_history or []
        )
        payload = {
            "model": settings.OPENAI_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": "Answer the user's question directly and accurately.",
                },
                {"role": "user", "content": f"{history}\nUser: {query}"},
            ],
            "max_tokens": 350,
        }
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {api_key}"},
            )
            if response.status_code == 200:
                return response.json()["choices"][0]["message"]["content"].strip()
            logger.warning("OpenAI general HTTP %s", response.status_code)
        return None

    async def _call_ollama_general(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        history = "\n".join(
            f"{message.get('role', 'user')}: {message.get('content', '')}"
            for message in conversation_history or []
        )
        payload = {
            "model": settings.OLLAMA_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": "Answer the user's question directly and accurately.",
                },
                {"role": "user", "content": f"{history}\nUser: {query}"},
            ],
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
                json=payload,
            )
            if response.status_code == 200:
                return response.json()["message"]["content"].strip()
            logger.warning("Ollama general HTTP %s", response.status_code)
        return None

    async def _call_openai(
        self,
        query: str,
        intent: str,
        location: str,
        temp: Optional[float],
        rain_prob: Optional[float],
        weather_desc: str,
        occupation: str,
        events: List[str],
        actions: List[str],
        rag_context: List[str],
        api_key: str,
        forecast_context: Optional[str],
        answer_basis: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        url = "https://api.openai.com/v1/chat/completions"
        prompt = self._build_prompt(
            query,
            intent,
            location,
            temp,
            rain_prob,
            weather_desc,
            occupation,
            events,
            actions,
            rag_context,
            forecast_context,
            answer_basis,
            conversation_history,
        )
        payload = {
            "model": settings.OPENAI_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 150,
        }
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {api_key}"},
            )
            if response.status_code == 200:
                return response.json()["choices"][0]["message"]["content"].strip()
            logger.warning("OpenAI HTTP %s", response.status_code)
        return None

    async def _call_ollama(
        self,
        query: str,
        intent: str,
        location: str,
        temp: Optional[float],
        rain_prob: Optional[float],
        weather_desc: str,
        occupation: str,
        events: List[str],
        actions: List[str],
        rag_context: List[str],
        forecast_context: Optional[str],
        answer_basis: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
        prompt = self._build_prompt(
            query,
            intent,
            location,
            temp,
            rain_prob,
            weather_desc,
            occupation,
            events,
            actions,
            rag_context,
            forecast_context,
            answer_basis,
            conversation_history,
        )
        payload = {
            "model": settings.OLLAMA_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=payload)
            if response.status_code == 200:
                return response.json()["message"]["content"].strip()
            logger.warning("Ollama HTTP %s", response.status_code)
        return None


llm_adapter = LLMAdapter()
