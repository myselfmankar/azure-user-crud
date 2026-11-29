import logging
import os
import uuid

from azure.cosmos import CosmosClient, PartitionKey, exceptions
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFProtect

# Load .env for local development only. Azure should use app settings,
# Key Vault references, or Managed Identity.
load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="[%(asctime)s] %(levelname)s: %(message)s",
)
log = logging.getLogger(__name__)

APP_ENV = os.getenv("APP_ENV", "development").lower()
IS_PRODUCTION = APP_ENV == "production"
secret_key = os.getenv("SECRET_KEY")

if IS_PRODUCTION and not secret_key:
    raise RuntimeError("SECRET_KEY must be configured in production.")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=secret_key or os.urandom(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=IS_PRODUCTION,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=16 * 1024,
)

# Protect every state-changing form against cross-site request forgery.
csrf = CSRFProtect(app)

DATABASE_NAME = "cloudDB"
CONTAINER_NAME = "users"
container = None


def connect_to_cosmos():
    """Use a local connection string or Azure identity."""
    db_url = os.getenv("DB_URL")
    endpoint = os.getenv("COSMOS_ENDPOINT")
    cosmos_key = os.getenv("COSMOS_KEY")

    if db_url:
        client = CosmosClient.from_connection_string(db_url)
        log.info("Cosmos DB configured using DB_URL.")
    elif endpoint and cosmos_key:
        client = CosmosClient(endpoint, credential=cosmos_key)
        log.info("Cosmos DB configured using an explicit key.")
    elif endpoint:
        client = CosmosClient(endpoint, credential=DefaultAzureCredential())
        log.info("Cosmos DB configured using Azure identity.")
    else:
        log.warning("Cosmos DB is not configured; set DB_URL or COSMOS_ENDPOINT.")
        return None

    # Provisioning is convenient locally, but production should use pre-created
    # resources so the runtime identity does not need resource-creation permissions.
    provision_resources = os.getenv(
        "COSMOS_PROVISION_RESOURCES",
        "false" if IS_PRODUCTION else "true",
    ).lower() == "true"

    if provision_resources:
        database = client.create_database_if_not_exists(id=DATABASE_NAME)
        cosmos_container = database.create_container_if_not_exists(
            id=CONTAINER_NAME,
            partition_key=PartitionKey(path="/id"),
        )
    else:
        database = client.get_database_client(DATABASE_NAME)
        cosmos_container = database.get_container_client(CONTAINER_NAME)

    log.info("Cosmos DB database and container clients are ready.")
    return cosmos_container


try:
    container = connect_to_cosmos()
except Exception as exc:
    # Log the exception type, not its message or request/credential details.
    log.error("Cosmos DB initialization failed (%s).", type(exc).__name__)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'self'; "
        "frame-ancestors 'none'; form-action 'self'",
    )
    if IS_PRODUCTION:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


def get_name_from_form():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Name cannot be empty.", "error")
        return None
    if len(name) > 100:
        flash("Name must be 100 characters or fewer.", "error")
        return None
    return name


@app.route("/")
def home():
    users = []
    if container is None:
        flash("Database is not connected. Check the application configuration.", "error")
    else:
        try:
            users = [
                (item["id"], item.get("name", ""))
                for item in container.read_all_items()
            ]
        except Exception as exc:
            log.error("Failed to fetch users from Cosmos DB (%s).", type(exc).__name__)
            flash("Could not load users from the database.", "error")
    return render_template("index.html", users=users)


@app.route("/save", methods=["POST"])
def save():
    name = get_name_from_form()
    if name is None:
        return redirect(url_for("home"))
    if container is None:
        flash("Database is not connected.", "error")
        return redirect(url_for("home"))
    try:
        container.upsert_item({"id": str(uuid.uuid4()), "name": name})
        log.info("A user record was created.")
    except Exception as exc:
        log.error("Failed to create user record (%s).", type(exc).__name__)
        flash("Failed to add user.", "error")
    return redirect(url_for("home"))


@app.route("/update/<id>", methods=["POST"])
def update(id):
    name = get_name_from_form()
    if name is None:
        return redirect(url_for("home"))
    if container is None:
        flash("Database is not connected.", "error")
        return redirect(url_for("home"))
    try:
        item = container.read_item(item=id, partition_key=id)
        item["name"] = name
        container.upsert_item(item)
        log.info("A user record was updated.")
    except exceptions.CosmosResourceNotFoundError:
        flash("User not found.", "error")
    except Exception as exc:
        log.error("Failed to update user record (%s).", type(exc).__name__)
        flash("Failed to update user.", "error")
    return redirect(url_for("home"))


@app.route("/delete/<id>", methods=["POST"])
def delete(id):
    if container is None:
        flash("Database is not connected.", "error")
        return redirect(url_for("home"))
    try:
        container.delete_item(item=id, partition_key=id)
        log.info("A user record was deleted.")
    except exceptions.CosmosResourceNotFoundError:
        flash("User not found.", "error")
    except Exception as exc:
        log.error("Failed to delete user record (%s).", type(exc).__name__)
        flash("Failed to delete user.", "error")
    return redirect(url_for("home"))


if __name__ == "__main__":
    # Local development only. Production starts through Gunicorn.
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
