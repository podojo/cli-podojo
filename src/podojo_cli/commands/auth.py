import os

import httpx
import typer
from rich.console import Console

from .. import oauth
from ..config import clear_api_key, load_config, save_config

app = typer.Typer(help="Authenticate with Podojo")
console = Console()


def _api_status(token: str) -> int | None:
    """The API's answer to this API key or access token; None if unreachable."""
    base_url = load_config()["base_url"].rstrip("/") + "/api/v1"
    try:
        r = httpx.get(
            f"{base_url}/projects",
            params={"limit": 1},
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        return r.status_code
    except httpx.RequestError:
        return None


def _login_with_key(api_key: str):
    console.print("Verifying key…", end=" ")
    if _api_status(api_key) != 200:
        console.print("[red]failed[/red]")
        console.print("[red]Error:[/red] Invalid API key or could not reach the server.")
        raise typer.Exit(1)
    save_config(api_key)
    oauth.clear_session()
    console.print("[green]done[/green]")


def _login_with_browser():
    auth_config = oauth.fetch_auth_config(load_config()["base_url"])
    if auth_config is None:
        console.print(
            "[red]Error:[/red] This server does not offer browser login. "
            "Log in with an API key: `podojo auth login --key XXX`."
        )
        raise typer.Exit(1)

    def show_url(url: str):
        console.print("Opening your browser to log in. If it does not open, visit:")
        typer.echo(url)

    tokens = oauth.login(auth_config, show_url=show_url)
    status = _api_status(tokens["access_token"])
    if status == 403:
        console.print(
            "[red]Error:[/red] Your account has no Podojo workspace yet. If you just signed up, "
            "confirm your email address with the link we sent you, then log in again."
        )
        raise typer.Exit(1)
    if status != 200:
        console.print("[red]Error:[/red] Logged in, but the Podojo API did not accept the login.")
        raise typer.Exit(1)
    oauth.save_session(auth_config, tokens)
    clear_api_key()
    if os.getenv("PODOJO_API_KEY"):
        console.print("[yellow]Note:[/yellow] PODOJO_API_KEY is set and takes precedence over this login.")


@app.command("login")
def login(
    api_key: str = typer.Option(
        None, "--key", "-k", help="Log in with a Podojo API key instead of the browser"
    ),
):
    """Log in through the browser, or with an API key (--key)."""
    if api_key:
        _login_with_key(api_key)
    else:
        _login_with_browser()
    console.print("[green]Logged in successfully.[/green]")


@app.command("logout")
def logout():
    """Remove the saved login or API key."""
    clear_api_key()
    oauth.clear_session()
    console.print("Logged out.")
