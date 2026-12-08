from shared.jobe_wrapper import JobeWrapper
from shared.check_result import CheckResult
import uuid
from pathlib import Path

ANSWER_FILENAME = "answer.py"

def _student_answer_file(code: str):
    return [(uuid.uuid4().hex, ANSWER_FILENAME, code.encode("utf-8"))]


def _with_student_answer_file(code: str, files=None):
    auxiliary_files = list(files or [])
    auxiliary_files = [
        file_spec for file_spec in auxiliary_files
        if file_spec[1] not in {ANSWER_FILENAME, "helpers.py"}
    ]
    # Runner support files are provided independently of question-specific files.
    helper_files = JobeWrapper.createFiles({
        "helpers.py": Path(__file__).with_name("helpers.py").read_bytes(),
    })
    return _student_answer_file(code) + auxiliary_files + helper_files


def checkCode(server, code, testCode, files=None, cputime=None):
    from shared.feedback import failed_check
    runner = Path(__file__).with_name("python_check_runner.py").read_text(encoding="utf-8")
    runner = runner.replace("from execution_diagnostics import diagnostic", Path(__file__).with_name("python_diagnostics.py").read_text(encoding="utf-8"))
    code2run = "TEST_SOURCE = " + repr(testCode) + "\n" + runner
    jobe = JobeWrapper(server)
    result = jobe.run_test('python3', code2run, 'test.py', _with_student_answer_file(code, files), cputime=cputime)
    if not result.success():
        return failed_check('Error running Jobe unit tests. ' + repr(result).strip())
    return CheckResult.from_str(result.stdout)
