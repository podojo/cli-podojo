# podojo-cli

Command-line tool for the [Podojo](https://podojo.com) user research platform.

`podojo` lets UX researchers manage projects, upload and transcribe interviews,
build unmoderated user tests, run AI voice interviews, download research
videos, cut showreels, and run synthetic test participants — all without
leaving the terminal.

## Installation

```bash
uv tool install podojo-cli
```

Or with pip:

```bash
pip install podojo-cli
```

Requires Python 3.11+. Some commands need extra tooling:

- `showreel` requires [`ffmpeg`](https://ffmpeg.org/) with text support (`brew install ffmpeg-full`; the plain `ffmpeg` formula leaves it out).
- `synth` requires the optional `synth` extra: `pip install 'podojo-cli[synth]'` then `playwright install chromium`.

## Authentication

Log in once with your Podojo account — the CLI opens your browser and keeps the
login in your system keychain:

```bash
podojo auth login            # log in through the browser
podojo auth logout           # remove the stored login
```

The browser sends the login back to the CLI on `127.0.0.1` (port 8914, 8915 or
8916), so the CLI and the browser have to run on the same machine. Where they
don't — CI, a remote shell, a sandbox — use an API key instead:

```bash
podojo auth login --key XXX  # store an API key in the keychain
export PODOJO_API_KEY=XXX    # or set it for the session
```

An API key always wins over a browser login. Configuration is read from, in
order of precedence:

1. `~/.podojo.toml`
2. Environment variables — `PODOJO_API_KEY`, `PODOJO_BASE_URL`
3. The system keyring (set by `podojo auth login`)

## Usage

```bash
podojo --help            # top-level help
podojo <group> --help    # help for a command group
```

### Projects

```bash
podojo projects list
podojo projects create "Checkout Redesign" --brief "Q1 usability study"
```

### Interviews & transcripts

```bash
podojo interviews upload session-03.mp4 --project "Checkout Redesign"
podojo transcripts list "Checkout Redesign"
podojo transcripts download "Checkout Redesign" <batch-id> -o transcript.txt
podojo transcripts download "Checkout Redesign" --all -o transcripts/
```

`--all` saves one `<name> - <batch-id>.txt` per interview, so each file carries
its batch ID for showreel clips. When several user tests or AI interviews file
into the same project (a shared `project_name`), each study's transcripts go
into a subfolder named after its ID.

Where participants answered screening questions, the file lists their answers
above the transcript.

```bash
podojo interviews quality <batch-id>
podojo interviews quality <batch-id> --verdict ok
```

The quality check says whether an AI interview or user test session is itself
usable (it broke, the participant rushed or stayed silent, the audio cannot be
understood, a repeat, a tester). A poor session is flagged in the app and in
`podojo transcripts list`; nothing is excluded because of it. The first command
shows the verdict and its reasons, the second clears a flag you disagree with.
Where the automatic check is switched on for your workspace, new sessions are
checked once a day.

### AI interview audio

```bash
podojo audio download <batch-id> -o interview.mp3
```

Saves an AI interview's recording as MP3; `podojo transcripts list` shows the
batch IDs. Recordings are deleted 90 days after the interview.

### Videos & showreels

```bash
podojo videos list "Checkout Redesign"
podojo videos download <batch-id> -o clip.mp4
podojo showreel create clips.json -o showreel.mp4
podojo showreel create clips.json -o showreel.mp4 --subtitles
```

The showreel `clips.json` is a list of clips, each with `batch_id`,
`participant`, `country`, `topic`, `start`, and `end` (`MM:SS` or `HH:MM:SS`).
Each clip gets an auto-generated title card.

`--subtitles` burns English subtitles into clips from non-English sessions,
translated on every run. English clips stay as they are, and so do clips from
sessions transcribed before subtitles were available; both are listed at the end.

### Unmoderated user tests

```bash
podojo usertests example > my-test.yaml   # print a template to start from (--native: a test of a live app)
podojo usertests validate my-test.yaml    # check it without creating
podojo usertests create -f my-test.yaml
podojo usertests list
podojo usertests get checkout-usability-v1
podojo usertests update checkout-usability-v1 -f changes.yaml
podojo usertests status checkout-usability-v1   # responses and how full each answer quota is (--json for scripts)
podojo usertests delete checkout-usability-v1
podojo usertests snippet                  # recording snippet: two script tags + recorder.js
```

A user test can open with optional on-screen `screening_questions` (closed
questions, single- or multi-select), answered before consent and recording;
answers are recorded with each session. A question marked `screener: true`
also gates entry: its options carry `qualifies: true` flags, and participants
who don't pick a qualifying option see the test's `rejection_message` and
never reach the recorded test. See `podojo usertests example` for the exact
shape.

Set `required_device: mobile` or `required_device: desktop` to restrict a test
to one kind of device. Participants who open the link on the other kind are
asked to switch over before the welcome screen, so they never start a screener
or use up a session. Tablets count as mobile.

Set `language: de` to write a test in German (`en` for English). The test app
shows its own buttons and notices in that language, the AI moderator speaks it
and the transcript is made in it. Your texts are used as written; nothing is
translated. Without `language` a test runs in English and its transcripts
detect the language.

A test asks all its questions one way. With `ai_moderator: true` an AI voice
interviewer asks every question and follows up, and question steps use
`variant: ai-question`; with `false` participants read the questions and answer
on their own (`variant: question`). Mixing the two variants is rejected. The AI
moderator also reads task and instruction steps aloud, word for word.

A prototype can tell the test when a participant completed an activity. Mark
the screen they have to reach with `data-podojo-on-show="<name>"`, or the button
they have to click with `data-podojo-on-click="<name>"`, and put that name on
the activity's prototype step as `success_signal`. The AI moderator's next
question is then told whether they completed it. It needs the `recorder.js`
that `podojo usertests snippet` prints.

A test can also be of a live app on the participant's phone, instead of a
prototype in the browser: set `recording_mode: native-app`
(`podojo usertests example --native` prints a template). Testers install the
User Test Recorder app on their iPhone or Android phone and enter the test's
join code. The app records the screen and the microphone while they use the
real app, and shows your steps as cards in between. `create`, `get` and
`status` show the join code, and `create` and `get` the recorder's store
links; you write the invite yourself.

- The app under test is the Bolt app unless the YAML gives its own
  `target_app` (a name, the link that opens it on an iPhone, its Android
  package name).
- Steps are `instruction`, `task` and `question` screens. There is no
  prototype, no AI moderator and no `required_device`, and the test is English
  only.
- A task in another app than the app under test is an `instruction` step: it
  has no button for that app, so its text tells the tester to switch to it and
  to come back when done.
- The mode can't be changed once the test exists.

### AI interviews

An AI interview is a self-serve voice conversation: an AI interviewer asks
your questions in order and adaptively follows up. One YAML file defines one
study:

```bash
podojo aiinterviews example > my-interview.yaml   # print a template to start from
podojo aiinterviews validate my-interview.yaml    # check it without creating
podojo aiinterviews create -f my-interview.yaml
podojo aiinterviews list
podojo aiinterviews get checkout-experience-v1
podojo aiinterviews update checkout-experience-v1 -f changes.yaml
podojo aiinterviews reset-preview checkout-experience-v1   # new preview link; old ones stop working
podojo aiinterviews delete checkout-experience-v1
```

`create` and `get` print the participant Preview and Live URLs. The Preview URL
carries the study's preview key (`?key=...`): anyone you send it to can try the
study, and `reset-preview` replaces the key if a link got out. The frontend
base URL can be overridden via `ai_interviews_url` in `~/.podojo.toml` or
`PODOJO_AI_INTERVIEWS_URL`.

A study can open with optional on-screen `screening_questions` (closed
multiple-choice questions; `multi_select: true` allows several picks). Answers
are recorded with each session. A question marked `screener: true` also gates
entry: its options carry `qualifies: true` flags, and participants who don't
pick a qualifying option see the study's `rejection_message` and never reach
the voice interview. A question can carry a `show_if` condition to appear only
when an earlier question was answered with specific options. Each closed
question can also carry a `subtitle` — optional secondary text shown under the
question on the participant's screen. One option per question can set
`free_text: true` to act as an "Other" option: participants who pick it type
their own answer, which is recorded with the session. An interview question
can carry a `show_if` as well: the interviewer then asks it only of participants
who answered a closed question with one of the given options. See
`podojo aiinterviews example` for the exact shape.

### Synthetic participants

The `synth` group drives a Playwright browser through a user test preview so an
agent (e.g. Claude Code) can act as a synthetic participant:

```bash
podojo synth start checkout-usability-v1   # or a preview URL
podojo synth state
podojo synth click "Get Started"
podojo synth fill "#answer" "It felt slow"
podojo synth advance
podojo synth stop
```

## Links

- [Source & issues](https://github.com/podojo/cli-podojo)
- [Changelog](https://github.com/podojo/cli-podojo/blob/main/CHANGELOG.md)

## License

MIT
