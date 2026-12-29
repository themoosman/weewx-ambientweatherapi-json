"""Run with WeeWX installed: PYTHONPATH=bin python -m unittest discover -s tests."""

import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from user import ambientweatherapi


class RainTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cache = os.path.join(directory.name, 'rain.txt')
        self.driver = self.new_driver()

    def new_driver(self):
        driver = ambientweatherapi.AmbientWeatherAPI()
        driver.rainfilepath = self.cache
        return driver

    def test_normal_intervals_and_daily_reset(self):
        rain = self.driver.check_rain_rate
        self.assertEqual(rain(0.5), 0.0)
        self.assertEqual(rain(0.5), 0.0)
        self.assertEqual(rain(0.75), 0.25)
        self.assertEqual(rain(0.125), 0.125)
        self.assertEqual(rain(0), 0.0)

    def test_missing_gauge_keeps_other_observations(self):
        self.driver.check_rain_rate(0.25)
        data = {'dateutc': 1609459200000, 'tempf': 42}
        device = SimpleNamespace(last_data=data)
        with patch.object(ambientweatherapi, 'AmbientAPI') as api, \
                patch.object(ambientweatherapi.time, 'sleep', side_effect=[None]):
            api.return_value.get_devices.return_value = [device]
            packet = next(self.driver.genLoopPackets())
        self.assertEqual(packet['outTemp'], 42.0)
        self.assertIsNone(packet['rain'])
        self.assertIsNone(self.driver.check_rain_rate(0.75))
        self.assertEqual(self.driver.check_rain_rate(0.875), 0.125)

    def test_outage_survives_restart(self):
        self.driver.check_rain_rate(1.25)
        self.assertIsNone(self.driver.check_rain_rate(None))
        self.assertIsNone(self.driver.check_rain_rate(None))
        rain = self.new_driver().check_rain_rate
        self.assertIsNone(rain(0.5))
        self.assertEqual(rain(0.5), 0.0)
        self.assertEqual(rain(0.75), 0.25)

    def test_invalid_totals_do_not_count_as_rain(self):
        for value in ('', 'invalid', -1, float('nan'), float('inf')):
            with self.subTest(value=value):
                self.driver.check_rain_rate(0.25)
                self.assertIsNone(self.driver.check_rain_rate(value))
                self.assertIsNone(self.driver.check_rain_rate(0.75))
                self.assertEqual(self.driver.check_rain_rate('1.0'), 0.25)
