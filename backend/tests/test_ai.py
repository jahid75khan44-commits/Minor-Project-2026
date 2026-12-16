import pytest
import json
import respx
from httpx import Response

from app.ai.llm_adapter import LLMAdapter
from app.ai.llm_adapter import llm_adapter
from app.ai.intent_classifier import intent_classifier
from app.ai.rag_knowledge_base import rag_knowledge_base
from app.alerts.risk_engine import risk_engine
from app.core.config import settings
from app.schemas.weather import WeatherSnapshot, LocationInfo
from app.services.weathergpt_service import weathergpt_service
from app.schemas.chat import ChatRequest

def test_intent_classification():
    assert intent_classifier.classify("Will it rain this evening?") == "RAIN_QUERY"
    assert intent_classifier.classify("Is there a cyclone warning?") == "WARNING_QUERY"
    assert intent_classifier.classify("What is the crop advisory for paddy?") == "AGRICULTURE_ADVISORY"
    assert intent_classifier.classify("Indore ka mausam batao") == "CURRENT_WEATHER"
    assert intent_classifier.classify("Aaj Indore mein barish hogi?") == "RAIN_QUERY"
    assert intent_classifier.classify("Kal Delhi ka temperature kya hoga?") == "TEMPERATURE_QUERY"
    assert intent_classifier.classify("Weather in Mumbai") == "CURRENT_WEATHER"
    assert intent_classifier.classify("Will it rain tomorrow?") == "RAIN_QUERY"
    assert intent_classifier.classify("Hello, how are you?") == "GENERAL_QUERY"
    assert intent_classifier.classify("What is machine learning?") == "GENERAL_QUERY"


def test_natural_weather_measurement_queries_are_weather_intents():
    cases = {
        "Is it humid and windy outside in Indore?": "HUMIDITY_QUERY",
        "What is the wind like in Pune?": "WIND_QUERY",
        "What is the pressure in Indore?": "PRESSURE_QUERY",
        "How much rain can I expect in Mumbai today?": "RAIN_QUERY",
        "Is it sunny in Chennai?": "WEATHER_CONDITIONS",
        "Will it be warmer tomorrow in Delhi?": "TEMPERATURE_QUERY",
        "What will the weather be like next week?": "FORECAST",
    }
    for query, expected_intent in cases.items():
        intent = intent_classifier.classify(query)
        assert intent == expected_intent
        assert intent_classifier.is_weather_intent(intent)

    assert intent_classifier.classify("Explain machine learning.") == "GENERAL_QUERY"


def test_location_extraction_supports_english_and_hinglish():
    assert weathergpt_service._extract_location("Indore ka mausam batao") == "Indore"
    assert weathergpt_service._extract_location("Aaj Indore mein barish hogi?") == "Indore"
    assert weathergpt_service._extract_location("Kal Delhi ka temperature kya hoga?") == "Delhi"
    assert weathergpt_service._extract_location("Weather in Mumbai") == "Mumbai"
    assert weathergpt_service._extract_location("Will it rain tomorrow in Bhopal?") == "Bhopal"
    assert weathergpt_service._extract_location("Explain today's weather in simple Hindi") is None
    assert intent_classifier.classify("Hello") == "GENERAL_QUERY"
    assert intent_classifier.classify("What is Python?") == "GENERAL_QUERY"
    assert intent_classifier.classify("Explain machine learning.") == "GENERAL_QUERY"
    assert intent_classifier.is_weather_intent("RAIN_QUERY")
    assert not intent_classifier.is_weather_intent("GENERAL_QUERY")

def test_risk_engine():
    dummy_snapshot = WeatherSnapshot(
        location=LocationInfo(name="Test", latitude=22.7196, longitude=75.8577),
        temperature=29.0,
        rain_probability=85.0,
        rain=12.0,
        weather_code=95
    )
    events, actions = risk_engine.evaluate_risk(dummy_snapshot)
    assert "HIGH_RAIN_PROBABILITY" in events or "EVENING_RAIN_LIKELY" in events
    assert "THUNDERSTORM_LIGHTNING_RISK" in events
    assert len(actions) > 0

@pytest.mark.asyncio
async def test_weathergpt_pipeline(mock_om):
    req = ChatRequest(
        query="Will it rain today?",
        location="700001",
        occupation="student",
        language="en"
    )
    res = await weathergpt_service.process_chat_query(req)
    assert res is not None
    assert res.intent == "RAIN_QUERY"
    assert res.answer is not None
    assert res.why_explainability is not None
    assert res.why_explainability.temperature is not None


def test_rag_vector_store_retrieves_document_specific_knowledge():
    results = rag_knowledge_base.retrieve("wired landline phones during lightning")
    assert any("wired landline" in result.lower() for result in results)


@pytest.mark.asyncio
async def test_gemini_accepts_configured_key_and_uses_rag_and_history(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "configured-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-1.5-flash")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    adapter = LLMAdapter()

    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
        ).mock(
            return_value=Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": "Grounded advisory"}]}}
                    ]
                },
            )
        )
        answer, llm_used = await adapter.generate_advisory_response(
            query="What should I do now?",
            intent="RAIN_QUERY",
            location_name="Indore",
            temperature=31.5,
            rain_prob=78,
            weather_desc="Slight rain",
            occupation="student",
            events=["HIGH_RAIN_PROBABILITY"],
            actions=["carry_umbrella_or_raincoat"],
            rag_context=["Avoid wired landline phones during lightning."],
            conversation_history=[
                {"role": "user", "content": "Will it rain?"},
                {"role": "assistant", "content": "Rain is likely."},
            ],
        )

    assert answer == "Grounded advisory"
    assert llm_used is True
    assert route.called
    prompt = json.loads(route.calls[0].request.content)["contents"][0]["parts"][0]["text"]
    assert "Avoid wired landline phones" in prompt
    assert "assistant: Rain is likely." in prompt


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("llm_answer", "expected_llm_used"),
    [
        (
            "I cannot fetch real-time weather data because I am an AI assistant "
            "without live internet browsing capabilities.",
            False,
        ),
        ("It is 99°C with a 100% chance of rain.", False),
        (
            "In Indore it is 31.5°C, humidity is 70%, wind is 12.4 km/h, "
            "and rain probability is 78%.",
            True,
        ),
    ],
)
async def test_weather_llm_response_uses_snapshot_and_rejects_ungrounded_output(
    monkeypatch, llm_answer, expected_llm_used
):
    monkeypatch.setattr(settings, "DEFAULT_LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "configured-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-1.5-flash")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    adapter = LLMAdapter()
    snapshot = WeatherSnapshot(
        location=LocationInfo(name="Indore", latitude=22.72, longitude=75.86),
        temperature=31.5,
        feels_like=34.0,
        humidity=70.0,
        pressure=1008.2,
        wind_speed=12.4,
        wind_gust=25.0,
        rain_probability=78.0,
        rain=1.2,
        weather_desc="Slight rain",
    )

    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
        ).mock(
            return_value=Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": llm_answer}]}}
                    ]
                },
            )
        )
        answer, llm_used = await adapter.generate_advisory_response(
            query="What are the current conditions?",
            intent="CURRENT_WEATHER",
            location_name="Indore",
            temperature=snapshot.temperature,
            rain_prob=snapshot.rain_probability,
            weather_desc=snapshot.weather_desc,
            occupation="general",
            events=[],
            actions=[],
            rag_context=[],
            weather_snapshot=snapshot,
        )

    assert route.called
    assert llm_used is expected_llm_used
    prompt = json.loads(route.calls[0].request.content)["contents"][0]["parts"][0]["text"]
    assert "live weather data has already been fetched" in prompt.lower()
    assert "must use these facts" in prompt.lower()
    assert "Humidity: 70%" in prompt
    assert "Wind speed: 12.4 km/h" in prompt
    if expected_llm_used:
        assert answer == llm_answer
    else:
        assert "31.5°C" in answer
        assert "Humidity: 70%" in answer
        assert "12.4 km/h" in answer
        assert "99°C" not in answer


@pytest.mark.asyncio
async def test_local_provider_skips_external_llms(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_LLM_PROVIDER", "local")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "configured-key")
    adapter = LLMAdapter()

    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
        ).mock(return_value=Response(200, json={"candidates": []}))
        answer, llm_used = await adapter.generate_advisory_response(
            query="Will it rain?",
            intent="RAIN_QUERY",
            location_name="Indore",
            temperature=31.5,
            rain_prob=78,
            weather_desc="Slight rain",
            occupation="student",
            events=["HIGH_RAIN_PROBABILITY"],
            actions=["carry_umbrella_or_raincoat"],
            rag_context=[],
        )

    assert "31.5" in answer
    assert llm_used is False
    assert not route.called


@pytest.mark.asyncio
async def test_general_query_uses_gemini_without_weather_api(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "configured-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-1.5-flash")
    monkeypatch.setattr(llm_adapter, "provider", "gemini")

    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
        ).mock(
            return_value=Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": "Python is a general-purpose language."}]}}
                    ]
                },
            )
        )
        response = await weathergpt_service.process_chat_query(
            ChatRequest(query="What is Python?", language="en")
        )

    assert response.intent == "GENERAL_QUERY"
    assert response.answer == "Python is a general-purpose language."
    assert response.weather_snapshot is None
    assert response.why_explainability is None
    assert response.answer_basis == "general_ai"
    assert response.llm_used is True
    assert route.called
