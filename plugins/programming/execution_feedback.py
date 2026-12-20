"""Issue a separate teacher token to configuration scripts presenting their secret."""
import hmac
import logging
import os
import re
import secrets
from pathlib import Path
import traceback
import uuid

from shared.feedback import QUESTION_ERROR, SYSTEM_ERROR

logger = logging.getLogger('plugin-python.feedback')
TEACHER_TOKEN = secrets.token_urlsafe(32)


def _resource_root():
    return Path(os.getenv('RESOURCE_DIR', str(Path(__file__).resolve().parent / 'resources')))


def _secret_pattern(plugin):
    return re.compile(r'(?m)^(\s*const\s+' + plugin.upper() + r'_CONFIG_TEACHER_SECRET\s*=\s*")([^"\r\n]*)("\s*;)')


_teacher_secrets: dict[str, str] = {}


def initialize_teacher_secrets():
    """Publish a complete new set only after checking all read-only templates."""
    global _teacher_secrets
    rotated = {}
    for plugin in ('Python', 'Cpp', 'SQL'):
        path = _resource_root() / 'plugins' / plugin / (plugin + 'ConfigScript.js')
        match = _secret_pattern(plugin).search(path.read_text(encoding='utf-8'))
        if match is None:
            raise RuntimeError(f'Missing configuration secret declaration in {path.name}')
        if match[2]:
            rotated[plugin] = secrets.token_urlsafe(32)
    _teacher_secrets = rotated
    logger.info('Rotated configuration secrets for %s plugins', len(rotated))


def teacher_params(plugin: str) -> dict[str, str]:
    return {'teacherSecret': _teacher_secrets.get(plugin, '')}


def configured_teacher_secrets():
    return list(_teacher_secrets.values())


def accepts_teacher_secret(secret):
    return isinstance(secret, str) and bool(secret) and any(
        hmac.compare_digest(secret.encode(), expected.encode()) for expected in configured_teacher_secrets())


def token_from_request(request):
    auth = request.headers.get('authorization', '')
    if auth.lower().startswith('bearer '):
        return auth[7:].strip()
    return request.headers.get('x-plugin-token', '').strip()


def is_teacher(request):
    return hmac.compare_digest(TEACHER_TOKEN.encode(), token_from_request(request).encode())


def check_output(result, request):
    if is_teacher(request):
        return repr(result)
    return result.student_output()


def error_output(request, error, origin='system'):
    diagnostic_id = uuid.uuid4().hex
    logger.error('Execution diagnostic %s: %s', diagnostic_id, error, exc_info=True)
    if is_teacher(request):
        detail = ''.join(traceback.format_exception(error)) if isinstance(error, BaseException) else str(error)
        return f'{detail}\nDiagnose-ID: {diagnostic_id}'
    return QUESTION_ERROR if origin == 'teacher' else SYSTEM_ERROR
