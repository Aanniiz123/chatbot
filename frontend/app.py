import json
import os
from urllib.error import HTTPError, URLError

from dotenv import load_dotenv

load_dotenv()
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from services.chat import (
    DEFAULT_CHAT_TITLE,
    clear_chat_checkpoint,
    create_session,
    load_chat_messages,
    send_chat_message,
    title_from_message,
)

app = Flask(__name__)

secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("Set the FLASK_SECRET_KEY environment variable.")

app.config["SECRET_KEY"] = secret_key


def _chat_entries() -> list[dict[str, str]]:
    chats = session.get("chats")
    if not isinstance(chats, list):
        session["chats"] = []
        return session["chats"]
    return chats


def _remember_chat(session_id: str, title: str | None = None) -> None:
    chats = _chat_entries()
    for chat in chats:
        if isinstance(chat, dict) and chat.get("id") == session_id:
            if title is not None:
                chat["title"] = title
                session.modified = True
            return

    chats.insert(
        0,
        {
            "id": session_id,
            "title": title or DEFAULT_CHAT_TITLE,
        },
    )
    session.modified = True


def get_chat_session_id() -> str:
    current = session.get("chat_session_id")
    if isinstance(current, str) and current:
        _remember_chat(current)
        return current

    session_id = create_session()
    session["chat_session_id"] = session_id
    _remember_chat(session_id)
    return session_id


def _known_session_ids() -> set[str]:
    ids: set[str] = set()
    for chat in _chat_entries():
        if isinstance(chat, dict) and isinstance(chat.get("id"), str):
            ids.add(chat["id"])
    return ids


@app.get("/")
def home():
    requested = request.args.get("session_id")
    if requested and requested in _known_session_ids():
        session["chat_session_id"] = requested

    messages: list[dict[str, str]] = []
    try:
        session_id = get_chat_session_id()
        messages = load_chat_messages(session_id)
    except HTTPError as error:
        flash(
            f"The chat backend returned status {error.code} while loading history.",
            "error",
        )
    except URLError as error:
        flash(f"Could not reach the chat backend: {error.reason}", "error")
    except TimeoutError:
        flash("The chat backend timed out while loading history.", "error")
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The chat backend returned an invalid history response.", "error")

    return render_template(
        "chat.html",
        messages=messages,
        chats=_chat_entries(),
        current_session_id=session.get("chat_session_id"),
    )


@app.post("/new")
def new_chat():
    try:
        session_id = create_session()
    except HTTPError as error:
        flash(f"The chat backend returned status {error.code}.", "error")
        return redirect(url_for("home"))
    except URLError as error:
        flash(f"Could not reach the chat backend: {error.reason}", "error")
        return redirect(url_for("home"))
    except TimeoutError:
        flash("The chat backend timed out while creating a chat.", "error")
        return redirect(url_for("home"))
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The chat backend returned an invalid session id.", "error")
        return redirect(url_for("home"))

    session["chat_session_id"] = session_id
    _remember_chat(session_id, DEFAULT_CHAT_TITLE)
    return redirect(url_for("home"))


@app.post("/clear")
def clear_chat():
    is_ajax_request = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    session_id = session.get("chat_session_id")
    if session_id is not None:
        try:
            clear_chat_checkpoint(session_id)
        except HTTPError as error:
            if is_ajax_request:
                return "", error.code
            flash(f"The chat backend returned status {error.code}.", "error")
            return redirect(url_for("home"))
        except URLError as error:
            if is_ajax_request:
                return "", 503
            flash(f"Could not reach the chat backend: {error.reason}", "error")
            return redirect(url_for("home"))
        except TimeoutError:
            if is_ajax_request:
                return "", 504
            flash("The chat backend timed out while clearing the conversation.", "error")
            return redirect(url_for("home"))

        _remember_chat(session_id, DEFAULT_CHAT_TITLE)

    if is_ajax_request:
        return "", 204
    return redirect(url_for("home"))


@app.post("/chat")
def chat():
    message = request.form.get("message", "").strip()

    if not message:
        flash("Please enter a message.", "error")
        return redirect(url_for("home"))

    try:
        session_id = get_chat_session_id()
        send_chat_message(session_id, message)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The chat backend returned an invalid response.", "error")
        return redirect(url_for("home"))
    except HTTPError as error:
        flash(f"The chat backend returned status {error.code}.", "error")
        return redirect(url_for("home"))
    except URLError as error:
        flash(f"Could not reach the chat backend: {error.reason}", "error")
        return redirect(url_for("home"))
    except TimeoutError:
        flash("The chat backend timed out. Please try again.", "error")
        return redirect(url_for("home"))

    chats = _chat_entries()
    for chat in chats:
        if (
            isinstance(chat, dict)
            and chat.get("id") == session_id
            and chat.get("title") in {None, "", DEFAULT_CHAT_TITLE}
        ):
            chat["title"] = title_from_message(message)
            session.modified = True
            break

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)