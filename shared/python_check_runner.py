"""Executed inside the sandbox, with TEST_SOURCE supplied by shared.check."""
import contextlib
import io
import json
import linecache
import traceback
import types
import unittest

from helpers import RedirectedStdout


from execution_diagnostics import diagnostic


def main():
    import sys
    ret = {'count': 0, 'errors': [], 'failures': [], 'exceptions': [],
           'failure_count': 0, 'error_count': 0, 'diagnostics': [], 'student_messages': []}

    def record(exc_info):
        item, full = diagnostic(exc_info)
        ret['diagnostics'].append(item)
        ret['errors'].append(full)

    class Result(unittest.TestResult):
        def addError(self, test, err):
            super().addError(test, err)
            record(err)

        def addFailure(self, test, err):
            super().addFailure(test, err)
            ret['failures'].append(''.join(traceback.format_exception(*err)))
            item, full = diagnostic(err)
            if item['origin'] == 'student':
                ret['diagnostics'].append(item)
                return
            # Only an explicitly supplied assertion msg is student feedback.
            message = getattr(test, '_student_feedback', '')
            if message:
                ret['student_messages'].append(message)

        def startTest(self, test):
            test._student_feedback = ''
            super().startTest(test)

        def addSubTest(self, test, subtest, err):
            super().addSubTest(test, subtest, err)
            if err:
                if issubclass(err[0], test.failureException):
                    ret['failures'].append(''.join(traceback.format_exception(*err)))
                    item, full = diagnostic(err)
                    if item['origin'] == 'student':
                        ret['diagnostics'].append(item)
                        return
                    message = getattr(test, '_student_feedback', '')
                    if message:
                        ret['student_messages'].append(message)
                else:
                    record(err)

    captured = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            module = types.ModuleType('teacher_tests')
            module.__file__ = 'teacher_tests.py'
            module.RedirectedStdout = RedirectedStdout
            sys.modules['teacher_tests'] = module
            namespace = module.__dict__
            linecache.cache['teacher_tests.py'] = (len(TEST_SOURCE), None, TEST_SOURCE.splitlines(True), 'teacher_tests.py')
            exec(compile(TEST_SOURCE, 'teacher_tests.py', 'exec'), namespace)
            checker = namespace['Checker']
            original_format = checker._formatMessage

            def format_message(self, msg, standard):
                self._student_feedback = str(msg) if msg is not None else ''
                return original_format(self, msg, standard)

            checker._formatMessage = format_message
            suite = unittest.TestLoader().loadTestsFromTestCase(checker)
            result = Result()
            suite.run(result)
            ret['count'] = result.testsRun
            ret['failure_count'] = len(result.failures)
            ret['error_count'] = len(result.errors)
            if not result.testsRun and not ret['diagnostics']:
                raise ValueError('Checker does not define any tests')
    except BaseException:
        record(sys.exc_info())
        ret['error_count'] = max(ret['error_count'], len(ret['errors']))
    ret['captured_output'] = captured.getvalue()
    return ret


if __name__ == '__main__':
    print('\n__magic_string__' + json.dumps(main(), separators=(',', ':')))
