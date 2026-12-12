"""Build Python wrappers without interpolating SQL into executable Python."""
from pathlib import Path

from shared.check import checkCode


def sql_answer(code, preparation=''):
    header = f'sql = {code!r}\npreparation = {preparation!r}\n'
    return header + Path(__file__).with_name('sql_answer.py').read_text(encoding='utf-8')


def sql_program(code, preparation=''):
    program = sql_answer(code, preparation) + '''
for index, result in enumerate(results, 1):
    print('Result', index)
    print(' | '.join(result['columns']))
    for row in result['rows']:
        print(repr(row))
if not results:
    print('SQL executed successfully (no result sets).')
'''
    return '''import json, sys, traceback
try:
    exec(compile(''' + repr(program) + ''', 'sql_runtime.py', 'exec'))
except BaseException as error:
    print('__sql_diagnostic__' + json.dumps({
        'origin': getattr(error, '_sql_origin', 'system'),
        'message': type(error).__name__ + ': ' + str(error),
        'location': getattr(error, '_sql_location', None)}))
    traceback.print_exc()
    sys.exit(1)
'''


def sql_run_feedback(result, teacher=False):
    from shared.feedback import QUESTION_ERROR, SYSTEM_ERROR, run_diagnostic, run_output, student_diagnostic_feedback
    if teacher:
        return {'output': repr(result)}
    item = run_diagnostic(result, '__sql_diagnostic__')
    if item is not None:
        if item.get('origin') == 'student':
            return student_diagnostic_feedback(item)
        return {'output': QUESTION_ERROR if item.get('origin') == 'teacher' else SYSTEM_ERROR}
    if result.success():
        return {'output': run_output(result)}
    return {'output': SYSTEM_ERROR}


def sql_run_output(result, teacher=False):
    return sql_run_feedback(result, teacher)['output']


def check_sql(server, code, testcode, preparation='', files=None, cputime=None):
    return checkCode(server, sql_answer(code, preparation),
                     testcode + '\nimport answer\n', files=files, cputime=cputime)
