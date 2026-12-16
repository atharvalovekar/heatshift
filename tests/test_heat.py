from heatshift.heat import band, heat_index_c, productivity


def test_heat_index_matches_noaa_table():
    # NWS table: 96°F (35.6°C) at 50% RH -> about 108°F (42.2°C)
    assert abs(heat_index_c(35.56, 50) - 42.2) < 0.6


def test_mild_weather_uses_simple_formula():
    assert abs(heat_index_c(20, 50) - 19.6) < 1.0


def test_bands_and_productivity_are_monotonic():
    assert band(30) == "caution" and band(45) == "danger" and band(60) == "extreme danger"
    vals = [productivity(x) for x in (25, 35, 45, 60)]
    assert vals == sorted(vals, reverse=True)
