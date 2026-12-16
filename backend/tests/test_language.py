from app.language.bhashini_adapter import bhashini_adapter
from app.ai.llm_adapter import llm_adapter
from app.language.language_service import language_service


def test_language_list_and_scripts():
    langs = {l["code"]: l for l in language_service.get_supported_languages()}
    assert len(langs) >= 22 and {"hi", "bn", "ta", "mai"} <= set(langs)
    assert langs["kn"]["native"] == "ಕನ್ನಡ"
    assert langs["or"]["native"] == "ଓଡ଼ିଆ"


async def test_english_passthrough():
    assert await bhashini_adapter.translate("Heavy rain", "en") == "Heavy rain"


async def test_offline_fallback_returns_text(monkeypatch):
    async def no_translation(*args, **kwargs):
        return None

    monkeypatch.setattr(llm_adapter, "translate_text", no_translation)
    out = await bhashini_adapter.translate("Heavy rain expected", target_lang="hi")
    assert out.startswith("Heavy rain expected")


async def test_gemini_translation_fallback_is_used_for_hindi(monkeypatch):
    async def translate(*args, **kwargs):
        return "भारी बारिश की संभावना है"

    monkeypatch.setattr(llm_adapter, "translate_text", translate)
    out = await bhashini_adapter.translate("Heavy rain expected", target_lang="hi")
    assert out == "भारी बारिश की संभावना है"


async def test_offline_fallback_includes_native_weather_phrase():
    out = await bhashini_adapter.translate("Heavy rain expected", target_lang="hi")
    assert "बारिश" in out
