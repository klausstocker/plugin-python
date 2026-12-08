"""C/C++ execution endpoints, separate from the existing Python endpoints."""
import os

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ValidationError

from plugins.programming import code_execution_endpoints as common
from shared.check_catch2 import check_catch2
from plugins.programming.execution_feedback import check_output, error_output, is_teacher
from shared.feedback import run_output, compiler_location, compiler_origin, QUESTION_ERROR
from shared.cpp_examples import cpp_examples
from shared.cpp_dataset import cpp_dataset_files_from_payload, cpp_helper_files
from shared.jobe_wrapper import JobeWrapper
from shared.question_config import CppQuestionConfigDto
from shared.compiler_flags import parse_compiler_flags
from plugins.programming.formatting_endpoints import format_request

CPP_SERVICEPATH = os.getenv('CPP_SERVICEPATH', '/plugincpp').rstrip('/')
JOBE_SERVER = os.getenv('JOBE_SERVER', 'jobe:80')
router = APIRouter(prefix=CPP_SERVICEPATH)


class CppRequest(BaseModel):
    code: str
    testcode: str = ''
    questionConfigDto: CppQuestionConfigDto = Field(default_factory=CppQuestionConfigDto)


@router.post('/format')
async def format_code(request: Request):
    return await format_request(request, cpp=True)


@router.post('/run')
@router.post('/compile')
@router.post('/check')
@router.post('/scorePlugin')
async def execute(request: Request):
    operation = request.url.path.rsplit('/', 1)[-1]
    denied = common._authorize_or_response(request, '/cpp/' + operation)
    if denied is not None:
        return denied
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError('Request must be a JSON object')
        data = CppRequest.model_validate(body)
        config = data.questionConfigDto
        compiler_flags = parse_compiler_flags(config.compilerFlags)
        file_data = common._file_specs_from_body(body, include_dataset=False)
        file_data.pop('dataset.h', None)
        file_data.update(cpp_helper_files(config.language) if operation in ('run', 'compile')
                         else cpp_dataset_files_from_payload(config.datasetVariables, config.language))
        files = common.JobeWrapper.createFiles(file_data)
        if operation in ('run', 'compile'):
            standard = '-std=c17' if config.language == 'c' else '-std=c++17'
            filename = 'answer.c' if config.language == 'c' else 'answer.cpp'
            files = [spec for spec in files if spec[1] != filename]
            parameters = {'compileargs': [standard, '-Wall', '-Werror', *compiler_flags]}
            if config.language == 'cpp' and operation == 'run':
                parameters['linkargs'] = ['-lfmt']
            result = JobeWrapper(JOBE_SERVER).run_test(
                ('compile' + config.language) if operation == 'compile' else config.language,
                data.code, filename, files=files,
                cputime=common._cputime_from_question_config(config.model_dump()),
                parameters=parameters)
            if operation == 'compile':
                compiler_output = result.cmpinfo or ''
                if not is_teacher(request) and not result.success() and result.outcome()[0] != 11:
                    return JSONResponse({'output': run_output(result), 'compilerOutput': '', 'success': False})
                if (not is_teacher(request) and compiler_output
                        and compiler_origin(compiler_output) != 'student'):
                    return JSONResponse({'output': QUESTION_ERROR, 'compilerOutput': '', 'success': result.success()})
                summary = 'Compilation successful.' if result.success() else f'Compilation failed: {result.outcome()[1]}.'
                output = summary + '\nCompiler output:\n' + (compiler_output or '(no compiler diagnostics)')
                if result.stderr:
                    output += '\nstderr:\n' + result.stderr
                return JSONResponse({'output': output, 'compilerOutput': compiler_output,
                                     'success': result.success(), 'timings': result.timings,
                                     **compiler_location(compiler_output)})
            output = run_output(result, is_teacher(request))
            if (not is_teacher(request) and result.cmpinfo
                    and compiler_origin(result.cmpinfo) != 'student'):
                return JSONResponse({'output': QUESTION_ERROR, 'timings': result.timings})
            location = compiler_location(result.cmpinfo) if result.outcome()[0] in (11, 12) else {}
            return JSONResponse({'output': output, 'timings': result.timings, **location})
        if not data.testcode.strip():
            return JSONResponse({'output': error_output(request, 'Catch2 test code is required.', 'teacher'), 'score': 0.0}, status_code=400)
        result = check_catch2(JOBE_SERVER, data.code, data.testcode, language=config.language,
                              files=files, cputime=common._cputime_from_question_config(config.model_dump()),
                              compiler_flags=config.compilerFlags)
        return JSONResponse({'output': check_output(result, request), 'score': result.score(), 'status': result.status()})
    except (ValidationError, ValueError, TypeError) as error:
        return JSONResponse({'output': error_output(request, error, 'teacher'), 'score': 0.0}, status_code=400)
    except Exception as error:
        common.logger.exception('C/C++ execution failed')
        return JSONResponse({'output': error_output(request, error), 'score': 0.0}, status_code=502)


@router.post('/example')
async def example(request: Request):
    denied = common._authorize_or_response(request, '/cpp/example')
    if denied is not None:
        return denied
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError('Request must be a JSON object')
        CppQuestionConfigDto.model_validate(body.get('questionConfigDto') or {})
        entries = cpp_examples('c') + cpp_examples('cpp')
        index = body.get('index', 0)
        if type(index) is not int or not 0 <= index < len(entries):
            raise ValueError('Invalid example index')
        return JSONResponse({'count': len(entries),
                             'names': [entry['title'] for entry in entries],
                             'languages': [entry['language'] for entry in entries],
                             'output': entries[index]})
    except (ValueError, TypeError) as error:
        return JSONResponse({'count': 0, 'output': None, 'error': str(error)}, status_code=400)


@router.get('/help')
async def help_page():
    return FileResponse(os.path.join(os.getenv('RESOURCE_DIR', '/app/resources'), 'help/Cpp.html'), media_type='text/html')


# Share upload storage and authentication while exposing distinct Cpp URLs.
router.add_api_route('/exectoken', common.execution_token, methods=['GET', 'POST'])
router.add_api_route('/buildhash', common.get_buildhash, methods=['GET'])
router.add_api_route('/files/upload', common.upload_file, methods=['POST'])
router.add_api_route('/files/delete', common.delete_file, methods=['POST'])
router.add_api_route('/files/download/{stored_name}', common.download_file, methods=['GET'])
