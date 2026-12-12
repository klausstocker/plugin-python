"""Exception attribution used inside the execution sandbox."""
import os
import copy
import linecache
import traceback


def diagnostic(exc_info):
    kind, error, tb = exc_info
    full = ''.join(traceback.format_exception(kind, error, tb))
    # SQL records which operation failed; answer.py is generated support code
    # in SQL exercises, so a filename alone cannot identify the author.
    if getattr(error, '_sql_origin', None):
        origin = error._sql_origin
        public = f'{kind.__name__}: {error}'
        return {'origin': origin, 'message': public}, full
    frames = []
    current = tb
    last_owned = None
    while current:
        name = os.path.basename(current.tb_frame.f_code.co_filename)
        filename = current.tb_frame.f_code.co_filename
        if (name in ('answer.py', 'teacher_tests.py', 'dataset.py', 'helpers.py')
                or os.path.dirname(os.path.abspath(filename)) == os.getcwd()):
            last_owned = name
        if name == 'answer.py':
            frames.append(traceback.FrameSummary('answer.py', current.tb_lineno,
                                                current.tb_frame.f_code.co_name,
                                                line=linecache.getline(filename, current.tb_lineno)))
        current = current.tb_next
    if isinstance(error, SyntaxError):
        last_owned = os.path.basename(error.filename or '')
    origin = 'student' if last_owned == 'answer.py' else 'teacher'
    if origin == 'student':
        if isinstance(error, SyntaxError):
            error = copy.copy(error)
            error.filename = 'answer.py'
        public = 'Traceback (most recent call last):\n' + ''.join(traceback.format_list(frames)) if frames else ''
        public += ''.join(traceback.format_exception_only(kind, error))
    else:
        public = full
    item = {'origin': origin, 'message': public}
    if origin == 'student':
        line = error.lineno if isinstance(error, SyntaxError) else frames[-1].lineno
        if line and line > 0:
            item['location'] = {'line': line}
    return item, full

