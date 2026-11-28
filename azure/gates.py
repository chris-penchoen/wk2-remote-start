"""Optional school calendar and weather gates; no user-specific settings."""
import json
import math
import os
from datetime import date, datetime, timezone
from urllib.parse import urlencode
from urllib.request import urlopen

import district_closures

def school_allowed(day):
    if day.weekday() >= 5:
        return False
    excluded = {date.fromisoformat(s.strip()) for s in os.getenv('JEEP_EXTRA_NO_SCHOOL_DATES', '').split(',') if s.strip()}
    if day in excluded:
        return False
    mode = os.getenv('JEEP_SCHOOL_MODE', 'weekdays').strip().lower()
    if mode == 'weekdays':
        return True
    if mode == 'custom':
        days = json.loads(os.environ['JEEP_SCHOOL_DATES_JSON'])
        if not isinstance(days, list):
            raise ValueError('School dates must be a JSON array')
        return day in {date.fromisoformat(d) for d in days}
    raise ValueError('Unknown school mode')


def outside_band(value, low=50, high=70):
    if isinstance(value, bool) or not all(math.isfinite(x) for x in (value, low, high)) or low >= high:
        raise ValueError('Invalid temperature or thresholds')
    return value < low or value > high


def parse_temperature(payload, now):
    current = payload['current']
    utc = now.astimezone(timezone.utc)
    expected = utc.replace(minute=utc.minute // 15 * 15, second=0, microsecond=0)
    reported = datetime.fromisoformat(current['time'])
    reported = reported.replace(tzinfo=timezone.utc) if reported.tzinfo is None else reported.astimezone(timezone.utc)
    if reported != expected or payload['current_units']['temperature_2m'] != '°F':
        raise ValueError('Weather data is stale or uses unexpected units')
    value = current['temperature_2m']
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('Invalid temperature')
    return float(value)


def weather_temperature(now):
    lat = float(os.environ['JEEP_WEATHER_LAT'])
    lon = float(os.environ['JEEP_WEATHER_LON'])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError('Invalid weather coordinates')
    params = urlencode({'latitude': lat, 'longitude': lon, 'current': 'temperature_2m',
                        'temperature_unit': 'fahrenheit', 'timezone': 'GMT'})
    with urlopen('https://api.open-meteo.com/v1/forecast?' + params, timeout=10) as response:
        return parse_temperature(json.load(response), now)


def gate(now):
    if not school_allowed(now.date()):
        return 'no_school'
    mode = os.getenv('JEEP_SCHOOL_MODE', 'weekdays').strip().lower()
    live = os.getenv('JEEP_LIVE_CLOSURES', 'false').lower()
    if live not in ('true', 'false'):
        raise ValueError('JEEP_LIVE_CLOSURES must be true or false')
    if live == 'true':
        if district_closures.live_disruption():
            return 'closure_or_delay'
    weather = os.getenv('JEEP_WEATHER_ENABLED', 'false').lower()
    if weather not in ('true', 'false'):
        raise ValueError('JEEP_WEATHER_ENABLED must be true or false')
    if weather == 'true':
        low = float(os.getenv('JEEP_COLD_F', '50'))
        high = float(os.getenv('JEEP_HOT_F', '70'))
        if not outside_band(weather_temperature(now), low, high):
            return 'comfortable_temperature'
    return 'eligible'
