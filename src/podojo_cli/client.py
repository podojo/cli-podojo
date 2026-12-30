import urllib.parse
from pathlib import Path

import httpx

from . import oauth
from .config import load_config


class PodojoClient:
    def __init__(self):
        config = load_config()
        self.base_url = config["base_url"].rstrip("/") + "/api/v1"
        self.api_key = config["api_key"]

    def _headers(self) -> dict:
        token = self.api_key or oauth.access_token()
        if not token:
            raise oauth.LoginError("Not logged in. Run `podojo auth login`.")
        return {"Authorization": f"Bearer {token}"}

    def list_projects(self, skip: int = 0, limit: int = 50) -> list:
        r = httpx.get(
            f"{self.base_url}/projects",
            params={"skip": skip, "limit": limit},
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()["projects"]

    def create_project(self, name: str, brief: str = "") -> dict:
        r = httpx.post(
            f"{self.base_url}/projects",
            json={"name": name, "brief": brief},
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def upload_interview(
        self,
        project: str,
        file_path: Path,
        audio_only: bool = False,
        batch_name: str | None = None,
    ) -> dict:
        encoded = urllib.parse.quote(project, safe="")
        data = {"audio_only": str(audio_only).lower()}
        if batch_name:
            data["batch_name"] = batch_name
        with file_path.open("rb") as f:
            r = httpx.post(
                f"{self.base_url}/projects/{encoded}/interviews",
                files={"file": (file_path.name, f)},
                data=data,
                headers=self._headers(),
                timeout=httpx.Timeout(None),
            )
        r.raise_for_status()
        return r.json()

    def get_interview_quality(self, batch_id: str) -> dict:
        r = httpx.get(f"{self.base_url}/interviews/{batch_id}/quality", headers=self._headers())
        r.raise_for_status()
        return r.json()

    def set_interview_quality(self, batch_id: str, check: dict) -> dict:
        r = httpx.put(
            f"{self.base_url}/interviews/{batch_id}/quality",
            json=check,
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def list_transcripts(self, project: str) -> dict:
        r = httpx.get(
            f"{self.base_url}/projects/{project}/transcripts",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def download_transcript(self, project: str, batch_id: str) -> str:
        r = httpx.get(
            f"{self.base_url}/projects/{project}/transcripts/{batch_id}",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.text

    def list_videos(self, project: str) -> dict:
        r = httpx.get(
            f"{self.base_url}/projects/{project}/videos",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def get_video_url(self, batch_id: str) -> dict:
        r = httpx.get(
            f"{self.base_url}/videos/{batch_id}",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    # The server converts the recording before it answers.
    AUDIO_TIMEOUT = httpx.Timeout(300.0)

    def download_audio(self, batch_id: str) -> bytes:
        r = httpx.get(
            f"{self.base_url}/audio/{batch_id}",
            headers=self._headers(),
            timeout=self.AUDIO_TIMEOUT,
        )
        r.raise_for_status()
        return r.content

    # Non-English clips wait for the server to translate them, retried once on
    # failure.
    SUBTITLES_TIMEOUT = httpx.Timeout(120.0)

    def get_subtitles(self, batch_id: str, start: str, end: str) -> dict:
        r = httpx.post(
            f"{self.base_url}/videos/{batch_id}/subtitles",
            json={"start": start, "end": end},
            headers=self._headers(),
            timeout=self.SUBTITLES_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()

    def list_usertests(self, skip: int = 0, limit: int = 50) -> dict:
        r = httpx.get(
            f"{self.base_url}/usertests",
            params={"skip": skip, "limit": limit},
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def get_usertest(self, usertest_id: str) -> dict:
        r = httpx.get(
            f"{self.base_url}/usertests/{usertest_id}",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    IMAGE_CONTENT_TYPES = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }

    def upload_usertest_image(self, file_path: Path) -> dict:
        content_type = self.IMAGE_CONTENT_TYPES.get(file_path.suffix.lower())
        if content_type is None:
            raise ValueError(
                f"Unsupported image type '{file_path.suffix}'. Allowed: PNG, JPEG, WebP, GIF."
            )
        with file_path.open("rb") as f:
            r = httpx.post(
                f"{self.base_url}/usertests/images",
                files={"file": (file_path.name, f, content_type)},
                headers=self._headers(),
                timeout=httpx.Timeout(None),
            )
        r.raise_for_status()
        return r.json()

    # Going live triggers a server-side fetch of the prototype (snippet gate),
    # which can take well beyond the default 5s timeout.
    USERTEST_WRITE_TIMEOUT = httpx.Timeout(90.0)

    def create_usertest(self, data: dict, skip_snippet_check: bool = False) -> dict:
        r = httpx.post(
            f"{self.base_url}/usertests",
            json=data,
            params={"skip_snippet_check": "true"} if skip_snippet_check else None,
            headers=self._headers(),
            timeout=self.USERTEST_WRITE_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()

    def update_usertest(self, usertest_id: str, data: dict, skip_snippet_check: bool = False) -> dict:
        r = httpx.put(
            f"{self.base_url}/usertests/{usertest_id}",
            json=data,
            params={"skip_snippet_check": "true"} if skip_snippet_check else None,
            headers=self._headers(),
            timeout=self.USERTEST_WRITE_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()

    def delete_usertest(self, usertest_id: str) -> dict:
        r = httpx.delete(
            f"{self.base_url}/usertests/{usertest_id}",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def list_ai_interviews(self, skip: int = 0, limit: int = 50) -> dict:
        r = httpx.get(
            f"{self.base_url}/ai-interviews",
            params={"skip": skip, "limit": limit},
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def get_ai_interview(self, interview_id: str) -> dict:
        r = httpx.get(
            f"{self.base_url}/ai-interviews/{interview_id}",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def get_ai_interview_preview_key(self, interview_id: str) -> dict:
        r = httpx.get(
            f"{self.base_url}/ai-interviews/{interview_id}/preview-key",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def reset_ai_interview_preview_key(self, interview_id: str) -> dict:
        r = httpx.post(
            f"{self.base_url}/ai-interviews/{interview_id}/preview-key",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()

    def upload_ai_interview_image(self, file_path: Path) -> dict:
        content_type = self.IMAGE_CONTENT_TYPES.get(file_path.suffix.lower())
        if content_type is None:
            raise ValueError(
                f"Unsupported image type '{file_path.suffix}'. Allowed: PNG, JPEG, WebP, GIF."
            )
        with file_path.open("rb") as f:
            r = httpx.post(
                f"{self.base_url}/ai-interviews/images",
                files={"file": (file_path.name, f, content_type)},
                headers=self._headers(),
                timeout=httpx.Timeout(None),
            )
        r.raise_for_status()
        return r.json()

    # Saving a non-English study waits for the server to translate it: about
    # 15s for a large study, retried once on failure.
    AI_INTERVIEW_WRITE_TIMEOUT = httpx.Timeout(120.0)

    def create_ai_interview(self, data: dict) -> dict:
        r = httpx.post(
            f"{self.base_url}/ai-interviews",
            json=data,
            headers=self._headers(),
            timeout=self.AI_INTERVIEW_WRITE_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()

    def update_ai_interview(self, interview_id: str, data: dict) -> dict:
        r = httpx.put(
            f"{self.base_url}/ai-interviews/{interview_id}",
            json=data,
            headers=self._headers(),
            timeout=self.AI_INTERVIEW_WRITE_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()

    def delete_ai_interview(self, interview_id: str) -> dict:
        r = httpx.delete(
            f"{self.base_url}/ai-interviews/{interview_id}",
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.json()
