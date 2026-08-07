import datetime


class WeatherLookupError(Exception):
    """Raised for any user-facing weather lookup failure."""


MIN_DAYS_AGO = 5


def parse_date(date_str):
    try:
        return datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise WeatherLookupError(
            "'{}' is not a valid date (use YYYY-MM-DD).".format(date_str)
        )


def parse_time(time_str):
    try:
        return datetime.datetime.strptime(time_str, "%H:%M").time()
    except (TypeError, ValueError):
        raise WeatherLookupError(
            "'{}' is not a valid time (use HH:MM).".format(time_str)
        )


def validate_date_is_historical(target_date, today=None):
    today = today or datetime.date.today()
    cutoff = today - datetime.timedelta(days=MIN_DAYS_AGO)
    if target_date > cutoff:
        raise WeatherLookupError(
            "'{}' is too recent or in the future; historical data is only "
            "available up to {}.".format(target_date.isoformat(), cutoff.isoformat())
        )


def select_geocoding_result(results, country=None):
    if not results:
        raise WeatherLookupError("Couldn't find that place.")
    if country:
        for result in results:
            if (result.get("country") or "").strip().lower() == country.strip().lower():
                return result
        raise WeatherLookupError(
            "Found places matching that name, but none in '{}'.".format(country)
        )
    return results[0]


def pick_nearest_hour(hourly, target_dt):
    times = hourly.get("time") or []
    if not times:
        raise WeatherLookupError("No hourly data returned for that date.")
    parsed_times = [datetime.datetime.fromisoformat(t) for t in times]
    diffs = [abs((t - target_dt).total_seconds()) for t in parsed_times]
    return diffs.index(min(diffs))


def build_result(place_info, date_str, hourly, index):
    def value_at(variable):
        values = hourly.get(variable)
        if not values or index >= len(values):
            return None
        return values[index]

    return {
        "resolved_place": place_info.get("name"),
        "resolved_country": place_info.get("country"),
        "date": date_str,
        "hour_used": hourly["time"][index],
        "temperature_c": value_at("temperature_2m"),
        "precipitation_mm": value_at("precipitation"),
        "wind_speed_kmh": value_at("wind_speed_10m"),
        "wind_direction_deg": value_at("wind_direction_10m"),
        "relative_humidity_pct": value_at("relative_humidity_2m"),
    }
