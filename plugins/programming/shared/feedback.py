"""Public feedback is built explicitly; private diagnostics never default to public."""

QUESTION_ERROR = 'Die Aufgabe kann derzeit nicht bewertet werden. Bitte die Lehrkraft informieren.'
SYSTEM_ERROR = 'Die Ausführung ist wegen einer technischen Störung derzeit nicht möglich. Bitte später erneut versuchen.'


def python_run_program(code):
    from pathlib import Path
    support = Path(__file__).with_name('python_diagnostics.py').read_text(encoding='utf-8')
    return support + '''
import json, sys, linecache, types
source = ''' + repr(code) + '''
linecache.cache['answer.py'] = (len(source), None, source.splitlines(True), 'answer.py')
try:
    main_module = types.ModuleType('__main__')
    main_module.__file__ = 'answer.py'
    sys.modules['__main__'] = main_module
    exec(compile(source, 'answer.py', 'exec'), main_module.__dict__)
except SystemExit as error:
    if error.code is None or error.code == 0:
        raise
    item, full = diagnostic(sys.exc_info())
    print('__python_diagnostic__' + json.dumps(item))
    print(full, file=sys.stderr)
    sys.exit(1)
except BaseException:
    item, full = diagnostic(sys.exc_info())
    print('__python_diagnostic__' + json.dumps(item))
    print(full, file=sys.stderr)
    sys.exit(1)
'''


def run_diagnostic(result, marker):
    import json
    if marker in (result.stdout or ''):
        try:
            item = json.loads(result.stdout.rsplit(marker, 1)[1])
            if isinstance(item, dict) and isinstance(item.get('message'), str):
                return item
        except ValueError:
            pass
        return {'origin': 'system', 'message': SYSTEM_ERROR}
    return None


def student_diagnostic_feedback(item):
    response = {'output': item['message']}
    location = item.get('location')
    if isinstance(location, dict):
        line = location.get('line')
        start, end = location.get('start'), location.get('end')
        if type(line) is int and line > 0:
            response['location'] = {'line': line}
        elif type(start) is int and type(end) is int and 0 <= start < end:
            response['location'] = {'start': start, 'end': end}
    return response


def python_run_feedback(result, teacher=False):
    if not teacher:
        item = run_diagnostic(result, '__python_diagnostic__')
        if item is not None:
            if item.get('origin') == 'student':
                return student_diagnostic_feedback(item)
            return {'output': QUESTION_ERROR if item.get('origin') == 'teacher' else SYSTEM_ERROR}
    if not teacher and not result.success() and result.outcome()[0] in (11, 12):
        return {'output': SYSTEM_ERROR}
    return {'output': run_output(result, teacher)}


def python_run_output(result, teacher=False):
    return python_run_feedback(result, teacher)['output']


def failed_check(message, origin='system', student_message=None):
    from shared.check_result import CheckResult
    return CheckResult({'count': 0, 'errors': [message], 'diagnostics': [
        {'origin': origin, 'message': student_message if origin == 'student' else message}
    ]})


def run_output(result, teacher=False):
    if teacher:
        return repr(result)
    if result.success():
        return (result.stdout or '') + (result.stderr or '')
    if result.outcome()[0] in (11, 12):
        return '\n'.join(part for part in (result.cmpinfo, result.stderr) if part) or result.outcome()[1]
    if result.outcome()[0] in (13, 17, 19):
        return result.outcome()[1]
    return SYSTEM_ERROR


def compiler_origin(output):
    """Use GCC source locations, never diagnostic keywords, for attribution."""
    import re
    from pathlib import PurePosixPath
    locations = re.findall(r'(?m)^([^\n:]+):\d+(?::\d+)?:', output or '')
    names = {PurePosixPath(location.strip()).name for location in locations}
    return 'student' if names and names <= {'answer.c', 'answer.cpp'} else 'teacher'


def compiler_location(output):
    import re
    location = re.search(r'(?m)^(?:[^\n:]*/)?answer\.(?:c|cpp):([1-9]\d*)(?::\d+)?:', output or '')
    return {'location': {'line': int(location[1])}} if location else {}
