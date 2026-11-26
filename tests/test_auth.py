import json
import threading
import time
import urllib.parse
import urllib.request

import pytest

from podojo_cli import oauth
from podojo_cli.config import KEYRING_SERVICE, KEYRING_USERNAME
from podojo_cli.main import app

AUTH_CONFIG = {"domain": "auth.test", "client_id": "cli-client", "audience": "https://api.test"}
TOKEN_URL = "https://auth.test/oauth/token"


def stored(keyring_backend, name):
    value = keyring_backend.get_password(KEYRING_SERVICE, name)
    return json.loads(value) if value else None


def form(request):
    return dict(urllib.parse.parse_qsl(request.content.decode()))


@pytest.fixture
def browser(monkeypatch):
    """Stands in for the browser: follows the authorize URL straight to the
    CLI's callback, the way Auth0 redirects after a login."""
    monkeypatch.setattr(oauth, "CALLBACK_PORTS", (0,))
    seen = {"answer": {"code": "auth-code"}}

    def open_url(url):
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        seen["url"] = url
        seen["query"] = query
        answer = {"state": query["state"], **seen["answer"]}
        callback = query["redirect_uri"] + "?" + urllib.parse.urlencode(answer)
        threading.Thread(target=lambda: urllib.request.urlopen(callback).read()).start()

    monkeypatch.setattr(oauth.webbrowser, "open", open_url)
    return seen


def test_login_valid_key(runner, httpx_mock, mock_keyring):
    httpx_mock.add_response(
        url="http://test.local/api/v1/projects?limit=1",
        status_code=200,
        json=[],
    )

    result = runner.invoke(app, ["auth", "login", "--key", "valid-key-abc"])

    assert result.exit_code == 0
    assert "Logged in successfully" in result.output
    assert mock_keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME) == "valid-key-abc"


def test_login_invalid_key(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/projects?limit=1",
        status_code=401,
    )

    result = runner.invoke(app, ["auth", "login", "--key", "bad-key"])

    assert result.exit_code != 0
    assert "Invalid API key" in result.output


def test_login_with_key_replaces_browser_login(runner, httpx_mock, mock_keyring):
    oauth.save_session(AUTH_CONFIG, {"access_token": "at", "expires_in": 3600})
    httpx_mock.add_response(url="http://test.local/api/v1/projects?limit=1", json=[])

    result = runner.invoke(app, ["auth", "login", "--key", "valid-key-abc"])

    assert result.exit_code == 0
    assert stored(mock_keyring, oauth.KEYRING_SESSION) is None
    assert stored(mock_keyring, oauth.KEYRING_ACCESS_TOKEN) is None


def test_browser_login(runner, httpx_mock, mock_keyring, browser):
    mock_keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, "old-key")
    httpx_mock.add_response(url="http://test.local/api/v1/auth/config", json=AUTH_CONFIG)
    httpx_mock.add_response(
        url=TOKEN_URL,
        method="POST",
        json={"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 86400},
    )
    httpx_mock.add_response(
        url="http://test.local/api/v1/projects?limit=1",
        match_headers={"Authorization": "Bearer access-1"},
        json=[],
    )

    result = runner.invoke(app, ["auth", "login"])

    assert result.exit_code == 0, result.output
    assert "Logged in successfully" in result.output

    authorize = browser["query"]
    assert browser["url"].startswith("https://auth.test/authorize?")
    assert authorize["client_id"] == "cli-client"
    assert authorize["audience"] == "https://api.test"
    assert authorize["code_challenge_method"] == "S256"
    assert "offline_access" in authorize["scope"]

    exchange = form(httpx_mock.get_request(url=TOKEN_URL))
    assert exchange["grant_type"] == "authorization_code"
    assert exchange["code"] == "auth-code"
    assert exchange["redirect_uri"] == authorize["redirect_uri"]
    assert oauth._challenge(exchange["code_verifier"]) == authorize["code_challenge"]

    assert stored(mock_keyring, oauth.KEYRING_SESSION) == {
        "domain": "auth.test",
        "client_id": "cli-client",
        "refresh_token": "refresh-1",
    }
    assert stored(mock_keyring, oauth.KEYRING_ACCESS_TOKEN)["token"] == "access-1"
    assert mock_keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME) is None


def test_browser_login_denied(runner, httpx_mock, mock_keyring, browser):
    browser["answer"] = {"error": "access_denied", "error_description": "User cancelled the login"}
    httpx_mock.add_response(url="http://test.local/api/v1/auth/config", json=AUTH_CONFIG)

    result = runner.invoke(app, ["auth", "login"])

    assert result.exit_code != 0
    assert "User cancelled the login" in result.output
    assert stored(mock_keyring, oauth.KEYRING_SESSION) is None


def test_browser_login_rejects_foreign_state(runner, httpx_mock, mock_keyring, browser):
    browser["answer"] = {"code": "auth-code", "state": "someone-elses"}
    httpx_mock.add_response(url="http://test.local/api/v1/auth/config", json=AUTH_CONFIG)

    result = runner.invoke(app, ["auth", "login"])

    assert result.exit_code != 0
    assert "did not match" in result.output
    assert stored(mock_keyring, oauth.KEYRING_SESSION) is None


def test_browser_login_without_workspace(runner, httpx_mock, mock_keyring, browser):
    httpx_mock.add_response(url="http://test.local/api/v1/auth/config", json=AUTH_CONFIG)
    httpx_mock.add_response(
        url=TOKEN_URL,
        method="POST",
        json={"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 86400},
    )
    httpx_mock.add_response(url="http://test.local/api/v1/projects?limit=1", status_code=403)

    result = runner.invoke(app, ["auth", "login"])

    assert result.exit_code != 0
    assert "no Podojo workspace" in result.output
    assert "confirm your email" in " ".join(result.output.split())
    assert stored(mock_keyring, oauth.KEYRING_SESSION) is None


def test_browser_login_not_offered(runner, httpx_mock, mock_keyring):
    httpx_mock.add_response(url="http://test.local/api/v1/auth/config", status_code=404)

    result = runner.invoke(app, ["auth", "login"])

    assert result.exit_code != 0
    assert "--key" in result.output


def test_logout(runner, mock_keyring):
    mock_keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, "some-key")

    result = runner.invoke(app, ["auth", "logout"])

    assert result.exit_code == 0
    assert mock_keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME) is None


def test_logout_revokes_browser_login(runner, httpx_mock, mock_keyring):
    oauth.save_session(AUTH_CONFIG, {"access_token": "at", "refresh_token": "rt", "expires_in": 3600})
    httpx_mock.add_response(url="https://auth.test/oauth/revoke", method="POST")

    result = runner.invoke(app, ["auth", "logout"])

    assert result.exit_code == 0
    revoked = json.loads(httpx_mock.get_request().content)
    assert revoked == {"client_id": "cli-client", "token": "rt"}
    assert stored(mock_keyring, oauth.KEYRING_SESSION) is None
    assert stored(mock_keyring, oauth.KEYRING_ACCESS_TOKEN) is None


@pytest.fixture
def logged_in_by_browser(monkeypatch, mock_keyring):
    monkeypatch.delenv("PODOJO_API_KEY")
    oauth.save_session(AUTH_CONFIG, {"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 86400})
    return mock_keyring


def test_commands_use_the_browser_login(runner, httpx_mock, logged_in_by_browser):
    httpx_mock.add_response(
        url="http://test.local/api/v1/projects?skip=0&limit=50",
        match_headers={"Authorization": "Bearer access-1"},
        json={"projects": []},
    )

    result = runner.invoke(app, ["projects", "list"])

    assert result.exit_code == 0, result.output


def test_expired_access_token_is_refreshed(runner, httpx_mock, logged_in_by_browser):
    oauth.save_secret(oauth.KEYRING_ACCESS_TOKEN, {"token": "access-1", "expires_at": time.time() - 1})
    httpx_mock.add_response(url=TOKEN_URL, method="POST", json={"access_token": "access-2", "expires_in": 86400})
    httpx_mock.add_response(
        url="http://test.local/api/v1/projects?skip=0&limit=50",
        match_headers={"Authorization": "Bearer access-2"},
        json={"projects": []},
    )

    result = runner.invoke(app, ["projects", "list"])

    assert result.exit_code == 0, result.output
    refresh = form(httpx_mock.get_request(url=TOKEN_URL))
    assert refresh == {"client_id": "cli-client", "grant_type": "refresh_token", "refresh_token": "refresh-1"}
    assert stored(logged_in_by_browser, oauth.KEYRING_ACCESS_TOKEN)["token"] == "access-2"
    assert stored(logged_in_by_browser, oauth.KEYRING_SESSION)["refresh_token"] == "refresh-1"


def test_rotated_refresh_token_is_kept(runner, httpx_mock, logged_in_by_browser):
    oauth.clear_secret(oauth.KEYRING_ACCESS_TOKEN)
    httpx_mock.add_response(
        url=TOKEN_URL,
        method="POST",
        json={"access_token": "access-2", "refresh_token": "refresh-2", "expires_in": 86400},
    )
    httpx_mock.add_response(url="http://test.local/api/v1/projects?skip=0&limit=50", json={"projects": []})

    result = runner.invoke(app, ["projects", "list"])

    assert result.exit_code == 0, result.output
    assert stored(logged_in_by_browser, oauth.KEYRING_SESSION)["refresh_token"] == "refresh-2"


def test_expired_login_asks_to_log_in_again(runner, httpx_mock, logged_in_by_browser):
    oauth.clear_secret(oauth.KEYRING_ACCESS_TOKEN)
    httpx_mock.add_response(
        url=TOKEN_URL,
        method="POST",
        status_code=403,
        json={"error": "invalid_grant", "error_description": "Unknown or invalid refresh token."},
    )

    result = runner.invoke(app, ["projects", "list"])

    assert result.exit_code != 0
    assert "podojo auth login" in result.output


def test_not_logged_in(runner, monkeypatch, mock_keyring):
    monkeypatch.delenv("PODOJO_API_KEY")

    result = runner.invoke(app, ["projects", "list"])

    assert result.exit_code != 0
    assert "Not logged in" in result.output


def test_api_key_wins_over_browser_login(runner, httpx_mock, mock_keyring):
    oauth.save_session(AUTH_CONFIG, {"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 86400})
    httpx_mock.add_response(
        url="http://test.local/api/v1/projects?skip=0&limit=50",
        match_headers={"Authorization": "Bearer test-key"},
        json={"projects": []},
    )

    result = runner.invoke(app, ["projects", "list"])

    assert result.exit_code == 0, result.output
