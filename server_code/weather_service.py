import datetime

import anvil.server
import requests

import weather_logic
from weather_logic import WeatherLookupError

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

HOURLY_VARIABLES = (
    "temperature_2m,precipitation,wind_speed_10m,"
    "wind_direction_10m,relative_humidity_2m"
)


def _lookup_weather(place, country, date, time):
    if not place or not place.strip():
        raise WeatherLookupError("Please enter a place name.")
    place = place.strip()

    target_date = weather_logic.parse_date(date)
    target_time = weather_logic.parse_time(time)
    weather_logic.validate_date_is_historical(target_date)
    date_str = target_date.isoformat()

    geo_response = requests.get(
        GEOCODING_URL,
        params={"name": place, "count": 10, "language": "en"},
        timeout=10,
    )
    geo_response.raise_for_status()
    results = geo_response.json().get("results") or []
    place_info = weather_logic.select_geocoding_result(results, country)

    weather_response = requests.get(
        ARCHIVE_URL,
        params={
            "latitude": place_info["latitude"],
            "longitude": place_info["longitude"],
            "start_date": date_str,
            "end_date": date_str,
            "hourly": HOURLY_VARIABLES,
            "timezone": place_info.get("timezone", "GMT"),
        },
        timeout=10,
    )
    weather_response.raise_for_status()
    hourly = weather_response.json().get("hourly") or {}

    target_dt = datetime.datetime.combine(target_date, target_time)
    index = weather_logic.pick_nearest_hour(hourly, target_dt)
    return weather_logic.build_result(place_info, date_str, hourly, index)


def _safe_lookup(place, country, date, time):
    try:
        return _lookup_weather(place, country, date, time)
    except WeatherLookupError as e:
        return {"error": str(e)}
    except requests.RequestException:
        return {"error": "Couldn't reach the weather service. Try again shortly."}
    except Exception:
        return {"error": "Unexpected response from the weather service."}


@anvil.server.callable
def get_weather(place, country, date, time):
    return _safe_lookup(place, country, date, time)


@anvil.server.http_endpoint("/weather")
def weather_endpoint(**q):
    return _safe_lookup(q.get("place"), q.get("country"), q.get("date"), q.get("time"))
