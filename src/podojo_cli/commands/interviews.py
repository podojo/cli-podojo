import re
from enum import Enum
from pathlib import Path

import httpx
import typer
from rich.console import Console

from ..client import PodojoClient

app = typer.Typer(help="Manage interviews")
console = Console()

VERDICT_COLORS = {"ok": "green", "poor": "red"}
_REASON = re.compile(r"^(?P<code>[a-z][a-z0-9_]+)(?:@(?P<at>\d{1,3}:[0-5]\d))?:\s*(?P<note>.+)$")


class Verdict(str, Enum):
    ok = "ok"
    poor = "poor"


@app.command("upload")
def upload_interview(
    file: Path = typer.Argument(
        ...,
        exists=True,
        dir_okay=False,
        readable=True,
        help="Audio/video file to upload",
    ),
    project: str = typer.Option(..., "--project", "-p", help="Existing project name"),
    audio_only: bool = typer.Option(False, "--audio-only", help="Skip video processing"),
    batch_name: str = typer.Option(
        None, "--name", "-n", help="Override interview name (defaults to filename)"
    ),
):
    """Upload an audio/video interview file to an existing project."""
    client = PodojoClient()
    size_mb = file.stat().st_size / (1024 * 1024)
    with console.status(f"Uploading {file.name} ({size_mb:.1f} MB)..."):
        try:
            result = client.upload_interview(
                project, file, audio_only=audio_only, batch_name=batch_name
            )
        except httpx.HTTPStatusError as e:
            status = e.response.status_code
            detail = ""
            try:
                detail = e.response.json().get("detail", "")
            except Exception:
                detail = e.response.text
            if status == 404:
                console.print(
                    f"[red]Project '{project}' not found.[/red] "
                    f"Create it first: [bold]podojo projects create \"{project}\"[/bold]"
                )
            elif status == 400:
                console.print(f"[red]{detail}[/red]")
            else:
                console.print(f"[red]{status}: {detail}[/red]")
            raise typer.Exit(code=1)

    console.print(
        f"Uploaded [bold]{file.name}[/bold] → {project} "
        f"(batch_id={result['batch_id']})"
    )


def _parse_reason(value: str) -> dict:
    match = _REASON.match(value.strip())
    if not match:
        raise typer.BadParameter(
            f"'{value}' is not 'code: note' or 'code@MM:SS: note'", param_hint="--reason"
        )
    return match.groupdict()


def _print_quality(batch_id: str, check: dict | None) -> None:
    if not check:
        console.print(f"[bold]{batch_id}[/bold] has not been checked.")
        return
    verdict = check["verdict"]
    checked = " · ".join(v for v in ((check.get("checked_at") or "")[:10], check.get("checked_by")) if v)
    console.print(
        f"[bold]{batch_id}[/bold] [{VERDICT_COLORS.get(verdict, 'white')}]{verdict}[/]"
        + (f" ({checked})" if checked else "")
    )
    if check.get("summary"):
        console.print(check["summary"])
    for reason in check.get("reasons") or []:
        at = f" at {reason['at']}" if reason.get("at") else ""
        console.print(f"  - {reason['code']}{at}: {reason['note']}")


@app.command("quality")
def interview_quality(
    batch_id: str = typer.Argument(..., help="Interview batch_id"),
    verdict: Verdict = typer.Option(
        None, "--verdict", "-v", help="Set the verdict; without it the current one is shown",
        case_sensitive=False,
    ),
    summary: str = typer.Option("", "--summary", "-s", help="One sentence on what happened in the session"),
    reason: list[str] = typer.Option(
        [], "--reason", "-r",
        help="'code: note' or 'code@MM:SS: note', e.g. 'no_engagement@00:41: skips every task'. Repeatable",
    ),
):
    """Show an interview's quality check, or set it.

    A poor session is flagged in the app with its reasons; nothing is excluded
    because of it. Setting a verdict replaces the earlier one.
    """
    client = PodojoClient()
    try:
        if verdict is None:
            if summary or reason:
                raise typer.BadParameter("needs --verdict", param_hint="--summary/--reason")
            check = client.get_interview_quality(batch_id)["quality_check"]
        else:
            body = {
                "verdict": verdict.value,
                "summary": summary,
                "reasons": [_parse_reason(r) for r in reason],
            }
            if verdict is Verdict.poor and not (summary.strip() and reason):
                raise typer.BadParameter(
                    "a poor verdict needs --summary and at least one --reason", param_hint="--verdict"
                )
            check = client.set_interview_quality(batch_id, body)["quality_check"]
    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        try:
            detail = e.response.json().get("detail", "")
        except Exception:
            detail = e.response.text
        if status == 404:
            console.print(f"[red]Interview '{batch_id}' not found.[/red]")
        else:
            console.print(f"[red]{status}: {detail}[/red]")
        raise typer.Exit(code=1)

    _print_quality(batch_id, check)
