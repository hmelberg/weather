# Weather lookup app — design spec

Date: 2026-08-07

## Purpose

Look up the historical weather (temperature primarily; also rain, wind, humidity)
at a named place (city, or a smaller named locality) in a given country, on a
specific past date and time. Used ad hoc, e.g. for matching weather conditions
to a past event or record.

## Scope

- **Historical only.** No forecast/future-date support (YAGNI — can be added
  later if needed; the same data source supports it).
- Single place lookup per request. No batch/bulk lookups.
- No user accounts, no saved history, no persistence — a pure lookup tool.

## Data source

**Open-Meteo** — chosen over yr.no/MET Norway and paid-registration services
(WeatherAPI.com, Visual Crossing):

- Free, **no API key or signup required** (up to 10,000 calls/day).
- Global coverage, hourly historical data back to 1940 (ERA5 reanalysis).
- Includes temperature, precipitation, wind speed/direction, relative
  humidity.
- Also provides a free geocoding endpoint (place name → lat/lon), so no
  separate geocoding service is needed.

Trade-off accepted: ERA5 is modeled/reanalysis data (blend of satellite,
station, and model data), not a raw station reading. Accuracy is very good
but not exact-instrument precision. The most recent ~5 days before "today"
may only have preliminary (ERA5T) data.

Rejected alternatives:
- **yr.no (MET Norway) Locationforecast** — forecast only, no historical
  archive.
- **MET Norway Frost API** — has historical observations, but Norway-only
  and requires a registered (free) client ID. Doesn't fit "any place in any
  country."
- **WeatherAPI.com / Visual Crossing** — both support historical lookups but
  require registering for an API key and have free-tier call caps. No
  benefit over Open-Meteo here, just added setup friction and a secret to
  manage.

APIs used:
- Geocoding: `https://geocoding-api.open-meteo.com/v1/search?name=<place>`
- Historical weather: `https://archive-api.open-meteo.com/v1/archive`

## Architecture

An **Anvil Works** app (repo: `weather`, plain GitHub repo built here; Hans
will create the Anvil app and link/pull this repo in afterward).

- **Server module** (`server_code`): one function,
  `get_weather(place, country, date, time)`, that:
  1. Calls the Open-Meteo geocoding API with `place` (+ `country` to narrow
     results) to resolve coordinates.
  2. Calls the Open-Meteo archive API for those coordinates and `date`,
     requesting hourly temperature, precipitation, wind speed/direction, and
     relative humidity.
  3. Picks the hourly record closest to the requested `time`.
  4. Returns a plain dict with the resolved place/country, the date, the
     actual hour used, and the weather values.
- Same function also exposed as an **HTTP endpoint**
  (`@anvil.server.http_endpoint("/weather")`), callable directly, e.g.:
  `GET /_/api/weather?place=Bergen&country=Norway&date=2024-06-01&time=14:00`
- **Form1** (frontend): four inputs — place, country, date, time — a "Get
  weather" button, and a result area. Calls the same server function via
  `anvil.server.call`.

Both the UI and the HTTP endpoint share the same underlying function — no
duplicated logic.

## Data flow & error handling

- Geocoding may return 0, 1, or multiple matches.
  - 0 matches → clear error: "couldn't find that place."
  - Multiple matches → use Open-Meteo's best-ranked match (relevance/
    population), but always return the resolved place name + region in the
    response, so it's obvious which place was actually used (handles
    ambiguous names like "Springfield" or "San Jose").
- If the requested date is too recent (within the last few days) or in the
  future, return a clear error rather than an empty/confusing result, since
  the archive only has settled data up to a few days ago.
- The requested time is matched to the nearest available hour; the response
  states which hour was actually used.
- Any upstream API failure (network error, service down, unexpected
  response shape) surfaces as a short readable error message, not a raw
  stack trace.

## Response contents

- Resolved place name and country/region
- Date and the actual hour used (nearest match to requested time)
- Temperature (°C)
- Precipitation (mm)
- Wind speed (and direction, if simple to include)
- Relative humidity (%)

## Testing

Thin wrapper around two well-established free APIs — no mocked unit-test
suite. Verify manually with a handful of known place/date combinations
(e.g. Oslo on a specific past date) and sanity-check the returned values
before handing off.

## Explicitly out of scope (for now)

- Forecast / future dates
- Saved search history or accounts
- Batch lookups
- Non-Open-Meteo data sources
