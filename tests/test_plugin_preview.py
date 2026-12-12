import base64
import json
import io
import os
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from core.static_resources import resource_path
from app.main import app
from app.static_resources import install_static_resources


class PreviewParser(HTMLParser):
    def handle_starttag(self, tag, attrs):
        if tag == 'iframe':
            self.document = dict(attrs)['srcdoc']


def preview_data(markup, plugin):
    parser = PreviewParser()
    parser.feed(markup)
    match = re.search(r'initPlugin' + plugin + r'\(JSON.stringify\((.*)\), false\);', parser.document)
    dto = json.loads(match[1])
    return parser.document, dto, json.loads(dto['jsonData'])


class TestPluginPreview(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_image_preview_is_static_and_specific_to_each_language(self):
        resources = Path(__file__).resolve().parents[1] / 'plugins/programming/resources'
        images = []
        with patch.dict(os.environ, {'RESOURCE_DIR': str(resources)}):
            for plugin in ('Python', 'Cpp', 'SQL'):
                with self.subTest(plugin=plugin):
                    payload = {'typ': plugin, 'config': '{"indication":"private task"}'}
                    response = self.client.post('/pluginpython/open/image', json=payload)
                    self.assertEqual(response.status_code, 200)
                    body = response.json()
                    self.assertFalse(body['error'])
                    png = base64.b64decode(body['base64Image'])
                    self.assertEqual(png, (resources / 'plugins' / plugin / 'editor-preview.png').read_bytes())
                    images.append(png)
                    with Image.open(io.BytesIO(png)) as image:
                        self.assertEqual(image.format, 'PNG')
                        self.assertEqual(image.size, (body['imageInfoDto']['width'], body['imageInfoDto']['height']))
                    payload.update(config='{}', params='time=01:23;bgcolor=red')
                    second = self.client.post('/pluginpython/open/image', json=payload).json()
                    self.assertEqual(second['base64Image'], body['base64Image'])
        self.assertEqual(len(set(images)), 3)

    def test_all_plugins_share_readonly_html_and_result_preview(self):
        code = 'Grüße < & "\n</script><script>alert(1)</script>'
        for plugin, service in (('Python', '/pluginpython'), ('Cpp', '/plugincpp'), ('SQL', '/pluginsql')):
            for encoded in (False, True):
                with self.subTest(plugin=plugin, encoded=encoded):
                    config = json.dumps({'indication': code, 'language': 'c',
                                         'validation': 'SECRET_TESTS', 'preparation': 'SECRET_SQL',
                                         'files': {'secret.txt': 'SECRET_FILE'}})
                    data = base64.b64encode(config.encode()).decode() if encoded else config
                    payload = {'typ': plugin, 'config': '{"indication":"stale"}',
                               'pluginDto': {'tagName': 'original', 'jsonData': data},
                               'antwort': '<script>UNSAFE_ANSWER</script>'}
                    response = self.client.post('/pluginpython/open/gethtml', json=payload)
                    self.assertEqual(response.status_code, 200)
                    document, dto, display = preview_data(response.text, plugin)
                    self.assertEqual(display['indication'], code)
                    self.assertEqual(dto['serviceBase'], service)
                    self.assertIn(f'{service}/static/{plugin}Script.js', document)
                    self.assertNotIn('</script><script>alert', document)
                    for secret in ('SECRET_TESTS', 'SECRET_SQL', 'SECRET_FILE', 'UNSAFE_ANSWER'):
                        self.assertNotIn(secret, response.text)
                    if plugin == 'Cpp':
                        self.assertEqual(display['language'], 'c')
                    result = self.client.post('/pluginpython/open/renderpluginresult', json=payload)
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.json()['source'], response.text)

    def test_config_fallback_empty_template_and_invalid_dto(self):
        for plugin in ('Python', 'Cpp', 'SQL'):
            for plugin_dto, expected in (
                (None, 'fallback'),
                ({'jsonData': 'invalid'}, 'fallback'),
                ({'jsonData': '[]'}, 'fallback'),
                ({'jsonData': '{"indication":""}'}, ''),
                ({'params': {'config': '{"indication":"from params"}'}}, 'from params'),
            ):
                with self.subTest(plugin=plugin, dto=plugin_dto):
                    response = self.client.post('/pluginpython/open/gethtml', json={
                        'typ': plugin, 'config': '{"indication":"fallback"}', 'pluginDto': plugin_dto})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(preview_data(response.text, plugin)[2]['indication'], expected)
            response = self.client.post('/pluginpython/open/gethtml', json={'typ': plugin, 'config': 'invalid'})
            self.assertEqual(preview_data(response.text, plugin)[2]['indication'], '')

    def test_tex_and_unknown_plugin_remain_empty(self):
        response = self.client.post('/pluginpython/open/renderpluginresult', json={'typ': 'Python', 'tex': True})
        self.assertEqual(response.json()['source'], '')
        response = self.client.post('/pluginpython/open/gethtml', json={'typ': 'unknown'})
        self.assertEqual(response.text, '')

    def test_preview_assets_are_public_without_development_ui(self):
        resources = Path(__file__).resolve().parents[1] / 'plugins/programming/resources'
        with patch.dict(os.environ, {'RESOURCE_DIR': str(resources), 'PLUGIN_DEV_UI': 'false'}):
            static_app = FastAPI()
            for plugin in ('Python', 'Cpp', 'SQL'):
                prefix = '/custom-' + plugin.lower()
                install_static_resources(static_app, prefix, plugin, root_alias=False)
            client = TestClient(static_app)
            for plugin in ('Python', 'Cpp', 'SQL'):
                prefix = '/custom-' + plugin.lower()
                for script in ('plugintools.js', 'editor-theme.js'):
                    response = client.get(f'{prefix}/static/shared/{script}?filename=../secret')
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.content, resource_path(resources, f"plugins/{script}").read_bytes())
                self.assertEqual(client.get(f'{prefix}/static/{plugin}Script.js').status_code, 200)
                self.assertEqual(client.get(f'{prefix}/static/ace/1.44.0/ace.js').status_code, 200)
