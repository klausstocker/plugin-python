"""Catch2 checks using sandboxed C17/C++17 compilation in Jobe."""

import xml.etree.ElementTree as ET

from shared.check_result import CheckResult
from shared.jobe_wrapper import JobeWrapper
from shared.compiler_flags import parse_compiler_flags
from shared.cpp_dataset import cpp_dataset_files
from shared.feedback import failed_check, compiler_origin

REPORT_MARKER = '__catch2_report__\n'


def parse_catch2_report(stdout):
    try:
        if not stdout or REPORT_MARKER not in stdout:
            raise ValueError('Missing Catch2 report')
        root = ET.fromstring(stdout.rsplit(REPORT_MARKER, 1)[1])
        totals = root.find('OverallResultsCases')
        if root.tag != 'Catch2TestRun' or totals is None:
            raise ValueError('Missing Catch2 test case totals')
        successful = int(totals.attrib['successes'])
        failed = int(totals.attrib['failures'])
        if successful < 0 or failed < 0 or successful + failed == 0:
            raise ValueError('Catch2 did not run any test cases')
        failures = []
        diagnostics = []
        for case in root.iter('TestCase'):
            result = case.find('OverallResult')
            if result is not None and result.get('success') == 'false':
                failures.append(case.get('name', 'Failed Catch2 test case'))
            if case.find('.//Exception') is not None or case.find('.//FatalErrorCondition') is not None:
                diagnostics.append({'origin': 'teacher', 'message': 'Unattributed exception during test execution.'})
        return CheckResult({
            'count': successful + failed,
            'failure_count': failed,
            'failures': failures,
            'student_messages': [],
            'captured_output': stdout,
            'diagnostics': diagnostics,
        })
    except (ET.ParseError, ValueError, KeyError, TypeError) as error:
        return failed_check(f'Could not read Catch2 result: {error}')


def check_catch2(server, code, test_code, language='cpp', files=None, cputime=None, compiler_flags=''):
    if language not in {'c', 'cpp'}:
        raise ValueError('Catch2 answer language must be c or cpp')
    answer_name = 'answer.c' if language == 'c' else 'answer.cpp'
    reserved = {'answer.c', 'answer.cpp', 'answer.o', 'test.cpp', 'test.cpp.exe', 'helpers.h', 'helpers.c',
                'catch2-tests.o', 'catch2-results.xml'}
    auxiliary_files = [spec for spec in files or [] if spec[1] not in reserved]
    support = cpp_dataset_files([], language)
    if any(spec[1] == 'dataset.h' for spec in auxiliary_files):
        support.pop('dataset.h')
    auxiliary_files += JobeWrapper.createFiles(support)
    answer_files = JobeWrapper.createFiles({answer_name: code.encode('utf-8')})
    result = JobeWrapper(server).run_test(
        'catch2' + language, test_code, 'test.cpp',
        files=answer_files + auxiliary_files, cputime=cputime,
        parameters={'compileargs': parse_compiler_flags(compiler_flags)})
    if not result.success():
        # Phase metadata comes from the compiler wrapper, never from matching
        # diagnostic text. Link/runtime failures cannot safely be attributed.
        phase = result.timings.get('failure_phase')
        origin = compiler_origin(result.cmpinfo) if phase == 'answer_compile' else 'teacher' if phase in ('test_compile', 'link') else 'system'
        return failed_check(f'Error running Jobe Catch2 tests. {repr(result).strip()}', origin,
                            '\n'.join(part for part in (result.cmpinfo, result.stderr) if part))
    return parse_catch2_report(result.stdout)
