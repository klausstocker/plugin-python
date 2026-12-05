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
GENERATE_AT_STARTUP = '__GENERATE_AT_STARTUP__'


def _resource_root():
    return Path(os.getenv('RESOURCE_DIR', str(Path(__file__).resolve().parents[1] / 'resources')))


def _secret_pattern(plugin):
    return re.compile(r'(?m)^(\s*const\s+' + plugin.upper() + r'_CONFIG_TEACHER_SECRET\s*=\s*")([^"\r\n]*)("\s*;)')


def initialize_teacher_secrets():
    """Rotate before serving requests or copying resources to webserver volumes."""
    updates = []
    for plugin in ('Python', 'Cpp', 'SQL'):
        path = _resource_root() / 'plugins' / plugin / (plugin + 'ConfigScript.js')
        source = path.read_text(encoding='utf-8')
        match = _secret_pattern(plugin).search(source)
        if match is None:
            raise RuntimeError(f'Missing configuration secret declaration in {path.name}')
        if not match[2]:
            continue  # An explicitly empty secret keeps this dialog in student mode.
        updated = source[:match.start(2)] + secrets.token_urlsafe(32) + source[match.end(2):]
        updates.append((path, updated))
    for path, source in updates:
        temporary = path.with_name('.' + path.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            temporary.write_text(source, encoding='utf-8')
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    logger.info('Rotated configuration secrets for %s plugins', len(updates))


def configured_teacher_secrets():
    root = _resource_root()
    values = []
    for plugin in ('Python', 'Cpp', 'SQL'):
        try:
            source = (root / 'plugins' / plugin / (plugin + 'ConfigScript.js')).read_text(encoding='utf-8')
        except OSError:
            continue
        match = _secret_pattern(plugin).search(source)
        if match and match[2] and match[2] != GENERATE_AT_STARTUP:
            values.append(match[2])
    return values


def accepts_teacher_secret(secret):
    return isinstance(secret, str) and bool(secret) and any(
        hmac.compare_digest(secret.encode(), expected.encode()) for expected in configured_teacher_secrets())


def token_from_request(request):
    auth = request.headers.get('authorization', '')
    if auth.lower().startswith('bearer '):
        return auth[7:].strip()
    return (request.headers.get('x-plugin-token') or request.query_params.get('token') or '').strip()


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
