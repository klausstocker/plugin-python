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
        'message': type(error).__name__ + ': ' + str(error)}))
    traceback.print_exc()
    sys.exit(1)
'''


def sql_run_output(result, teacher=False):
    import json
    from shared.feedback import QUESTION_ERROR, SYSTEM_ERROR, run_output
    if teacher:
        return repr(result)
    if '__sql_diagnostic__' in (result.stdout or ''):
        try:
            item = json.loads(result.stdout.rsplit('__sql_diagnostic__', 1)[1])
            if item['origin'] == 'student':
                return item['message']
            return QUESTION_ERROR if item['origin'] == 'teacher' else SYSTEM_ERROR
        except (ValueError, KeyError, TypeError):
            return SYSTEM_ERROR
    if result.success():
        return run_output(result)
    return SYSTEM_ERROR


def check_sql(server, code, testcode, preparation='', files=None, cputime=None):
    return checkCode(server, sql_answer(code, preparation),
                     testcode + '\nimport answer\n', files=files, cputime=cputime)
