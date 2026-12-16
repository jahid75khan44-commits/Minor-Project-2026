from app.location.pincode_service import pincode_service, haversine_km


def test_index_loaded():
    pincode_service.load_data()
    assert len(pincode_service.offices) > 19000


def test_known_pin_indore():
    p = pincode_service.get_by_pincode("452001")
    assert p.district == "Indore" and p.state == "Madhya Pradesh"
    assert 22.5 < p.latitude < 23.0 and 75.5 < p.longitude < 76.2


def test_unknown_pin():
    assert pincode_service.get_by_pincode("999999") is None


def test_get_does_not_mutate_cache():
    a = pincode_service.get_by_pincode("700001")
    a.latitude = 0.0
    b = pincode_service.get_by_pincode("700001")
    assert b.latitude != 0.0


def test_all_pin_coordinates_inside_india_box():
    for pin, (lat, lon) in pincode_service.pin_coords.items():
        assert 6.0 <= lat <= 37.5 and 68.0 <= lon <= 97.5, pin


def test_search_ranks_exact_first_and_min_length():
    assert pincode_service.search_by_name("ab") == []
    res = pincode_service.search_by_name("Indore")
    assert res and res[0].district == "Indore" or "Indore" in res[0].office_name


def test_nearest_kolkata_and_ocean():
    near = pincode_service.nearest(22.5726, 88.3639)
    assert near and near[0].district == "Kolkata"
    assert pincode_service.nearest(10.0, 60.0) is None  # Arabian sea, far from any PIN


def test_haversine():
    assert abs(haversine_km(28.6139, 77.2090, 19.0760, 72.8777) - 1150) < 30  # Delhi-Mumbai ~1150 km
