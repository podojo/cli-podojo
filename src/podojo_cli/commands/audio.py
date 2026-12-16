from pathlib import Path

import httpx
import typer
from rich.console import Console

from ..client import PodojoClient

app = typer.Typer(help="Manage AI interview audio")
console = Console()


@app.callback()
def root() -> None:
    """Manage AI interview audio."""


def _error_detail(response: httpx.Response) -> str:
    try:
        return response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return f"HTTP {response.status_code}"


@app.command("download")
def download_audio(
    batch_id: str = typer.Argument(help="Batch ID (see `podojo transcripts list`)"),
    output: Path = typer.Option(None, "-o", "--output", help="Output file path (default: <batch-id>.mp3)"),
):
    """Download an AI interview's recording as MP3."""
    client = PodojoClient()
    try:
        with console.status("Preparing the audio…"):
            audio = client.download_audio(batch_id)
    except httpx.HTTPStatusError as e:
        console.print(f"[red]Error:[/red] {_error_detail(e.response)}")
        raise typer.Exit(1)

    path = output or Path(f"{batch_id}.mp3")
    path.write_bytes(audio)
    console.print(f"Saved to {path}", soft_wrap=True, markup=False)
