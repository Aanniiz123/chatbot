import json
import os
import uuid
from urllib.error import HTTPError, URLError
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

BACKEND_CHAT_URL = os.environ.get("BACKEND_URL", "http://localhost:8000") + "/chat"


chat_histories: dict[str, list[dict[str, str]]] = {}


def get_chat_session_id() -> str:
    if "chat_session_id" not in session:
        session["chat_session_id"] = str(uuid.uuid4())

    return session["chat_session_id"]


@app.get("/")
def home():
    session_id = get_chat_session_id()
    messages = chat_histories.get(session_id, [])
    return render_template("chat.html", messages=messages)


@app.post("/clear")
def clear_chat():
    session_id = session.get("chat_session_id")
    if session_id is not None:
        chat_histories.pop(session_id, None)

    session["chat_session_id"] = str(uuid.uuid4())
    return "", 204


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

    except HTTPError as error:
        flash(f"The chat backend returned status {error.code}.", "error")
        return redirect(url_for("home"))

    except URLError as error:
        flash(f"Could not reach the chat backend: {error.reason}", "error")
        return redirect(url_for("home"))

    if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
        flash("The chat backend returned an invalid response.", "error")
        return redirect(url_for("home"))

    messages = chat_histories.setdefault(session_id, [])
    messages.append({"role": "user", "content": message})
    messages.append({"role": "assistant", "content": result["reply"]})

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True,)