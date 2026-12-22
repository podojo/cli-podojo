from podojo_cli.main import app


def test_list_transcripts(runner, httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/projects/Alpha/transcripts",
        json={
            "project": "Alpha",
            "total": 2,
            "interviews": [
                {
                    "batch_id": "batch-1",
                    "batch_name": "session_1",
                    "date": "2026-05-01T12:00:00",
                },
                {
                    "batch_id": "batch-2",
                    "batch_name": "session_2",
                    "date": "2026-05-02T12:00:00",
                },
            ],
        },
    )

    result = runner.invoke(app, ["transcripts", "list", "Alpha"])

    assert result.exit_code == 0
    assert "batch-1" in result.output
    assert "session_2" in result.output


def test_list_transcripts_shows_quality_once_a_session_was_checked(runner, httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/projects/Alpha/transcripts",
        json={
            "project": "Alpha",
            "total": 2,
            "interviews": [
                {"batch_id": "batch-1", "batch_name": "session_1", "quality_check": {"verdict": "poor"}},
                {"batch_id": "batch-2", "batch_name": "session_2", "quality_check": None},
            ],
        },
    )

    result = runner.invoke(app, ["transcripts", "list", "Alpha"])

    assert result.exit_code == 0
    assert "Quality" in result.output and "poor" in result.output


BATCH_ID = "62d1b9bf-8f03-41d1-b5e0-d0c4bd0e7eb6"


def test_list_transcripts_keeps_batch_ids_whole_off_terminal(runner, httpx_mock, monkeypatch):
    monkeypatch.setenv("COLUMNS", "80")
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/projects/Alpha/transcripts",
        json={
            "project": "Alpha",
            "total": 1,
            "interviews": [
                {"batch_id": BATCH_ID, "batch_name": "RapidUsertest 32721 1 (3)", "date": "2026-09-17T14:10:00"},
            ],
        },
    )

    result = runner.invoke(app, ["transcripts", "list", "Alpha"])

    assert result.exit_code == 0
    assert BATCH_ID in result.output
    assert "RapidUsertest 32721 1 (3)" in result.output


def test_download_all_transcripts(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/projects/Alpha/transcripts",
        json={
            "project": "Alpha",
            "total": 3,
            "interviews": [
                {"batch_id": BATCH_ID, "batch_name": "Session 1/2"},
                {"batch_id": "batch-2", "batch_name": "[DE] session_2"},
                {"batch_id": "batch-3", "batch_name": "session_3"},
            ],
        },
    )
    httpx_mock.add_response(
        method="GET", url=f"http://test.local/api/v1/projects/Alpha/transcripts/{BATCH_ID}", text="Hello"
    )
    httpx_mock.add_response(
        method="GET", url="http://test.local/api/v1/projects/Alpha/transcripts/batch-2", text="Hallo"
    )
    httpx_mock.add_response(
        method="GET", url="http://test.local/api/v1/projects/Alpha/transcripts/batch-3", text=""
    )
    folder = tmp_path / "transcripts"

    result = runner.invoke(app, ["transcripts", "download", "Alpha", "--all", "-o", str(folder)])

    assert result.exit_code == 0
    assert (folder / f"Session 1_2 - {BATCH_ID}.txt").read_text() == "Hello"
    assert (folder / "[DE] session_2 - batch-2.txt").read_text() == "Hallo"
    assert sorted(p.name for p in folder.iterdir()) == [f"Session 1_2 - {BATCH_ID}.txt", "[DE] session_2 - batch-2.txt"]
    assert "Downloaded 2 transcripts" in result.output
    assert "No transcript yet: session_3" in result.output


def test_download_transcript_needs_batch_id_or_all(runner):
    for args in (["Alpha"], ["Alpha", "batch-1", "--all"]):
        result = runner.invoke(app, ["transcripts", "download", *args])

        assert result.exit_code == 1
        assert "Pass either a batch ID or --all" in result.output


def test_download_all_transcripts_splits_studies_into_folders(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/projects/Alpha/transcripts",
        json={
            "project": "Alpha",
            "total": 3,
            "interviews": [
                {"batch_id": "batch-1", "batch_name": "s1", "study_type": "usertest", "study_id": "checkout-ng-v1"},
                {"batch_id": "batch-2", "batch_name": "s2", "study_type": "ai-interview", "study_id": "checkout-pt-v1"},
                {"batch_id": "batch-3", "batch_name": "upload"},
            ],
        },
    )
    for batch_id in ("batch-1", "batch-2", "batch-3"):
        httpx_mock.add_response(
            method="GET", url=f"http://test.local/api/v1/projects/Alpha/transcripts/{batch_id}", text=batch_id
        )
    folder = tmp_path / "transcripts"

    result = runner.invoke(app, ["transcripts", "download", "Alpha", "--all", "-o", str(folder)])

    assert result.exit_code == 0
    assert (folder / "checkout-ng-v1" / "s1 - batch-1.txt").read_text() == "batch-1"
    assert (folder / "checkout-pt-v1" / "s2 - batch-2.txt").read_text() == "batch-2"
    assert (folder / "upload - batch-3.txt").read_text() == "batch-3"
    assert "Downloaded 3 transcripts" in result.output


def test_download_all_transcripts_of_one_study_stays_flat(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/projects/Alpha/transcripts",
        json={
            "project": "Alpha",
            "total": 1,
            "interviews": [{"batch_id": "batch-1", "batch_name": "s1", "study_id": "checkout-ng-v1"}],
        },
    )
    httpx_mock.add_response(
        method="GET", url="http://test.local/api/v1/projects/Alpha/transcripts/batch-1", text="Hi"
    )

    result = runner.invoke(app, ["transcripts", "download", "Alpha", "--all", "-o", str(tmp_path)])

    assert result.exit_code == 0
    assert (tmp_path / "s1 - batch-1.txt").read_text() == "Hi"


def test_list_transcripts_shows_study(runner, httpx_mock, monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")
    httpx_mock.add_response(
        method="GET",
        url="http://test.local/api/v1/projects/Alpha/transcripts",
        json={
            "project": "Alpha",
            "total": 1,
            "interviews": [{"batch_id": "batch-1", "batch_name": "s1", "study_id": "checkout-ng-v1"}],
        },
    )

    result = runner.invoke(app, ["transcripts", "list", "Alpha"])

    assert result.exit_code == 0
    assert "Study" in result.output
    assert "checkout-ng-v1" in result.output
