# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["keyring==25.7.0", "requests==2.34.2", "python-dotenv==1.2.4"]
# ///
"""Offline MyLists tests on macOS. No Keychain, browser or production requests."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from http.client import HTTPResponse
from io import StringIO
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pcb/MesoShatter-PCB/scripts'))
import digikey_auth as auth
from digikey_auth import DEFAULT_REDIRECT, authorize, callback_code
import digikey_lists as dk


def item(number, qty):
    return dict(RequestedPartNumber=number, CustomerReference='U1 U13 U15',
                SelectedQuantityIndex=0, Quantities=[dict(Quantity=qty)])


WANTED = {'TL072CP': item('296-14997-5-ND', 3), '1-2199298-2': item('SOCKET-ND', 3)}


class Fake(dk.MyLists):
    def __init__(self):
        self.rows = []
        self.meta = None
        self.writes = []

    def request(self, method, path='', **kwargs):
        if method == 'GET':
            if not path:
                return [self.meta] if self.meta else []
            if path == '/test':
                return dict(self.meta, TotalParts=len(self.rows))
            assert path == '/test/parts'
            return dict(PartsList=deepcopy(self.rows), TotalParts=len(self.rows))
        self.writes.append((method, path))
        data = kwargs['json']
        if not path:
            assert method == 'POST' and not self.meta and data['ListSettings']['Visibility'] == 'Private'
            self.meta = dict(data, Id='test', CanEdit=True)
            return 'test'
        for part in data if isinstance(data, list) else [data]:
            n = int(part['UniqueId']) if method == 'PUT' else len(self.rows)
            assert (method, path) in [('POST', '/test/parts'), ('PUT', '/test/parts/' + str(n))]
            number = part['RequestedPartNumber']
            qty = part['Quantities'][0]['Quantity']
            row = dict(ManufacturerPartNumber='TL072IP' if number.startswith('296-') else '1-2199298-2',
                       CustomerReference=part['CustomerReference'], UniqueId=str(n), DigiKeyPartNumber=number,
                       Quantities=[dict(QuantityRequested=qty, SelectedPackOptionIndex=0,
                                        PackOptions=[dict(DigiKeyPartNumber=number, Quantity=qty)])])
            self.rows[n:n+1] = [row]


class TestLists(unittest.TestCase):
    def setUp(self):
        self.api = Fake()
        with redirect_stdout(StringIO()):
            dk.sync(self.api, WANTED)
            self.assertEqual([], self.api.writes)
            dk.sync(self.api, WANTED, apply=True)
        self.assertEqual([('POST', ''), ('POST', '/test/parts')], self.api.writes)
        self.api.writes.clear()

    def test_update_and_repeat(self):
        self.api.rows[0].update(ManufacturerPartNumber='TL072CP', DigiKeyPartNumber='296-1775-5-ND')
        self.api.rows[1]['Quantities'][0]['QuantityRequested'] = 1
        self.api.rows[1]['Quantities'][0]['PackOptions'][0]['Quantity'] = 1
        with redirect_stdout(StringIO()):
            for _ in range(2):
                dk.sync(self.api, WANTED, apply=True)
        self.assertEqual([('PUT', '/test/parts/0'), ('PUT', '/test/parts/1')], self.api.writes)

    def test_resume_partial_upload(self):
        self.api.rows.pop()
        with redirect_stdout(StringIO()):
            dk.sync(self.api, WANTED, apply=True)
        self.assertEqual([('POST', '/test/parts')], self.api.writes)

    def test_stop_before_writing(self):
        for change in [dict(CustomerReference='other'), dict(ManufacturerPartNumber='1-2199298-2'),
                       dict(ManufacturerPartNumber='TL072CP', Notes='preserve'), dict(ManufacturerPartNumber='unknown')]:
            with self.subTest(change=change), patch.dict(self.api.rows[0], change):
                with self.assertRaises(RuntimeError):
                    dk.sync(self.api, WANTED, apply=True)
        with patch.dict(self.api.meta['ListSettings'], Visibility='ReadWrite'):
            with self.assertRaises(RuntimeError):
                dk.sync(self.api, WANTED, apply=True)
        self.assertEqual([], self.api.writes)

    def test_production_visibility_and_selected_package(self):
        self.api.rows[0]['DigiKeyPartNumber'] = 'MASTER-PACK-ND'
        q = self.api.rows[0]['Quantities'][0]
        q['PackOptions'].insert(0, dict(DigiKeyPartNumber='MASTER-PACK-ND', Quantity=5000))
        q['SelectedPackOptionIndex'] = 1
        with redirect_stdout(StringIO()), patch.dict(self.api.meta['ListSettings'], Visibility='readWrite'):
            dk.sync(self.api, WANTED)
            with self.assertRaisesRegex(RuntimeError, 'private list'):
                dk.sync(self.api, WANTED, apply=True)
        with redirect_stdout(StringIO()), patch.dict(self.api.meta['ListSettings'], Visibility='private'):
            dk.sync(self.api, WANTED, apply=True)
        self.assertEqual(self.api.writes, [])
        for index in (-1, 0, 2, None):
            with patch.dict(q, SelectedPackOptionIndex=index), self.assertRaises(RuntimeError):
                dk.changes(WANTED, self.api.rows)

    def test_inactive_quantity_visible_but_never_rewritten(self):
        row = self.api.rows[0]
        row['Quantities'][0]['IsInactive'] = True
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(dk.changes(WANTED, self.api.rows), ([], []))
            self.assertIn('inactive', output.getvalue())
            row['ManufacturerPartNumber'] = 'TL072CP'
            with self.assertRaisesRegex(RuntimeError, 'inactive or locked'):
                dk.sync(self.api, WANTED, apply=True)
        self.assertEqual(self.api.writes, [])

    def test_default_browser_launch(self):
        with patch('digikey_auth.subprocess.run') as launch:
            launch.return_value.returncode = 0
            auth.open_browser('https://api.digikey.com/v1/oauth2/authorize?client_id=test-id')
            self.assertIn('open location "https://api.digikey.com/', launch.call_args.kwargs['input'])
            self.assertNotIn('test-id', str(launch.call_args.args))
            launch.return_value.returncode = 1
            with self.assertRaises(RuntimeError):
                auth.open_browser('https://example.org/')

    def test_reject_external_callbacks_and_busy_port(self):
        with patch('digikey_auth.open_browser') as browser:
            for redirect in ('https://example.org:18443/', 'http://localhost:18443/',
                             'https://localhost:443/', 'https://user@localhost:18443/'):
                with self.assertRaisesRegex(RuntimeError, 'Register'):
                    authorize('test-id', redirect)
            with patch('digikey_auth.ssl.SSLContext'), patch('digikey_auth.socket.socket', side_effect=OSError):
                with self.assertRaisesRegex(RuntimeError, 'Cannot bind'):
                    authorize('test-id', DEFAULT_REDIRECT)
            browser.assert_not_called()

    @unittest.skipUnless(shutil.which('mkcert'), 'needs mkcert to create an isolated test certificate')
    def test_https_callback(self):
        # A throwaway test CA, never installed in the OS or used for the real login.
        with tempfile.TemporaryDirectory() as temp, patch.object(auth, 'TLS_DIR', Path(temp)):
            subprocess.run(['mkcert', '-cert-file', 'localhost.pem', '-key-file', 'localhost-key.pem', 'localhost'],
                           env=dict(os.environ, CAROOT=temp), cwd=temp, check=True, capture_output=True)
            client = ssl.create_default_context(cafile=str(Path(temp) / 'rootCA.pem'))
            for address, mode in [('127.0.0.1', 'valid'), ('::1', 'valid'), ('127.0.0.1', 'mismatch')]:
                with socket.socket() as sock:
                    sock.bind(('127.0.0.1', 0))
                    port = sock.getsockname()[1]
                redirect = f'https://localhost:{port}/'

                def visit(url):
                    params = parse_qs(urlsplit(url).query)
                    self.assertEqual(params['redirect_uri'], [redirect])
                    state = params['state'][0] if mode == 'valid' else 'incorrect'
                    for path, host, status in [('/favicon.ico', f'localhost:{port}', 404),
                                               ('/?code=secret', 'other.example', 404),
                                               ('/?code=secret&state=' + state, f'localhost:{port}',
                                                200 if mode == 'valid' else 400)]:
                        with socket.create_connection((address, port), timeout=3) as raw:
                            with client.wrap_socket(raw, server_hostname='localhost') as conn:
                                conn.sendall(f'GET {path} HTTP/1.1\r\nHost: {host}\r\n\r\n'.encode())
                                with HTTPResponse(conn) as reply:
                                    reply.begin()
                                    self.assertEqual(reply.status, status)
                                    self.assertNotIn(b'secret', reply.read())

                with ThreadPoolExecutor(1) as pool, redirect_stdout(StringIO()), redirect_stderr(StringIO()) as log:
                    visits = []
                    with patch('digikey_auth.open_browser', side_effect=lambda url: visits.append(pool.submit(visit, url))) as browser:
                        if mode == 'valid':
                            self.assertEqual(authorize('test-id', redirect, timeout=5), 'secret')
                        else:
                            with self.assertRaisesRegex(RuntimeError, 'state differs'):
                                authorize('test-id', redirect, timeout=5)
                        browser.assert_called_once()
                        visits[0].result(timeout=4)
                    self.assertNotIn('secret', log.getvalue())

    def test_rotating_keychain_grant(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(auth, 'BUILD', Path(tmp)), \
                patch.object(auth, 'credentials', return_value=('app', 'test-secret')), \
                patch.object(auth, 'dotenv_values', return_value={}), patch.object(auth, 'Keyring') as keyring, \
                patch.object(auth, 'authorize', return_value='one-time'), patch.object(auth.requests, 'post') as post:
            saved = {}
            vault = keyring.return_value
            vault.set_password.side_effect = lambda service, account, value: saved.update(grant=value)
            vault.get_password.side_effect = lambda *args: saved.get('grant')
            post.return_value.status_code = 200
            post.return_value.json.return_value = dict(access_token='a1', refresh_token='r1', expires_in=1800)
            self.assertEqual(auth.token(login=True), 'a1')
            self.assertEqual(post.call_args.kwargs['data']['grant_type'], 'authorization_code')
            self.assertEqual(auth.token(), 'a1')
            self.assertEqual(post.call_count, 1)
            for i in (2, 3):
                post.return_value.json.return_value = dict(access_token=f'a{i}', refresh_token=f'r{i}', expires_in=1800)
                with patch.object(auth.time, 'time', return_value=auth.time.time() + i * 3600):
                    self.assertEqual(auth.token(), f'a{i}')
                self.assertEqual(post.call_args.kwargs['data']['refresh_token'], f'r{i-1}')
                self.assertFalse(post.call_args.kwargs['allow_redirects'])

    def test_callback(self):
        good = 'https://localhost/?state=abc&code=ok'
        self.assertEqual(callback_code(good, 'https://localhost', 'abc'), 'ok')
        for prefix in ('localhost:18443/', 'http://localhost:18443/', 'https://localhost/', 'localhost:18443.example/'):
            with self.assertRaises(RuntimeError):
                callback_code(prefix + '?state=abc&code=ok', DEFAULT_REDIRECT, 'abc')
        for bad in [good.replace('abc', 'bad'), good.replace('localhost', 'localhost.example'),
                    good + '&code=extra', good + '&error=denied', good + '&state=', good.replace('abc', 'null'),
                    good.replace('state=abc&', ''), good.replace('code=ok', 'code=')]:
            with self.assertRaises(RuntimeError):
                callback_code(bad, 'https://localhost', 'abc')


if __name__ == '__main__':
    unittest.main()
