"""A fresh application grades a complete LeTTo score request."""

import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from plugins.programming.main import create_programming_app
from shared.check_result import CheckResult
from shared.score_result import ScoreResult


class TestStatelessScore(unittest.TestCase):
    def test_score_uses_only_the_request_for_all_programming_plugins(self):
        for plugin_type, module, method, result, validation_index in (
            ("Python", "python_plugin", "scoreCode", (1.0, ScoreResult(CheckResult({"count": 1}))), 2),
            ("Cpp", "cpp_plugin", "check_catch2", CheckResult({"count": 1}), 2),
            ("SQL", "sql_plugin", "check_sql", CheckResult({"count": 1}), 2),
        ):
            target = f"plugins.programming.{module}.{method}"
            with self.subTest(plugin_type=plugin_type), patch(target, return_value=result) as grade:
                app = create_programming_app()
                response = TestClient(app).post("/open/score", json={
                    "typ": plugin_type,
                    "name": "fresh-question",
                    "antwort": "student answer",
                    "grade": 3,
                    "config": json.dumps({"validation": "question validation", "cpuTime": 11}),
                })

                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["punkteIst"], 3)
                self.assertEqual(grade.call_args.args[1], "student answer")
                self.assertEqual(grade.call_args.args[validation_index], "question validation")
                self.assertEqual(grade.call_args.kwargs["cputime"], 11)
                self.assertFalse(app.state.plugin_configurations.states)
