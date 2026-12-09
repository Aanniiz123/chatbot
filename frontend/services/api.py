import json
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request as URLRequest, urlopen

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BACKEND_BASE_URL = os.environ.get("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")


def request_json(
    method: str,
    path: str,
    token: str | None = None,
    body: dict | None = None,
    timeout: int = 15,
) -> object | None:
    headers: dict[str, str] = {"Accept": "application/json"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    backend_request = URLRequest(
        f"{BACKEND_BASE_URL}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    with urlopen(backend_request, timeout=timeout) as response:
        raw = response.read()
        if not raw:
            return None
        return json.loads(raw.decode("utf-8"))


def session_path(session_id: str, suffix: str) -> str:
    return f"/chat/{quote(session_id, safe='')}{suffix}"
