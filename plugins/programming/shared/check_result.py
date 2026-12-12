import json

class CheckResult():
    __magic_string__ = '__magic_string__'
    def __init__(self, resultDict: dict):
        self.count = resultDict['count'] if 'count' in resultDict else 0
        self.failures = resultDict['failures'] if 'failures' in resultDict else []
        self.errors = resultDict['errors'] if 'errors' in resultDict else []
        self.exceptions = resultDict['exceptions'] if 'exceptions' in resultDict else []
        self.failure_count = resultDict['failure_count'] if 'failure_count' in resultDict else len(self.failures)
        self.error_count = resultDict['error_count'] if 'error_count' in resultDict else len(self.errors)
        self.exception_count = resultDict['exception_count'] if 'exception_count' in resultDict else len(self.exceptions)
        # Unclassified diagnostics are private. Only the runner can identify a
        # diagnostic as belonging to the submitted code.
        self.diagnostics = resultDict.get('diagnostics', [
            {'origin': 'teacher', 'message': str(message)}
            for message in self.errors + self.exceptions
        ])
        self.student_messages = resultDict.get('student_messages', [])
        self.captured_output = resultDict.get('captured_output', '')

    def has_internal_error(self):
        return (not self.count and not self.diagnostics) or any(item.get('origin') != 'student' for item in self.diagnostics)

    def student_output(self):
        from shared.feedback import QUESTION_ERROR, SYSTEM_ERROR
        if self.has_internal_error():
            return SYSTEM_ERROR if any(item.get('origin') == 'system' for item in self.diagnostics) else QUESTION_ERROR
        messages = [str(item['message']) for item in self.diagnostics if item.get('origin') == 'student']
        messages.extend(str(message) for message in self.student_messages)
        if self.count:
            messages.append(f'Prüfungen: {max(0, self.count - self.negCount())} erfolgreich, {self.negCount()} fehlgeschlagen.')
        elif not messages:
            return QUESTION_ERROR
        return '\n'.join(messages)

    @classmethod
    def from_str(cls, text):
        magic_index = text.rfind('\n' + cls.__magic_string__) if text else -1
        if magic_index >= 0:
            magic_index += 1
        elif text:
            magic_index = text.find(cls.__magic_string__)
        if magic_index < 0:
            return cls({
                'count': 0,
                'errors': [
                    'Could not read the unit test result from Jobe output. '
                    'Please check that the validation code defines class Checker(unittest.TestCase) '
                    'and that the submitted code can be imported as answer.py.'
                ],
                'diagnostics': [{'origin': 'system', 'message': 'Missing execution result.'}],
            })
        resultJson = text[magic_index+len(cls.__magic_string__):]
        try:
            value = json.loads(resultJson)
            if not isinstance(value, dict):
                raise ValueError('Result must be an object')
            for field in ('count', 'failure_count', 'error_count', 'exception_count'):
                if field in value and (type(value[field]) is not int or value[field] < 0):
                    raise ValueError('Invalid result count')
            for field in ('failures', 'errors', 'exceptions', 'student_messages'):
                if field in value and (not isinstance(value[field], list)
                                       or not all(isinstance(item, str) for item in value[field])):
                    raise ValueError('Invalid result messages')
            if 'diagnostics' in value:
                if not isinstance(value['diagnostics'], list) or not all(
                        isinstance(item, dict) and item.get('origin') in ('student', 'teacher', 'system')
                        and isinstance(item.get('message'), str) for item in value['diagnostics']):
                    raise ValueError('Invalid result diagnostics')
            if not isinstance(value.get('captured_output', ''), str):
                raise ValueError('Invalid captured output')
            return cls(value)
        except (ValueError, TypeError):
            return cls({'errors': ['Invalid result returned by the execution service.'],
                        'diagnostics': [{'origin': 'system', 'message': 'Invalid execution result.'}]})

    def wasSuccessful(self):
        return not self.has_internal_error() and self.count > 0 and self.negCount() == 0

    def negCount(self):
        return self.failure_count + self.error_count + self.exception_count

    def status(self):
        if self.has_internal_error():
            return "NotScored"
        if self.count == 0:
            return "FALSCH" if self.diagnostics else "NotScored"
        if self.negCount() == 0:
            return "OK"
        if self.negCount() < self.count:
            return "TEILWEISE_OK"
        return "FALSCH"

    def score(self):
        if self.count == 0 or self.has_internal_error():
            return 0.
        return max(0, self.count - self.negCount()) / self.count

    def __repr__(self):
        ret = self.captured_output
        for failure in self.failures:
            ret += f'Assertion message: {str(failure)}\n'
        for error in self.errors:
            ret += f'{str(error)}\n'
        for ex in self.exceptions:
            ret += f'{str(ex)}\n'
        failing_count = self.negCount()
        successful_count = max(0, self.count - failing_count)
        ret += f'Unit tests: {successful_count} successful, {failing_count} failing.\n'
        ret += f'Unit test score: {(self.score() * 100.):.2f} %\n'
        return ret
