import json

import pytest
import yaml

from podojo_cli.main import app


VALID_USERTEST_YAML = """\
usertest_id: test-usertest-1
client: Test Corp
title: Test User Test
logo: https://example.com/logo.png
prototype_url: https://example.com/proto
steps:
  - type: screen
    variant: question
    title: First Question
    text: What do you see?
  - type: prototype
    title: Try the Flow
"""

LIST_RESPONSE = {
    "usertests": [
        {
            "usertest_id": "ut-1",
            "title": "User Test One",
            "client": "Acme",
            "step_count": 3,
            "live": True,
            "max_responses": 20,
            "response_count": 7,
            "last_updated": "2026-03-01T12:00:00",
        },
        {
            "usertest_id": "ut-2",
            "title": "User Test Two",
            "client": "Beta",
            "step_count": 5,
            "live": False,
            "last_updated": "2026-03-02T12:00:00",
        },
    ],
    "total": 2,
}

GET_RESPONSE = {
    "id": "abc123",
    "usertest_id": "ut-1",
    "title": "User Test One",
    "client": "Acme",
    "logo": "https://example.com/logo.png",
    "prototype_url": "https://example.com/proto",
    "steps": [{"type": "screen", "variant": "question", "title": "Q1"}],
    "group": "test-group",
    "max_responses": 20,
    "response_count": 7,
    "created_at": "2026-03-01T12:00:00",
    "created_by": "user@example.com",
    "last_updated": "2026-03-01T12:00:00",
}


def test_list_usertests(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests?skip=0&limit=50",
        json=LIST_RESPONSE,
    )

    result = runner.invoke(app, ["usertests", "list"])

    assert result.exit_code == 0
    assert "User Test One" in result.output
    assert "User Test Two" in result.output
    assert "7 / 20" in result.output


def test_list_usertests_empty(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests?skip=0&limit=50",
        json={"usertests": [], "total": 0},
    )

    result = runner.invoke(app, ["usertests", "list"])

    assert result.exit_code == 0
    assert "No user tests found" in result.output


def test_get_usertest(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json=GET_RESPONSE,
    )

    result = runner.invoke(app, ["usertests", "get", "ut-1"])

    assert result.exit_code == 0
    assert "usertest_id: ut-1" in result.output
    assert "title: User Test One" in result.output
    # max_responses is editable config; response_count is server-managed and
    # shown as a progress line instead
    assert "max_responses: 20" in result.output
    assert "response_count" not in result.output
    assert "Responses: 7 / 20" in result.output
    # Server-managed fields should be stripped
    assert "created_at" not in result.output
    assert "created_by" not in result.output
    # URLs should be displayed
    assert "https://usertests.podojo.com/preview/test-group/ut-1" in result.output
    assert "https://usertests.podojo.com/test-group?test=ut-1" in result.output


def test_get_usertest_stdout_round_trips(runner, httpx_mock):
    long_url = "https://uxr-prototypes.static.boltable.eu/_t/y2eb-2jft-ekzv-cn53/price-lock-test/1.html"
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json={
            **GET_RESPONSE,
            "prototype_url": long_url,
            "welcome_text": "Tap [Continue] when you are ready",
        },
    )

    result = runner.invoke(app, ["usertests", "get", "ut-1"])

    data = yaml.safe_load(result.stdout)
    assert data["prototype_url"] == long_url
    assert data["welcome_text"] == "Tap [Continue] when you are ready"
    assert "Responses" not in data and "Preview" not in data and "Live" not in data
    assert "Preview: https://usertests.podojo.com/preview/test-group/ut-1" in result.stderr


def test_get_usertest_not_found(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/nonexistent",
        status_code=404,
        json={"detail": "User test not found"},
    )

    result = runner.invoke(app, ["usertests", "get", "nonexistent"])

    assert result.exit_code == 1
    assert "not found" in result.output


def test_create_usertest(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML)

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests",
        method="POST",
        json={"usertest_id": "test-usertest-1", "id": "abc123", "group": "test-group"},
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 0
    assert "test-usertest-1" in result.output
    assert "https://usertests.podojo.com/preview/test-group/test-usertest-1" in result.output
    assert "https://usertests.podojo.com/test-group?test=test-usertest-1" in result.output
    assert "podojo usertests snippet" in result.output


def test_create_usertest_collect_contact(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "collect_contact: true\n")

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests",
        method="POST",
        json={"usertest_id": "test-usertest-1", "id": "abc123", "group": "test-group"},
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 0
    request = httpx_mock.get_requests()[-1]
    import json

    assert json.loads(request.content)["collect_contact"] is True


def test_create_usertest_file_not_found(runner):
    result = runner.invoke(app, ["usertests", "create", "-f", "/nonexistent/usertest.yaml"])

    assert result.exit_code == 1
    assert "File not found" in result.output


def test_create_usertest_invalid_yaml(runner, tmp_path):
    yaml_file = tmp_path / "bad.yaml"
    yaml_file.write_text(":\n  invalid: [yaml\n  broken")

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "Invalid YAML" in result.output


def test_create_usertest_missing_fields(runner, tmp_path):
    yaml_file = tmp_path / "incomplete.yaml"
    yaml_file.write_text("title: Just a title\n")

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "Missing required field" in result.output
    assert "'usertest_id'" in result.output


def test_create_usertest_invalid_step_type(runner, tmp_path):
    yaml_file = tmp_path / "badstep.yaml"
    yaml_file.write_text(
        "usertest_id: test\n"
        "client: Test\n"
        "title: Test\n"
        "logo: https://example.com/logo.png\n"
        "prototype_url: https://example.com/proto\n"
        "steps:\n"
        "  - type: invalid\n"
        "    title: Bad Step\n"
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "'type' must be 'screen' or 'prototype'" in result.output


def test_create_usertest_step_url(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML.replace(
            "  - type: prototype\n    title: Try the Flow\n",
            "  - type: prototype\n"
            "    title: Try the Flow\n"
            "    url: https://example.com/proto?state=basic-active\n",
        )
    )

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests",
        method="POST",
        json={"usertest_id": "test-usertest-1", "id": "abc123", "group": "test-group"},
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 0


def test_create_usertest_step_url_empty(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML.replace(
            "  - type: prototype\n    title: Try the Flow\n",
            "  - type: prototype\n    title: Try the Flow\n    url: \"\"\n",
        )
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "'url' must be a non-empty string" in result.output


def test_create_usertest_step_url_not_string(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML.replace(
            "  - type: prototype\n    title: Try the Flow\n",
            "  - type: prototype\n    title: Try the Flow\n    url: 123\n",
        )
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "'url' must be a non-empty string" in result.output


def test_create_usertest_duplicate(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML)

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests",
        method="POST",
        status_code=409,
        json={"detail": "User test with this ID already exists"},
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "already exists" in result.output


def test_update_usertest(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "update.yaml"
    yaml_file.write_text("title: Updated Title\n")

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        method="PUT",
        json={"usertest_id": "ut-1", "title": "Updated Title"},
    )

    result = runner.invoke(app, ["usertests", "update", "ut-1", "-f", str(yaml_file)])

    assert result.exit_code == 0
    assert "Updated user test" in result.output


def test_update_usertest_not_found(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "update.yaml"
    yaml_file.write_text("title: Updated Title\n")

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/nonexistent",
        method="PUT",
        status_code=404,
        json={"detail": "User test not found"},
    )

    result = runner.invoke(app, ["usertests", "update", "nonexistent", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "not found" in result.output


SNIPPET_GATE_RESPONSE = {
    "detail": {
        "code": "snippet-check-failed",
        "status": "missing",
        "url": "https://example.com/proto",
    }
}


def test_create_usertest_snippet_gate(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "live: true\n")

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests",
        method="POST",
        status_code=412,
        json=SNIPPET_GATE_RESPONSE,
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "recording snippet was not found" in result.output
    assert "https://example.com/proto" in result.output
    assert "--allow-missing-snippet" in result.output


def test_create_usertest_allow_missing_snippet(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "live: true\n")

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests?skip_snippet_check=true",
        method="POST",
        json={"usertest_id": "test-usertest-1", "id": "abc123", "group": "test-group"},
    )

    result = runner.invoke(
        app, ["usertests", "create", "-f", str(yaml_file), "--allow-missing-snippet"]
    )

    assert result.exit_code == 0
    assert "test-usertest-1" in result.output


def test_update_usertest_snippet_gate(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "update.yaml"
    yaml_file.write_text("live: true\n")

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        method="PUT",
        status_code=412,
        json=SNIPPET_GATE_RESPONSE,
    )

    result = runner.invoke(app, ["usertests", "update", "ut-1", "-f", str(yaml_file)])

    assert result.exit_code == 1
    assert "recording snippet was not found" in result.output
    assert "--allow-missing-snippet" in result.output


def test_update_usertest_allow_missing_snippet(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "update.yaml"
    yaml_file.write_text("live: true\n")

    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1?skip_snippet_check=true",
        method="PUT",
        json={"usertest_id": "ut-1", "live": True},
    )

    result = runner.invoke(
        app, ["usertests", "update", "ut-1", "-f", str(yaml_file), "--allow-missing-snippet"]
    )

    assert result.exit_code == 0
    assert "Updated user test" in result.output


def test_delete_usertest(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        method="DELETE",
        json={"status": "deleted", "usertest_id": "ut-1"},
    )

    result = runner.invoke(app, ["usertests", "delete", "ut-1", "--yes"])

    assert result.exit_code == 0
    assert "Deleted user test" in result.output


def test_delete_usertest_not_found(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/nonexistent",
        method="DELETE",
        status_code=404,
        json={"detail": "User test not found"},
    )

    result = runner.invoke(app, ["usertests", "delete", "nonexistent", "--yes"])

    assert result.exit_code == 1
    assert "not found" in result.output


def test_validate_valid(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML)

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0
    assert "Valid user test config" in result.output


def test_validate_invalid(runner, tmp_path):
    yaml_file = tmp_path / "bad.yaml"
    yaml_file.write_text("title: Just a title\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "Missing required field" in result.output


def test_validate_max_responses(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "max_responses: 20\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0


def test_validate_max_responses_must_be_positive(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "max_responses: 0\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'max_responses' must be a positive integer" in result.output


def test_validate_max_responses_must_be_an_integer(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "max_responses: twenty\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'max_responses' must be a positive integer" in result.output


def test_validate_required_device(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "required_device: mobile\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0


def test_validate_required_device_rejects_other_values(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "required_device: tablet\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'required_device' must be 'mobile' or 'desktop'" in result.output


@pytest.mark.parametrize("language", ["en", "de"])
def test_validate_language(runner, tmp_path, language):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + f"language: {language}\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0


def test_validate_language_rejects_other_values(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "language: fr\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'language' must be 'en' or 'de'" in result.output


def test_validate_accepts_a_test_without_a_language(runner, tmp_path):
    # `usertests get` prints language: null for tests saved without one.
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(VALID_USERTEST_YAML + "language: null\n")

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0


SCREENING_YAML = VALID_USERTEST_YAML + """\
screening_questions:
  - text: Do you shop online?
    screener: true
    options:
      - text: "Yes"
        qualifies: true
      - text: "No"
  - text: How often do you shop online?
    multi_select: true
    screener: true
    options:
      - text: Never
      - text: Monthly
        qualifies: true
      - text: Weekly
        qualifies: true
rejection_message: You did not meet the research criteria for this study.
"""


def test_validate_with_screening(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(SCREENING_YAML)

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0
    assert "Valid user test config" in result.output


def test_validate_screening_question_needs_two_options(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML
        + "screening_questions:\n"
        + "  - text: Only one way to answer?\n"
        + "    options:\n"
        + "      - text: \"Yes\"\n"
        + "        qualifies: true\n"
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'options' must list at least 2 options" in result.output


def test_validate_screener_needs_a_qualifying_option(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML
        + "screening_questions:\n"
        + "  - text: Nobody can pass this one\n"
        + "    screener: true\n"
        + "    options:\n"
        + "      - text: A\n"
        + "      - text: B\n"
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "needs at least one option with 'qualifies: true'" in result.output


def test_validate_plain_closed_question_needs_no_qualifying_option(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML
        + "screening_questions:\n"
        + "  - text: Which device do you use?\n"
        + "    options:\n"
        + "      - text: Phone\n"
        + "      - text: Laptop\n"
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0
    assert "Valid user test config" in result.output


def test_validate_rejects_mixed_qualifies_without_screener_flag(runner, tmp_path):
    # Non-qualifying options are screener intent; without the flag they would
    # silently stop screening anyone out.
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML
        + "screening_questions:\n"
        + "  - text: Do you shop online?\n"
        + "    options:\n"
        + "      - text: \"Yes\"\n"
        + "        qualifies: true\n"
        + "      - text: \"No\"\n"
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "has non-qualifying options but no 'screener: true'" in result.output


def test_validate_screening_screener_must_be_bool(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML
        + "screening_questions:\n"
        + "  - text: Q\n"
        + "    screener: yep\n"
        + "    options:\n"
        + "      - text: A\n"
        + "      - text: B\n"
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'screener' must be true or false" in result.output


def test_validate_screening_multi_select_must_be_bool(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML
        + "screening_questions:\n"
        + "  - text: Q\n"
        + "    multi_select: yep\n"
        + "    options:\n"
        + "      - text: A\n"
        + "        qualifies: true\n"
        + "      - text: B\n"
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'multi_select' must be true or false" in result.output


def test_validate_screening_option_qualifies_must_be_bool(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML
        + "screening_questions:\n"
        + "  - text: Q\n"
        + "    options:\n"
        + "      - text: A\n"
        + "        qualifies: yep\n"
        + "      - text: B\n"
        + "        qualifies: true\n"
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "'qualifies' must be true or false" in result.output


def test_example(runner):
    result = runner.invoke(app, ["usertests", "example"])

    assert result.exit_code == 0
    assert "usertest_id:" in result.output
    assert "steps:" in result.output
    assert "prototype" in result.output
    assert "screen" in result.output
    assert "screening_questions:" in result.output
    assert "rejection_message:" in result.output


def test_example_validates(runner, tmp_path):
    from podojo_cli.commands.usertests import EXAMPLE_YAML

    yaml_file = tmp_path / "example.yaml"
    yaml_file.write_text(EXAMPLE_YAML)

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0
    assert "Valid user test config" in result.output


def test_snippet(runner):
    result = runner.invoke(app, ["usertests", "snippet"])

    assert result.exit_code == 0
    assert "player-v1.js" in result.output
    assert 'integrity="sha384-' in result.output
    assert '<script src="./recorder.js"></script>' in result.output
    assert "rrweb.record" in result.output
    # the recording must start from recorder.js: Boltable refuses inline scripts
    assert "<script>" not in result.output
    # recorder.js also reports the screens and buttons a designer marked
    assert 'type: "podojo-signal"' in result.output
    assert "data-podojo-on-show" in result.output
    assert "data-podojo-on-click" in result.output
    assert "success_signal: setup-complete" in result.output


def _validate_steps(runner, tmp_path, steps_yaml):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        VALID_USERTEST_YAML.split("steps:")[0] + "steps:\n" + steps_yaml
    )
    return runner.invoke(app, ["usertests", "validate", str(yaml_file)])


def test_validate_ai_question_valid(runner, tmp_path):
    result = _validate_steps(
        runner,
        tmp_path,
        "  - type: screen\n    variant: ai-question\n    title: Pass\n"
        "    text: How did buying the pass go?\n    probe_for: price clarity\n"
        "    max_follow_ups: 0\n",
    )

    assert result.exit_code == 0


def test_validate_ai_question_follow_up_fields_optional(runner, tmp_path):
    result = _validate_steps(
        runner,
        tmp_path,
        "  - type: screen\n    variant: ai-question\n    title: Pass\n    text: How was it?\n",
    )

    assert result.exit_code == 0


def test_validate_ai_question_requires_text(runner, tmp_path):
    result = _validate_steps(
        runner, tmp_path, "  - type: screen\n    variant: ai-question\n    title: Pass\n"
    )

    assert result.exit_code == 1
    assert "non-empty 'text'" in result.output


def test_validate_ai_question_max_follow_ups_must_be_non_negative_int(runner, tmp_path):
    for value in ("-1", "1.5", "two", "true"):
        result = _validate_steps(
            runner,
            tmp_path,
            "  - type: screen\n    variant: ai-question\n    title: Pass\n"
            f"    text: How was it?\n    max_follow_ups: {value}\n",
        )

        assert result.exit_code == 1, value
        assert "max_follow_ups" in result.output


def test_validate_ai_question_probe_for_must_be_string(runner, tmp_path):
    result = _validate_steps(
        runner,
        tmp_path,
        "  - type: screen\n    variant: ai-question\n    title: Pass\n"
        "    text: How was it?\n    probe_for: 5\n",
    )

    assert result.exit_code == 1
    assert "'probe_for' must be a string" in result.output


def test_validate_probe_for_rejected_on_other_steps(runner, tmp_path):
    result = _validate_steps(
        runner,
        tmp_path,
        "  - type: screen\n    variant: question\n    title: Q\n    text: Hi\n"
        "    probe_for: x\n    max_follow_ups: 2\n",
    )

    assert result.exit_code == 1
    assert "'probe_for' is only allowed" in result.output
    assert "'max_follow_ups' is only allowed" in result.output


def test_validate_null_ai_question_fields_on_other_steps(runner, tmp_path):
    # `usertests get` prints every stored step with these keys, so a fetched
    # config must validate again unchanged.
    result = _validate_steps(
        runner,
        tmp_path,
        "  - type: prototype\n    title: Task\n    probe_for: null\n    max_follow_ups: null\n",
    )

    assert result.exit_code == 0


def test_validate_success_signal_on_a_prototype_step(runner, tmp_path):
    result = _validate_steps(
        runner, tmp_path, "  - type: prototype\n    title: Task\n    success_signal: order-confirmed\n"
    )

    assert result.exit_code == 0


def test_validate_success_signal_rejected_on_screen_steps(runner, tmp_path):
    result = _validate_steps(
        runner,
        tmp_path,
        "  - type: screen\n    variant: task\n    title: Task\n    success_signal: order-confirmed\n",
    )

    assert result.exit_code == 1
    assert "'success_signal' is only allowed on prototype steps" in result.output


def test_validate_success_signal_must_be_a_plain_name(runner, tmp_path):
    for value in ('"order confirmed"', "5", '""'):
        result = _validate_steps(
            runner, tmp_path, f"  - type: prototype\n    title: Task\n    success_signal: {value}\n"
        )

        assert result.exit_code == 1
        assert "'success_signal' must be a name" in result.output


def test_validate_null_success_signal_on_other_steps(runner, tmp_path):
    # `usertests get` prints every stored step with this key.
    result = _validate_steps(
        runner, tmp_path, "  - type: screen\n    variant: task\n    title: Task\n    success_signal: null\n"
    )

    assert result.exit_code == 0


AI_QUESTION_STEP = "  - type: screen\n    variant: ai-question\n    title: Pass\n    text: How was it?\n"
QUESTION_STEP = "  - type: screen\n    variant: question\n    title: Home\n"
TASK_STEP = "  - type: screen\n    variant: task\n    title: Find the return policy\n"


def test_validate_rejects_mixed_question_variants(runner, tmp_path):
    result = _validate_steps(runner, tmp_path, AI_QUESTION_STEP + QUESTION_STEP)

    assert result.exit_code == 1
    assert "Steps mix 'question' and 'ai-question'" in result.output


def test_validate_ai_moderator_fits_the_question_steps(runner, tmp_path):
    for steps, ai_moderator in (
        (AI_QUESTION_STEP + TASK_STEP, "true"),
        (QUESTION_STEP + TASK_STEP, "false"),
        (TASK_STEP, "true"),
    ):
        result = _validate_steps(runner, tmp_path, steps + f"ai_moderator: {ai_moderator}\n")

        assert result.exit_code == 0, result.output


def test_validate_rejects_question_steps_that_do_not_fit_ai_moderator(runner, tmp_path):
    on = _validate_steps(runner, tmp_path, QUESTION_STEP + "ai_moderator: true\n")
    off = _validate_steps(runner, tmp_path, AI_QUESTION_STEP + "ai_moderator: false\n")

    assert on.exit_code == 1
    assert "question steps need variant 'ai-question'" in on.output
    assert off.exit_code == 1
    assert "question steps need variant 'question'" in off.output


def test_validate_ai_moderator_must_be_bool(runner, tmp_path):
    result = _validate_steps(runner, tmp_path, TASK_STEP + "ai_moderator: maybe\n")

    assert result.exit_code == 1
    assert "'ai_moderator' must be true or false" in result.output


def test_example_template_validates(runner, tmp_path):
    example = runner.invoke(app, ["usertests", "example"])
    yaml_file = tmp_path / "example.yaml"
    yaml_file.write_text(example.output)

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert "variant: ai-question" in example.output
    assert "ai_moderator: true" in example.output
    assert result.exit_code == 0


def _quota_yaml(question: str) -> str:
    return VALID_USERTEST_YAML + "screening_questions:\n" + question


def test_validate_quota_valid(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        _quota_yaml(
            "  - text: How long?\n"
            "    options:\n"
            "      - text: Short\n"
            "        quota: 5\n"
            "      - text: Long\n"
            "        quota: null\n"
            "  - text: Abandoned a purchase?\n"
            "    screener: true\n"
            "    options:\n"
            "      - text: \"Yes\"\n"
            "        qualifies: true\n"
            "        quota: 10\n"
            "      - text: \"No\"\n"
        )
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 0
    assert "Valid user test config" in result.output


def test_validate_quota_must_be_a_positive_integer(runner, tmp_path):
    for bad in ("0", "-2", "1.5", "true", "many"):
        yaml_file = tmp_path / "usertest.yaml"
        yaml_file.write_text(
            _quota_yaml(
                "  - text: How long?\n"
                "    options:\n"
                "      - text: Short\n"
                f"        quota: {bad}\n"
                "      - text: Long\n"
            )
        )

        result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

        assert result.exit_code == 1, bad
        assert "Screening question 1, option 1: 'quota' must be a positive integer" in result.output


def test_validate_quota_rejected_on_multi_select(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        _quota_yaml(
            "  - text: Which devices?\n"
            "    multi_select: true\n"
            "    options:\n"
            "      - text: Phone\n"
            "        quota: 5\n"
            "      - text: Laptop\n"
            "        quota: 5\n"
        )
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert result.output.count("'quota' isn't supported on multi_select questions") == 1
    assert "Screening question 1: 'quota' isn't supported on multi_select questions" in result.output


def test_validate_quota_on_screener_needs_qualifying_option(runner, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(
        _quota_yaml(
            "  - text: Abandoned a purchase?\n"
            "    screener: true\n"
            "    options:\n"
            "      - text: \"Yes\"\n"
            "        qualifies: true\n"
            "      - text: \"No\"\n"
            "        quota: 3\n"
        )
    )

    result = runner.invoke(app, ["usertests", "validate", str(yaml_file)])

    assert result.exit_code == 1
    assert "Screening question 1, option 2: 'quota' only works on" in result.output
    assert "'qualifies: true'" in result.output


def test_get_usertest_drops_quota_counts(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json={**GET_RESPONSE, "quota_counts": [[1, 2]]},
    )

    result = runner.invoke(app, ["usertests", "get", "ut-1"])

    assert result.exit_code == 0
    assert "quota_counts" not in result.stdout


STATUS_RESPONSE = {
    **GET_RESPONSE,
    "title": "Customer onboarding test",
    "live": True,
    "max_responses": None,
    "response_count": 12,
    "screening_questions": [
        {
            "text": "How long have you been a customer?",
            "options": [
                {"text": "Less than 1 year", "quota": 5},
                {"text": "1–3 years", "quota": 5},
                {"text": "More than 3 years", "quota": 5},
            ],
        },
        {"text": "Plain question?", "options": [{"text": "A"}, {"text": "B"}]},
        {
            "text": "Are you a buyer?",
            "screener": True,
            "options": [
                {"text": "Yes", "qualifies": True, "quota": 10},
                {"text": "Sometimes", "qualifies": True},
                {"text": "No"},
            ],
        },
    ],
    "quota_counts": [[5, 3, 4], [0, 0], [2, 6, 9]],
}


def test_status_live_with_quotas(runner, httpx_mock):
    httpx_mock.add_response(url="http://test.local/api/v1/usertests/ut-1", json=STATUS_RESPONSE)

    result = runner.invoke(app, ["usertests", "status", "ut-1"])

    assert result.exit_code == 0
    assert result.stdout == (
        "Customer onboarding test · Live\n"
        "Responses: 12\n"
        "\n"
        "How long have you been a customer?\n"
        "  Less than 1 year   5 /  5  full\n"
        "  1–3 years          3 /  5  2 left\n"
        "  More than 3 years  4 /  5  1 left\n"
        "Are you a buyer?\n"
        "  Yes                2 / 10  8 left\n"
        "  Sometimes          6       no limit\n"
    )


def test_status_closed_by_full_question(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json={
            **STATUS_RESPONSE,
            "live": False,
            "max_responses": 50,
            "quota_counts": [[5, 5, 5], [0, 0], [0, 0, 0]],
        },
    )

    result = runner.invoke(app, ["usertests", "status", "ut-1"])

    lines = result.stdout.splitlines()
    assert lines[0] == "Customer onboarding test · Not live"
    assert lines[1] == 'Closed automatically: every answer to "How long have you been a customer?" is full'
    assert lines[2] == "Responses: 12 / 50"


def test_status_closed_by_max_responses(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json={**STATUS_RESPONSE, "live": False, "max_responses": 12},
    )

    result = runner.invoke(app, ["usertests", "status", "ut-1"])

    assert "Closed automatically: max responses reached" in result.stdout
    assert "Responses: 12 / 12" in result.stdout


def test_status_not_live_without_a_reason(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json={**STATUS_RESPONSE, "live": False},
    )

    result = runner.invoke(app, ["usertests", "status", "ut-1"])

    assert "Not live" in result.stdout
    assert "Closed automatically" not in result.stdout


def test_status_without_quotas(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json={**GET_RESPONSE, "title": "Plain", "live": True, "max_responses": None},
    )

    result = runner.invoke(app, ["usertests", "status", "ut-1"])

    assert result.exit_code == 0
    assert result.stdout == "Plain · Live\nResponses: 7\n"


def test_status_missing_quota_counts_means_zeros(runner, httpx_mock):
    data = {k: v for k, v in STATUS_RESPONSE.items() if k != "quota_counts"}
    httpx_mock.add_response(url="http://test.local/api/v1/usertests/ut-1", json=data)

    result = runner.invoke(app, ["usertests", "status", "ut-1"])

    assert result.exit_code == 0
    assert "  Less than 1 year   0 /  5  5 left" in result.stdout


def test_status_json(runner, httpx_mock):
    httpx_mock.add_response(url="http://test.local/api/v1/usertests/ut-1", json=STATUS_RESPONSE)

    result = runner.invoke(app, ["usertests", "status", "ut-1", "--json"])

    assert result.exit_code == 0
    data = json.loads(result.stdout)
    assert data["usertest_id"] == "ut-1"
    assert data["live"] is True
    assert data["response_count"] == 12
    assert data["max_responses"] is None
    assert data["closed_reason"] is None
    assert [q["question"] for q in data["quotas"]] == [
        "How long have you been a customer?",
        "Are you a buyer?",
    ]
    assert data["quotas"][0]["options"][0] == {
        "text": "Less than 1 year", "count": 5, "quota": 5, "full": True, "left": 0,
    }
    assert data["quotas"][1]["options"][1] == {
        "text": "Sometimes", "count": 6, "quota": None, "full": False, "left": None,
    }


def test_status_not_found(runner, httpx_mock):
    httpx_mock.add_response(url="http://test.local/api/v1/usertests/nope", status_code=404)

    result = runner.invoke(app, ["usertests", "status", "nope"])

    assert result.exit_code == 1
    assert "User test 'nope' not found" in result.output


# --- native-app tests -----------------------------------------------------------------------

NATIVE_USERTEST_YAML = """\
usertest_id: rides-native
title: Booking a ride
recording_mode: native-app
steps:
  - type: screen
    variant: instruction
    title: Welcome
  - type: screen
    variant: task
    title: Plan a ride
  - type: screen
    variant: question
    title: Your impression
"""

RECORDER_STORE_URLS = {
    "ios": "https://apps.apple.com/app/user-test-recorder/id6844508186",
    "android": "https://play.google.com/store/apps/details?id=com.podojo.recorder",
}

NATIVE_GET_RESPONSE = {
    **GET_RESPONSE,
    "usertest_id": "rides-native",
    "recording_mode": "native-app",
    "prototype_url": "",
    "join_code": "K7P42Q",
    "target_app": {
        "name": "Bolt",
        "ios": {"open_url": "bolt://", "store_url": None},
        "android": {"package": "ee.mtakso.client", "store_url": None},
    },
    "recorder_store_urls": RECORDER_STORE_URLS,
}


def _validate(runner, tmp_path, text):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(text)
    return runner.invoke(app, ["usertests", "validate", str(yaml_file)])


def test_validate_native_test_needs_no_prototype(runner, tmp_path):
    result = _validate(runner, tmp_path, NATIVE_USERTEST_YAML)

    assert result.exit_code == 0, result.output


def test_native_example_validates(runner, tmp_path):
    result = runner.invoke(app, ["usertests", "example", "--native"])
    assert result.exit_code == 0
    assert "recording_mode: native-app" in result.output
    assert "prototype_url:" not in result.output

    assert _validate(runner, tmp_path, result.output).exit_code == 0


@pytest.mark.parametrize(
    "extra, message",
    [
        ("prototype_url: https://example.com/proto", "no 'prototype_url'"),
        ("language: de", "English only"),
        ("required_device: mobile", "'required_device' is not for native-app tests"),
        ("ai_moderator: true", "no AI moderator"),
        ("target_app: Uber", "'target_app' must be a mapping"),
        (
            "target_app: {name: Uber, ios: {store_url: 'https://apps.apple.com/app/id1'},"
            " android: {package: com.ubercab}}",
            "ios: open_url",
        ),
        ("target_app: {name: Uber, ios: {open_url: 'uber://'}}", "android: package"),
        (
            "target_app: {ios: {open_url: 'uber://'}, android: {package: com.ubercab}}",
            "needs a 'name'",
        ),
    ],
)
def test_validate_native_test_rejects_what_the_recorder_cannot_run(runner, tmp_path, extra, message):
    result = _validate(runner, tmp_path, f"{NATIVE_USERTEST_YAML}{extra}\n")

    assert result.exit_code == 1
    assert message in " ".join(result.output.split())


def test_validate_native_test_takes_another_target_app(runner, tmp_path):
    target_app = "target_app: {name: Uber, ios: {open_url: 'uber://'}, android: {package: com.ubercab}}"
    result = _validate(runner, tmp_path, f"{NATIVE_USERTEST_YAML}{target_app}\n")

    assert result.exit_code == 0, result.output


@pytest.mark.parametrize(
    "step",
    [
        "{type: prototype, title: Explore}",
        "{type: screen, variant: ai-question, title: Why, text: Why did you stop}",
        "{type: screen, title: No variant}",
    ],
)
def test_validate_native_test_only_has_cards(runner, tmp_path, step):
    result = _validate(runner, tmp_path, f"{NATIVE_USERTEST_YAML}  - {step}\n")

    assert result.exit_code == 1
    assert "Step 4: a native-app test only has screen steps" in " ".join(result.output.split())


def test_validate_browser_test_takes_no_target_app(runner, tmp_path):
    result = _validate(runner, tmp_path, f"{VALID_USERTEST_YAML}target_app: {{name: Uber}}\n")

    assert result.exit_code == 1
    assert "only for tests with 'recording_mode: native-app'" in " ".join(result.output.split())


def test_validate_rejects_an_unknown_recording_mode(runner, tmp_path):
    result = _validate(runner, tmp_path, f"{VALID_USERTEST_YAML}recording_mode: phone\n")

    assert result.exit_code == 1
    assert "'recording_mode' must be 'browser' or 'native-app'" in result.output


def test_create_native_test_prints_how_to_join(runner, httpx_mock, tmp_path):
    yaml_file = tmp_path / "usertest.yaml"
    yaml_file.write_text(NATIVE_USERTEST_YAML)
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests",
        method="POST",
        json={
            "usertest_id": "rides-native",
            "id": "abc123",
            "group": "test-group",
            "join_code": "K7P42Q",
            "recorder_store_urls": RECORDER_STORE_URLS,
        },
    )

    result = runner.invoke(app, ["usertests", "create", "-f", str(yaml_file)])

    assert result.exit_code == 0
    sent = json.loads(httpx_mock.get_request().content)
    assert sent["recording_mode"] == "native-app"
    assert "prototype_url" not in sent
    assert "Join code: K7P42Q" in result.output
    assert RECORDER_STORE_URLS["ios"] in result.output
    assert RECORDER_STORE_URLS["android"] in "".join(result.output.split())
    assert "https://usertests.podojo.com/preview/test-group/rides-native" in result.output
    assert "?test=rides-native" not in result.output
    assert "podojo usertests snippet" not in result.output


def test_get_native_test(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/rides-native", json=NATIVE_GET_RESPONSE
    )

    result = runner.invoke(app, ["usertests", "get", "rides-native"])

    assert result.exit_code == 0
    data = yaml.safe_load(result.stdout)
    assert data["recording_mode"] == "native-app"
    assert data["target_app"]["android"]["package"] == "ee.mtakso.client"
    # Server-managed: shown, but not part of the editable file.
    assert "join_code" not in data and "recorder_store_urls" not in data
    assert "Join code: K7P42Q" in result.stderr
    assert RECORDER_STORE_URLS["ios"] in result.stderr
    assert "preview/test-group/rides-native" in result.stderr
    assert "?test=rides-native" not in result.stderr


def test_get_browser_test_does_not_mention_the_mode(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/ut-1",
        json={**GET_RESPONSE, "recording_mode": "browser"},
    )

    result = runner.invoke(app, ["usertests", "get", "ut-1"])

    assert "recording_mode" not in result.stdout
    assert "Join code" not in result.stderr


def test_status_of_a_native_test_shows_the_join_code(runner, httpx_mock):
    httpx_mock.add_response(
        url="http://test.local/api/v1/usertests/rides-native",
        json={**NATIVE_GET_RESPONSE, "live": True},
        is_reusable=True,
    )

    result = runner.invoke(app, ["usertests", "status", "rides-native"])
    assert "Join code: K7P42Q" in result.output

    result = runner.invoke(app, ["usertests", "status", "rides-native", "--json"])
    assert json.loads(result.output)["join_code"] == "K7P42Q"
