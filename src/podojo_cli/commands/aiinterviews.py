from pathlib import Path
from urllib.parse import quote

import httpx
import typer
import yaml
from rich.console import Console
from rich.table import Table

from ..client import PodojoClient
from ..config import load_config
from ..tables import print_table

app = typer.Typer(help="Manage AI voice interviews")
console = Console()
err_console = Console(stderr=True, soft_wrap=True)

REQUIRED_FIELDS = ["interview_id", "title", "questions"]
REQUIRED_QUESTION_FIELDS = ["text"]

EXAMPLE_YAML = """\
# Podojo AI Interview Configuration
#
# One file = one study. This YAML is the source of truth: editing it edits the
# interview. The AI interviewer conducts a voice conversation built from the
# questions below. The participant app ends every interview with a fixed
# thank-you screen — no closing text to author.
#
# Required fields: interview_id, title, questions
#
# Write the study in English. With language: de, Podojo translates what
# participants see and hear (title, welcome/rejection message, question texts,
# screening questions and options) when the study is saved, and again whenever
# that English changes. The translation isn't part of this file; review it on
# the study's page in Podojo.
#
# Optional fields: language (en or de, default en), project_name, overview,
#                  decision, screening_questions, welcome_message,
#                  rejection_message, live, collect_contact, follow_up_style,
#                  max_responses
#
# Each question:
#   text            (required) the main question, asked verbatim-ish in order
#   section         (optional) researcher-facing grouping label
#   max_follow_ups  (optional, default 2) adaptive follow-up budget
#   probe_for       (optional) what a concrete answer must cover — drives follow-ups
#   image / image_file (optional) show participants an image alongside the
#                   question -- either:
#     image:      a URL to an externally-hosted image, or
#     image_file: a path to a local image (uploaded to Podojo storage on
#                 create/update; relative paths resolve against this YAML
#                 file's location)
#   show_if         (optional) ask this question only of participants who
#                   answered a screening question with one of the given
#                   options, e.g. `show_if: {question: 0, options: [1, 2]}` —
#                   0-based indices into screening_questions and that
#                   question's options. Everyone else never hears it. At least
#                   one question must have no show_if.
#
# Each screening question (optional closed questions, answered on screen
# before the voice interview starts; answers are recorded with the session):
#   text            (required) multiple-choice question
#   subtitle        (optional) secondary text shown under the question on the
#                   participant's screen
#   multi_select    (optional, default false) participants can pick several
#                   options
#   max_selections  (optional) cap on picks for multi_select questions, e.g.
#                   `max_selections: 3`; omit for no limit ("select all that
#                   apply")
#   screener        (optional, default false) the question screens: participants
#                   must pick an option with `qualifies: true`, otherwise they
#                   see the rejection_message and the interview never starts
#   show_if         (optional) show this question only if an earlier screening
#                   question was answered with one of the given options, e.g.
#                   `show_if: {question: 0, options: [1, 2]}` — 0-based indices
#                   into screening_questions and that question's options
#   options         (required, at least 2) each with `text`; `qualifies: true`
#                   marks the accepted answers of a screener question and is
#                   ignored on plain closed questions. One option per question
#                   may set `free_text: true` (an "Other" option): participants
#                   who pick it type their own answer, which is recorded with
#                   the session

interview_id: checkout-experience-v1
title: Checkout Experience Research
language: en

# Optional: link interview to a project
project_name: checkout-redesign-q1

# Optional: research context that grounds the interviewer's follow-ups
overview: |
  We're redesigning the checkout flow of our online store. This study targets
  recent customers to understand how they decide what to buy, what slows them
  down during checkout, and what would make them complete a purchase.

  Key questions:
  - How do customers move from browsing to buying?
  - What friction shows up during checkout (payment, shipping, account creation)?
  - What would make customers abandon a purchase at the last step?

# Optional: the decision this research informs
decision: >
  Redesign the checkout flow to reduce cart abandonment.

# Optional: intro paragraph on the welcome page, below the study title
welcome_message: >
  Thanks for joining! We'd like to have a short, friendly conversation about
  your experience. There are no right or wrong answers — just talk naturally.

# Optional: set interview live (default: false)
# live: true

# Optional: collect participant name, email and country on a dedicated
# incentive screen after the interview (default: true). Set false to skip it.
# collect_contact: false

# Optional: what the interviewer's follow-ups go after (default: guide).
#   guide        only covers probe_for, so answers are easier to compare. Best for
#                benchmarks and concept comparisons.
#   participant  explores what each person brings up, then any gaps in probe_for.
#                Best for understanding reasons and finding what you didn't expect.
# follow_up_style: participant

# Optional: close the interview automatically once this many participants have
# completed a session (default: unlimited). The interview goes off live and new
# visitors see "not available"; participants already mid-conversation still
# finish, so the final count can slightly exceed this number. To collect more
# responses later, raise max_responses and set live: true again.
# max_responses: 20

# Optional: closed questions — shown on screen (no audio) before the
# conversation. Answers are captured alongside the session's recording; only
# questions marked `screener: true` can screen participants out.
screening_questions:
  - text: How often do you shop online?
    subtitle: A quick warm-up question — there are no wrong answers.
    options:
      - text: Rarely or never
      - text: A few times a year
      - text: At least once a month
      - text: Weekly or more

  - text: Have you abandoned an online purchase at checkout in the past 3 months?
    screener: true
    options:
      - text: "Yes"
        qualifies: true
      - text: "No"
      - text: Not sure

  # Asked only when the previous question (index 1) was answered "Yes" (option 0)
  - text: What made you abandon the purchase?
    multi_select: true
    max_selections: 2
    show_if:
      question: 1
      options: [0]
    options:
      - text: Unexpected costs
      - text: Forced account creation
      - text: Missing payment options
      - text: Delivery time
      - text: Other
        free_text: true

# Optional: shown to participants whose screener answers don't qualify
rejection_message: >
  Thank you for your time, you did not meet the research criteria for this
  study!

questions:
  - section: Shopping Habits
    text: >
      Think about the last time you bought something online. Walk me through
      how you went from finding the product to completing the purchase.
    max_follow_ups: 3
    probe_for: >
      Specific steps taken (search, comparison, reviews), devices used, and
      anything that slowed them down or almost made them give up.

  - section: Checkout Friction
    text: >
      Think about a time you abandoned an online purchase at checkout.
      What made you stop?
    max_follow_ups: 3
    probe_for: >
      Unexpected costs, forced account creation, missing payment options,
      delivery times. Ask what would have changed their mind.

  - section: Checkout Friction
    text: >
      Look at this checkout page. What's the first thing you look at
      before entering your details?
    max_follow_ups: 1
    image_file: ./screenshots/checkout-page.png

  # Asked only of participants who shop online at least once a month
  # (screening question 0, options 2 and 3)
  - section: Shopping Habits
    text: >
      You shop online regularly. Which store do you find easiest to check
      out with, and what makes it easy?
    max_follow_ups: 2
    show_if:
      question: 0
      options: [2, 3]
"""


def _show_if_errors(label: str, show_if, screening_questions, allowed: int, target: str) -> list[str]:
    """Errors for one show_if. It may point at the first `allowed` screening
    questions; `target` names those in the message."""
    if not isinstance(show_if, dict):
        return [f"{label}: 'show_if' must be a mapping with 'question' and 'options'"]
    errors = []
    ref = show_if.get("question")
    if isinstance(ref, bool) or not isinstance(ref, int) or not 0 <= ref < allowed:
        errors.append(f"{label}: 'show_if.question' must be the 0-based index of {target}")
        ref = None
    ref_options = show_if.get("options")
    if not isinstance(ref_options, list) or len(ref_options) == 0:
        errors.append(f"{label}: 'show_if.options' must list at least one option index")
    elif ref is not None:
        trigger = screening_questions[ref]
        trigger_options = trigger.get("options") if isinstance(trigger, dict) else None
        limit = len(trigger_options) if isinstance(trigger_options, list) else 0
        for index in ref_options:
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < limit:
                errors.append(
                    f"{label}: 'show_if.options' index {index} is out of range for "
                    f"screening question {ref + 1}"
                )
    return errors


def validate_ai_interview_data(data: dict) -> list[str]:
    """Validate AI interview YAML data, return list of error strings."""
    errors = []
    for field in REQUIRED_FIELDS:
        if field not in data or data[field] is None:
            errors.append(f"Missing required field: '{field}'")

    max_responses = data.get("max_responses")
    if max_responses is not None and (
        isinstance(max_responses, bool) or not isinstance(max_responses, int) or max_responses < 1
    ):
        errors.append("'max_responses' must be a positive integer")

    follow_up_style = data.get("follow_up_style")
    if follow_up_style is not None and follow_up_style not in ("guide", "participant"):
        errors.append("'follow_up_style' must be 'guide' or 'participant'")

    screening_questions = data.get("screening_questions")
    closed_questions = screening_questions if isinstance(screening_questions, list) else []

    questions = data.get("questions")
    if questions is not None:
        if not isinstance(questions, list):
            errors.append("'questions' must be a list")
        elif len(questions) == 0:
            errors.append("'questions' must contain at least one question")
        else:
            if all(isinstance(q, dict) and q.get("show_if") is not None for q in questions):
                errors.append(
                    "At least one question must have no 'show_if', so every participant "
                    "is asked something"
                )
            for i, question in enumerate(questions, 1):
                if not isinstance(question, dict):
                    errors.append(f"Question {i}: must be a mapping with 'text'")
                    continue
                for field in REQUIRED_QUESTION_FIELDS:
                    if field not in question:
                        errors.append(f"Question {i}: missing required field '{field}'")
                max_follow_ups = question.get("max_follow_ups")
                if max_follow_ups is not None and (
                    isinstance(max_follow_ups, bool)
                    or not isinstance(max_follow_ups, int)
                    or max_follow_ups < 0
                ):
                    errors.append(
                        f"Question {i}: 'max_follow_ups' must be an integer >= 0, got '{max_follow_ups}'"
                    )
                if question.get("show_if") is not None:
                    errors.extend(
                        _show_if_errors(
                            f"Question {i}",
                            question["show_if"],
                            closed_questions,
                            len(closed_questions),
                            "a screening question",
                        )
                    )

    if screening_questions is not None:
        if not isinstance(screening_questions, list):
            errors.append("'screening_questions' must be a list")
        else:
            for i, question in enumerate(screening_questions, 1):
                if not isinstance(question, dict) or "text" not in question:
                    errors.append(f"Screening question {i}: must be a mapping with 'text'")
                    continue
                subtitle = question.get("subtitle")
                if subtitle is not None and (
                    not isinstance(subtitle, str) or not subtitle.strip()
                ):
                    errors.append(
                        f"Screening question {i}: 'subtitle' must be a non-empty string"
                    )
                multi_select = question.get("multi_select", False)
                if not isinstance(multi_select, bool):
                    errors.append(
                        f"Screening question {i}: 'multi_select' must be true or false"
                    )
                screener = question.get("screener", False)
                if not isinstance(screener, bool):
                    errors.append(f"Screening question {i}: 'screener' must be true or false")
                    screener = False
                if question.get("show_if") is not None:
                    errors.extend(
                        _show_if_errors(
                            f"Screening question {i}",
                            question["show_if"],
                            screening_questions,
                            i - 1,
                            "an earlier screening question",
                        )
                    )
                options = question.get("options")
                if not isinstance(options, list) or len(options) < 2:
                    errors.append(f"Screening question {i}: 'options' must list at least 2 options")
                    continue
                max_selections = question.get("max_selections")
                if max_selections is not None and (
                    isinstance(max_selections, bool)
                    or not isinstance(max_selections, int)
                    or max_selections < 2
                ):
                    errors.append(
                        f"Screening question {i}: 'max_selections' must be an integer >= 2, "
                        f"got '{max_selections}'"
                    )
                elif max_selections is not None:
                    if multi_select is not True:
                        errors.append(
                            f"Screening question {i}: 'max_selections' requires "
                            "'multi_select: true'"
                        )
                    elif max_selections > len(options):
                        errors.append(
                            f"Screening question {i}: 'max_selections' must not exceed the "
                            f"{len(options)} options"
                        )
                qualifying = 0
                free_text_options = 0
                for j, option in enumerate(options, 1):
                    if not isinstance(option, dict) or "text" not in option:
                        errors.append(
                            f"Screening question {i}, option {j}: must be a mapping with 'text'"
                        )
                        continue
                    qualifies = option.get("qualifies", False)
                    if not isinstance(qualifies, bool):
                        errors.append(
                            f"Screening question {i}, option {j}: 'qualifies' must be true or false"
                        )
                    elif qualifies:
                        qualifying += 1
                    free_text = option.get("free_text", False)
                    if not isinstance(free_text, bool):
                        errors.append(
                            f"Screening question {i}, option {j}: 'free_text' must be true or false"
                        )
                    elif free_text:
                        free_text_options += 1
                if free_text_options > 1:
                    errors.append(
                        f"Screening question {i}: only one option can have 'free_text: true'"
                    )
                if screener and qualifying == 0:
                    errors.append(
                        f"Screening question {i}: needs at least one option with 'qualifies: true'"
                    )
                if not screener and 0 < qualifying < len(options):
                    errors.append(
                        f"Screening question {i}: has non-qualifying options but no "
                        "'screener: true' — set it, or drop the 'qualifies' flags"
                    )
    return errors


def _load_yaml(path: Path) -> dict:
    """Load and parse YAML file."""
    if not path.exists():
        console.print(f"[red]Error:[/red] File not found: {path}")
        raise typer.Exit(1)
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        console.print(f"[red]Error:[/red] Invalid YAML syntax:\n{e}")
        raise typer.Exit(1)
    if not isinstance(data, dict):
        console.print("[red]Error:[/red] YAML file must contain a mapping (key-value pairs)")
        raise typer.Exit(1)
    return data


def _resolve_image_files(data: dict, base_dir: Path, client: PodojoClient) -> None:
    """Upload any question `image_file` (local path) and replace it with the hosted URL."""
    questions = data.get("questions")
    if not isinstance(questions, list):
        return
    for i, question in enumerate(questions, 1):
        if not isinstance(question, dict) or "image_file" not in question:
            continue
        raw_path = question.pop("image_file")
        if not raw_path:
            continue
        image_path = Path(raw_path)
        if not image_path.is_absolute():
            image_path = (base_dir / image_path).resolve()
        if not image_path.exists():
            console.print(f"[red]Error:[/red] Question {i}: image file not found: {image_path}")
            raise typer.Exit(1)
        try:
            result = client.upload_ai_interview_image(image_path)
        except ValueError as ve:
            console.print(f"[red]Error:[/red] Question {i}: {ve}")
            raise typer.Exit(1)
        except httpx.HTTPStatusError as he:
            console.print(f"[red]Error:[/red] Question {i}: image upload failed: {_format_api_error(he)}")
            raise typer.Exit(1)
        question["image"] = result["url"]
        console.print(f"[dim]Uploaded image for question {i}: {result['url']}[/dim]")


def _format_api_error(e: httpx.HTTPStatusError) -> str:
    """Format API error into actionable message."""
    try:
        detail = e.response.json().get("detail", "")
        if isinstance(detail, list):
            messages = []
            for err in detail:
                loc = " -> ".join(str(x) for x in err.get("loc", []))
                messages.append(f"  {loc}: {err.get('msg', '')}")
            return "Validation errors:\n" + "\n".join(messages)
        return str(detail)
    except Exception:
        return e.response.text


def _saving(data: dict):
    """Spinner while the API saves; a non-English study is translated first."""
    if data.get("language", "en") == "en":
        return err_console.status("Saving…")
    return err_console.status("Saving and translating (this can take a minute)…")


def _print_translation_note(result: dict) -> None:
    if result.get("translation_regenerated"):
        console.print(
            "  The translation was generated from the English — review it on the study's page in Podojo."
        )


def _ai_interviews_url() -> str:
    return load_config()["ai_interviews_url"].rstrip("/")


def _preview_url(group: str, interview_id: str, preview_key: str) -> str:
    """The study's preview link. It carries the study's preview key: the
    interview app runs a preview only for that key."""
    return f"{_ai_interviews_url()}/preview/{group}/{interview_id}?key={quote(preview_key, safe='')}"


@app.command("list")
def list_ai_interviews(
    skip: int = typer.Option(0, help="Number of AI interviews to skip"),
    limit: int = typer.Option(50, help="Max AI interviews to return"),
):
    """List all AI interviews."""
    client = PodojoClient()
    try:
        result = client.list_ai_interviews(skip=skip, limit=limit)
    except httpx.HTTPStatusError as e:
        console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    ai_interviews = result.get("ai_interviews", [])
    if not ai_interviews:
        console.print("No AI interviews found.")
        return

    table = Table(title="AI Interviews")
    table.add_column("Interview ID", no_wrap=True)
    table.add_column("Title")
    table.add_column("Language")
    table.add_column("Questions", justify="right")
    table.add_column("Live")
    table.add_column("Responses", justify="right")
    table.add_column("Last Updated")

    for s in ai_interviews:
        live = "[green]Yes[/green]" if s.get("live") else "[dim]No[/dim]"
        count = s.get("response_count") or 0
        max_responses = s.get("max_responses")
        responses = f"{count} / {max_responses}" if max_responses else str(count)
        table.add_row(
            s.get("interview_id", ""),
            s.get("title", ""),
            s.get("language", ""),
            str(s.get("question_count", "")),
            live,
            responses,
            s.get("last_updated", ""),
        )

    print_table(console, table)


@app.command("get")
def get_ai_interview(
    interview_id: str = typer.Argument(help="AI interview ID to retrieve"),
):
    """Get an AI interview and output as YAML."""
    client = PodojoClient()
    try:
        interview = client.get_ai_interview(interview_id)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] AI interview '{interview_id}' not found")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    # Remove server-managed fields for a clean editable output
    group = interview.pop("group", "")
    response_count = interview.pop("response_count", 0) or 0
    for key in ("id", "created_at", "created_by", "last_updated", "translations"):
        interview.pop(key, None)

    # Plain stdout, so `get > file.yaml` round-trips: rich would hard-wrap long
    # lines and eat [markup]. The info lines go to stderr for the same reason.
    typer.echo(yaml.dump(interview, default_flow_style=False, sort_keys=False, allow_unicode=True))
    max_responses = interview.get("max_responses")
    if max_responses:
        err_console.print(f"Responses: {response_count} / {max_responses}")
    elif response_count:
        err_console.print(f"Responses: {response_count}")
    if group:
        try:
            preview_key = client.get_ai_interview_preview_key(interview_id)["preview_key"]
        except httpx.HTTPError:
            # The study itself is already printed; only the preview link is left out.
            preview_key = None
        if preview_key:
            err_console.print(f"Preview: {_preview_url(group, interview_id, preview_key)}")
        err_console.print(f"Live:    {_ai_interviews_url()}/{group}/{interview_id}")


@app.command("create")
def create_ai_interview(
    from_file: Path = typer.Option(..., "--from-file", "-f", help="YAML file with AI interview config"),
):
    """Create a new AI interview from a YAML file."""
    data = _load_yaml(from_file)

    errors = validate_ai_interview_data(data)
    if errors:
        console.print("[red]Validation errors:[/red]")
        for err in errors:
            console.print(f"  {err}")
        raise typer.Exit(1)

    client = PodojoClient()
    _resolve_image_files(data, from_file.parent, client)
    try:
        with _saving(data):
            result = client.create_ai_interview(data)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 409:
            console.print(f"[red]Error:[/red] AI interview '{data.get('interview_id')}' already exists")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    interview_id = result.get("interview_id", "")
    group = result.get("group", "")
    console.print(f"[green]Created AI interview:[/green] {interview_id}")
    _print_translation_note(result)
    if group:
        if result.get("preview_key"):
            # soft_wrap: a wrapped link is not clickable and does not copy in one piece.
            console.print(
                f"  Preview: {_preview_url(group, interview_id, result['preview_key'])}",
                soft_wrap=True,
            )
        console.print(f"  Live:    {_ai_interviews_url()}/{group}/{interview_id}")


@app.command("update")
def update_ai_interview(
    interview_id: str = typer.Argument(help="AI interview ID to update"),
    from_file: Path = typer.Option(..., "--from-file", "-f", help="YAML file with fields to update"),
):
    """Update an AI interview from a YAML file (partial updates OK)."""
    data = _load_yaml(from_file)

    client = PodojoClient()
    _resolve_image_files(data, from_file.parent, client)
    try:
        with _saving(data):
            result = client.update_ai_interview(interview_id, data)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] AI interview '{interview_id}' not found")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    console.print(f"[green]Updated AI interview:[/green] {result.get('interview_id', interview_id)}")
    _print_translation_note(result)


@app.command("reset-preview")
def reset_preview(
    interview_id: str = typer.Argument(help="AI interview ID whose preview link to reset"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
):
    """Replace an AI interview's preview link; the links shared so far stop working."""
    if not yes:
        typer.confirm(
            f"Reset the preview link of '{interview_id}'? Preview links shared so far stop working",
            abort=True,
        )

    client = PodojoClient()
    try:
        result = client.reset_ai_interview_preview_key(interview_id)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] AI interview '{interview_id}' not found")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    console.print(f"[green]Reset preview link:[/green] {interview_id}")
    console.print(
        f"  Preview: {_preview_url(result['group'], interview_id, result['preview_key'])}",
        soft_wrap=True,
    )


@app.command("delete")
def delete_ai_interview(
    interview_id: str = typer.Argument(help="AI interview ID to delete"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
):
    """Delete an AI interview."""
    if not yes:
        typer.confirm(f"Delete AI interview '{interview_id}'?", abort=True)

    client = PodojoClient()
    try:
        client.delete_ai_interview(interview_id)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] AI interview '{interview_id}' not found")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    console.print(f"[green]Deleted AI interview:[/green] {interview_id}")


@app.command("validate")
def validate(
    file: Path = typer.Argument(help="YAML file to validate"),
):
    """Validate an AI interview YAML file without creating it."""
    data = _load_yaml(file)

    errors = validate_ai_interview_data(data)
    if errors:
        console.print("[red]Validation errors:[/red]")
        for err in errors:
            console.print(f"  {err}")
        raise typer.Exit(1)

    console.print("[green]Valid AI interview config.[/green]")


@app.command("example")
def example():
    """Print an example AI interview YAML template."""
    print(EXAMPLE_YAML)
