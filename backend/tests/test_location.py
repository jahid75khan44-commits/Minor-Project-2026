import pytest
import respx
from httpx import Response

from app.core.errors import InvalidLocationQuery, LocationNotFound
from app.location.location_engine import location_engine
from tests.conftest import GEOCODE


async def test_pin_resolves():
    loc = await location_engine.resolve_location("452001")
    assert loc.pincode == "452001" and loc.state == "Madhya Pradesh"


async def test_pin_inside_sentence():
    loc = await location_engine.resolve_location("near 700001 please")
    assert loc.pincode == "700001"


async def test_district_name_offline_no_kolkata_fallback():
    loc = await location_engine.resolve_location("Indore")
    assert loc.district == "Indore" and 22 < loc.latitude < 23.5  # not Kolkata (22.57, 88.36)
    assert loc.longitude < 80


async def test_gps_gives_real_pin_not_700001():
    loc = await location_engine.resolve_location(lat=22.7196, lon=75.8577)  # Indore
    assert loc.district == "Indore"
    assert loc.pincode != "700001"


async def test_gps_far_from_any_pin_has_no_fake_pin():
    loc = await location_engine.resolve_location(lat=10.0, lon=60.0)
    assert loc.pincode is None and loc.district is None


async def test_unknown_place_raises_not_kolkata():
    with respx.mock() as m:
        m.get(GEOCODE).mock(return_value=Response(200, json={}))
        with pytest.raises(LocationNotFound):
            await location_engine.resolve_location("Qzxwvutsr Nowhere")


async def test_geocoder_down_raises_not_kolkata():
    with respx.mock() as m:
        m.get(GEOCODE).mock(return_value=Response(500))
        with pytest.raises(LocationNotFound):
            await location_engine.resolve_location("Qzxwvutsr Nowhere")


async def test_geocoder_used_with_india_filter():
    with respx.mock() as m:
        route = m.get(GEOCODE).mock(return_value=Response(200, json={"results": [
            {"name": "Zzzville", "admin1": "Kerala", "latitude": 10.5, "longitude": 76.2}]}))
        loc = await location_engine.resolve_location("Zzzville")
        assert route.calls.last.request.url.params["countryCode"] == "IN"
        assert loc.state == "Kerala" and loc.latitude == 10.5


async def test_empty_and_out_of_range():
    with pytest.raises(InvalidLocationQuery):
        await location_engine.resolve_location("   ")
    with pytest.raises(InvalidLocationQuery):
        await location_engine.resolve_location(lat=95, lon=10)
