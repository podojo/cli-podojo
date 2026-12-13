import json
import re
from pathlib import Path

import httpx
import typer
import yaml
from rich.console import Console
from rich.table import Table

from ..client import PodojoClient
from ..tables import print_table

app = typer.Typer(help="Manage unmoderated user tests")
console = Console()
err_console = Console(stderr=True, soft_wrap=True)

REQUIRED_FIELDS = ["usertest_id", "title", "prototype_url", "steps"]
RECORDING_MODES = ("browser", "native-app")
VALID_STEP_TYPES = {"screen", "prototype"}
VALID_STEP_VARIANTS = {"question", "task", "instruction", "ai-question"}
NATIVE_STEP_VARIANTS = ("instruction", "task", "question")
URL_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
ANDROID_PACKAGE = re.compile(r"^[A-Za-z]\w*(\.[A-Za-z]\w*)+$")
REQUIRED_STEP_FIELDS = ["type", "title"]
SIGNAL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")

# The rrweb.record() call lives in recorder.js rather than an inline <script>:
# Boltable's CSP refuses inline scripts, so an inline call never runs there.
SNIPPET_TAGS = """\
<script src="https://usertests.podojo.com/player-v1.js" integrity="sha384-UpKcjeLZtEcYxELLISURK3MAcN3KQdTx8iygewcEWVl8LqgVrftgiMtuMHod7D8e" crossorigin="anonymous"></script>
<script src="./recorder.js"></script>"""

RECORDER_JS = """\
(function initRecorder() {
  if (typeof rrweb === "undefined") {
    console.error("[rrweb] failed to load — screen recording disabled");
    return;
  }

  rrweb.record({
    emit(event) {
      window.parent.postMessage({ type: "rrweb-event", event: event }, "*");
    },
    checkoutEveryNms: 30000,
  });
})();

// Signals: tell the test when a marked moment happens in the prototype.
//   <section data-podojo-on-show="setup-complete">      this screen is shown
//   <button data-podojo-on-click="booking-confirmed">   this button is clicked
(function initSignals() {
  var SHOW = "data-podojo-on-show";
  var CLICK = "data-podojo-on-click";

  function send(name, on) {
    if (name) window.parent.postMessage({ type: "podojo-signal", name: name, on: on }, "*");
  }

  document.addEventListener(
    "click",
    function (event) {
      var el = event.target instanceof Element ? event.target.closest("[" + CLICK + "]") : null;
      if (el) send(el.getAttribute(CLICK), "click");
    },
    true
  );

  // Shown = laid out inside the visible area (the observer knows) and not
  // hidden by its styles (a screen can be in place while still transparent).
  var onScreen = new WeakMap();
  var shown = new WeakSet();
  var observer = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      onScreen.set(entry.target, entry.isIntersecting);
    });
  });

  function hidden(el) {
    if (getComputedStyle(el).visibility !== "visible") return true;
    for (var node = el; node; node = node.parentElement) {
      if (getComputedStyle(node).opacity === "0") return true;
    }
    return false;
  }

  setInterval(function () {
    document.querySelectorAll("[" + SHOW + "]").forEach(function (el) {
      if (!onScreen.has(el)) {
        onScreen.set(el, false);
        observer.observe(el);
        return;
      }
      var isShown = onScreen.get(el) && !hidden(el);
      if (isShown && !shown.has(el)) send(el.getAttribute(SHOW), "show");
      if (isShown) shown.add(el);
      else shown.delete(el);
    });
  }, 250);
})();"""

RECORDER_SNIPPET = f"""\
1. Add these two lines to every HTML page of your prototype, just before </body>:

{SNIPPET_TAGS}

2. Save this as recorder.js in the same folder as your pages:

{RECORDER_JS}

Copy both exactly – any change stops the recording.

3. Optional: tell the test when a participant completed an activity. Mark the
   screen they have to reach, or the button they have to click, in your pages:

<section data-podojo-on-show="setup-complete">
<button data-podojo-on-click="booking-confirmed">

   Then name it on that activity's prototype step in the test:
   success_signal: setup-complete
"""

EXAMPLE_YAML = """\
# Podojo Unmoderated User Test Configuration
#
# This is a test of a prototype in the browser. For a test of a live app on
# the participant's phone, see `podojo usertests example --native`.
#
# Required fields: usertest_id, title, prototype_url, steps
# Optional fields: language, logo, welcome_text, promo_code, promo_code_info,
#                  screening_questions, rejection_message, project_name,
#                  live, collect_contact, max_responses, required_device,
#                  ai_moderator
#
# Each screening question (optional closed questions, answered on screen
# before consent and recording; answers are stored with the session):
#   text            (required) multiple-choice question
#   multi_select    (optional, default false) participants can pick several
#                   options
#   screener        (optional, default false) the question screens: participants
#                   must pick an option with `qualifies: true`, otherwise they
#                   see the rejection_message and the test never starts
#   options         (required, at least 2) each with `text`; `qualifies: true`
#                   marks the accepted answers of a screener question and is
#                   ignored on plain closed questions
#   quota           (optional, on an option) how many completed sessions you
#                   want from participants who pick it; once it's full, new
#                   participants who pick it are turned away. Single-select
#                   only, and on a screener only with `qualifies: true`. The
#                   test goes off live when every option that lets people
#                   through on one question is full. `podojo usertests status`
#                   shows how full each quota is.

usertest_id: checkout-usability-v1
title: Checkout Flow Usability Test
prototype_url: https://figma.com/proto/abc123

# Optional: the language you write this test in, "en" or "de". The test app
# shows its own buttons and notices in it, the AI moderator speaks it and the
# transcript is made in it. Your texts are used as written: nothing is
# translated (unlike AI interviews). On a German test the buttons are called
# "Weiter" and "Schritt abschließen"; use these names when a card mentions a
# button. Left out, the test runs in English and the transcript's language is
# detected.
# language: de

# Optional: logo URL shown to participants. Defaults to your account's logo --
# only set this to override it for a single test.
# logo: https://example.com/logo.png

# Optional: welcome message shown to participants (supports markdown)
welcome_text: |
  ## Welcome to our study!

  We're testing a new checkout flow. There are no right or wrong
  answers -- we want to understand your experience.

  This session takes about 10 minutes.

# Optional: reward for participants
promo_code: THANKS10
promo_code_info: "Use this code for 10% off your next purchase"

# Optional: link user test to a project
project_name: checkout-redesign-q1

# Optional: set user test live (default: false). Going live is blocked unless
# every prototype URL embeds the recording snippet (`podojo usertests snippet`);
# bypass with --allow-missing-snippet
# live: true

# Optional: collect participant name/email on the final screen (default: false)
# collect_contact: true

# Optional: close the test automatically once this many participants have
# completed a session (default: unlimited). The test goes off live and new
# visitors see "not available"; participants already mid-session still finish,
# so the final count can slightly exceed this number. To collect more
# responses later, raise max_responses and set live: true again.
# max_responses: 20

# Optional: restrict the test to one kind of device — "mobile" (phone or
# tablet) or "desktop" (default: any device). Participants who open the link on
# the other kind are asked to switch over before the welcome screen, so they
# never start a screener or use up a session.
# required_device: mobile

# Optional: closed questions — shown on screen before consent and recording.
# Answers are captured with the session; only questions marked
# `screener: true` can screen participants out. Screen-out answers are still
# captured for funnel metrics.
screening_questions:
  - text: How often do you shop online?
    options:
      - text: Rarely or never
      - text: A few times a year
      - text: At least once a month
        quota: 10
      - text: Weekly or more
        quota: 10

  - text: Have you abandoned an online purchase at checkout in the past 3 months?
    screener: true
    options:
      - text: "Yes"
        qualifies: true
      - text: "No"
      - text: Not sure

  - text: Which devices do you use to shop online?
    multi_select: true
    screener: true
    options:
      - text: Phone
        qualifies: true
      - text: Laptop or desktop
        qualifies: true
      - text: I don't shop online

# Optional: shown to participants whose screener answers don't qualify
rejection_message: >
  Thank you for your time, you did not meet the research criteria for this
  study!

# Optional: the AI moderator. A test asks all its questions one way:
#   ai_moderator: true   an AI voice interviewer asks every question out loud and
#                        follows up — question steps use variant "ai-question".
#                        It also reads task and instruction steps aloud, word
#                        for word (markdown is not spoken)
#   ai_moderator: false  participants read every question and answer on their
#                        own — question steps use variant "question"
# Mixing the two variants in one test is rejected. Left out, it follows the
# question steps.
ai_moderator: true

# Steps define what participants see and do
# Each step requires: type ("screen" or "prototype") and title
# Screen steps should have a variant: "task" (action-based), "instruction"
# (briefing screen shown before a prototype step — uses a "Continue" button), and
# for questions "ai-question" or "question", depending on ai_moderator:
#   ai-question  the AI moderator asks `text` and up to max_follow_ups follow-ups;
#                `text` is required, optional probe_for says what the follow-ups
#                should dig into, max_follow_ups defaults to 2
#   question     open-ended, shown as text (markdown)
# Optional per step: text (markdown), and either:
#   image:      a URL to an externally-hosted image, or
#   image_file: a path to a local image (uploaded to Podojo storage on create/update;
#               relative paths resolve against this YAML file's location)
# Optional on prototype steps: url — overrides prototype_url for that step only, so the
# iframe loads this URL instead (e.g. same prototype in a different state via a query
# param, like ?state=basic-active)
# Optional on prototype steps: success_signal — the name of a marker in the prototype
# that means the participant completed the activity: data-podojo-on-show="<name>" on
# the screen they have to reach, or data-podojo-on-click="<name>" on the button they
# have to click (needs the current recorder.js, see `podojo usertests snippet`). The
# AI moderator's next question is then told whether they completed it. Left out,
# the moderator is told nothing about how the activity went.
steps:
  - type: screen
    variant: ai-question
    title: First Impressions
    text: Looking at this homepage, what stands out to you first?
    image_file: ./screenshots/homepage.png

  - type: screen
    variant: instruction
    title: Next, you'll try the prototype
    text: |
      On the next screen you'll see a working prototype.
      Try to buy a pair of running shoes, and think aloud as you go.

  - type: prototype
    title: Complete a Purchase
    text: |
      Using the prototype below, try to buy a pair of running shoes.
      Think aloud as you go through each step.
    # url: https://figma.com/proto/abc123?state=basic-active
    # success_signal: order-confirmed

  - type: screen
    variant: ai-question
    title: About buying the pass
    text: How did buying the pass go for you?
    probe_for: What they expected after paying; whether the price was clear
    max_follow_ups: 2

  - type: screen
    variant: task
    title: Find the Return Policy
    text: |
      Without using search, try to find the return policy page.
      Describe where you would click.

  - type: screen
    variant: ai-question
    title: Overall Experience
    text: How easy was the checkout for you overall?
    probe_for: What they would improve; the step that slowed them down most
"""


EXAMPLE_NATIVE_YAML = """\
# Podojo Unmoderated User Test Configuration: a test of a live app
#
# Testers install the User Test Recorder app on their phone (iPhone or
# Android) and enter the test's join code. The app records the screen and the
# microphone while they use the real app with their own account, and shows
# your steps as cards in between. `podojo usertests create` prints the join
# code and the recorder's store links; you write the invite yourself.
#
# Required fields: usertest_id, title, recording_mode, steps
# Optional fields: target_app, logo, welcome_text, promo_code, promo_code_info,
#                  screening_questions, rejection_message, project_name,
#                  live, collect_contact, max_responses
# Not for these tests: prototype_url, prototype steps, the AI moderator,
#                  required_device, language (the recorder app is English only)

usertest_id: booking-a-ride-v1
title: Booking a ride

# Makes this a test of a live app. It can't be changed once the test exists.
recording_mode: native-app

# Optional: the app under test. Left out, it is the Bolt app. The task cards
# open it with an "Open <name>" button, or its store page when it isn't
# installed. A test runs on both platforms, so another app needs the link that
# opens it on an iPhone and its package name on Android; the store links are
# optional.
# target_app:
#   name: Bolt
#   ios:
#     open_url: bolt://
#     store_url: https://apps.apple.com/app/id675033630
#   android:
#     package: ee.mtakso.client
#     store_url: https://play.google.com/store/apps/details?id=ee.mtakso.client

# Optional: replaces the recorder's consent notice (supports markdown)
# welcome_text: |
#   ## Before you start
#   ...

# Optional: reward shown on the last screen
# promo_code: THANKS10
# promo_code_info: "Use this code for 10% off your next ride"

# Optional: set the test live (default: false). The recorder only takes the
# join code of a live test. To check the wording first, open the preview link
# that `create` prints: it shows your cards and questions in the browser.
# live: true

# Optional: ask for name and email after the last step (default: false)
# collect_contact: true

# Optional: close the test once this many testers have finished
# max_responses: 20

# Optional: closed questions, asked in the recorder before anything is
# recorded. They work as in a browser test (`podojo usertests example`
# explains screener, multi_select and quota).
screening_questions:
  - text: How often do you order a ride with an app?
    options:
      - text: Every week
      - text: A few times a month
      - text: Less often

# Steps are the cards the tester sees, one at a time. All are type "screen":
#   instruction  a briefing, with a "Continue" button
#   task         something to do in the app under test: "Open <name>" switches
#                to the app, and back in the recorder "Done with step" ends it
#   question     answered out loud, ended with "Done with step"
# Optional per step: text (markdown), and image or image_file as in a browser test.
# A task in another app than the app under test (a competitor, say) is an
# "instruction" step: there is no button for that app, so tell the tester to
# switch to it themselves and to come back and tap "Continue" when done.
steps:
  - type: screen
    variant: instruction
    title: Welcome
    text: |
      Thank you for taking part. You'll use the Bolt app with your own
      account, so anything you order is real. You don't need to order a ride.

      Please think aloud as you go.

  - type: screen
    variant: task
    title: Plan a ride
    text: |
      Find out what a ride from where you are to the nearest airport would
      cost. Stop before you order it.

  - type: screen
    variant: question
    title: Your impression
    text: How easy was it to find the price? What, if anything, was unclear?
"""


def _target_app_errors(target_app) -> list[str]:
    if not isinstance(target_app, dict):
        return ["'target_app' must be a mapping with 'name', 'ios' and 'android'"]
    errors = []
    name = target_app.get("name")
    if not (isinstance(name, str) and name.strip()):
        errors.append("'target_app' needs a 'name' (it is on the \"Open <name>\" button)")
    ios = target_app.get("ios")
    open_url = ios.get("open_url") if isinstance(ios, dict) else None
    if not (isinstance(open_url, str) and URL_SCHEME.match(open_url)):
        errors.append("'target_app' needs 'ios: open_url', the link that opens the app (e.g. bolt://)")
    android = target_app.get("android")
    package = android.get("package") if isinstance(android, dict) else None
    if not (isinstance(package, str) and ANDROID_PACKAGE.match(package)):
        errors.append(
            "'target_app' needs 'android: package', the app's package name (e.g. ee.mtakso.client)"
        )
    return errors


def validate_usertest_data(data: dict) -> list[str]:
    """Validate user test YAML data, return list of error strings."""
    errors = []
    recording_mode = data.get("recording_mode") or "browser"
    if recording_mode not in RECORDING_MODES:
        errors.append("'recording_mode' must be 'browser' or 'native-app'")
    native = recording_mode == "native-app"
    for field in REQUIRED_FIELDS:
        if native and field == "prototype_url":
            continue
        if field not in data or data[field] is None:
            errors.append(f"Missing required field: '{field}'")

    if native:
        if data.get("prototype_url"):
            errors.append("A native-app test has no 'prototype_url'")
        if data.get("language") == "de":
            errors.append("Native-app tests are English only")
        if data.get("required_device") is not None:
            errors.append("'required_device' is not for native-app tests")
        if data.get("ai_moderator") is True:
            errors.append("Native-app tests have no AI moderator")
        if data.get("target_app") is not None:
            errors.extend(_target_app_errors(data["target_app"]))
    elif data.get("target_app") is not None:
        errors.append("'target_app' is only for tests with 'recording_mode: native-app'")

    max_responses = data.get("max_responses")
    if max_responses is not None and (
        isinstance(max_responses, bool) or not isinstance(max_responses, int) or max_responses < 1
    ):
        errors.append("'max_responses' must be a positive integer")

    required_device = data.get("required_device")
    if required_device is not None and required_device not in ("mobile", "desktop"):
        errors.append("'required_device' must be 'mobile' or 'desktop'")

    language = data.get("language")
    if language is not None and language not in ("en", "de"):
        errors.append("'language' must be 'en' or 'de'")

    steps = data.get("steps")
    if steps is not None:
        if not isinstance(steps, list):
            errors.append("'steps' must be a list")
        elif len(steps) == 0:
            errors.append("'steps' must contain at least one step")
        else:
            for i, step in enumerate(steps, 1):
                if not isinstance(step, dict):
                    errors.append(f"Step {i}: must be a mapping with 'type' and 'title'")
                    continue
                for field in REQUIRED_STEP_FIELDS:
                    if field not in step:
                        errors.append(f"Step {i}: missing required field '{field}'")
                step_type = step.get("type")
                if step_type not in VALID_STEP_TYPES:
                    errors.append(
                        f"Step {i}: 'type' must be 'screen' or 'prototype', got '{step_type}'"
                    )
                variant = step.get("variant")
                if native and (step_type != "screen" or variant not in NATIVE_STEP_VARIANTS):
                    errors.append(
                        f"Step {i}: a native-app test only has screen steps with variant "
                        "'instruction', 'task' or 'question'"
                    )
                    continue
                if step_type == "screen" and variant is not None and variant not in VALID_STEP_VARIANTS:
                    errors.append(
                        f"Step {i}: 'variant' must be one of {sorted(VALID_STEP_VARIANTS)}, got '{variant}'"
                    )
                if "url" in step and not (isinstance(step["url"], str) and step["url"]):
                    errors.append(f"Step {i}: 'url' must be a non-empty string")
                # Like the ai-question fields, `usertests get` prints it as null on every step.
                success_signal = step.get("success_signal")
                if success_signal is not None:
                    if step_type != "prototype":
                        errors.append(
                            f"Step {i}: 'success_signal' is only allowed on prototype steps"
                        )
                    elif not (
                        isinstance(success_signal, str) and SIGNAL_NAME.match(success_signal)
                    ):
                        errors.append(
                            f"Step {i}: 'success_signal' must be a name of letters, digits, "
                            "'-' and '_' (e.g. order-confirmed)"
                        )
                is_ai_question = step_type == "screen" and variant == "ai-question"
                if is_ai_question:
                    text = step.get("text")
                    if not (isinstance(text, str) and text.strip()):
                        errors.append(
                            f"Step {i}: ai-question steps need a non-empty 'text' (the question)"
                        )
                    max_follow_ups = step.get("max_follow_ups")
                    if max_follow_ups is not None and (
                        isinstance(max_follow_ups, bool)
                        or not isinstance(max_follow_ups, int)
                        or max_follow_ups < 0
                    ):
                        errors.append(f"Step {i}: 'max_follow_ups' must be a non-negative integer")
                    probe_for = step.get("probe_for")
                    if probe_for is not None and not isinstance(probe_for, str):
                        errors.append(f"Step {i}: 'probe_for' must be a string")
                else:
                    # `usertests get` prints them as null on every step; only values count.
                    for field in ("probe_for", "max_follow_ups"):
                        if step.get(field) is not None:
                            errors.append(
                                f"Step {i}: '{field}' is only allowed on screen steps with variant 'ai-question'"
                            )

    ai_moderator = data.get("ai_moderator")
    if ai_moderator is not None and not isinstance(ai_moderator, bool):
        errors.append("'ai_moderator' must be true or false")
    if isinstance(steps, list):
        variants = {
            step.get("variant")
            for step in steps
            if isinstance(step, dict) and step.get("type") == "screen"
        }
        has_ai, has_regular = "ai-question" in variants, "question" in variants
        if has_ai and has_regular:
            errors.append(
                "Steps mix 'question' and 'ai-question' — a test asks all its questions one way"
            )
        elif ai_moderator is True and has_regular:
            errors.append("'ai_moderator' is true — question steps need variant 'ai-question'")
        elif ai_moderator is False and has_ai:
            errors.append("'ai_moderator' is false — question steps need variant 'question'")

    screening_questions = data.get("screening_questions")
    if screening_questions is not None:
        if not isinstance(screening_questions, list):
            errors.append("'screening_questions' must be a list")
        else:
            for i, question in enumerate(screening_questions, 1):
                if not isinstance(question, dict) or "text" not in question:
                    errors.append(f"Screening question {i}: must be a mapping with 'text'")
                    continue
                multi_select = question.get("multi_select", False)
                if not isinstance(multi_select, bool):
                    errors.append(
                        f"Screening question {i}: 'multi_select' must be true or false"
                    )
                screener = question.get("screener", False)
                if not isinstance(screener, bool):
                    errors.append(f"Screening question {i}: 'screener' must be true or false")
                    screener = False
                options = question.get("options")
                if not isinstance(options, list) or len(options) < 2:
                    errors.append(f"Screening question {i}: 'options' must list at least 2 options")
                    continue
                qualifying = 0
                if multi_select is True and any(
                    isinstance(o, dict) and o.get("quota") is not None for o in options
                ):
                    errors.append(
                        f"Screening question {i}: 'quota' isn't supported on multi_select questions"
                    )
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
                    quota = option.get("quota")
                    if quota is None or multi_select is True:
                        continue
                    if not isinstance(quota, int) or isinstance(quota, bool) or quota < 1:
                        errors.append(
                            f"Screening question {i}, option {j}: 'quota' must be a positive integer"
                        )
                    elif screener and qualifies is not True:
                        errors.append(
                            f"Screening question {i}, option {j}: 'quota' only works on "
                            "options with 'qualifies: true'"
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
    """Upload any step `image_file` (local path) and replace it with the hosted URL."""
    steps = data.get("steps")
    if not isinstance(steps, list):
        return
    for i, step in enumerate(steps, 1):
        if not isinstance(step, dict) or "image_file" not in step:
            continue
        raw_path = step.pop("image_file")
        if not raw_path:
            continue
        image_path = Path(raw_path)
        if not image_path.is_absolute():
            image_path = (base_dir / image_path).resolve()
        if not image_path.exists():
            console.print(f"[red]Error:[/red] Step {i}: image file not found: {image_path}")
            raise typer.Exit(1)
        try:
            result = client.upload_usertest_image(image_path)
        except ValueError as ve:
            console.print(f"[red]Error:[/red] Step {i}: {ve}")
            raise typer.Exit(1)
        except httpx.HTTPStatusError as he:
            console.print(f"[red]Error:[/red] Step {i}: image upload failed: {_format_api_error(he)}")
            raise typer.Exit(1)
        step["image"] = result["url"]
        console.print(f"[dim]Uploaded image for step {i}: {result['url']}[/dim]")


def _print_snippet_gate_error(e: httpx.HTTPStatusError) -> None:
    try:
        detail = e.response.json().get("detail") or {}
    except Exception:
        detail = {}
    url = detail.get("url", "the prototype URL")
    if detail.get("status") == "unreachable":
        reason = f"could not reach {url} to verify the recording snippet"
    else:
        reason = f"the recording snippet was not found at {url}"
    console.print(f"[red]Error:[/red] Not going live: {reason}.")
    console.print("Without the snippet, participant screens are not recorded.")
    console.print("  - Add the snippet to every page of your prototype: [bold]podojo usertests snippet[/bold]")
    console.print("  - or set [bold]live: false[/bold] to save a draft")
    console.print("  - or re-run with [bold]--allow-missing-snippet[/bold] to go live without screen recording")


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


@app.command("list")
def list_usertests(
    skip: int = typer.Option(0, help="Number of user tests to skip"),
    limit: int = typer.Option(50, help="Max user tests to return"),
):
    """List all user tests."""
    client = PodojoClient()
    try:
        result = client.list_usertests(skip=skip, limit=limit)
    except httpx.HTTPStatusError as e:
        console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    usertests = result.get("usertests", [])
    if not usertests:
        console.print("No user tests found.")
        return

    table = Table(title="User Tests")
    table.add_column("User Test ID", no_wrap=True)
    table.add_column("Title")
    table.add_column("Steps", justify="right")
    table.add_column("Live")
    table.add_column("Responses", justify="right")
    table.add_column("Last Updated")

    for s in usertests:
        live = "[green]Yes[/green]" if s.get("live") else "[dim]No[/dim]"
        count = s.get("response_count") or 0
        max_responses = s.get("max_responses")
        responses = f"{count} / {max_responses}" if max_responses else str(count)
        table.add_row(
            s.get("usertest_id", ""),
            s.get("title", ""),
            str(s.get("step_count", "")),
            live,
            responses,
            s.get("last_updated", ""),
        )

    print_table(console, table)


@app.command("get")
def get_usertest(
    usertest_id: str = typer.Argument(help="User test ID to retrieve"),
):
    """Get a user test and output as YAML."""
    client = PodojoClient()
    try:
        usertest = client.get_usertest(usertest_id)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] User test '{usertest_id}' not found")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    # Remove server-managed fields for a clean editable output
    group = usertest.pop("group", "")
    response_count = usertest.pop("response_count", 0) or 0
    for key in ("quota_counts", "id", "created_at", "created_by", "last_updated"):
        usertest.pop(key, None)
    join_code = usertest.pop("join_code", None)
    store_urls = usertest.pop("recorder_store_urls", None)
    if usertest.get("recording_mode") == "browser":
        usertest.pop("recording_mode")

    # Plain stdout, so `get > file.yaml` round-trips: rich would hard-wrap long
    # lines and eat [markup]. The info lines go to stderr for the same reason.
    typer.echo(yaml.dump(usertest, default_flow_style=False, sort_keys=False, allow_unicode=True))
    max_responses = usertest.get("max_responses")
    if max_responses:
        err_console.print(f"Responses: {response_count} / {max_responses}")
    elif response_count:
        err_console.print(f"Responses: {response_count}")
    if group:
        err_console.print(f"Preview: https://usertests.podojo.com/preview/{group}/{usertest_id}")
        if not join_code:
            err_console.print(f"Live:    https://usertests.podojo.com/{group}?test={usertest_id}")
    for line in _how_to_join(join_code, store_urls):
        err_console.print(line, markup=False)


def _how_to_join(join_code: str | None, store_urls: dict | None) -> list[str]:
    """What an invite to a native-app test has to carry: the recorder's store
    links and the test's join code."""
    if not join_code:
        return []
    store_urls = store_urls or {}
    return [
        f"Join code: {join_code}",
        "Testers install User Test Recorder and enter the code:",
        f"  iPhone:  {store_urls.get('ios', '')}",
        f"  Android: {store_urls.get('android', '')}",
    ]


def _quota_status(usertest: dict) -> dict:
    """Work out each quota's fill level and why a closed test closed."""
    counts = usertest.get("quota_counts") or []
    quotas = []
    closed_question = None
    for qi, question in enumerate(usertest.get("screening_questions") or []):
        if question.get("multi_select"):
            continue
        screener = question.get("screener", False)
        question_counts = counts[qi] if qi < len(counts) else []
        passing = []
        for oi, option in enumerate(question.get("options") or []):
            if screener and not option.get("qualifies"):
                continue
            count = question_counts[oi] if oi < len(question_counts) else 0
            quota = option.get("quota")
            passing.append(
                {
                    "text": option["text"],
                    "count": count,
                    "quota": quota,
                    "full": quota is not None and count >= quota,
                    "left": None if quota is None else max(quota - count, 0),
                }
            )
        if not any(o["quota"] is not None for o in passing):
            continue
        quotas.append({"question": question["text"], "options": passing})
        if closed_question is None and all(o["full"] for o in passing):
            closed_question = question["text"]

    live = bool(usertest.get("live"))
    max_responses = usertest.get("max_responses")
    response_count = usertest.get("response_count") or 0
    closed_reason = None
    if not live:
        if closed_question is not None:
            closed_reason = f'every answer to "{closed_question}" is full'
        elif max_responses and response_count >= max_responses:
            closed_reason = "max responses reached"
    status = {
        "usertest_id": usertest.get("usertest_id"),
        "title": usertest.get("title"),
        "live": live,
        "response_count": response_count,
        "max_responses": max_responses,
        "closed_reason": closed_reason,
        "quotas": quotas,
    }
    if usertest.get("join_code"):
        status["join_code"] = usertest["join_code"]
    return status


@app.command("status")
def usertest_status(
    usertest_id: str = typer.Argument(help="User test ID to check"),
    as_json: bool = typer.Option(False, "--json", help="Output as JSON"),
):
    """Show how far a user test is: responses and how full each quota is."""
    client = PodojoClient()
    try:
        usertest = client.get_usertest(usertest_id)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] User test '{usertest_id}' not found")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    status = _quota_status(usertest)
    if as_json:
        typer.echo(json.dumps(status, indent=2, ensure_ascii=False))
        return

    typer.echo(f"{status['title']} · {'Live' if status['live'] else 'Not live'}")
    if status.get("join_code"):
        typer.echo(f"Join code: {status['join_code']}")
    if status["closed_reason"]:
        typer.echo(f"Closed automatically: {status['closed_reason']}")
    if status["max_responses"]:
        typer.echo(f"Responses: {status['response_count']} / {status['max_responses']}")
    else:
        typer.echo(f"Responses: {status['response_count']}")
    all_options = [o for q in status["quotas"] for o in q["options"]]
    if all_options:
        typer.echo("")
    text_width = max((len(o["text"]) for o in all_options), default=0)
    count_width = max((len(str(o["count"])) for o in all_options), default=0)
    quota_width = max((len(str(o["quota"])) for o in all_options if o["quota"]), default=0)
    for quota in status["quotas"]:
        typer.echo(quota["question"])
        for o in quota["options"]:
            progress = f"{o['count']:>{count_width}}"
            if o["quota"] is None:
                note = "no limit"
                progress = f"{progress}   {'':>{quota_width}}"
            else:
                progress = f"{progress} / {o['quota']:>{quota_width}}"
                note = "full" if o["full"] else f"{o['left']} left"
            typer.echo(f"  {o['text']:<{text_width}}  {progress}  {note}")


@app.command("create")
def create_usertest(
    from_file: Path = typer.Option(..., "--from-file", "-f", help="YAML file with user test config"),
    allow_missing_snippet: bool = typer.Option(
        False,
        "--allow-missing-snippet",
        help="Go live even though the prototype lacks the recording snippet (screens won't be recorded)",
    ),
):
    """Create a new user test from a YAML file."""
    data = _load_yaml(from_file)

    errors = validate_usertest_data(data)
    if errors:
        console.print("[red]Validation errors:[/red]")
        for err in errors:
            console.print(f"  {err}")
        raise typer.Exit(1)

    if "project_name" not in data:
        data["project_name"] = data["usertest_id"]

    client = PodojoClient()
    _resolve_image_files(data, from_file.parent, client)
    try:
        result = client.create_usertest(data, skip_snippet_check=allow_missing_snippet)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 409:
            console.print(f"[red]Error:[/red] User test '{data.get('usertest_id')}' already exists")
        elif e.response.status_code == 412:
            _print_snippet_gate_error(e)
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    usertest_id = result.get("usertest_id", "")
    group = result.get("group", "")
    console.print(f"[green]Created user test:[/green] {usertest_id}")
    if group:
        console.print(f"  Preview: https://usertests.podojo.com/preview/{group}/{usertest_id}")
    if data.get("recording_mode") == "native-app":
        for line in _how_to_join(result.get("join_code"), result.get("recorder_store_urls")):
            console.print(f"  {line}", markup=False)
        return
    if group:
        console.print(f"  Live:    https://usertests.podojo.com/{group}?test={usertest_id}")
    console.print(
        "\n[dim]To record participants' screens, every page of your prototype needs "
        "the recording snippet.\n"
        "Run [bold]podojo usertests snippet[/bold] to print it.[/dim]"
    )


@app.command("update")
def update_usertest(
    usertest_id: str = typer.Argument(help="User test ID to update"),
    from_file: Path = typer.Option(..., "--from-file", "-f", help="YAML file with fields to update"),
    allow_missing_snippet: bool = typer.Option(
        False,
        "--allow-missing-snippet",
        help="Go live even though the prototype lacks the recording snippet (screens won't be recorded)",
    ),
):
    """Update a user test from a YAML file (partial updates OK)."""
    data = _load_yaml(from_file)

    client = PodojoClient()
    _resolve_image_files(data, from_file.parent, client)
    try:
        result = client.update_usertest(usertest_id, data, skip_snippet_check=allow_missing_snippet)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] User test '{usertest_id}' not found")
        elif e.response.status_code == 412:
            _print_snippet_gate_error(e)
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    console.print(f"[green]Updated user test:[/green] {result.get('usertest_id', usertest_id)}")


@app.command("delete")
def delete_usertest(
    usertest_id: str = typer.Argument(help="User test ID to delete"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
):
    """Delete a user test."""
    if not yes:
        typer.confirm(f"Delete user test '{usertest_id}'?", abort=True)

    client = PodojoClient()
    try:
        client.delete_usertest(usertest_id)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Error:[/red] User test '{usertest_id}' not found")
        else:
            console.print(f"[red]Error:[/red] {_format_api_error(e)}")
        raise typer.Exit(1)

    console.print(f"[green]Deleted user test:[/green] {usertest_id}")


@app.command("validate")
def validate(
    file: Path = typer.Argument(help="YAML file to validate"),
):
    """Validate a user test YAML file without creating it."""
    data = _load_yaml(file)

    errors = validate_usertest_data(data)
    if errors:
        console.print("[red]Validation errors:[/red]")
        for err in errors:
            console.print(f"  {err}")
        raise typer.Exit(1)

    console.print("[green]Valid user test config.[/green]")


@app.command("example")
def example(
    native: bool = typer.Option(
        False, "--native", help="Print the template for a test of a live app on the phone"
    ),
):
    """Print an example user test YAML template."""
    print(EXAMPLE_NATIVE_YAML if native else EXAMPLE_YAML)


@app.command("snippet")
def snippet():
    """Print the recording snippet: two script tags for every page, plus recorder.js."""
    print(RECORDER_SNIPPET)
