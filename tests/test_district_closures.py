import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'azure'))
from district_closures import parse_homepage, live_disruption

def homepage(alert="", news="", events="No School: Winter Break", end=""):
    return f"""<html><body><header>Example School District
    </header><main><h2>Current Notices</h2>{alert}{news}{end}
    <h2>Upcoming Events</h2>{events}</main><footer>Example School District
    Example footer</footer></body></html>"""

@patch.dict(os.environ, {"JEEP_CLOSURE_PAGE_IDENTITY":"Example School District","JEEP_CLOSURE_URL":"https://school.example.org/status","JEEP_CLOSURE_START_MARKER":"current notices","JEEP_CLOSURE_END_MARKER":"upcoming events"}, clear=True)
class ClosureTests(unittest.TestCase):
    def test_normal_and_future_holiday(self):
        self.assertFalse(parse_homepage(homepage(news="Monday Late Start; Elementary Early Dismissal")))
    def test_snow_closure(self):
        self.assertTrue(parse_homepage(homepage(alert="All schools will be closed today due to snow.")))
    def test_delay(self):
        for alert in ("2-hour late start", "Two hours late", "2‑hour late start", "Delayed opening due to ice"):
            self.assertTrue(parse_homepage(homepage(alert=alert)))
    def test_emergency(self):
        self.assertTrue(parse_homepage(homepage(news="Emergency closure due to a power outage")))
    def test_notice_after_calendar(self):
        self.assertTrue(parse_homepage(homepage(end="<div role='alert'>No school today</div>")))
    def test_scripts_not_content(self):
        self.assertFalse(parse_homepage(homepage(alert="<script>var phrase = 'school closed';</script>")))
    def test_changed_layout(self):
        with self.assertRaises(ValueError):
            parse_homepage("<html>Example School District</html>")
    def test_network_error_propagates(self):
        with patch("district_closures.urlopen", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                live_disruption()

if __name__ == "__main__":
    unittest.main()
