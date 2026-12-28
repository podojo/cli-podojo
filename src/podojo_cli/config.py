import json
import os
from pathlib import Path

import keyring
import keyring.errors
import tomllib

KEYRING_SERVICE = "podojo-cli"
KEYRING_USERNAME = "api_key"
CONFIG_PATH = Path.home() / ".podojo.toml"
DEFAULT_BASE_URL = "https://api.podojo.com"
DEFAULT_AI_INTERVIEWS_URL = "https://ai-interviews.podojo.com"


def load_config() -> dict:
    config = {}
    if CONFIG_PATH.exists():
        config = tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    config.setdefault("base_url", os.getenv("PODOJO_BASE_URL", DEFAULT_BASE_URL))
    config.setdefault(
        "ai_interviews_url", os.getenv("PODOJO_AI_INTERVIEWS_URL", DEFAULT_AI_INTERVIEWS_URL)
    )
    api_key = (
        os.getenv("PODOJO_API_KEY")
        or keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        or ""
    )
    config.setdefault("api_key", api_key)
    return config


def save_config(api_key: str):
    keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, api_key)


def load_secret(name: str) -> dict | None:
    value = keyring.get_password(KEYRING_SERVICE, name)
    return json.loads(value) if value else None


def save_secret(name: str, value: dict):
    keyring.set_password(KEYRING_SERVICE, name, json.dumps(value))


def clear_secret(name: str):
    try:
        keyring.delete_password(KEYRING_SERVICE, name)
    except keyring.errors.PasswordDeleteError:
        pass


def clear_api_key():
    clear_secret(KEYRING_USERNAME)
    if not CONFIG_PATH.exists():
        return
    config = tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    config.pop("api_key", None)
    if config:
        lines = "\n".join(f'{k} = "{v}"' for k, v in config.items())
        CONFIG_PATH.write_text(lines + "\n", encoding="utf-8")
    else:
        CONFIG_PATH.unlink()
