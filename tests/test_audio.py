from podojo_cli.main import app

URL = "http://test.local/api/v1/audio/batch-1"


def test_download_audio(runner, httpx_mock, tmp_path):
    httpx_mock.add_response(method="GET", url=URL, content=b"mp3")
    path = tmp_path / "interview.mp3"

    result = runner.invoke(app, ["audio", "download", "batch-1", "-o", str(path)])

    assert result.exit_code == 0
    assert path.read_bytes() == b"mp3"


def test_download_audio_defaults_to_the_batch_id(runner, httpx_mock, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    httpx_mock.add_response(method="GET", url=URL, content=b"mp3")

    result = runner.invoke(app, ["audio", "download", "batch-1"])

    assert result.exit_code == 0
    assert (tmp_path / "batch-1.mp3").read_bytes() == b"mp3"


def test_download_audio_shows_why_there_is_none(runner, httpx_mock, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    httpx_mock.add_response(
        method="GET", url=URL, status_code=404, json={"detail": "No recording found for this interview"}
    )

    result = runner.invoke(app, ["audio", "download", "batch-1"])

    assert result.exit_code == 1
    assert "No recording found for this interview" in result.output
    assert list(tmp_path.iterdir()) == []
