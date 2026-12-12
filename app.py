"""
Secure Flask app: JSON API from a backend file + form → MongoDB Atlas.
Credentials and secrets come from environment variables only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_wtf import CSRFProtect, FlaskForm
from flask_wtf.csrf import CSRFError
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, Optional, ValidationError
from werkzeug.exceptions import BadRequest

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "items.json"

# ---- App & security config -------------------------------------------------

app = Flask(__name__)

secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    # Dev-only fallback so the app can start; set FLASK_SECRET_KEY in .env for real use.
    secret_key = "dev-only-insecure-key-change-me"
    if os.environ.get("FLASK_DEBUG") != "1":
        app.logger.warning(
            "FLASK_SECRET_KEY is not set. Sessions/CSRF will be insecure. "
            "Set it in .env before any real deployment."
        )

app.config["SECRET_KEY"] = secret_key
app.config["WTF_CSRF_TIME_LIMIT"] = 3600
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024  # 16 KB form body cap
app.config["JSONIFY_PRETTYPRINT_REGULAR"] = False

# Do not leak debug traces unless explicitly enabled.
app.config["DEBUG"] = os.environ.get("FLASK_DEBUG") == "1"

csrf = CSRFProtect(app)

# ---- Mongo helpers ---------------------------------------------------------

_mongo_client: MongoClient | None = None


def get_mongo_collection(collection_name: str | None = None):
    """Return the configured collection, or raise a clear config/connection error."""
    global _mongo_client

    uri = os.environ.get("MONGODB_URI", "").strip()
    if not uri:
        raise RuntimeError(
            "MONGODB_URI is not configured. Copy .env.example to .env and set your "
            "Atlas connection string."
        )

    if "USERNAME" in uri or "PASSWORD" in uri:
        raise RuntimeError(
            "MONGODB_URI still contains placeholder USERNAME/PASSWORD. "
            "Replace them with your Atlas credentials."
        )

    db_name = os.environ.get("MONGODB_DB", "tutedude").strip() or "tutedude"
    coll_name = collection_name or (
        os.environ.get("MONGODB_COLLECTION", "form_submissions").strip()
        or "form_submissions"
    )

    if _mongo_client is None:
        # Atlas requires TLS; pymongo enables it for mongodb+srv:// automatically.
        _mongo_client = MongoClient(
            uri,
            serverSelectionTimeoutMS=8000,
            connectTimeoutMS=8000,
            # Prefer stable API / safe defaults
            retryWrites=True,
        )
        # Fail fast if credentials or network are wrong
        _mongo_client.admin.command("ping")

    return _mongo_client[db_name][coll_name]


# ---- Form validation -------------------------------------------------------

_PHONE_RE = re.compile(r"^[0-9+\-\s().]{7,20}$")


def validate_phone(form, field):  # noqa: ARG001 — wtforms signature
    if field.data and not _PHONE_RE.match(field.data.strip()):
        raise ValidationError(
            "Enter a valid phone number (digits, spaces, +, -, parentheses only)."
        )


class SubmissionForm(FlaskForm):
    name = StringField(
        "Name",
        validators=[
            DataRequired(message="Name is required."),
            Length(min=2, max=100, message="Name must be 2–100 characters."),
        ],
    )
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Email is required."),
            Email(message="Enter a valid email address."),
            Length(max=254),
        ],
    )
    phone = StringField(
        "Phone",
        validators=[Optional(), Length(max=20), validate_phone],
    )
    message = TextAreaField(
        "Message",
        validators=[
            DataRequired(message="Message is required."),
            Length(min=5, max=2000, message="Message must be 5–2000 characters."),
        ],
    )
    submit = SubmitField("Submit")


def sanitize_text(value: str) -> str:
    """Normalize whitespace; Jinja autoescape handles HTML output."""
    return " ".join(value.strip().split())


# ---- Routes ----------------------------------------------------------------


@app.get("/api")
def api_list():
    """Task 1: return JSON list read from the backend data file."""
    try:
        if not DATA_FILE.is_file():
            return jsonify({"error": "Backend data file not found."}), 500

        with DATA_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        if not isinstance(data, list):
            return jsonify({"error": "Backend data must be a JSON list."}), 500

        return jsonify(data)
    except json.JSONDecodeError:
        return jsonify({"error": "Backend data file is not valid JSON."}), 500
    except OSError:
        return jsonify({"error": "Unable to read backend data file."}), 500


@app.get("/todo")
def todo():
    return render_template("todo.html")


@app.post("/submittodoitem")
def submit_todo_item():
    item_name = sanitize_text(request.form.get("itemName", ""))
    item_description = sanitize_text(request.form.get("itemDescription", ""))

    if not item_name or not item_description:
        return jsonify({"error": "Item Name and Item Description are required."}), 400
    if len(item_name) > 100 or len(item_description) > 1000:
        return jsonify({"error": "Item Name or Item Description is too long."}), 400

    item_uuid = str(uuid.uuid4())
    item_hash = hashlib.sha256(
        f"{item_name}\0{item_description}".encode("utf-8")
    ).hexdigest()
    item_object_id = ObjectId()
    item_id = str(item_object_id)
    document = {
        "_id": item_object_id,
        "itemId": item_id,
        "itemName": item_name,
        "itemDescription": item_description,
        "itemUuid": item_uuid,
        "itemHash": item_hash,
        "created_at": datetime.now(timezone.utc),
    }
    todo_collection = (
        os.environ.get("MONGODB_TODO_COLLECTION", "todo_items").strip()
        or "todo_items"
    )

    try:
        get_mongo_collection(todo_collection).insert_one(document)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503
    except PyMongoError:
        app.logger.exception("MongoDB to-do item insert failed")
        return (
            jsonify({"error": "Could not save the to-do item. Please try again later."}),
            500,
        )

    return (
        jsonify(
            {
                "message": "To-do item saved.",
                "item": {
                    "itemId": item_id,
                    "itemUuid": item_uuid,
                    "itemHash": item_hash,
                },
            }
        ),
        201,
    )


@app.route("/", methods=["GET", "POST"])
def index():
    """Task 2: form → MongoDB Atlas; errors stay on page; success redirects."""
    form = SubmissionForm()
    error_message = None

    if request.method == "POST":
        if form.validate_on_submit():
            document = {
                "name": sanitize_text(form.name.data),
                "email": sanitize_text(form.email.data).lower(),
                "phone": sanitize_text(form.phone.data) if form.phone.data else None,
                "message": form.message.data.strip(),
                "submitted_at": datetime.now(timezone.utc),
                "source_ip": request.headers.get("X-Forwarded-For", request.remote_addr),
            }
            try:
                collection = get_mongo_collection()
                collection.insert_one(document)
                return redirect(url_for("success"))
            except RuntimeError as exc:
                # Config / placeholder URI — safe to show to the operator
                error_message = str(exc)
            except PyMongoError:
                app.logger.exception("MongoDB insert failed")
                error_message = (
                    "Could not save your submission. Please try again later. "
                    "If this persists, check MongoDB Atlas connectivity and credentials."
                )
        else:
            # Field-level errors are shown next to inputs; also surface a summary.
            error_message = "Please fix the errors below and try again."

    return render_template("index.html", form=form, error_message=error_message)


@app.get("/success")
def success():
    return render_template("success.html")


@app.errorhandler(CSRFError)
def handle_csrf_error(e):
    if request.endpoint == "submit_todo_item":
        return (
            jsonify({"error": "Security check failed. Reload the page and try again."}),
            400,
        )

    form = SubmissionForm()
    return (
        render_template(
            "index.html",
            form=form,
            error_message="Security check failed (invalid or expired CSRF token). "
            "Please reload the page and submit again.",
        ),
        400,
    )


@app.errorhandler(BadRequest)
def handle_bad_request(e):
    return jsonify({"error": "Bad request."}), 400


@app.errorhandler(413)
def handle_too_large(e):
    form = SubmissionForm()
    return (
        render_template(
            "index.html",
            form=form,
            error_message="Submitted data is too large.",
        ),
        413,
    )


if __name__ == "__main__":
    # Bind localhost by default for safer local runs; override with HOST=0.0.0.0 if needed.
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    app.run(host=host, port=port, debug=app.config["DEBUG"])
