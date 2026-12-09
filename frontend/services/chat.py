from services.api import request_json, session_path

DEFAULT_CHAT_TITLE = "New chat"


def create_session(token: str) -> str:
    result = request_json("GET", "/chat/create_session", token=token)
    if not isinstance(result, str) or not result.strip():
        raise ValueError("The chat backend returned an invalid session id.")

    session_id = result.strip()
    if not session_id or len(session_id) > 255:
        raise ValueError("The chat backend returned an invalid session id.")

    return session_id


def list_chat_sessions(token: str) -> list[dict[str, str]]:
    result = request_json("GET", "/chat/sessions", token=token)
    if not isinstance(result, dict) or not isinstance(result.get("sessions"), list):
        raise ValueError("The chat backend returned an invalid session list.")

    chats: list[dict[str, str]] = []
    for item in result["sessions"]:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("session_id"), str)
            or not isinstance(item.get("title"), str)
        ):
            raise ValueError("The chat backend returned an invalid session list.")
        chats.append({"id": item["session_id"], "title": item["title"]})
    return chats


def load_chat_messages(token: str, session_id: str) -> list[dict[str, str]]:
    result = request_json("GET", session_path(session_id, "/history"), token=token)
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


def send_chat_message(token: str, session_id: str, message: str) -> str:
    result = request_json(
        "POST",
        "/chat",
        token=token,
        body={"message": message, "session_id": session_id},
        timeout=60,
    )
    if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
        raise ValueError("The chat backend returned an invalid response.")
    return result["reply"]


def clear_chat_checkpoint(token: str, session_id: str) -> None:
    request_json(
        "DELETE",
        session_path(session_id, "/checkpoint"),
        token=token,
    )
