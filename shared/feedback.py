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


def python_run_output(result, teacher=False):
    import json
    if not teacher and '__python_diagnostic__' in (result.stdout or ''):
        try:
            item = json.loads(result.stdout.rsplit('__python_diagnostic__', 1)[1])
            return item['message'] if item['origin'] == 'student' else QUESTION_ERROR
        except (ValueError, KeyError, TypeError):
            return SYSTEM_ERROR
    if not teacher and not result.success() and result.outcome()[0] in (11, 12):
        return SYSTEM_ERROR
    return run_output(result, teacher)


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
