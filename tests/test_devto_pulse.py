import argparse
import io
import json
import os
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import devto_pulse


class PollTests(unittest.TestCase):
    def test_unauthorized_reports_secret_and_does_not_change_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "pulse.csv")
            with open(path, "w") as f:
                f.write("existing data\n")
            error = urllib.error.HTTPError(devto_pulse.API, 401, "Unauthorized", {}, None)
            args = argparse.Namespace(csv=path, fixture=None, max_age_days=14)
            with patch.dict(os.environ, {"DEV_API_KEY": "test-key"}), \
                    patch("urllib.request.urlopen", side_effect=error):
                with self.assertRaises(SystemExit) as result:
                    devto_pulse.poll(args)
            self.assertIn("DEV_API_KEY", str(result.exception))
            self.assertIn("401", str(result.exception))
            self.assertNotIn("test-key", str(result.exception))
            with open(path) as f:
                self.assertEqual(f.read(), "existing data\n")

    def test_other_http_errors_still_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "pulse.csv")
            error = urllib.error.HTTPError(devto_pulse.API, 503, "Unavailable", {}, None)
            args = argparse.Namespace(csv=path, fixture=None, max_age_days=14)
            with patch.dict(os.environ, {"DEV_API_KEY": "test-key"}), \
                    patch("urllib.request.urlopen", side_effect=error):
                with self.assertRaises(urllib.error.HTTPError):
                    devto_pulse.poll(args)
            self.assertFalse(os.path.exists(path))

    def test_fixture_poll_still_writes_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "pulse.csv")
            fixture = os.path.join(directory, "articles.json")
            with open(fixture, "w") as f:
                json.dump([{"id": 1, "slug": "example",
                            "published_at": devto_pulse.datetime.now(
                                devto_pulse.timezone.utc).isoformat(),
                            "page_views_count": 3, "public_reactions_count": 1,
                            "comments_count": 0}], f)
            args = argparse.Namespace(csv=path, fixture=fixture, max_age_days=14)
            with patch.dict(os.environ, {}, clear=True), patch("sys.stdout", new_callable=io.StringIO):
                devto_pulse.poll(args)
                devto_pulse.poll(args)
            with open(path, newline="") as f:
                rows = list(devto_pulse.csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual((rows[0]["article_id"], rows[0]["views"]), ("1", "3"))


if __name__ == "__main__":
    unittest.main()
