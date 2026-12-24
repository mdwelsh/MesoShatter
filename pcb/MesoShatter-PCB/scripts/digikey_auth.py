# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["keyring==25.7.0", "requests==2.34.2", "python-dotenv==1.2.4"]
# ///
"""One-time interactive user consent for DigiKey MyLists. No user token enters MCP."""
from contextlib import ExitStack
import fcntl
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import selectors
import socket
import ssl
import subprocess
import sys
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import requests
from dotenv import dotenv_values
from keyring.backends.macOS import Keyring

from digikey import BUILD, ROOT, credentials

OAUTH = 'https://api.digikey.com/v1/oauth2/'
SERVICE = 'MesoShatter.DigiKey.MyLists'
DEFAULT_REDIRECT = 'https://localhost:18443/'
TLS_DIR = Path.home() / 'Library/Application Support/MesoShatter/DigiKey'


def callback_code(url, redirect, state):
    registered = urlsplit(redirect)
    target = urlsplit(url)
    # Browsers normalize an empty path to '/'; keep the exact registered
    # string (including any trailing slash) for both OAuth requests.
    if target._replace(query='', path=target.path or '/') != registered._replace(path=registered.path or '/'):
        raise RuntimeError('Unexpected DigiKey callback address.')
    params = parse_qs(target.query, keep_blank_values=True)
    states = params.get('state', [])
    if not states or states in ([''], ['null']):
        raise RuntimeError('DigiKey callback missing session state. No token requested.')
    if len(states) != 1 or not secrets.compare_digest(states[0].encode(), state.encode()):
        raise RuntimeError('DigiKey callback state differs from the current login. No token requested.')
    if 'error' in params or len(params.get('code', [])) != 1 or not params['code'][0]:
        raise RuntimeError('DigiKey authorization was cancelled or declined.')
    return params['code'][0]


class CallbackServer(HTTPServer):
    """Short-lived HTTPS endpoint. Never write request lines or tracebacks to stderr."""
    # Allow a new login after closing a previous TLS connection (TIME_WAIT).
    allow_reuse_address = True

    def finish_request(self, request, client_address):
        # Bound the delay from a browser's speculative connection.
        request.settimeout(3)
        with self.context.wrap_socket(request, server_side=True) as conn:
            super().finish_request(conn, client_address)

    def handle_error(self, request, client_address):
        # Neither TLS errors nor malformed requests should expose a callback.
        if not isinstance(sys.exception(), OSError):
            raise RuntimeError('Local HTTPS callback handler failed.') from None


class IPv6CallbackServer(CallbackServer):
    address_family = socket.AF_INET6


class CallbackHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # The URL contains a short-lived authorization code.

    def do_GET(self):
        target = self.server.target
        if self.headers.get_all('Host') != [target.netloc] or self.path.split('?', 1)[0] != (target.path or '/'):
            self.send_error(404)
            return
        query = self.path.partition('?')[2]
        if not query:
            self.send_error(400)
            return
        try:
            self.server.result = callback_code('https://' + target.netloc + self.path,
                                               target.geturl(), self.server.state)
        except (ValueError, RuntimeError) as error:
            self.server.result = error if isinstance(error, RuntimeError) else RuntimeError('Invalid callback.')
            status, message = 400, 'Authorization not accepted. Return to Pi for details.'
        else:
            status, message = 200, 'DigiKey response received. You can close this tab and return to Pi.'
        # Remove the query from the address bar and browser history. No external resources.
        nonce = secrets.token_hex(16)
        body = (f'<!doctype html><title>MesoShatter</title><script nonce="{nonce}">'
                f'history.replaceState(null,"",location.pathname)</script><p>{message}</p>').encode()
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', f"default-src 'none'; script-src 'nonce-{nonce}'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)


def open_browser(url):
    # Pass the URL over stdin, not in process arguments or command output.
    result = subprocess.run(['/usr/bin/osascript', '-'], input='open location ' + json.dumps(url),
                            text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    if result.returncode:
        raise RuntimeError('Unable to launch your default browser.')


def authorize(client_id, redirect, *, timeout=600):
    target = urlsplit(redirect)
    if (target.scheme != 'https' or target.hostname != 'localhost' or not target.port
            or target.port < 1024 or target.netloc != f'localhost:{target.port}'
            or target.query or target.fragment or target.geturl() != redirect):
        raise RuntimeError('Register an HTTPS localhost callback with a non-privileged port.')
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        context.load_cert_chain(TLS_DIR / 'localhost.pem', TLS_DIR / 'localhost-key.pem')
    except OSError:
        raise RuntimeError('Local TLS certificate unavailable. Check the DigiKey mkcert setup.') from None

    # Bind both loopbacks before opening the browser. Never bind a LAN interface.
    state = secrets.token_hex(24)
    with ExitStack() as stack:
        selector = stack.enter_context(selectors.DefaultSelector())
        for server_class, address in ((CallbackServer, '127.0.0.1'), (IPv6CallbackServer, '::1')):
            try:
                listener = stack.enter_context(server_class((address, target.port), CallbackHandler))
            except OSError:
                raise RuntimeError('Cannot bind the DigiKey callback port on both loopback addresses.') from None
            listener.target, listener.state, listener.context = target, state, context
            listener.result = None
            selector.register(listener, selectors.EVENT_READ)
        url = OAUTH + 'authorize?' + urlencode(dict(response_type='code', client_id=client_id,
                                                    redirect_uri=redirect, state=state))
        print('Waiting for DigiKey consent in your default browser.', flush=True)
        open_browser(url)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for key, _ in selector.select(max(0, deadline - time.monotonic())):
                server = key.fileobj
                server.handle_request()
                if isinstance(server.result, RuntimeError):
                    raise server.result
                if server.result is not None:
                    return server.result
        raise RuntimeError('DigiKey consent timed out. No token requested.')


def token(*, login=False, force_refresh=False):
    client_id, secret = credentials()
    account = hashlib.sha256(client_id.encode()).hexdigest()
    vault = Keyring()
    BUILD.mkdir(parents=True, exist_ok=True)
    # Refresh tokens rotate. Serialize refresh + Keychain write across CLI calls.
    with (BUILD / 'mylists.lock').open('a') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if login:
            config = dotenv_values(ROOT / '.envrc', interpolate=False)
            redirect = os.getenv('DIGIKEY_REDIRECT_URI') or config.get('DIGIKEY_REDIRECT_URI') or DEFAULT_REDIRECT
            grant = dict(grant_type='authorization_code', redirect_uri=redirect,
                         code=authorize(client_id, redirect))
        else:
            stored = vault.get_password(SERVICE, account)
            if not stored:
                raise RuntimeError('MyLists needs user consent. Use digikey_auth.py login only with permission.')
            saved = json.loads(stored)
            if not force_refresh and saved['expires'] > time.time() + 90:
                return saved['access']
            grant = dict(grant_type='refresh_token', refresh_token=saved['refresh'])
        response = requests.post(OAUTH + 'token', timeout=20, allow_redirects=False,
                                 data=dict(grant, client_id=client_id, client_secret=secret))
        if response.status_code != 200:
            raise RuntimeError(f'DigiKey OAuth HTTP {response.status_code}; check callback registration or reauthorize.')
        data = response.json()
        if not data.get('access_token') or not data.get('refresh_token') or int(data.get('expires_in', 0)) <= 0:
            raise RuntimeError('DigiKey returned an incomplete user token response.')
        vault.set_password(SERVICE, account, json.dumps(dict(access=data['access_token'],
                           refresh=data['refresh_token'], expires=time.time() + int(data['expires_in']))))
        return data['access_token']


if __name__ == '__main__':
    if sys.argv[1:] != ['login']:
        sys.exit('Usage: uv run --script digikey_auth.py login')
    try:
        token(login=True)
        print('User grant saved in macOS Keychain. No lists modified.')
    except RuntimeError as exc:
        sys.exit(str(exc))
    except Exception as exc:
        # Browser and network exceptions can contain the callback or query string.
        sys.exit(f'Login not completed ({type(exc).__name__}). No token details logged.')
