# Podojo CLI

CLI tool for the Podojo user research platform. Part of the Podojo multi-repo architecture.

## Tech Stack

- Python 3.11+ (floor kept at 3.11 so the CLI runs in Claude Cowork), uv for dependency management
- Typer for CLI framework
- httpx for HTTP client
- Rich for terminal output
- ffmpeg for video editing (system dependency, install via `brew install ffmpeg-full`; the plain formula has no text filters)

## Usage

Command groups (registered in `src/podojo_cli/main.py`): `auth`, `projects`, `interviews`,
`usertests`, `aiinterviews`, `synth`, `transcripts`, `audio`, `videos`, `showreel`. The CLI is
self-documenting — use `podojo --help` and `podojo <group> --help` for current commands
rather than maintaining a list here.

## User Tests (Unmoderated Tests)

```bash
podojo usertests list
podojo usertests get <usertest_id>
podojo usertests create --from-file usertest.yaml
podojo usertests update <usertest_id> --from-file updates.yaml
podojo usertests delete <usertest_id> [--yes]
podojo usertests example [--native]   # print template YAML to stdout
podojo usertests validate usertest.yaml # validate without creating
```

User test configs are YAML files. Run `podojo usertests example` for the full template.
Required fields: `usertest_id`, `title`, `prototype_url`, `steps`. `logo` is optional —
the test app falls back to the account's logo (group mapping in unmoderated-usertests).
Each step needs `type` ("screen" or "prototype") and `title`. Screen steps should have `variant` ("question", "task", "instruction" or "ai-question" — instruction screens render a "Continue" button instead of "Done with Step", useful as a briefing before a prototype step; ai-question has an AI voice interviewer ask `text` plus follow-ups, with optional `probe_for` and `max_follow_ups`, default 2). A test asks all its questions one way: `ai_moderator: true` goes with "ai-question" steps, `false` with "question" steps, and mixing the two is rejected (left out, `ai_moderator` follows the question steps). With `ai_moderator` the test app also reads task and instruction steps aloud. A prototype step may carry `success_signal`: the name of a marker in the prototype (`data-podojo-on-show` on a screen, `data-podojo-on-click` on a button, reported by `recorder.js`) that means the activity was completed — the AI moderator's next question is then told how it went. `RECORDER_JS` in `commands/usertests.py` is a copy of `unmoderated-usertests/frontend/public/recorder.js`; keep them identical.

`recording_mode: native-app` makes a test of a live app on the phone, recorded by the User Test Recorder apps (`podojo-native-app`) instead of the browser. It needs no `prototype_url`; `target_app` is optional (the server fills in the Bolt app) and needs `name`, `ios.open_url` and `android.package`. Only `instruction`, `task` and `question` screens are allowed, and no AI moderator, `required_device` or `language: de`. The server gives the test its `join_code` and fixes the mode. `validate_usertest_data` mirrors these rules from fastapi-podojo's `usertest_models.py`; `get` keeps `join_code` and `recorder_store_urls` out of the YAML and prints them to stderr.

## Synthetic User Tests (experimental)

The `synth` command group drives a Playwright-controlled browser through a usertest
preview so an agent (typically Claude Code) can act as a synthetic participant.
It's an experimental, optional extra:

```bash
pip install 'podojo-cli[synth]'
playwright install chromium
```

```bash
podojo synth start <usertest_id|preview-url> [--headed]
podojo synth state
podojo synth click "Get Started"
podojo synth click-role button "Submit"
podojo synth fill "textarea" "..."
podojo synth press Enter
podojo synth advance 1        # auto-click "Done with Step" / "Continue"
podojo synth stop
```

Each action prints the new page state (URL, title, buttons, links, inputs, body text)
plus the path to a fresh full-page screenshot. The agent reads the screenshot and
decides the next action. State lives in `~/.podojo/synth/`; v1 supports one session
at a time. No LLM is bundled with the CLI — the calling agent provides the reasoning.

## Authentication

`podojo auth login` logs in through the browser (OAuth authorization code flow
with PKCE, `src/podojo_cli/oauth.py`); `--key` or `PODOJO_API_KEY` uses an API
key instead and wins over a browser login. The CLI asks the API where to log in
(`GET /api/v1/auth/config`: Auth0 domain, client ID, audience), so it holds no
Auth0 settings of its own. Auth0 redirects to `http://127.0.0.1:<port>/callback`
on one of `CALLBACK_PORTS`, which must match the Allowed Callback URLs of the
"Podojo CLI" application in Auth0. The keyring keeps the refresh token
(`session`) and the current access token (`access_token`).

## Configuration

Set via env vars or `~/.podojo.toml`:

```toml
base_url = "https://your-api.example.com"
api_key = "your-api-key"
```

## Linting, type checking and tests

`uv run ruff check .`, `uv run pyright` and `uv run pytest` must pass: the pre-push hook (`.githooks/pre-push`, via `core.hooksPath`) runs all three and stops on any finding, and the publish workflow (`.github/workflows/publish.yml`) runs them again before it builds, so a failure blocks the PyPI release. Ruff's rule set and Pyright's scope (`src`, standard mode) are in `pyproject.toml`. The hook also stops a push whose `uv.lock` does not match `pyproject.toml`, which happens when a version bump is committed without the lock file.
