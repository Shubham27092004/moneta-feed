import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import generate


class PublisherTest(unittest.TestCase):
    def test_publishes_quotes_and_retains_failure(self):
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as temp:
            try:
                os.chdir(temp)
                Path("symbols.json").write_text(json.dumps([
                    dict(name="Infosys", symbol="INFY", exchange="NSE"),
                    dict(name="TCS", symbol="TCS", exchange="NSE"),
                ]), encoding="utf-8")
                previous = dict(symbol="TCS.NS", price="100.00", date="2026-01-01",
                                currency="INR", updatedAt="2026-01-01T10:00:00Z")
                fresh = dict(previous, symbol="INFY.NS")
                with patch.object(generate, "quote", side_effect=[fresh, ValueError()]), \
                     patch.object(generate, "details", return_value=None), \
                     patch.object(generate, "previous_quotes", return_value={"TCS.NS":previous}), \
                     patch.object(generate.time, "sleep"):
                    generate.main()
                feed = json.loads(Path("site/feed.json").read_text(encoding="utf-8"))
                self.assertEqual(feed["stocks"][0]["quote"], fresh)
                self.assertEqual(feed["stocks"][1]["quote"], previous)
                self.assertIsNotNone(feed["stocks"][1]["error"])
            finally:
                os.chdir(original)


if __name__ == "__main__":
    unittest.main()
