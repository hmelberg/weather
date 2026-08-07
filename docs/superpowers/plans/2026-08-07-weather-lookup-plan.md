# Weather Lookup App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an Anvil Works app (repo `weather`) that looks up historical weather (temperature, precipitation, wind, humidity) for a named place + country on a past date/time, usable both as a web form and as an HTTP API.

**Architecture:** Pure, network-free lookup logic (date/time validation, geocoding-result selection, nearest-hour matching, result formatting) lives in `server_code/weather_logic.py` with no Anvil imports, so it can be unit tested with plain `pytest`. A thin `server_code/weather_service.py` wires that logic to the two live external calls (Open-Meteo geocoding + archive APIs, via the `requests` library) and exposes it both as an `@anvil.server.callable` (for the form) and an `@anvil.server.http_endpoint` (for direct API use). `client_code/Form1` is a minimal form built from code (`TextBox`/`Button`/`Label`, added via `add_component`) so it doesn't depend on any Anvil visual-designer/theme internals.

**Tech Stack:** Python 3 (Anvil server module, "Full Python" server environment), `requests`, Anvil's built-in client component library, `pytest` for local unit tests. Data source: Open-Meteo Geocoding API + Historical Weather (Archive) API — free, no API key.

## Global Constraints

- Historical lookups only — no forecast/future-date support (per spec).
- Data source is Open-Meteo (`geocoding-api.open-meteo.com`, `archive-api.open-meteo.com`) — free, no API key, no signup.
- The UI and the HTTP endpoint must share one underlying lookup function — no duplicated logic.
- Errors (place not found, ambiguous country match, date too recent/future, upstream API failure) must return a short readable message, never a raw stack trace.
- No accounts, no saved history, no batch lookups (out of scope per spec).
- This repo (`weather`) is plain git for now; Hans will create the Anvil Works app and connect/pull this repo afterward — there is no live Anvil environment to test against during implementation, so Anvil-specific wiring (Tasks 4–5) is verified by manual inspection/instructions, not automated tests.

---

### Task 1: Date/time parsing and validation logic

**Files:**
- Create: `weather/server_code/weather_logic.py`
- Create: `weather/tests/test_weather_logic.py`

**Interfaces:**
- Produces: `weather_logic.WeatherLookupError(Exception)` — raised for any user-facing lookup failure, with a plain-text message.
- Produces: `weather_logic.parse_date(date_str: str) -> datetime.date` — raises `WeatherLookupError` if not valid `YYYY-MM-DD`.
- Produces: `weather_logic.parse_time(time_str: str) -> datetime.time` — raises `WeatherLookupError` if not valid `HH:MM`.
- Produces: `weather_logic.validate_date_is_historical(target_date: datetime.date, today: datetime.date | None = None) -> None` — raises `WeatherLookupError` if `target_date` is within the last 5 days or in the future (relative to `today`, defaulting to `datetime.date.today()`). `today` is an explicit parameter so tests don't depend on the real clock.
- Produces: `weather_logic.MIN_DAYS_AGO = 5` (module constant, used by the validation above).

- [ ] **Step 1: Write the failing tests**

Create `weather/tests/test_weather_logic.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd weather && python -m pytest tests/test_weather_logic.py -v`
Expected: FAIL/ERROR — `weather_logic.py` does not exist yet (`ModuleNotFoundError`).

- [ ] **Step 3: Write the minimal implementation**

Create `weather/server_code/weather_logic.py`:

```python
import datetime


class WeatherLookupError(Exception):
    """Raised for any user-facing weather lookup failure."""


MIN_DAYS_AGO = 5


def parse_date(date_str):
    try:
        return datetime.date.fromisoformat(date_str)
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd weather && python -m pytest tests/test_weather_logic.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
cd weather
git add server_code/weather_logic.py tests/test_weather_logic.py
git commit -m "Add date/time parsing and historical-range validation"
```

---

### Task 2: Geocoding result selection logic

**Files:**
- Modify: `weather/server_code/weather_logic.py`
- Modify: `weather/tests/test_weather_logic.py`

**Interfaces:**
- Consumes: `weather_logic.WeatherLookupError` from Task 1.
- Produces: `weather_logic.select_geocoding_result(results: list[dict], country: str | None) -> dict` — `results` is the Open-Meteo geocoding API's `results` list (each a dict with at least `name` and `country` keys). Raises `WeatherLookupError` if `results` is empty. If `country` is given (non-empty), returns the first result whose `country` matches case-insensitively, or raises `WeatherLookupError` if none match. If `country` is falsy, returns `results[0]` (Open-Meteo already ranks by relevance).

- [ ] **Step 1: Write the failing tests**

Add to `weather/tests/test_weather_logic.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd weather && python -m pytest tests/test_weather_logic.py -v`
Expected: FAIL — `AttributeError: module 'weather_logic' has no attribute 'select_geocoding_result'`

- [ ] **Step 3: Write the minimal implementation**

Add to `weather/server_code/weather_logic.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd weather && python -m pytest tests/test_weather_logic.py -v`
Expected: PASS (11 tests)

- [ ] **Step 5: Commit**

```bash
cd weather
git add server_code/weather_logic.py tests/test_weather_logic.py
git commit -m "Add geocoding result selection logic"
```

---

### Task 3: Nearest-hour matching and result building

**Files:**
- Modify: `weather/server_code/weather_logic.py`
- Modify: `weather/tests/test_weather_logic.py`

**Interfaces:**
- Consumes: `weather_logic.WeatherLookupError` from Task 1.
- Produces: `weather_logic.pick_nearest_hour(hourly: dict, target_dt: datetime.datetime) -> int` — `hourly` is the Open-Meteo archive API's `hourly` dict (`{"time": [...ISO strings...], <variable>: [...values...], ...}`). Returns the index into `hourly["time"]` closest to `target_dt`; on an exact tie, returns the earlier index. Raises `WeatherLookupError` if `hourly["time"]` is missing/empty.
- Produces: `weather_logic.build_result(place_info: dict, date_str: str, hourly: dict, index: int) -> dict` — returns a dict with keys `resolved_place`, `resolved_country`, `date`, `hour_used`, `temperature_c`, `precipitation_mm`, `wind_speed_kmh`, `wind_direction_deg`, `relative_humidity_pct`, reading `place_info["name"]`/`place_info["country"]` and, at `index`, `hourly["time"]`, `hourly["temperature_2m"]`, `hourly["precipitation"]`, `hourly["wind_speed_10m"]`, `hourly["wind_direction_10m"]`, `hourly["relative_humidity_2m"]` (each missing/short list yields `None` for that field).

- [ ] **Step 1: Write the failing tests**

Add to `weather/tests/test_weather_logic.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd weather && python -m pytest tests/test_weather_logic.py -v`
Expected: FAIL — `AttributeError: module 'weather_logic' has no attribute 'pick_nearest_hour'`

- [ ] **Step 3: Write the minimal implementation**

Add to `weather/server_code/weather_logic.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd weather && python -m pytest tests/test_weather_logic.py -v`
Expected: PASS (18 tests)

- [ ] **Step 5: Commit**

```bash
cd weather
git add server_code/weather_logic.py tests/test_weather_logic.py
git commit -m "Add nearest-hour matching and result building"
```

---

### Task 4: Anvil server wiring (callable + HTTP endpoint)

**Files:**
- Create: `weather/server_code/weather_service.py`

**Interfaces:**
- Consumes: everything produced in Tasks 1–3 (`weather_logic.WeatherLookupError`, `parse_date`, `parse_time`, `validate_date_is_historical`, `select_geocoding_result`, `pick_nearest_hour`, `build_result`).
- Produces: `@anvil.server.callable get_weather(place, country, date, time) -> dict` — either the `build_result(...)` dict from Task 3, or `{"error": "<message>"}`.
- Produces: `@anvil.server.http_endpoint("/weather") weather_endpoint(**q) -> dict` — same shape, reading `place`/`country`/`date`/`time` from query-string kwargs `q`. Available (once the Anvil app is published) at `GET /_/api/weather?place=...&country=...&date=...&time=...`.

This task has no automated test: it requires a live Anvil server environment (`anvil.server`) and live network calls to Open-Meteo, neither of which exist until Hans connects this repo to an Anvil app. Verify by reading the code against the interfaces above, and re-verify manually end-to-end in Task 6 once the app is live.

- [ ] **Step 1: Write `weather_service.py`**

Create `weather/server_code/weather_service.py`:

```python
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

    target_date = weather_logic.parse_date(date)
    target_time = weather_logic.parse_time(time)
    weather_logic.validate_date_is_historical(target_date)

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
            "start_date": date,
            "end_date": date,
            "hourly": HOURLY_VARIABLES,
            "timezone": place_info.get("timezone", "GMT"),
        },
        timeout=10,
    )
    weather_response.raise_for_status()
    hourly = weather_response.json().get("hourly") or {}

    target_dt = datetime.datetime.combine(target_date, target_time)
    index = weather_logic.pick_nearest_hour(hourly, target_dt)
    return weather_logic.build_result(place_info, date, hourly, index)


@anvil.server.callable
def get_weather(place, country, date, time):
    try:
        return _lookup_weather(place, country, date, time)
    except WeatherLookupError as e:
        return {"error": str(e)}
    except requests.RequestException:
        return {"error": "Couldn't reach the weather service. Try again shortly."}


@anvil.server.http_endpoint("/weather")
def weather_endpoint(**q):
    try:
        return _lookup_weather(q.get("place"), q.get("country"), q.get("date"), q.get("time"))
    except WeatherLookupError as e:
        return {"error": str(e)}
    except requests.RequestException:
        return {"error": "Couldn't reach the weather service. Try again shortly."}
```

- [ ] **Step 2: Review against the interface list above**

Confirm: both `get_weather` and `weather_endpoint` call the same `_lookup_weather`, both catch `WeatherLookupError` and `requests.RequestException`, neither lets a raw exception propagate.

- [ ] **Step 3: Commit**

```bash
cd weather
git add server_code/weather_service.py
git commit -m "Add Anvil server wiring for weather lookup"
```

---

### Task 5: Anvil app scaffold (anvil.yaml, theme, Form1)

**Files:**
- Create: `weather/anvil.yaml`
- Create: `weather/__init__.py`
- Create: `weather/theme/parameters.yaml`
- Create: `weather/client_code/Form1/form_template.yaml`
- Create: `weather/client_code/Form1/__init__.py`

**Interfaces:**
- Consumes: `anvil.server.call('get_weather', place, country, date, time)` from Task 4 — returns the `get_weather` result dict (either the weather fields or `{"error": ...}`).
- Produces: a `Form1` the Anvil Editor can load as the app's startup form.

This task's files describe Anvil's proprietary app-export format, which isn't independently verifiable outside a live Anvil Editor. They're written to match Anvil's documented/observed schema as closely as possible, and the `Form1` UI is built entirely in Python code (not YAML component definitions) so that if the visual layout doesn't render correctly on first pull, the fix is a quick manual one — see the fallback note in Step 5.

- [ ] **Step 1: Create the app package marker and config**

Create `weather/__init__.py` (empty file).

Create `weather/anvil.yaml`:

```yaml
allow_embedding: false
package_name: Weather
name: Weather
startup_form: Form1
runtime_options: {version: 2, client_version: '3', server_spec: {base: full}, server_version: python3-full}
metadata: {title: Weather}
services: []
```

- [ ] **Step 2: Create the minimal theme**

Create `weather/theme/parameters.yaml`:

```yaml
roles: []
color_scheme: {preset_groups: [], colors: []}
```

- [ ] **Step 3: Create Form1's (empty) template**

Create `weather/client_code/Form1/form_template.yaml`:

```yaml
container:
  type: ColumnPanel
  properties: {}
components: []
```

- [ ] **Step 4: Build Form1's UI and behavior in code**

Create `weather/client_code/Form1/__init__.py`:

```python
from anvil import *
import anvil.server


class Form1(Form1Template):
    def __init__(self, **properties):
        self.init_components(**properties)

        self.place_box = TextBox(placeholder="Place, e.g. Bergen")
        self.country_box = TextBox(placeholder="Country, e.g. Norway")
        self.date_box = TextBox(placeholder="Date (YYYY-MM-DD), e.g. 2024-06-01")
        self.time_box = TextBox(placeholder="Time (HH:MM), e.g. 14:00")
        self.submit_button = Button(text="Get weather")
        self.submit_button.set_event_handler("click", self.submit_button_click)
        self.result_label = Label(text="")

        for component in (
            Label(text="Place"),
            self.place_box,
            Label(text="Country"),
            self.country_box,
            Label(text="Date"),
            self.date_box,
            Label(text="Time"),
            self.time_box,
            self.submit_button,
            self.result_label,
        ):
            self.add_component(component)

    def submit_button_click(self, **event_args):
        self.result_label.text = "Looking up..."
        result = anvil.server.call(
            "get_weather",
            self.place_box.text,
            self.country_box.text,
            self.date_box.text,
            self.time_box.text,
        )
        if "error" in result:
            self.result_label.text = "Error: " + result["error"]
        else:
            self.result_label.text = (
                "{place}, {country} — {date} {hour}\n"
                "Temperature: {temp}°C\n"
                "Precipitation: {precip} mm\n"
                "Wind: {wind} km/h ({wind_dir}°)\n"
                "Humidity: {humidity}%"
            ).format(
                place=result["resolved_place"],
                country=result["resolved_country"],
                date=result["date"],
                hour=result["hour_used"],
                temp=result["temperature_c"],
                precip=result["precipitation_mm"],
                wind=result["wind_speed_kmh"],
                wind_dir=result["wind_direction_deg"],
                humidity=result["relative_humidity_pct"],
            )
```

- [ ] **Step 5: Commit**

```bash
cd weather
git add anvil.yaml __init__.py theme/parameters.yaml client_code/Form1/form_template.yaml client_code/Form1/__init__.py
git commit -m "Add Anvil app scaffold: config, theme, and Form1"
```

Fallback note (for Task 6's README, not code): if pulling this repo into a fresh Anvil app doesn't render `Form1` correctly, the fix is to recreate `Form1` from Anvil's "Blank Panel" template in the visual designer, then paste the contents of `client_code/Form1/__init__.py` into its code view — all the actual behavior lives in that Python code, not in the YAML.

---

### Task 6: README and end-to-end verification instructions

**Files:**
- Create: `weather/README.md`

**Interfaces:**
- Consumes: nothing new — documents Tasks 1–5.

- [ ] **Step 1: Write the README**

Create `weather/README.md`:

```markdown
# weather

Look up historical weather (temperature, precipitation, wind, humidity) for a
place + country on a past date and time. Built as an Anvil Works app so it
works both as a small web form and as a plain HTTP API.

Data source: [Open-Meteo](https://open-meteo.com/) — free, no API key
required. Historical data only; the most recent ~5 days aren't available
(not yet settled), and future dates aren't supported.

## Local development

The core lookup logic (`server_code/weather_logic.py`) has no Anvil
dependency and is unit tested with plain `pytest`:

    cd weather
    python -m pytest tests/ -v

`server_code/weather_service.py` and `client_code/Form1` require a live
Anvil environment (see below) and are not covered by these tests — verify
them manually once the app is connected.

## Connecting this repo to Anvil Works

1. In the Anvil Editor, create a new blank app.
2. Go to the app's Version History (or GitHub/Git settings) and connect it
   to this repository's remote.
3. Pull the repo into the Anvil Editor.
4. In App Settings, confirm the server's Python version is set to a "Full"
   environment (needed for the `requests` package used by
   `weather_service.py`). If `requests` isn't available, add it as a
   dependency from App Settings.
5. If `Form1` doesn't render correctly after the pull (Anvil's exact
   export format can differ slightly from what's checked in here): recreate
   `Form1` from the "Blank Panel" template in the visual designer, then
   paste the contents of `client_code/Form1/__init__.py` into its code
   view. All the real behavior lives in that Python code, not the YAML.
6. Publish the app.

## Using it

**Web form:** open the published app's URL, fill in place/country/date/time,
click "Get weather".

**HTTP API:**

    curl "https://<your-app>.anvil.app/_/api/weather?place=Bergen&country=Norway&date=2024-06-01&time=14:00"

Returns JSON with `resolved_place`, `resolved_country`, `date`, `hour_used`,
`temperature_c`, `precipitation_mm`, `wind_speed_kmh`, `wind_direction_deg`,
`relative_humidity_pct` — or `{"error": "..."}` on failure (place not
found, ambiguous country, date out of range, or an upstream API problem).

## Manual end-to-end verification checklist

Once the app is connected and published, check:

- [ ] A known place/date (e.g. place=Oslo, country=Norway, a date from
      last year) returns a plausible temperature.
- [ ] A nonexistent place returns `{"error": "Couldn't find that place."}`
      (or the form shows that error), not a stack trace.
- [ ] A place name that exists in multiple countries, with a country that
      doesn't match any of them, returns the "found places matching that
      name, but none in '<country>'" error.
- [ ] A future date, and a date within the last 5 days, both return the
      "too recent or in the future" error.
- [ ] The HTTP endpoint (`curl`, as above) returns the same result shape
      as the web form for the same inputs.
```

- [ ] **Step 2: Commit**

```bash
cd weather
git add README.md
git commit -m "Add README with setup and verification instructions"
```

---

## Plan Self-Review Notes

- **Spec coverage:** data source choice (spec §Data source) → Task 4/5; architecture (shared function, callable + HTTP endpoint, Form1) → Tasks 4–5; error handling (0/multiple geocoding matches, too-recent/future date, nearest-hour, upstream failure) → Tasks 1–4, each with tests where the logic is pure; response contents → Task 3 (`build_result`); testing approach (manual for the Anvil/network layer, but the spec doesn't forbid — and the app benefits from — unit tests on the pure logic it actually contains) → Tasks 1–3 automated, Tasks 4–6 manual, matching the spec's intent that this is a thin wrapper without a mocked external-API test suite.
- **Type consistency:** `WeatherLookupError`, `parse_date`, `parse_time`, `validate_date_is_historical`, `select_geocoding_result`, `pick_nearest_hour`, `build_result` are defined once (Tasks 1–3) and used with the same names/signatures in Task 4. The `get_weather`/`weather_endpoint` result dict keys used in Task 5's `Form1` match exactly what `build_result` produces in Task 3.
- **Out of scope confirmed not built:** no forecast/future-date path, no accounts/history/persistence, no batch lookups.
