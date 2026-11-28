"""Local-time weekday start window; independent of the Azure host timezone."""
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def local_now(now=None):
    zone = ZoneInfo(os.getenv('JEEP_TIMEZONE', 'America/Los_Angeles'))
    return (now or datetime.now(timezone.utc)).astimezone(zone)


def allowed(now=None):
    target = os.getenv('JEEP_START_TIME', '08:00')
    hour, minute = map(int, target.split(':'))
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError('JEEP_START_TIME must be HH:MM')
    local = local_now(now)
    offset = local.hour * 60 + local.minute - (hour * 60 + minute)
    return local.weekday() < 5 and 0 <= offset < 5


def enabled():
    return os.getenv('JEEP_ENABLED', 'false').strip().lower() == 'true'
