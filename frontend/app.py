import json
import os
from functools import wraps
from pathlib import Path
from urllib.error import HTTPError, URLError

from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

load_dotenv(Path(__file__).resolve().parent / ".env")

from services.auth import login as backend_login, register as backend_register
from services.chat import (
    clear_chat_checkpoint,
    create_session,
    list_chat_sessions,
    load_chat_messages,
    send_chat_message,
)

app = Flask(__name__)

secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("Set the FLASK_SECRET_KEY environment variable.")

app.config["SECRET_KEY"] = secret_key
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def _access_token() -> str | None:
    token = session.get("access_token")
    if isinstance(token, str) and token:
        return token
    return None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if _access_token() is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def _store_auth(auth: dict[str, str]) -> None:
    session.clear()
    session["access_token"] = auth["access_token"]
    session["user_email"] = auth["email"]
    session["user_display_name"] = auth["display_name"]


def _unauthorized_redirect(error: HTTPError):
    if error.code != 401:
        return None
    session.clear()
    flash("Please sign in to continue.", "error")
    return redirect(url_for("login"))


def _read_backend_error(error: HTTPError) -> str:
    try:
        payload = json.loads(error.read().decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return f"The server returned status {error.code}."
    detail = payload.get("detail") if isinstance(payload, dict) else None
    if isinstance(detail, str) and detail:
        return detail
    if isinstance(detail, list) and detail:
        first = detail[0]
        if isinstance(first, dict) and isinstance(first.get("msg"), str):
            return first["msg"]
    return f"The server returned status {error.code}."


@app.get("/login")
def login():
    if _access_token() is not None:
        return redirect(url_for("home"))
    return render_template("login.html")


@app.post("/login")
def login_submit():
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    if not email or not password:
        flash("Email and password are required.", "error")
        return redirect(url_for("login"))

    try:
        _store_auth(backend_login(email, password))
    except HTTPError as error:
        flash(_read_backend_error(error), "error")
        return redirect(url_for("login"))
    except URLError as error:
        flash(f"Could not reach the auth server: {error.reason}", "error")
        return redirect(url_for("login"))
    except TimeoutError:
        flash("The auth server timed out. Please try again.", "error")
        return redirect(url_for("login"))
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The auth server returned an invalid response.", "error")
        return redirect(url_for("login"))

    return redirect(url_for("home"))


@app.get("/register")
def register():
    if _access_token() is not None:
        return redirect(url_for("home"))
    return render_template("register.html")


@app.post("/register")
def register_submit():
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")
    display_name = request.form.get("display_name", "").strip() or None

    if not email or not password:
        flash("Email and password are required.", "error")
        return redirect(url_for("register"))
    if len(password) < 8:
        flash("Password must be at least 8 characters.", "error")
        return redirect(url_for("register"))
    if password != confirm:
        flash("Passwords do not match.", "error")
        return redirect(url_for("register"))

    try:
        _store_auth(backend_register(email, password, display_name))
    except HTTPError as error:
        flash(_read_backend_error(error), "error")
        return redirect(url_for("register"))
    except URLError as error:
        flash(f"Could not reach the auth server: {error.reason}", "error")
        return redirect(url_for("register"))
    except TimeoutError:
        flash("The auth server timed out. Please try again.", "error")
        return redirect(url_for("register"))
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The auth server returned an invalid response.", "error")
        return redirect(url_for("register"))

    return redirect(url_for("home"))


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@login_required
def home():
    token = _access_token()
    assert token is not None
    chats: list[dict[str, str]] = []
    messages: list[dict[str, str]] = []

    try:
        chats = list_chat_sessions(token)
        known = {chat["id"] for chat in chats}
        requested = request.args.get("session_id")
        current = session.get("chat_session_id")

        if requested and requested in known:
            session["chat_session_id"] = requested
        elif not isinstance(current, str) or current not in known:
            if chats:
                session["chat_session_id"] = chats[0]["id"]
            else:
                session["chat_session_id"] = create_session(token)
                chats = list_chat_sessions(token)

        messages = load_chat_messages(token, session["chat_session_id"])
    except HTTPError as error:
        unauthorized = _unauthorized_redirect(error)
        if unauthorized is not None:
            return unauthorized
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
        chats=chats,
        current_session_id=session.get("chat_session_id"),
        user_email=session.get("user_email"),
        user_display_name=session.get("user_display_name"),
    )


@app.post("/new")
@login_required
def new_chat():
    token = _access_token()
    assert token is not None
    try:
        session["chat_session_id"] = create_session(token)
    except HTTPError as error:
        unauthorized = _unauthorized_redirect(error)
        if unauthorized is not None:
            return unauthorized
        flash(f"The chat backend returned status {error.code}.", "error")
    except URLError as error:
        flash(f"Could not reach the chat backend: {error.reason}", "error")
    except TimeoutError:
        flash("The chat backend timed out while creating a chat.", "error")
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The chat backend returned an invalid session id.", "error")
    return redirect(url_for("home"))


@app.post("/clear")
@login_required
def clear_chat():
    token = _access_token()
    assert token is not None
    is_ajax_request = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    session_id = session.get("chat_session_id")
    if session_id is not None:
        try:
            clear_chat_checkpoint(token, session_id)
        except HTTPError as error:
            unauthorized = _unauthorized_redirect(error)
            if unauthorized is not None:
                return unauthorized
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

    if is_ajax_request:
        return "", 204
    return redirect(url_for("home"))


@app.post("/chat")
@login_required
def chat():
    token = _access_token()
    assert token is not None
    message = request.form.get("message", "").strip()

    if not message:
        flash("Please enter a message.", "error")
        return redirect(url_for("home"))

    session_id = session.get("chat_session_id")
    try:
        if not isinstance(session_id, str) or not session_id:
            session_id = create_session(token)
            session["chat_session_id"] = session_id
        send_chat_message(token, session_id, message)
    except HTTPError as error:
        unauthorized = _unauthorized_redirect(error)
        if unauthorized is not None:
            return unauthorized
        flash(f"The chat backend returned status {error.code}.", "error")
        return redirect(url_for("home"))
    except URLError as error:
        flash(f"Could not reach the chat backend: {error.reason}", "error")
        return redirect(url_for("home"))
    except TimeoutError:
        flash("The chat backend timed out. Please try again.", "error")
        return redirect(url_for("home"))
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        flash("The chat backend returned an invalid response.", "error")
        return redirect(url_for("home"))

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
