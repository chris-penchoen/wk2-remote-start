import os
import sys
import unittest
from pathlib import Path
from datetime import date, datetime
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'azure'))
from gates import school_allowed, outside_band, parse_temperature, gate

class GateTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_default_weekdays(self):
        self.assertTrue(school_allowed(date(2026,11,30)))
        self.assertFalse(school_allowed(date(2026,11,29)))
    @patch.dict(os.environ, {'JEEP_SCHOOL_MODE':'custom','JEEP_SCHOOL_DATES_JSON':'["2026-11-30","2026-12-01"]','JEEP_EXTRA_NO_SCHOOL_DATES':'2026-12-01'}, clear=True)
    def test_custom_calendar(self):
        self.assertTrue(school_allowed(date(2026,11,30)))
        self.assertFalse(school_allowed(date(2026,12,1)))
        self.assertFalse(school_allowed(date(2026,12,2)))
    def test_temperature_band(self):
        for x, expected in [(49.9,True),(50,False),(60,False),(70,False),(70.1,True)]:
            self.assertEqual(outside_band(x),expected)
        with self.assertRaises(ValueError): outside_band(float('nan'))
        with self.assertRaises(ValueError): outside_band(60,70,50)
    def test_fresh_weather(self):
        now = datetime.fromisoformat('2026-11-30T08:03:00-08:00')
        data = {'current':{'time':'2026-11-30T16:00','temperature_2m':45},'current_units':{'temperature_2m':'°F'}}
        self.assertEqual(parse_temperature(data,now),45)
        data['current']['time']='2026-11-30T15:45'
        with self.assertRaises(ValueError): parse_temperature(data,now)
    @patch.dict(os.environ, {'JEEP_SCHOOL_MODE':'custom','JEEP_SCHOOL_DATES_JSON':'["2026-11-30"]','JEEP_LIVE_CLOSURES':'true','JEEP_WEATHER_ENABLED':'true'}, clear=True)
    @patch('gates.district_closures.live_disruption', return_value=True)
    @patch('gates.weather_temperature')
    def test_closure_precedes_weather(self, weather, closure):
        self.assertEqual(gate(datetime.fromisoformat('2026-11-30T08:00:00-08:00')), 'closure_or_delay')
        weather.assert_not_called()
    @patch.dict(os.environ, {'JEEP_WEATHER_ENABLED':'true'}, clear=True)
    @patch('gates.weather_temperature', return_value=60)
    def test_comfortable(self, weather):
        self.assertEqual(gate(datetime.fromisoformat('2026-11-30T08:00:00-08:00')), 'comfortable_temperature')
    @patch.dict(os.environ, {'JEEP_WEATHER_ENABLED':'true'}, clear=True)
    @patch('gates.weather_temperature', side_effect=TimeoutError)
    def test_weather_failure(self, weather):
        with self.assertRaises(TimeoutError): gate(datetime.fromisoformat('2026-11-30T08:00:00-08:00'))
