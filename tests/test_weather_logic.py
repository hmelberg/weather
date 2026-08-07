import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server_code"))

import weather_logic
from weather_logic import WeatherLookupError


def test_parse_date_valid():
    assert weather_logic.parse_date("2024-06-01") == datetime.date(2024, 6, 1)


def test_parse_date_invalid():
    try:
        weather_logic.parse_date("not-a-date")
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_parse_date_rejects_iso_week_format():
    """ISO week-date strings like 2024-W23-6 should be rejected (not YYYY-MM-DD)."""
    try:
        weather_logic.parse_date("2024-W23-6")
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_parse_date_rejects_compact_format():
    """Compact format like 20240601 should be rejected (not YYYY-MM-DD)."""
    try:
        weather_logic.parse_date("20240601")
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_parse_time_valid():
    assert weather_logic.parse_time("14:00") == datetime.time(14, 0)


def test_parse_time_invalid():
    try:
        weather_logic.parse_time("2pm")
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_validate_date_is_historical_rejects_future():
    today = datetime.date(2026, 8, 7)
    try:
        weather_logic.validate_date_is_historical(datetime.date(2026, 8, 10), today=today)
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_validate_date_is_historical_rejects_too_recent():
    today = datetime.date(2026, 8, 7)
    try:
        weather_logic.validate_date_is_historical(datetime.date(2026, 8, 5), today=today)
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_validate_date_is_historical_accepts_valid_past_date():
    today = datetime.date(2026, 8, 7)
    weather_logic.validate_date_is_historical(datetime.date(2024, 6, 1), today=today)


def test_select_geocoding_result_no_results():
    try:
        weather_logic.select_geocoding_result([], country="Norway")
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_select_geocoding_result_matches_country():
    results = [
        {"name": "Bergen", "country": "United States"},
        {"name": "Bergen", "country": "Norway"},
    ]
    result = weather_logic.select_geocoding_result(results, country="Norway")
    assert result["country"] == "Norway"


def test_select_geocoding_result_country_match_is_case_insensitive():
    results = [{"name": "Bergen", "country": "Norway"}]
    result = weather_logic.select_geocoding_result(results, country="norway")
    assert result["country"] == "Norway"


def test_select_geocoding_result_no_country_given_returns_top_result():
    results = [{"name": "Bergen", "country": "Norway"}, {"name": "Bergen", "country": "United States"}]
    result = weather_logic.select_geocoding_result(results, country=None)
    assert result["name"] == "Bergen"
    assert result["country"] == "Norway"


def test_select_geocoding_result_country_not_found():
    results = [{"name": "Bergen", "country": "Norway"}]
    try:
        weather_logic.select_geocoding_result(results, country="Sweden")
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_pick_nearest_hour_exact_match():
    hourly = {"time": ["2024-06-01T13:00", "2024-06-01T14:00", "2024-06-01T15:00"]}
    target = datetime.datetime(2024, 6, 1, 14, 0)
    assert weather_logic.pick_nearest_hour(hourly, target) == 1


def test_pick_nearest_hour_rounds_to_closest():
    hourly = {"time": ["2024-06-01T13:00", "2024-06-01T14:00", "2024-06-01T15:00"]}
    target = datetime.datetime(2024, 6, 1, 14, 40)
    assert weather_logic.pick_nearest_hour(hourly, target) == 2


def test_pick_nearest_hour_ties_prefer_earlier_index():
    hourly = {"time": ["2024-06-01T13:00", "2024-06-01T15:00"]}
    target = datetime.datetime(2024, 6, 1, 14, 0)
    assert weather_logic.pick_nearest_hour(hourly, target) == 0


def test_pick_nearest_hour_no_data_raises():
    try:
        weather_logic.pick_nearest_hour({"time": []}, datetime.datetime(2024, 6, 1, 14, 0))
        assert False, "expected WeatherLookupError"
    except WeatherLookupError:
        pass


def test_build_result_extracts_matching_values():
    place_info = {"name": "Bergen", "country": "Norway"}
    hourly = {
        "time": ["2024-06-01T13:00", "2024-06-01T14:00"],
        "temperature_2m": [10.0, 12.5],
        "precipitation": [0.0, 0.2],
        "wind_speed_10m": [5.0, 6.0],
        "wind_direction_10m": [180, 190],
        "relative_humidity_2m": [80, 78],
    }
    result = weather_logic.build_result(place_info, "2024-06-01", hourly, 1)
    assert result == {
        "resolved_place": "Bergen",
        "resolved_country": "Norway",
        "date": "2024-06-01",
        "hour_used": "2024-06-01T14:00",
        "temperature_c": 12.5,
        "precipitation_mm": 0.2,
        "wind_speed_kmh": 6.0,
        "wind_direction_deg": 190,
        "relative_humidity_pct": 78,
    }


def test_build_result_missing_variable_is_none():
    place_info = {"name": "Bergen", "country": "Norway"}
    hourly = {"time": ["2024-06-01T14:00"], "temperature_2m": [12.5]}
    result = weather_logic.build_result(place_info, "2024-06-01", hourly, 0)
    assert result["temperature_c"] == 12.5
    assert result["precipitation_mm"] is None
    assert result["wind_speed_kmh"] is None
