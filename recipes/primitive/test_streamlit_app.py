"""Run with python -m unittest. Neither test contacts a service."""

import json
import os
import unittest
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest


def app():
    return AppTest.from_file("streamlit_app.py", default_timeout=10)


def reply(**value):
    response = Mock(status=200)
    response.read.return_value = json.dumps(value).encode()
    return response


@patch("forecast.HTTPSConnection")
class ForecastTests(unittest.TestCase):
    @patch.dict(os.environ, FORECAST_MODE="local")
    def test_local(self, connection):
        page = app().run()
        page.button[0].click().run()
        self.assertFalse(page.exception)
        self.assertEqual([m.value for m in page.metric], ["49.415%", "13.19"])
        page.button[0].click().run()
        self.assertFalse(page.metric)
        connection.assert_not_called()

    @patch.dict(os.environ, FORECAST_MODE="hosted")
    def test_lost_reply(self, connection):
        receipt = {"id": "run_" + "1" * 32, "job": "inventory", "versionId": "ver_test"}
        me = reply(environment="development", projectId="project_test", scopes=["read", "run"])
        jobs = reply(items=[{"name": "inventory", "activeVersionId": "ver_test"}])
        output = {"trials": 100_000, "stockouts": 49_415, "totalShortfall": 1_319_085}
        http = connection.return_value
        http.getresponse.side_effect = [
            me, jobs, TimeoutError(),
            me, jobs, reply(**receipt),
            me, reply(**receipt, status="unknown"),
            me, reply(**receipt, status="running"),
            me, reply(**receipt, status="succeeded", output=output),
        ]
        page = app()
        page.secrets["primitive"] = {
            "api_key": "fixture", "project_id": "project_test", "version_id": "ver_test"
        }
        page.run()
        http.request.assert_not_called()
        page.button[0].click().run()
        self.assertEqual(page.button[0].label, "Retry the same request")
        page.run()
        self.assertEqual(http.request.call_count, 3)
        page.button[0].click().run()
        self.assertEqual(page.code[0].value, receipt["id"])
        page.button[0].click().run()
        self.assertTrue(page.error)
        self.assertEqual(page.code[0].value, receipt["id"])
        page.button[0].click().run()
        self.assertFalse(page.error)
        self.assertEqual(page.button[0].label, "Check status")
        page.button[0].click().run()
        page.run()
        self.assertFalse(page.exception)
        self.assertEqual(page.metric[0].value, "49.415%")
        calls = [call.args for call in http.request.call_args_list]
        self.assertEqual(len(calls), 12)
        self.assertEqual(calls[2], calls[5])
        method, path, body, headers = calls[2]
        self.assertEqual((method, path), ("POST", "/v1/jobs/inventory/runs"))
        self.assertEqual(json.loads(body)["input"], {"stock": 300, "seed": 41, "trials": 100_000})
        self.assertRegex(headers["Idempotency-Key"], r"^inventory/[0-9a-f]{32}$")
        for read in (calls[7], calls[9], calls[11]):
            self.assertEqual(read[:2], ("GET", "/v1/runs/" + receipt["id"]))
