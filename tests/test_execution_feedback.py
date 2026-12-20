"""Exercise the generated sandbox programs and their public API responses."""
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from fastapi import FastAPI

from app import main, code_execution_endpoints as common
from shared.check import checkCode
from shared.check_catch2 import check_catch2, parse_catch2_report
from shared.check_result import CheckResult
from shared.check_sql import check_sql, sql_program, sql_run_output
from shared.feedback import QUESTION_ERROR, SYSTEM_ERROR, python_run_program, python_run_output
from shared.jobe_wrapper import JobeWrapper, RunResult
from shared.score_result import ScoreResult
from tests.test_sql_plugin import local_jobe_run


TESTS = '''import unittest
import answer
class Checker(unittest.TestCase):
    def test_answer(self):
        self.assertEqual(answer.calculate(), 42)
'''


class TestConfigSecrets(unittest.TestCase):
    def setUp(self):
        secrets = patch('app.execution_feedback._teacher_secrets', {})
        secrets.start()
        self.addCleanup(secrets.stop)

    def test_shipped_scripts_can_request_teacher_tokens(self):
        from app.execution_feedback import configured_teacher_secrets, initialize_teacher_secrets
        resources = Path(__file__).resolve().parents[1] / 'plugins/programming/resources'
        with tempfile.TemporaryDirectory() as directory:
            for plugin in ('Python', 'Cpp', 'SQL'):
                relative = Path('plugins') / plugin / (plugin + 'ConfigScript.js')
                path = Path(directory) / relative
                path.parent.mkdir(parents=True)
                path.write_bytes((resources / relative).read_bytes())
            with patch.dict(os.environ, {'RESOURCE_DIR': directory}):
                self.assertEqual(configured_teacher_secrets(), [])
                client = TestClient(main.app)
                self.assertEqual(client.post('/pluginpython/exectoken', json={
                    'secret': '__GENERATE_AT_STARTUP__'}).json()['token'], common.get_exec_token())
                initialize_teacher_secrets()
                values = configured_teacher_secrets()
                self.assertEqual(len(set(values)), 3)
                for prefix, secret in zip(('pluginpython', 'plugincpp', 'pluginsql'), values):
                    self.assertGreaterEqual(len(secret), 40)
                    token = client.post('/' + prefix + '/exectoken', json={'secret': secret}).json()['token']
                    self.assertNotEqual(token, common.get_exec_token())
                    self.assertEqual(client.get('/' + prefix + '/exectoken', params={'secret': secret}).json()['token'], common.get_exec_token())

    def test_startup_rotates_in_memory_and_preserves_empty_secret(self):
        from app.execution_feedback import configured_teacher_secrets, accepts_teacher_secret
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for plugin in ('Python', 'Cpp', 'SQL'):
                path = root / 'plugins' / plugin / (plugin + 'ConfigScript.js')
                path.parent.mkdir(parents=True)
                value = '' if plugin == 'Cpp' else '__GENERATE_AT_STARTUP__'
                path.write_text(f'const {plugin.upper()}_CONFIG_TEACHER_SECRET = "{value}";\n// Grüße\n', encoding='utf-8')
            with patch.dict(os.environ, {'RESOURCE_DIR': directory,
                                       'letto_pathPlugins': str(root / 'export'),
                                       'letto_pathImages': str(root / 'images'),
                                       'PLUGIN_REGISTER_ON_READY': 'false'}):
                app = main.create_programming_app()
                with TestClient(app) as client:
                    first = configured_teacher_secrets()
                    self.assertEqual(len(first), 2)
                    self.assertNotIn('__GENERATE_AT_STARTUP__', first)
                    served = client.get('/pluginpython/static/PythonConfigScript.js')
                    self.assertEqual(served.status_code, 200)
                    self.assertNotIn(first[0], served.text)
                    self.assertIn('__GENERATE_AT_STARTUP__', served.text)
                    for name, expected in zip(('Python', 'Cpp', 'SQL'), (first[0], '', first[1])):
                        req = {'typ': name, 'name': 'Plugin1', 'configurationID': 'dialog-' + name}
                        client.post('/open/configurationinfo', json=req).raise_for_status()
                        config = client.post('/open/setconfigurationdata', json=req).json()
                        self.assertEqual(config['params']['teacherSecret'], expected)
                        self.assertNotIn('teacherSecret', config['pluginDto']['params'])
                        preview = client.post('/open/loadplugindto', json=req).json()
                        self.assertNotIn('teacherSecret', preview['params'])
                        if expected:
                            self.assertNotIn(expected, client.post('/open/generalinfo', json=name).text)
                            self.assertNotIn(expected, str(preview))
                    self.assertIn('Grüße', served.text)
                    for target in (root / 'export', root / 'images' / 'plugins'):
                        self.assertEqual((target / 'Python/PythonConfigScript.js').read_bytes(), served.content)
                with TestClient(app):
                    second = configured_teacher_secrets()
                    self.assertEqual(len(second), 2)
                    self.assertTrue(set(first).isdisjoint(second))
                    self.assertFalse(any(accepts_teacher_secret(value) for value in first))
                    self.assertTrue(all(accepts_teacher_secret(value) for value in second))
                    self.assertIn('= "";', (root / 'plugins/Cpp/CppConfigScript.js').read_text(encoding='utf-8'))

    def test_invalid_template_preserves_previous_secrets_and_scripts(self):
        from app.execution_feedback import initialize_teacher_secrets
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for plugin in ('Python', 'Cpp', 'SQL'):
                path = Path(directory) / 'plugins' / plugin / (plugin + 'ConfigScript.js')
                path.parent.mkdir(parents=True)
                path.write_text(f'const {plugin.upper()}_CONFIG_TEACHER_SECRET = "__GENERATE_AT_STARTUP__";', encoding='utf-8')
                paths.append(path)
            paths[-1].write_text('// missing declaration', encoding='utf-8')
            before = [path.read_bytes() for path in paths]
            from app.execution_feedback import _teacher_secrets, configured_teacher_secrets
            _teacher_secrets['Python'] = 'previous'
            with patch.dict(os.environ, {'RESOURCE_DIR': directory}), self.assertRaises(RuntimeError):
                initialize_teacher_secrets()
            self.assertEqual([path.read_bytes() for path in paths], before)
            self.assertEqual(configured_teacher_secrets(), ['previous'])


class TestPythonFeedback(unittest.TestCase):
    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_student_syntax_import_and_runtime_errors_keep_original_diagnostic(self):
        for code, expected in (
                ('def calculate(: pass', 'SyntaxError'),
                ('import nonexistent_student_library', 'ModuleNotFoundError'),
                ('def calculate():\n    return 1 / 0', 'ZeroDivisionError: division by zero'),
                ('def calculate():\n    assert False, "own assertion"', 'AssertionError: own assertion')):
            with self.subTest(code=code):
                result = checkCode('unused', code, TESTS)
                text = result.student_output()
                self.assertIn(expected, text)
                self.assertIn('answer.py', text)
                self.assertNotIn('teacher_tests', text)
                self.assertNotIn('unittest', text.lower())
                self.assertFalse(result.has_internal_error())
                self.assertEqual(result.status(), 'FALSCH')
                self.assertIn('teacher_tests', repr(result))

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_teacher_errors_and_empty_suite_are_private_and_not_scored(self):
        for tests in ('invalid syntax!', 'import missing_teacher_library',
                      'import dataset\nraise RuntimeError("secret dataset value")',
                      'import unittest\nclass Checker(unittest.TestCase): pass',
                      TESTS.replace('self.assertEqual(answer.calculate(), 42)', 'raise RuntimeError("teacher secret")'),
                      TESTS.replace('def test_answer(self):', '@classmethod\n    def setUpClass(cls):')):
            with self.subTest(tests=tests):
                result = checkCode('unused', 'def calculate(): return 42', tests)
                self.assertEqual(result.student_output(), QUESTION_ERROR)
                self.assertEqual(result.status(), 'NotScored')
                self.assertEqual(result.score(), 0)
                self.assertFalse(result.wasSuccessful())

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_error_in_uploaded_teacher_helper_is_private(self):
        files = JobeWrapper.createFiles({'private_support.py': b'def broken():\n    return 1 / 0'})
        result = checkCode('unused', 'from private_support import broken\ndef calculate(): return broken()', TESTS, files)
        self.assertEqual(result.student_output(), QUESTION_ERROR)
        self.assertIn('private_support.py', repr(result))

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_program_output_containing_result_marker_does_not_break_grading(self):
        result = checkCode('unused', 'def calculate():\n    print("__magic_string__")\n    return 42', TESTS)
        self.assertEqual(result.status(), 'OK', repr(result))
        self.assertEqual(result.score(), 1)

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_only_explicit_assertion_feedback_is_public(self):
        result = checkCode('unused', 'def calculate(): return 7', TESTS)
        self.assertNotIn('7 != 42', result.student_output())
        self.assertNotIn('Checker', result.student_output())
        self.assertEqual(result.score(), 0)
        self.assertEqual(result.status(), 'FALSCH')
        result = checkCode('unused', 'def calculate(): return 7', TESTS.replace('(), 42)', '(), 42, "Bitte noch einmal rechnen")'))
        self.assertIn('Bitte noch einmal rechnen', result.student_output())

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_mixed_success_and_teacher_error_invalidate_whole_grade(self):
        tests = TESTS + '\n    def test_broken(self):\n        raise ValueError("private")\n'
        result = checkCode('unused', 'def calculate(): return 42', tests)
        self.assertEqual(result.count, 2)
        self.assertEqual(result.status(), 'NotScored')
        self.assertEqual(result.score(), 0)
        self.assertEqual(ScoreResult(result, 1, 5).total_score(), 0)

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_run_preserves_student_traceback_and_output(self):
        for code in ('print("hello")', 'raise ValueError("own error")', 'def broken(: pass'):
            result = JobeWrapper('unused').run_test('python3', python_run_program(code), 'test.py')
            public = python_run_output(result)
            if code.startswith('print'):
                self.assertEqual(public, 'hello\n')
            else:
                self.assertIn('answer.py', public)
                self.assertNotIn('test.py', public)
                self.assertNotIn('__python_diagnostic__', public)

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_run_preserves_main_module_and_source_file_access(self):
        client = TestClient(main.app)
        code = ('from pathlib import Path\nimport __main__\n'
                'message = "own source"\n'
                'assert __main__.message == message\n'
                'assert Path(__file__).read_text(encoding="utf-8").startswith("from pathlib")\n'
                'print(message)')
        response = client.post('/pluginpython/run', headers={'Authorization': 'Bearer ' + common.get_exec_token()},
                               json={'code': code})
        self.assertEqual(response.json()['output'], 'own source\n')


class TestSqlFeedback(unittest.TestCase):
    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_preparation_and_student_sql_errors_are_distinguished_in_run_and_check(self):
        tests = 'import unittest\nimport answer\nclass Checker(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)'
        for code, preparation, expected, status in (
                ('SELECT missing;', '', 'OperationalError: no such column: missing', 'FALSCH'),
                ('SELECT 1;', 'broken preparation;', QUESTION_ERROR, 'NotScored')):
            with self.subTest(code=code, preparation=preparation):
                check = check_sql('unused', code, tests, preparation)
                self.assertIn(expected, check.student_output())
                self.assertEqual(check.status(), status)
                run = JobeWrapper('unused').run_test('python3', sql_program(code, preparation), 'answer.py')
                self.assertEqual(sql_run_output(run), expected)
                self.assertNotIn('sql_runtime.py', sql_run_output(run))
                self.assertIn('sql_runtime.py', sql_run_output(run, teacher=True))


class TestCppFeedback(unittest.TestCase):
    def test_compiler_phase_and_source_locations_control_visibility(self):
        for phase, diagnostic, expected, status in (
                ('answer_compile', 'answer.cpp:2:4: error: missing_symbol', 'missing_symbol', 'FALSCH'),
                ('answer_compile', 'dataset.h:2:4: error: secret value', QUESTION_ERROR, 'NotScored'),
                ('test_compile', 'test.cpp:2:4: error: secret test', QUESTION_ERROR, 'NotScored'),
                ('link', 'undefined reference in teacher tests', QUESTION_ERROR, 'NotScored'),
                (None, 'Jobe internal failure', SYSTEM_ERROR, 'NotScored')):
            with self.subTest(phase=phase), patch.object(JobeWrapper, 'run_test', return_value=RunResult({
                    'outcome': 11, 'cmpinfo': diagnostic, 'timings': {'failure_phase': phase}})):
                result = check_catch2('unused', '', '')
                self.assertIn(expected, result.student_output())
                self.assertIn(diagnostic, repr(result))
                self.assertEqual(result.status(), status)

    def test_test_names_and_assertion_expressions_stay_private(self):
        result = parse_catch2_report('__catch2_report__\n<Catch2TestRun><TestCase name="secret dataset UnitTest">'
                                     '<OverallResult success="false"/></TestCase>'
                                     '<OverallResultsCases successes="1" failures="1"/></Catch2TestRun>')
        self.assertIn('secret dataset', repr(result))
        self.assertNotIn('secret', result.student_output())
        self.assertEqual(result.score(), .5)


@unittest.skipUnless(os.getenv('FEEDBACK_JOBE_SERVER'), 'Set FEEDBACK_JOBE_SERVER for sandbox integration checks')
class TestJobeFeedbackIntegration(unittest.TestCase):
    def test_python_student_and_teacher_exceptions_in_real_sandbox(self):
        server = os.environ['FEEDBACK_JOBE_SERVER']
        student = checkCode(server, 'def calculate(): return 1 / 0', TESTS)
        self.assertIn('ZeroDivisionError: division by zero', student.student_output())
        self.assertNotIn('teacher_tests', student.student_output())
        self.assertEqual(student.status(), 'FALSCH')
        teacher = checkCode(server, 'def calculate(): return 42', TESTS + '\nraise ValueError("private dataset")')
        self.assertEqual(teacher.student_output(), QUESTION_ERROR)
        self.assertEqual(teacher.status(), 'NotScored')

    def test_actual_compiler_reports_student_and_teacher_phases(self):
        server = os.environ['FEEDBACK_JOBE_SERVER']
        tests = '#include <catch2/catch_test_macros.hpp>\nint calculate();\nTEST_CASE("private test") { REQUIRE(calculate() == 42); }'
        student = check_catch2(server, 'int calculate() { return missing_symbol; }', tests)
        self.assertIn('missing_symbol', student.student_output())
        self.assertNotIn('Jobe', student.student_output())
        self.assertEqual(student.status(), 'FALSCH')
        teacher = check_catch2(server, 'int calculate() { return 42; }', tests + '\ninvalid teacher code')
        self.assertEqual(teacher.student_output(), QUESTION_ERROR)
        self.assertEqual(teacher.status(), 'NotScored')
        self.assertIn('invalid teacher code', repr(teacher))


class TestFeedbackEndpoints(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.headers = {'Authorization': 'Bearer ' + common.get_exec_token()}
        self.secret = 'test-only-trusted-teacher-secret'
        self.env = patch('app.execution_feedback.configured_teacher_secrets', return_value=[self.secret])
        self.env.start()
        self.addCleanup(self.env.stop)
        token = self.client.post('/pluginpython/exectoken', json={'secret': self.secret}).json()['token']
        self.teacher_headers = {'Authorization': 'Bearer ' + token}

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_python_run_returns_student_location_with_original_error(self):
        for code, line, original in (
                ('# setup\ndef broken(: pass', 2, 'SyntaxError: invalid syntax'),
                ('def broken():\n    return 1 / 0\nbroken()', 2, 'ZeroDivisionError: division by zero')):
            with self.subTest(code=code):
                response = self.client.post('/pluginpython/run', headers=self.headers, json={'code': code})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()['location'], {'line': line})
                self.assertIn(original, response.json()['output'])

    @patch.object(JobeWrapper, 'run_test', local_jobe_run)
    def test_sql_run_returns_only_the_failing_student_statement(self):
        prefix = "SELECT '😀;';\n  "
        statement = 'SELECT missing;'
        response = self.client.post('/pluginsql/run', headers=self.headers,
                                    json={'code': prefix + statement + '\nSELECT 3;'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['output'], 'OperationalError: no such column: missing')
        self.assertEqual(response.json()['location'], {'start': len(prefix), 'end': len(prefix + statement)})

        response = self.client.post('/pluginsql/run', headers=self.headers,
                                    json={'code': 'SELECT 1;', 'questionConfigDto': {'preparation': 'invalid;'}})
        self.assertEqual(response.json()['output'], QUESTION_ERROR)
        self.assertNotIn('location', response.json())

    def test_cpp_run_and_compile_keep_original_diagnostics_with_safe_locations(self):
        compiler_output = '/sandbox/answer.cpp:2:4: error: missing_symbol'
        located_linker_output = "/sandbox/answer.cpp:2: undefined reference to `missing_symbol'\ncollect2: error: ld returned 1 exit status"
        linker_output = "answer.o: undefined reference to `missing_symbol'"
        for operation, diagnostic, location in (
                ('run', compiler_output, {'line': 2}), ('compile', compiler_output, {'line': 2}),
                ('run', located_linker_output, {'line': 2}),
                ('run', linker_output, None)):
            with self.subTest(operation=operation, diagnostic=diagnostic), patch.object(
                    JobeWrapper, 'run_test', return_value=RunResult({'outcome': 11, 'cmpinfo': diagnostic})):
                response = self.client.post('/plugincpp/' + operation, headers=self.headers,
                                            json={'code': '\nint main() {}'})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json().get('location'), location)
                if location:
                    self.assertIn(diagnostic, response.json()['output'])
                else:
                    self.assertEqual(response.json()['output'], QUESTION_ERROR)
                    teacher = self.client.post('/plugincpp/' + operation, headers=self.teacher_headers,
                                               json={'code': 'int main() {}'})
                    self.assertIn(linker_output, teacher.json()['output'])
                    self.assertNotIn('location', teacher.json())

    def test_teacher_bearer_is_required_even_with_student_token_or_legacy_header(self):
        private = CheckResult({'errors': ['Jobe dataset UnitTests private details']})
        targets = (('/pluginpython/check', 'app.code_execution_endpoints.checkCode'),
                   ('/plugincpp/check', 'app.cpp_execution_endpoints.check_catch2'),
                   ('/pluginsql/check', 'app.sql_execution_endpoints.check_sql'))
        for endpoint, target in targets:
            with self.subTest(endpoint=endpoint), patch(target, return_value=private):
                for token in ('', 'incorrect', self.secret, common.get_exec_token()):
                    headers = {**self.headers, 'X-Teacher-Diagnostics-Token': token}
                    response = self.client.post(endpoint + '?teacher=true', headers=headers,
                                                json={'code': '', 'testcode': 'private tests', 'teacher': True})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()['output'], QUESTION_ERROR)
                response = self.client.post(endpoint, headers=self.teacher_headers,
                                            json={'code': '', 'testcode': 'private tests'})
                self.assertIn('Jobe dataset UnitTests private details', response.json()['output'])

    def test_unconfigured_teacher_secret_issues_student_token(self):
        with patch('app.execution_feedback.configured_teacher_secrets', return_value=[]), patch(
                'app.code_execution_endpoints.checkCode', return_value=CheckResult({'errors': ['private']})):
            token = self.client.post('/pluginpython/exectoken', json={'secret': self.secret}).json()['token']
            self.assertEqual(token, common.get_exec_token())
            response = self.client.post('/pluginpython/check', headers={'Authorization': 'Bearer ' + token},
                                        json={'code': '', 'testcode': ''})
            self.assertEqual(response.json()['output'], QUESTION_ERROR)

    def test_token_requests_for_all_languages_validate_secret_and_default_to_student(self):
        for prefix in ('pluginpython', 'plugincpp', 'pluginsql'):
            url = '/' + prefix + '/exectoken'
            for body in ({}, {'secret': ''}, {'secret': 'incorrect'}, {'secret': None}, {'secret': 42}, []):
                with self.subTest(prefix=prefix, body=body):
                    self.assertEqual(self.client.post(url, json=body).json()['token'], common.get_exec_token())
            self.assertEqual(self.client.get(url).json()['token'], common.get_exec_token())
            token = self.client.post(url, json={'secret': self.secret}).json()['token']
            self.assertNotEqual(token, common.get_exec_token())
            self.assertNotEqual(token, self.secret)
            self.assertEqual(self.client.post(url, content='not JSON').status_code, 400)

    def test_all_score_dto_fields_are_public_and_teacher_errors_are_not_scored(self):
        private = CheckResult({'count': 2, 'errors': ['dataset UnitTests Jobe secret']})
        for typ, target, result in (
                ('Python', 'plugins.programming.python_plugin.scoreCode', (0, ScoreResult(private))),
                ('Cpp', 'plugins.programming.cpp_plugin.check_catch2', private),
                ('SQL', 'plugins.programming.sql_plugin.check_sql', private)):
            with self.subTest(typ=typ), patch(target, return_value=result):
                response = self.client.post('/open/score', json={'typ': typ, 'antwort': '', 'config': '{}', 'grade': 10})
                self.assertEqual(response.status_code, 200, response.text)
                data = response.json()
                self.assertEqual(data['status'], 'NotScored')
                self.assertEqual(data['punkteIst'], 0)
                self.assertEqual(data['feedback'], QUESTION_ERROR)
                for internal in ('dataset', 'UnitTests', 'Jobe', 'secret'):
                    self.assertNotIn(internal, response.text)

    def test_unexpected_exceptions_never_leak_to_students(self):
        for endpoint, target in (('/pluginpython/check', 'app.code_execution_endpoints.checkCode'),
                                 ('/plugincpp/check', 'app.cpp_execution_endpoints.check_catch2'),
                                 ('/pluginsql/check', 'app.sql_execution_endpoints.check_sql')):
            with self.subTest(endpoint=endpoint), patch(target, side_effect=RuntimeError('Jobe dataset secret')):
                response = self.client.post(endpoint, headers=self.headers, json={'code': '', 'testcode': 'tests'})
                self.assertEqual(response.json()['output'], SYSTEM_ERROR)
                self.assertNotIn('secret', response.text)

    def test_malformed_execution_results_fail_closed(self):
        for output in ('', '__magic_string__garbage', '__magic_string__[]',
                       '__magic_string__{"count": "invalid"}', '__magic_string__{"diagnostics": "invalid"}'):
            result = CheckResult.from_str(output)
            self.assertTrue(result.has_internal_error())
            self.assertEqual(result.status(), 'NotScored')
            self.assertNotIn('Jobe', result.student_output())

    def test_formatter_configuration_is_private_but_source_diagnostics_are_public(self):
        from shared.formatting import FormatterSourceError, FormatterUnavailable
        for error, expected in (
                (ValueError('secret formatter configuration'), QUESTION_ERROR),
                (FormatterUnavailable('internal tool path'), SYSTEM_ERROR),
                (FormatterSourceError('main.py:2: SyntaxError: invalid syntax'), 'main.py:2: SyntaxError: invalid syntax')):
            with self.subTest(error=error), patch('app.formatting_endpoints.format_source', side_effect=error):
                response = self.client.post('/pluginpython/format', headers=self.headers, json={'code': 'broken'})
                self.assertEqual(response.json()['output'], expected)
                response = self.client.post('/pluginpython/format', headers=self.teacher_headers,
                                            json={'code': 'broken'})
                self.assertIn(str(error), response.json()['output'])
