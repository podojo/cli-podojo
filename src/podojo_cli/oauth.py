"""Browser login: OAuth authorization code flow with PKCE against Podojo's Auth0.

The API tells the CLI where to log in (`/auth/config`), the browser hands the
authorization code to a short-lived server on 127.0.0.1, and the keyring keeps
the resulting tokens.
"""

import base64
import hashlib
import secrets
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

import httpx
import keyring
import keyring.errors

from .config import clear_secret, load_secret, save_secret

# Auth0 matches callback URLs exactly, port included, so these are registered
# on the "Podojo CLI" application.
CALLBACK_PORTS = (8914, 8915, 8916)
CALLBACK_PATH = "/callback"
LOGIN_TIMEOUT = 300
EXPIRY_MARGIN = 60
AUTH_TIMEOUT = httpx.Timeout(15.0)

KEYRING_SESSION = "session"
KEYRING_ACCESS_TOKEN = "access_token"

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Podojo CLI</title></head>
<body style="font-family: system-ui, sans-serif; text-align: center; margin-top: 20vh">
<h2>{title}</h2><p>{text}</p>
</body></html>"""


class LoginError(SystemExit):
    """Ends the command with a message, wherever in a command it is raised."""

    def __init__(self, message: str):
        super().__init__(f"Error: {message}")


class LoginRejected(LoginError):
    pass


def fetch_auth_config(base_url: str) -> dict | None:
    """Where to log in for this API, or None if it offers no browser login."""
    try:
        r = httpx.get(f"{base_url.rstrip('/')}/api/v1/auth/config", timeout=AUTH_TIMEOUT)
    except httpx.RequestError:
        raise LoginError(f"Could not reach {base_url}.")
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


class _CallbackServer(HTTPServer):
    params: dict | None = None
    timeout = 1


class _CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path != CALLBACK_PATH:
            self.send_error(404)
            return
        params = dict(urllib.parse.parse_qsl(url.query))
        cast(_CallbackServer, self.server).params = params
        if "code" in params:
            page = PAGE.format(title="You're logged in", text="You can close this tab and return to the terminal.")
        else:
            page = PAGE.format(title="Login failed", text="Return to the terminal for details.")
        body = page.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


def _start_callback_server() -> _CallbackServer:
    for port in CALLBACK_PORTS:
        try:
            return _CallbackServer(("127.0.0.1", port), _CallbackHandler)
        except OSError:
            continue
    ports = ", ".join(str(p) for p in CALLBACK_PORTS)
    raise LoginError(f"Ports {ports} are all in use; free one of them to log in.")


def _wait_for_callback(server: _CallbackServer) -> dict:
    deadline = time.monotonic() + LOGIN_TIMEOUT
    while server.params is None:
        if time.monotonic() > deadline:
            raise LoginError("Timed out waiting for the browser login.")
        server.handle_request()
    return server.params


def _token_request(auth_config: dict, data: dict) -> dict:
    try:
        r = httpx.post(
            f"https://{auth_config['domain']}/oauth/token",
            data={"client_id": auth_config["client_id"], **data},
            timeout=AUTH_TIMEOUT,
        )
    except httpx.RequestError:
        raise LoginError(f"Could not reach {auth_config['domain']}.")
    if r.is_client_error:
        raise LoginRejected(_error_description(r) or "Login was rejected.")
    r.raise_for_status()
    return r.json()


def _error_description(response: httpx.Response) -> str | None:
    try:
        return response.json().get("error_description")
    except ValueError:
        return None


def _challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def login(auth_config: dict, show_url=lambda url: None) -> dict:
    """Run the browser login and return Auth0's token response."""
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(32)

    server = _start_callback_server()
    try:
        redirect_uri = f"http://127.0.0.1:{server.server_port}{CALLBACK_PATH}"
        url = f"https://{auth_config['domain']}/authorize?" + urllib.parse.urlencode({
            "response_type": "code",
            "client_id": auth_config["client_id"],
            "redirect_uri": redirect_uri,
            "audience": auth_config["audience"],
            "scope": "openid offline_access",
            "code_challenge": _challenge(verifier),
            "code_challenge_method": "S256",
            "state": state,
        })
        show_url(url)
        webbrowser.open(url)
        params = _wait_for_callback(server)
    finally:
        server.server_close()

    if params.get("state") != state:
        raise LoginError("The login response did not match this login attempt.")
    if "code" not in params:
        raise LoginError(params.get("error_description") or params.get("error") or "Login failed.")

    return _token_request(auth_config, {
        "grant_type": "authorization_code",
        "code": params["code"],
        "code_verifier": verifier,
        "redirect_uri": redirect_uri,
    })


def save_session(auth_config: dict, tokens: dict, refresh_token: str | None = None):
    """Keep the tokens of a login, or of a refresh that used `refresh_token`."""
    save_secret(KEYRING_SESSION, {
        "domain": auth_config["domain"],
        "client_id": auth_config["client_id"],
        "refresh_token": tokens.get("refresh_token") or refresh_token,
    })
    try:
        save_secret(KEYRING_ACCESS_TOKEN, {
            "token": tokens["access_token"],
            "expires_at": time.time() + tokens["expires_in"],
        })
    except keyring.errors.PasswordSetError:
        # Windows Credential Manager caps an entry at about 1,280 characters;
        # without the cached token every command refreshes it instead.
        clear_secret(KEYRING_ACCESS_TOKEN)


def access_token() -> str | None:
    """A valid access token for the logged-in user, or None if nobody is."""
    cached = load_secret(KEYRING_ACCESS_TOKEN)
    if cached and cached["expires_at"] - EXPIRY_MARGIN > time.time():
        return cached["token"]
    session = load_secret(KEYRING_SESSION)
    if not session or not session.get("refresh_token"):
        return None
    try:
        tokens = _token_request(session, {
            "grant_type": "refresh_token",
            "refresh_token": session["refresh_token"],
        })
    except LoginRejected:
        raise LoginError("Your login has expired. Run `podojo auth login` again.")
    save_session(session, tokens, refresh_token=session["refresh_token"])
    return tokens["access_token"]


def clear_session():
    session = load_secret(KEYRING_SESSION)
    clear_secret(KEYRING_SESSION)
    clear_secret(KEYRING_ACCESS_TOKEN)
    if not session or not session.get("refresh_token"):
        return
    try:
        httpx.post(
            f"https://{session['domain']}/oauth/revoke",
            json={"client_id": session["client_id"], "token": session["refresh_token"]},
            timeout=AUTH_TIMEOUT,
        )
    except httpx.RequestError:
        pass
