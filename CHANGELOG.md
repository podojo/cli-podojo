# Changelog

All notable changes to the Podojo CLI will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com),
and this project adheres to [Semantic Versioning](https://semver.org).

## [1.44.0] - 2026-12-30

### Changed
- The Preview URL that `podojo aiinterviews create` and `get` print now carries
  the study's preview key (`?key=...`). The interview app runs a preview only
  with that key, so preview links from before this version no longer work: run
  `podojo aiinterviews get <id>` for the new one. The Live URL is unchanged.

### Added
- `podojo aiinterviews reset-preview <id>` replaces a study's preview link, so
  the links shared so far stop working.

## [1.43.0] - 2026-12-22

### Added
- `podojo interviews quality <batch-id>` shows the quality check of an AI
  interview or user test session: the verdict (`ok` or `poor`), one sentence on
  what happened, and the reasons with their place in the recording. A poor
  session is flagged in the app. Where the automatic check is switched on for
  your workspace, new sessions are checked once a day.
- `podojo interviews quality <batch-id> --verdict ok` (or `--verdict poor
  --summary "..." --reason "code@MM:SS: note"`) sets the verdict yourself, for
  example to clear a flag you disagree with.
- `podojo transcripts list` shows a "Quality" column once a session of the
  project has been checked.

## [1.42.0] - 2026-12-22

### Changed
- `podojo transcripts download <project> --all` now also splits a project that
  holds sessions of several AI interviews into one subfolder per interview,
  not only user tests. Each subfolder is named after the ID of its user test
  or AI interview.
- `podojo transcripts list` names that ID in a "Study" column, which replaces
  "User test" and is also filled for AI interview sessions.
- The `[INTERVIEW]` header of a downloaded transcript names the study as
  `study_type: usertest` or `study_type: ai-interview` plus `study_id: ...`,
  in place of `usertest_id: ...`.
- Both commands cover every interview of a project. Before, only the newest
  100 were listed and downloaded.

## [1.41.0] - 2026-12-21

### Added
- `podojo transcripts download <project> --all` puts the transcripts of a
  project that holds sessions of several user tests (links that share a
  `project_name`) into one subfolder per test, named after its `usertest_id`.
  Interviews that aren't from a user test stay in the main folder.
- `podojo transcripts list` shows a "User test" column for such sessions, and
  every downloaded transcript of a user test session names its test in the
  `[INTERVIEW]` header (`usertest_id: ...`).

## [1.40.0] - 2026-12-16

### Added
- `podojo audio download <batch-id>` saves the recording of an AI interview as
  an MP3, with the participant and the interviewer mixed into one channel. Get
  the batch ID from `podojo transcripts list`. Recordings are deleted 90 days
  after the interview and can't be downloaded after that.

## [1.39.0] - 2026-12-13

### Added
- User tests of a live app on the participant's phone: set
  `recording_mode: native-app` in the YAML. Testers install the User Test
  Recorder app (iPhone or Android) and enter the test's join code; the app
  records the screen and the microphone while they use the real app, and shows
  the steps as cards. `podojo usertests example --native` prints a template.
  - The app under test is the Bolt app unless the YAML gives its own
    `target_app`.
  - Steps are `instruction`, `task` and `question` screens. Such a test has no
    prototype, no AI moderator and no `required_device`, and is English only;
    `podojo usertests validate` checks this.
  - `create`, `get` and `status` show the join code, and `create` and `get`
    the recorder's store links, for the invite you write. The mode can't be
    changed once the test exists.

## [1.38.0] - 2026-12-05

### Added
- User tests can be written in German: set `language: de` (or `en`) in the
  YAML. The test app then shows its own buttons and notices in that language,
  the AI moderator speaks it and the transcript is made in it. Your texts are
  used as written, nothing is translated. Tests without `language` run in
  English and their transcripts detect the language, as before.
  `podojo usertests validate` checks the value and `podojo usertests example`
  shows it.

## [1.37.0] - 2026-12-01

### Added
- AI interview questions can be conditional: set `show_if` on a question to have
  the interviewer ask it only of participants who answered a screening question
  with one of the given options, e.g. `show_if: {question: 0, options: [1, 2]}`.
  At least one question must have no `show_if`. `podojo aiinterviews validate`
  checks the condition and `podojo aiinterviews example` shows it.

## [1.36.0] - 2026-11-30

### Added
- AI interview screening questions can have an "Other" option with a text
  field: set `free_text: true` on one option per question. Participants who
  pick it type their own answer, which is recorded with the session.
  `podojo aiinterviews validate` checks the flag and
  `podojo aiinterviews example` shows it.

## [1.35.1] - 2026-11-26

### Changed
- When `podojo auth login` finds no workspace for the account, it now says to
  confirm the email address first. New accounts get their workspace only after
  the email is confirmed.

## [1.35.0] - 2026-11-26

### Added
- `podojo auth login` logs in with your Podojo account through the browser, so
  you no longer need an API key. The login is kept in the system keychain and
  renewed on its own; `podojo auth logout` removes it.
- Commands say "Not logged in" when there is neither a login nor an API key,
  instead of failing with a 401.

### Changed
- `podojo auth login` without `--key` no longer prompts for an API key. API keys
  keep working with `podojo auth login --key XXX` or `PODOJO_API_KEY`, and win
  over a browser login. Use them where the CLI and the browser are not on the
  same machine (CI, remote shells, sandboxes).

## [1.34.0] - 2026-11-14

### Added
- `success_signal` on prototype steps in the user test YAML: the name of a
  marker in the prototype that means the participant completed the activity.
  The AI moderator's next question is then told whether they completed it.
  `usertests validate` checks it, `usertests example` shows it.
- `usertests snippet` prints a `recorder.js` that reports marked screens
  (`data-podojo-on-show`) and buttons (`data-podojo-on-click`) to the test, and
  explains how to mark them. Prototypes with the previous `recorder.js` keep
  recording as before; they just report no signals.

## [1.33.1] - 2026-11-14

### Changed
- `usertests example` and the README say that the AI moderator also reads task
  and instruction steps aloud.

## [1.33.0] - 2026-11-14

### Added
- `ai_moderator` in the user test YAML: `true` when an AI voice interviewer asks
  the questions, `false` when participants answer on their own. Left out, it
  follows the question steps. `usertests get` prints it.

### Changed
- A user test asks all its questions one way. `usertests validate` and the API
  reject tests that mix `question` and `ai-question` steps, or whose question
  steps don't fit `ai_moderator`. `usertests example` now shows an AI-moderated
  test.

## [1.32.0] - 2026-11-04

### Added
- Answer quotas in the user test YAML: give an option of a single-select
  screening question a `quota` (completed sessions wanted from participants who
  pick it). `usertests validate` checks them; `usertests get` leaves the
  server-managed `quota_counts` out so the output still goes back into `update`.
- `usertests status <id>` shows responses and how full each quota is, and says
  when a test closed itself because every answer to a question is full or
  max_responses was reached. `--json` for scripts.

## [1.31.0] - 2026-11-03

### Added
- `transcripts download <project> --all -o <folder>` downloads every transcript
  in a project, one `<name> - <batch-id>.txt` per interview, and lists the
  interviews that have no transcript yet.

### Fixed
- List tables no longer cut batch, interview and user test IDs. Off a terminal
  (Claude Code, a pipe) they were squeezed to 80 columns and IDs ended in "…",
  so agents guessed the rest and got 404s; tables now print at full width there.

## [1.30.0] - 2026-10-31

### Added
- `showreel create --subtitles` burns English subtitles into clips from
  non-English sessions. English clips stay as they are, and so do clips from
  sessions transcribed before subtitles were available; both are listed at the
  end. Subtitled clips sit above a caption band, so captions don't cover the UI.

### Changed
- `showreel create` checks that ffmpeg has the filters it needs and also finds
  Homebrew's `ffmpeg-full`. The plain `ffmpeg` formula no longer has text
  support, so install `ffmpeg-full` if title cards fail.

## [1.29.0] - 2026-10-30

### Added
- `follow_up_style` on AI interviews: `guide` (the default) only covers
  `probe_for`, so answers are easier to compare; `participant` explores what each
  person brings up, then any gaps in `probe_for`. `podojo aiinterviews example` explains when to use each.

## [1.28.0] - 2026-10-29

### Added
- German AI interviews: with `language: de`, Podojo translates what
  participants see and hear when the study is saved, and again whenever that
  English changes. `create` and `update` show a spinner while saving and a
  note when a translation was generated. The translation isn't part of the
  YAML: `get` leaves it out, and it is reviewed on the study's page in Podojo.

### Changed
- `create` and `update` wait up to 2 minutes for the API, since saving a
  German study includes the translation.

## [1.27.1] - 2026-10-29

### Changed
- AI interview `language` is now a language code, `en` or `de`, and the
  example config uses `language: en`. The API still accepts older values such
  as `en-GB`, `de-DE` or `English` and stores them as `en` / `de`.

## [1.27.0] - 2026-10-27

### Added
- User test steps support a new screen variant, `ai-question`: an AI voice
  interviewer asks the step's `text` and up to `max_follow_ups` follow-ups
  (default 2) aimed at `probe_for`. `podojo usertests validate` checks that
  `text` is set and rejects `probe_for` / `max_follow_ups` on other steps.
  `podojo usertests example` shows one.

## [1.26.1] - 2026-10-25

### Security
- Updated certifi to 2026.10.23, which removes the eMudhra/emSign root
  certificates compromised in October 2026. certifi is the CA bundle httpx
  uses for every API call to Podojo; without this update a man-in-the-middle
  with a fraudulently issued certificate could impersonate the Podojo API to
  the CLI.

## [1.26.0] - 2026-10-08

### Changed
- User test `screening_questions` no longer screen by default, matching AI
  interviews: a question only gates entry when it carries `screener: true`
  (then at least one option needs `qualifies: true`, as before). Questions
  without the flag are plain closed questions — every answer is accepted and
  recorded, and `qualifies` flags are not needed. Mixed `qualifies` flags
  without `screener: true` are rejected by `validate`/`create`/`update` so a
  test can't silently stop screening: add `screener: true` to existing
  screener questions in your YAML files. Tests already stored in Podojo keep
  screening as before.

## [1.25.3] - 2026-10-02

### Fixed
- The remaining file reads and writes use UTF-8 explicitly instead of the
  machine's locale encoding, finishing the Windows (cp1252) fix from 1.25.1:
  `transcripts download --output` no longer fails on or mis-encodes
  non-ASCII transcripts, `showreel create` reads the clips JSON as UTF-8 and
  writes ffmpeg's concat list as UTF-8 (paths with umlauts broke it), and
  `~/.podojo.toml` is read and written as UTF-8.

## [1.25.2] - 2026-10-01

### Changed
- `usertests snippet` prints the recording snippet as two script tags plus a
  `recorder.js` file to save next to the pages. The `rrweb.record()` call used
  to be an inline `<script>`, which Boltable's content security policy
  refuses, so recording never started on Boltable prototypes. The hints after
  `usertests create` and on a failed go-live check now say to add the snippet
  to every page instead of the `<head>`.

### Fixed
- `usertests get` and `aiinterviews get` print plain YAML, so
  `get > file.yaml` can be edited and pushed back with `update -f`. The
  output used to be hard-wrapped at the terminal width (or 80 columns when
  redirected), which split long links and broke the YAML, and `[...]` text
  was treated as console markup. The response count and preview/live links
  now go to stderr, so they no longer end up in the saved file.

## [1.25.1] - 2026-09-24

### Fixed
- YAML files for AI interviews and usertests are now read as UTF-8
  explicitly. Reading them with the machine's locale encoding double-
  encoded multi-byte characters (em-dashes, arrows) into mojibake when
  uploading from a Windows machine.

## [1.25.0] - 2026-09-20

### Added
- Multi-select closed questions (`screening_questions` with
  `multi_select: true`) accept an optional `max_selections`: the maximum
  number of options participants can pick (between 2 and the number of
  options). Without it there is no limit and participants see "Select all
  that apply"; with it they see "Select up to N". The Podojo app authors it
  too.

## [1.24.0] - 2026-09-19

### Added
- AI interview closed questions (`screening_questions`) accept an optional
  `subtitle`: secondary text shown under the question on the participant's
  screen. The Podojo app authors it too.

## [1.23.1] - 2026-09-18

### Changed
- The recorder snippet (`podojo usertests snippet`) now loads the versioned,
  immutable `https://usertests.podojo.com/player-v1.js` pinned with an SRI
  integrity hash instead of the unversioned `player.js`, which has been
  retired. Prototypes must use the new snippet.

## [1.23.0] - 2026-09-03

### Changed
- AI interviews collect incentive contact details (name, email, country) by
  default: `collect_contact` now defaults to true for newly created studies,
  matching how nearly every study is configured in practice. Set
  `collect_contact: false` to skip the incentive screen. Existing studies keep
  their stored setting.

## [1.22.0] - 2026-09-03

### Removed
- AI interview `closing_message`: the thank-you screen after an interview is
  now fixed platform copy (like unmoderated usertests). The key is no longer
  required in YAML files; existing files that still carry it keep working
  (the value is ignored).

## [1.21.0] - 2026-08-24

### Removed
- `interviews label` and the Quality column in `transcripts list`: the
  interview quality label feature has been removed from the platform.

## [1.20.0] - 2026-08-24

### Removed
- `projects upload-doc` and `projects get-doc`: the project documents feature
  (research brief / agent report / final report markdown slots) has been
  removed from the platform.

## [1.19.0] - 2026-08-19

### Changed
- AI interview `screening_questions` no longer screen by default: a question
  only gates entry when it carries `screener: true` (then at least one option
  needs `qualifies: true`, as before). Questions without the flag are plain
  closed questions — every answer is accepted and `qualifies` flags are not
  needed. Mixed `qualifies` flags without `screener: true` are rejected by
  `validate`/`create` so a study can't silently stop screening.

### Added
- AI interview screening questions support `show_if` display conditions: show
  a question only when an earlier screening question was answered with one of
  the given options (`show_if: {question: 0, options: [1, 2]}`, 0-based
  indices). See `podojo aiinterviews example`.

## [1.18.0] - 2026-08-13

### Added
- Usertests support an optional `required_device` (`mobile` or `desktop`):
  participants who open the link on the other kind of device are asked to
  switch over before the welcome screen, so they never start a screener or
  use up a session. Tablets count as mobile. Leave unset for any device.

## [1.17.0] - 2026-08-11

### Added
- AI interviews support the same optional `max_responses` response quota as
  usertests: once that many participants complete a session, the interview
  automatically goes off live and new visitors see "not available". Raise
  `max_responses` and set `live: true` again to collect more. `list` shows
  a Responses column and `get` prints a `Responses: N / M` progress line.

## [1.16.0] - 2026-08-08

### Added
- Usertests support an optional `max_responses` response quota: once that
  many participants complete a session, the test automatically goes off
  live and new visitors see "not available". Raise `max_responses` and set
  `live: true` again to collect more. `list` shows a Responses column and
  `get` prints a `Responses: N / M` progress line.

## [1.15.0] - 2026-08-08

### Added
- Going live is now gated on the recording snippet: the backend refuses
  `usertests create`/`update` with `live: true` when the prototype (or a
  per-step `url`) doesn't embed the recording snippet or can't be reached,
  since sessions would run without screen recording. The CLI explains the
  failure and the fixes; `--allow-missing-snippet` bypasses the gate
  deliberately.

## [1.14.0] - 2026-07-29

### Added
- Usertest `prototype` steps support an optional `url` field that overrides
  `prototype_url` for that step only, so the participant's iframe loads a
  different URL (e.g. the same prototype started in a different state via a
  query param). Validated as a non-empty string when present. `example`
  shows the new field.

## [1.13.0] - 2026-07-27

### Added
- Support `image` / `image_file:` in AI interview question config, mirroring
  the usertest step option: `image` is an externally-hosted URL used as-is,
  while `image_file` is a local path uploaded to Podojo-hosted storage on
  `create`/`update` and replaced with the hosted URL (relative paths resolve
  against the YAML file's location). `example` shows the new field.

## [1.12.1] - 2026-07-16

### Changed
- Lowered the required Python version from 3.12 to 3.11 so the CLI installs
  in environments that ship 3.11 by default (e.g. Claude Cowork). No code
  changes were needed; the full test suite passes on 3.11.

## [1.12.0] - 2026-07-16

### Changed
- Default API base URL is now `https://api.podojo.com` (was the Render
  hostname `podojo-fastapi-mcp.onrender.com`). The old hostname keeps
  working; `PODOJO_BASE_URL` and `base_url` overrides are unaffected.

## [1.11.0] - 2026-07-14

### Added
- AI interviews support `welcome_message`: the intro paragraph shown on the
  welcome page below the study title. Previously this text was fixed in the
  interview app; without the field the paragraph is omitted. `example` shows
  the new field.

## [1.10.0] - 2026-07-11

### Added
- AI interviews support `collect_contact: true`: participants are asked for
  their name/email on a dedicated incentive screen after the interview,
  mirroring the user-test option. `example` shows the new field.

## [1.9.0] - 2026-07-11

### Changed
- `logo` is now optional for user tests: the test app falls back to the account's
  logo (per-group mapping). Set it only to override the logo for a single test.

## [1.8.0] - 2026-07-05

### Added
- Screening questions (user tests and AI interviews) support `multi_select: true`: participants can pick several options, and any qualifying pick passes the question. `validate`/`create` check the flag, and `example` shows it.

## [1.7.0] - 2026-07-04

### Added
- User tests support an optional participant screener: `screening_questions` (single-select, options flagged `qualifies: true`) and `rejection_message`, mirroring AI interviews. `validate`/`create` check the screener shape, and `example` shows the new fields.

## [1.6.0] - 2026-07-03

### Added
- AI interviews support an optional participant screener: `screening_questions` (single-select, options flagged `qualifies: true`) and `rejection_message`. `validate`/`create` check the screener shape, and `example` shows the new fields.

## [1.5.2] - 2026-07-02

### Changed
- Document the `aiinterviews` command group in the README, so it shows up in the PyPI project description.

## [1.5.1] - 2026-07-02

### Changed
- Default AI interviews frontend URL is now `https://ai-interviews.podojo.com` (was the Render-hosted URL). Explicit `ai_interviews_url` / `PODOJO_AI_INTERVIEWS_URL` overrides are unaffected.

## [1.5.0] - 2026-07-02

### Added
- New `aiinterviews` command group to manage AI interview (voice-interviewer) study configs: `example`, `validate`, `create`, `get`, `update`, `delete`, and `list`. Participant Preview/Live URLs are built from the new `ai_interviews_url` config value (`~/.podojo.toml` key `ai_interviews_url`, env `PODOJO_AI_INTERVIEWS_URL`, or the default frontend URL).

## [1.4.0] - 2026-05-31

### Added
- Support `image_file:` in usertest step config — a local image path that is uploaded to Podojo-hosted storage on `create`/`update` and replaced with the hosted URL. Relative paths resolve against the YAML file's location. Externally-hosted `image:` URLs continue to work.

## [1.3.0] - 2026-05-25

### Removed
- Drop `privacy_text` field from usertest config. It was never used in practice, and the participant frontend no longer renders it.

## [1.2.0] - 2026-05-25

### Removed
- Drop `intro` and `feedback` step variants. They had no rendering effect on the participant frontend. Use `instruction` (briefing before a prototype step) or `question` (open-ended response) instead. Existing stored values are not migrated and continue to render as default.

## [1.1.2] - 2026-05-24

### Changed
- Re-publish to refresh PyPI verified-URLs status under the trusted publisher.

## [1.1.1] - 2026-05-24

### Changed
- Mark package as Production/Stable in PyPI classifiers. Add `LICENSE` file to the source tree.

## [1.1.0] - 2026-05-24

### Added
- `projects upload-doc --type agent` to upload an agent report markdown file to a project. Previously only the `brief` and `final` document types were uploadable via the CLI.

## [1.0.2] - 2026-05-23

### Added
- `synth swipe-xy` and `synth frame-swipe-xy` for drag/swipe gestures (slide-to-confirm, dismissable cards, carousels). Backed by Playwright `mouse.move` → `mouse.down` → stepped `mouse.move` → `mouse.up`. `--steps` controls swipe speed. The frame variant translates iframe-local coords to page coords automatically.

## [1.0.1] - 2026-05-23

### Fixed
- `synth frame_click_xy` now works on SVG elements (e.g. map icons, inline-SVG buttons). Uses real mouse events at the iframe offset instead of `elementFromPoint(...).click()`, which threw `e.click is not a function` on non-HTMLElement targets and didn't dispatch `mousedown`/`mouseup` for pointer-event listeners.

## [1.0.0] - 2026-05-21

### Changed
- First stable release. The CLI's commands and config format are now considered stable; no functional changes from 0.11.0.

## [0.11.0] - 2026-05-21

### Added
- `collect_contact` field for usertests. Set `collect_contact: true` in a usertest YAML (`create` or `update`) to make the recording app show a name/email form on the final screen. Defaults to false.

## [0.10.0] - 2026-05-14

### Added
- `interviews label <batch_id> --quality <good|review|exclude>` to set a quality indicator on an interview.
- Quality column in `transcripts list` showing each interview's quality label.

## [0.9.0] - 2026-05-14

### Removed
- `gdrive` command group (upload/list). The Google Drive integration was unused; this also drops the `google-auth` and `google-api-python-client` dependencies.

## [0.8.3] - 2026-05-14

### Changed
- Expanded the README with a full command reference, authentication/config docs, and setup notes for the `showreel` and `synth` extras.

## [0.8.2] - 2026-05-14

### Changed
- Enriched PyPI package metadata: added `keywords`, `classifiers`, author email, and a `Changelog` project URL.

## [0.8.1] - 2026-05-13

### Changed
- `projects upload-doc` strips embedded images (base64 reference definitions, inline `![](...)`, reference-style `![][ref]`, and `<img>` tags) before upload. Google-Docs-exported markdown often inlines images as multi-MB base64 blobs; the CLI now prints the count and size reduction.

## [0.8.0] - 2026-05-13

### Added
- `projects upload-doc` attaches a markdown research brief or final report to a project (`--type brief|final`). Enforces a `.md` extension and UTF-8 content.
- `projects get-doc` downloads a project document (`--type brief|agent|final`) to stdout or a file.

## [0.7.0] - 2026-05-12

### Added
- Experimental `synth` command group drives a Playwright-controlled browser through a usertest preview, so an agent (e.g. Claude Code) can play a synthetic participant. Install with `pip install 'podojo-cli[synth]'` and run `playwright install chromium`.

## [0.6.0] - 2026-05-05

### Added
- Background check against PyPI prints an upgrade notice when a newer version is available, with a 24h cache and zero added latency

## [0.5.0] - 2026-05-01

### Added
- `interviews upload` command uploads audio/video interview files to an existing project
- `projects create` command creates a new empty project (uploads now require a pre-existing project, no auto-creation)

## [0.4.5] - 2026-04-25

### Added
- Show interview date/time in `transcripts list` and `videos list` tables

## [0.4.4] - 2026-04-19

### Added
- `usertests snippet` command prints the recorder script to embed in self-hosted prototypes
- `usertests create` now hints at the snippet command so users know how to enable screen recording

## [0.4.3] - 2026-04-14

### Added
- Support `instruction` step variant for usertests (briefing screen with a "Continue" button, useful before prototype steps)

## [0.4.2] - 2026-04-05

### Changed
- Enable attestations in publish workflow for verified PyPI details

## [0.4.1] - 2026-04-05

### Changed
- Add project URLs and author metadata for verified PyPI details

## [0.4.0] - 2026-04-05

### Changed
- Store API key in OS credential store (Keychain/Credential Locker) via keyring instead of plaintext ~/.podojo.toml
- `auth login` now prompts for key with hidden input instead of accepting it as a positional argument

## [0.3.2] - 2026-04-04

### Added
- Support `intro` and `feedback` step variants for usertests

## [0.3.1] - 2026-04-04

### Added
- Auto-publish to PyPI on push to main
- CHANGELOG.md for tracking version history

## [0.3.0] - 2026-04-01

### Changed
- Renamed `sessions` command to `usertests` (breaking change)
- Removed `client` field from usertest commands

### Added
- Show preview and live URLs after `usertest create` and `usertest get`

## [0.2.1] - 2026-03-28

### Changed
- Default `project_name` to session ID on session creation

### Fixed
- Test mocks to match actual API response shape

## [0.2.0] - 2026-03-25

### Added
- `sessions` command for unmoderated test management
- Live status column in sessions list

### Fixed
- Publish workflow permissions for checkout
- Projects list iterating over paginated response dict

## [0.1.0] - 2026-03-20

### Added
- Initial CLI with Typer, httpx, and Rich
- `auth login/logout` commands with API key validation
- `showreel` command with video download
- `gdrive` upload and list commands
- `projects` list command
- PyPI publishing workflow
