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
Times, including `hour_used`, are in the resolved place's local timezone,
not UTC.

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
