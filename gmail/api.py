"""OAuth and REST access for the Gmail rule manager."""

from base64 import urlsafe_b64encode
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import random
import secrets
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen
import webbrowser


SCOPES = [f"https://www.googleapis.com/auth/gmail.{scope}"
          for scope in ("settings.basic", "modify")]
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me/"


class ApiError(Exception):
    def __init__(self, status, reason, method, resource):
        self.status = status
        self.reason = reason
        super().__init__(f"{method} {resource}: {status} {reason}".strip())


def request(method, base, resource="", *, token=None, params=None, data=None,
            form=None, retry=True):
    headers = {}
    body = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode()
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(form).encode()
    url = base + resource
    if params:
        url += "?" + urlencode(params, doseq=True)
    for attempt in range(7 if retry else 1):
        delay = 0
        try:
            with urlopen(Request(url, body, headers, method=method), timeout=30) as response:
                payload = response.read()
                return json.loads(payload) if payload else {}
        except HTTPError as exc:
            try:
                error = json.load(exc).get("error", {})
            except ValueError:
                error = {}
            if isinstance(error, dict):
                reason = next((item.get("reason", "")
                               for item in error.get("errors", [])), "")
            else:
                reason = error if error in {
                    "invalid_grant", "invalid_client", "invalid_scope",
                    "access_denied", "unauthorized_client",
                } else "OAuth request rejected"
            failure = ApiError(exc.code, reason, method, resource)
            transient = (exc.code in {429, 500, 502, 503, 504}
                         or exc.code == 403 and reason in {
                             "rateLimitExceeded", "userRateLimitExceeded",
                         })
            delay = exc.headers.get("Retry-After", "0")
            delay = int(delay) if delay.isdecimal() else 0
        except (URLError, TimeoutError):
            failure = ApiError(0, "network error", method, resource)
            transient = True
        if not retry or not transient or attempt == 6:
            raise failure
        time.sleep(max(delay, 2 ** attempt) + random.random())


def authorize(client_path, account, *, offline=False):
    client = json.loads(client_path.read_text(encoding="utf-8"))["installed"]
    verifier = secrets.token_urlsafe(64)
    challenge = urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    state = secrets.token_urlsafe(32)
    authorization = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass  # The callback URL contains the one-time OAuth code.

        def do_GET(self):
            path = urlsplit(self.path)
            values = parse_qs(path.query)
            if path.path != "/callback" or values.get("state") != [state]:
                self.send_error(400)
                return
            authorization.update(values)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Retorne ao terminal para conferir o resultado.")

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}/callback"
        query = urlencode({
            "client_id": client["client_id"], "redirect_uri": redirect,
            "response_type": "code", "scope": " ".join(SCOPES),
            "login_hint": account, "state": state,
            "code_challenge": challenge.decode().rstrip("="),
            "code_challenge_method": "S256",
            **({"access_type": "offline", "prompt": "consent"} if offline else {}),
        })
        if not webbrowser.open(f"{AUTH}?{query}"):
            raise ValueError("Nao foi possivel abrir o navegador para autorizar o Gmail.")
        deadline = time.monotonic() + 900
        server.timeout = 5
        while not authorization and time.monotonic() < deadline:
            server.handle_request()
    if "code" not in authorization:
        raise ValueError("Autorizacao OAuth recusada ou expirada.")
    response = request("POST", TOKEN, form={
        "client_id": client["client_id"], "client_secret": client["client_secret"],
        "code": authorization["code"][0], "code_verifier": verifier,
        "grant_type": "authorization_code", "redirect_uri": redirect,
    }, retry=False)
    if not set(SCOPES) <= set(response.get("scope", "").split()):
        raise ValueError("Os dois escopos da Gmail API precisam ser autorizados.")
    if offline:
        if not response.get("refresh_token"):
            raise ValueError("O Google nao concedeu acesso offline.")
        return {key: client[key] for key in ("client_id", "client_secret")} | {
            "refresh_token": response["refresh_token"]}
    return response["access_token"]


def refresh(credentials):
    response = request("POST", TOKEN, form={
        "grant_type": "refresh_token",
        **{key: credentials[key] for key in ("client_id", "client_secret", "refresh_token")},
    })
    if "scope" in response and not set(SCOPES) <= set(response["scope"].split()):
        raise ValueError("Permissoes insuficientes. Repita connect.")
    return response["access_token"]


def receive_access_token():
    """Accept a short-lived Playground token through a private loopback form."""
    path = "/" + secrets.token_urlsafe(32)
    result = []

    class TokenForm(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def page(self, body):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; form-action 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self):
            if self.path != path:
                self.send_error(404)
                return
            self.page('''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
                <title>Gmail OAuth local</title><h1>Gmail OAuth local</h1>
                <form method="post" autocomplete="off">
                <label>Token de acesso temporário <input type="password" name="token"
                autocomplete="off" required></label><button>Continuar</button></form>''')

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            if self.path != path or not 0 < length < 8192:
                self.send_error(400)
                return
            form = parse_qs(self.rfile.read(length).decode())
            token = form.get("token", [""])[0].strip()
            if not token or any(char.isspace() for char in token):
                self.send_error(400)
                return
            result.append(token)
            self.page("<!doctype html><title>Gmail OAuth local</title>Token recebido.")

    with HTTPServer(("127.0.0.1", 0), TokenForm) as server:
        print(f"http://127.0.0.1:{server.server_port}{path}", flush=True)
        deadline = time.monotonic() + 300
        server.timeout = 5
        while not result and time.monotonic() < deadline:
            server.handle_request()
    if not result:
        raise ValueError("Tempo limite ao receber o token local.")
    return result[0]


class Gmail:
    def __init__(self, token, renew=None):
        self.token = token
        self.renew = renew
        self.lock = threading.Lock()

    def call(self, method, resource, *, params=None, data=None, retry=True):
        token = self.token
        try:
            return request(method, GMAIL, resource, token=token, params=params,
                           data=data, retry=retry)
        except ApiError as error:
            if error.status != 401 or not self.renew:
                raise
        with self.lock:
            if token == self.token:
                self.token = self.renew()
        return request(method, GMAIL, resource, token=self.token, params=params,
                       data=data, retry=retry)

    def items(self, resource, key, **params):
        while True:
            page = self.call("GET", resource, params=params)
            yield from page.get(key, ())
            token = page.get("nextPageToken")
            if not token:
                return
            params["pageToken"] = token

    def messages(self, query="", label_id=None):
        params = {"maxResults": 500, "includeSpamTrash": "true"}
        if query:
            params["q"] = query
        if label_id:
            params["labelIds"] = label_id
        return self.items("messages", "messages", **params)
