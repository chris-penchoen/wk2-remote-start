import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'azure'))
from schedule import allowed, enabled

class ScheduleTests(unittest.TestCase):
    def check(self, value):
        return allowed(datetime.fromisoformat(value))

    @patch.dict(os.environ, {'JEEP_TIMEZONE':'America/Los_Angeles','JEEP_START_TIME':'08:00'}, clear=True)
    def test_winter_summer_window(self):
        self.assertTrue(self.check('2026-11-30T16:00:00+00:00'))
        self.assertTrue(self.check('2026-07-06T15:04:59+00:00'))
        self.assertFalse(self.check('2026-07-06T15:05:00+00:00'))
        self.assertFalse(self.check('2026-07-06T14:59:59+00:00'))
        self.assertFalse(self.check('2026-07-05T15:00:00+00:00'))

    @patch.dict(os.environ, {'JEEP_TIMEZONE':'America/New_York','JEEP_START_TIME':'07:23'}, clear=True)
    def test_custom(self):
        self.assertTrue(self.check('2026-11-30T12:23:00+00:00'))
        self.assertFalse(self.check('2026-11-30T12:28:00+00:00'))

    @patch.dict(os.environ, {}, clear=True)
    def test_disabled_default(self):
        self.assertFalse(enabled())
