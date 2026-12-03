import json
import os
from urllib.parse import quote
from urllib.request import Request as URLRequest, urlopen

BACKEND_BASE_URL = os.environ.get("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
BACKEND_CHAT_URL = f"{BACKEND_BASE_URL}/chat"
DEFAULT_CHAT_TITLE = "New chat"


def create_session() -> str:
    backend_request = URLRequest(
        f"{BACKEND_BASE_URL}/chat/create_session",
        method="GET",
    )
    with urlopen(backend_request, timeout=15) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not isinstance(result, str) or not result.strip():
        raise ValueError("The chat backend returned an invalid session id.")

    session_id = result.strip()
    if not session_id or len(session_id) > 255:
        raise ValueError("The chat backend returned an invalid session id.")

    return session_id


def load_chat_messages(session_id: str) -> list[dict[str, str]]:
    history_url = f"{BACKEND_BASE_URL}/chat/{quote(session_id, safe='')}/history"
    backend_request = URLRequest(history_url, method="GET")

    with urlopen(backend_request, timeout=15) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not isinstance(result, dict) or not isinstance(result.get("messages"), list):
        raise ValueError("The chat backend returned an invalid history response.")

    messages = result["messages"]
    for message in messages:
        if (
            not isinstance(message, dict)
            or message.get("role") not in {"user", "assistant"}
            or not isinstance(message.get("content"), str)
        ):
            raise ValueError("The chat backend returned an invalid history message.")

    return messages


def send_chat_message(session_id: str, message: str) -> str:
    payload = json.dumps({
        "message": message,
        "session_id": session_id,
    }).encode("utf-8")

    backend_request = URLRequest(
        BACKEND_CHAT_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(backend_request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
        raise ValueError("The chat backend returned an invalid response.")

    return result["reply"]


def clear_chat_checkpoint(session_id: str) -> None:
    backend_request = URLRequest(
        f"{BACKEND_BASE_URL}/chat/{quote(session_id, safe='')}/checkpoint",
        method="DELETE",
    )
    with urlopen(backend_request, timeout=15):
        pass


def title_from_message(message: str) -> str:
    compact = " ".join(message.split())
    if not compact:
        return DEFAULT_CHAT_TITLE
    if len(compact) <= 42:
        return compact
    return f"{compact[:41]}…"
