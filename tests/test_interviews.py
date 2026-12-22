from podojo_cli.main import app


def test_upload_interview(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(
        method="POST",
        url="http://test.local/api/v1/projects/Alpha/interviews",
        json={
            "batch_id": "batch-xyz",
            "filename": "session_20260501120000.mp4",
            "project_name": "Alpha",
            "message": "File successfully uploaded",
        },
    )

    file_path = tmp_path / "session.mp4"
    file_path.write_bytes(b"fake video bytes")

    result = runner.invoke(app, ["interviews", "upload", str(file_path), "--project", "Alpha"])

    assert result.exit_code == 0
    assert "session.mp4" in result.output
    assert "batch-xyz" in result.output


def test_upload_interview_url_encodes_project(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(
        method="POST",
        url="http://test.local/api/v1/projects/Acme%20Q4/interviews",
        json={
            "batch_id": "batch-1",
            "filename": "x.mp4",
            "project_name": "Acme Q4",
            "message": "ok",
        },
    )

    file_path = tmp_path / "x.mp4"
    file_path.write_bytes(b"data")

    result = runner.invoke(app, ["interviews", "upload", str(file_path), "--project", "Acme Q4"])

    assert result.exit_code == 0


def test_upload_interview_unknown_project(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(
        method="POST",
        url="http://test.local/api/v1/projects/Ghost/interviews",
        status_code=404,
        json={"detail": "Project 'Ghost' not found"},
    )

    file_path = tmp_path / "session.mp4"
    file_path.write_bytes(b"fake")

    result = runner.invoke(app, ["interviews", "upload", str(file_path), "--project", "Ghost"])

    assert result.exit_code == 1
    assert "not found" in result.output
    assert "projects create" in result.output


def test_upload_interview_bad_extension(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(
        method="POST",
        url="http://test.local/api/v1/projects/Alpha/interviews",
        status_code=400,
        json={"detail": "File type not allowed"},
    )

    file_path = tmp_path / "notes.txt"
    file_path.write_text("hello")

    result = runner.invoke(app, ["interviews", "upload", str(file_path), "--project", "Alpha"])

    assert result.exit_code == 1
    assert "File type not allowed" in result.output


def test_upload_interview_missing_file(runner, tmp_path):
    missing = tmp_path / "does-not-exist.mp4"

    result = runner.invoke(app, ["interviews", "upload", str(missing), "--project", "Alpha"])

    assert result.exit_code != 0


POOR_CHECK = {
    "verdict": "poor",
    "summary": "Ended every task within seconds.",
    "reasons": [{"code": "no_engagement", "note": "Tasks closed right after opening", "at": "00:41"}],
    "checked_at": "2026-12-22T06:00:00+00:00",
    "checked_by": "quality-check",
}


def test_show_interview_quality(runner, httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/interviews/batch-xyz/quality",
        json={"batch_id": "batch-xyz", "quality_check": POOR_CHECK},
    )

    result = runner.invoke(app, ["interviews", "quality", "batch-xyz"])

    assert result.exit_code == 0
    assert "poor" in result.output and "2026-12-22" in result.output
    assert "Ended every task within seconds." in result.output
    assert "no_engagement at 00:41: Tasks closed right after opening" in result.output


def test_show_interview_quality_unchecked(runner, httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/interviews/batch-xyz/quality",
        json={"batch_id": "batch-xyz", "quality_check": None},
    )

    result = runner.invoke(app, ["interviews", "quality", "batch-xyz"])

    assert result.exit_code == 0
    assert "has not been checked" in result.output


def test_set_interview_quality(runner, httpx_mock):
    httpx_mock.add_response(
        method="PUT",
        url="http://test.local/api/v1/interviews/batch-xyz/quality",
        match_json={
            "verdict": "poor",
            "summary": "Ended every task within seconds.",
            "reasons": [
                {"code": "no_engagement", "at": "00:41", "note": "Tasks closed right after opening"},
                {"code": "silent", "at": None, "note": "Says 12 words"},
            ],
        },
        json={"batch_id": "batch-xyz", "quality_check": POOR_CHECK},
    )

    result = runner.invoke(app, [
        "interviews", "quality", "batch-xyz", "--verdict", "poor",
        "--summary", "Ended every task within seconds.",
        "--reason", "no_engagement@00:41: Tasks closed right after opening",
        "--reason", "silent: Says 12 words",
    ])

    assert result.exit_code == 0
    assert "poor" in result.output


def test_set_interview_quality_ok_overrides_without_reasons(runner, httpx_mock):
    httpx_mock.add_response(
        method="PUT",
        url="http://test.local/api/v1/interviews/batch-xyz/quality",
        match_json={"verdict": "ok", "summary": "", "reasons": []},
        json={"batch_id": "batch-xyz", "quality_check": {"verdict": "ok", "summary": "", "reasons": []}},
    )

    result = runner.invoke(app, ["interviews", "quality", "batch-xyz", "--verdict", "ok"])

    assert result.exit_code == 0
    assert "ok" in result.output


def test_set_interview_quality_poor_needs_summary_and_reason(runner):
    result = runner.invoke(app, ["interviews", "quality", "batch-xyz", "--verdict", "poor"])

    assert result.exit_code != 0
    assert "needs --summary" in result.output


def test_set_interview_quality_rejects_malformed_reason(runner):
    result = runner.invoke(app, [
        "interviews", "quality", "batch-xyz", "--verdict", "poor",
        "--summary", "Rushed.", "--reason", "just some text",
    ])

    assert result.exit_code != 0


def test_interview_quality_not_found(runner, httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/interviews/ghost/quality",
        status_code=404,
        json={"detail": "Interview not found"},
    )

    result = runner.invoke(app, ["interviews", "quality", "ghost"])

    assert result.exit_code == 1
    assert "not found" in result.output
