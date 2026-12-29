from pathlib import Path

import keyring
import pytest
from typer.testing import CliRunner



class InMemoryKeyring(keyring.backend.KeyringBackend):
    priority = 10

    def __init__(self):
        self._store = {}

    def set_password(self, service, username, password):
        self._store[(service, username)] = password

    def get_password(self, service, username):
        return self._store.get((service, username))

    def delete_password(self, service, username):
        try:
            del self._store[(service, username)]
        except KeyError:
            raise keyring.errors.PasswordDeleteError()


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def mock_keyring():
    backend = InMemoryKeyring()
    keyring.set_keyring(backend)
    return backend


@pytest.fixture(autouse=True)
def mock_config(monkeypatch):
    monkeypatch.setenv("PODOJO_BASE_URL", "http://test.local")
    monkeypatch.setenv("PODOJO_AI_INTERVIEWS_URL", "http://interviews.test.local")
    monkeypatch.setenv("PODOJO_API_KEY", "test-key")
    monkeypatch.setattr("podojo_cli.config.CONFIG_PATH", Path("/nonexistent/.podojo.toml"))


@pytest.fixture(autouse=True)
def disable_version_check(monkeypatch):
    monkeypatch.setattr("podojo_cli.main.check_for_update", lambda: None)


@pytest.fixture(autouse=True)
def wide_terminal(monkeypatch):
    """Rich wraps table cells in the default 80-column test terminal, which
    breaks substring assertions on wider tables."""
    monkeypatch.setenv("COLUMNS", "120")


@pytest.fixture(autouse=True)
def plain_output(monkeypatch):
    """Typer forces colored output under GITHUB_ACTIONS, and the escape codes
    break substring assertions on error messages."""
    monkeypatch.setattr("typer.rich_utils.FORCE_TERMINAL", False)
