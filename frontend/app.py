import json
import os
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request as URLRequest, urlopen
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

app = Flask(__name__)

secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("Set the FLASK_SECRET_KEY environment variable.")

app.config["SECRET_KEY"] = secret_key

BACKEND_BASE_URL = os.environ.get("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
BACKEND_CHAT_URL = f"{BACKEND_BASE_URL}/chat"


def get_chat_session_id() -> str:
    if "chat_session_id" not in session:
        session["chat_session_id"] = str(uuid.uuid4())

    return session["chat_session_id"]


def load_chat_messages(session_id: str) -> list[dict[str, str]]:
    history_url = (
        f"{BACKEND_BASE_URL}/chat/{quote(session_id, safe='')}/history"
    )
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


@app.get("/")
def home():
    session_id = get_chat_session_id()
    try:
        messages = load_chat_messages(session_id)
    except HTTPError as error:
        flash(
            f"The chat backend returned status {error.code} while loading history.",
            "error",
        )
        messages = []
    except URLError as error:
        flash(f"Could not reach the chat backend: {error.reason}", "error")
        messages = []
    except TimeoutError:
        flash("The chat backend timed out while loading history.", "error")
        messages = []
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The chat backend returned an invalid history response.", "error")
        messages = []

    return render_template("chat.html", messages=messages)


@app.post("/clear")
def clear_chat():
    is_ajax_request = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    session_id = session.get("chat_session_id")
    if session_id is not None:
        backend_request = URLRequest(
            f"{BACKEND_BASE_URL}/chat/{quote(session_id, safe='')}/checkpoint",
            method="DELETE",
        )
        try:
            with urlopen(backend_request, timeout=15):
                pass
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

    session["chat_session_id"] = str(uuid.uuid4())
    if is_ajax_request:
        return "", 204
    return redirect(url_for("home"))


@app.post("/chat")
def chat():
    message = request.form.get("message", "").strip()

    if not message:
        flash("Please enter a message.", "error")
        return redirect(url_for("home"))

    session_id = get_chat_session_id()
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

    try:
        with urlopen(backend_request, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))

    except (json.JSONDecodeError, UnicodeDecodeError):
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

    if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
        flash("The chat backend returned an invalid response.", "error")
        return redirect(url_for("home"))

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True,)