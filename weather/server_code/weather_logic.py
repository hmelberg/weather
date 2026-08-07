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
            if result.get("country", "").strip().lower() == country.strip().lower():
                return result
        raise WeatherLookupError(
            "Found places matching that name, but none in '{}'.".format(country)
        )
    return results[0]
