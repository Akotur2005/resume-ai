import os
import sys
import types
import uuid

# Windows Application Control policy shim for uuid_utils binary DLL
try:
    import uuid_utils  # type: ignore
except ImportError:
    mod = types.ModuleType("uuid_utils")
    compat = types.ModuleType("uuid_utils.compat")
    compat.uuid7 = lambda *args, **kwargs: uuid.uuid4()
    mod.compat = compat
    mod.UUID = uuid.UUID
    mod.uuid7 = compat.uuid7
    sys.modules["uuid_utils"] = mod
    sys.modules["uuid_utils.compat"] = compat

from flask import Flask, jsonify, request  # type: ignore
from flask_cors import CORS  # type: ignore
from pathlib import Path
from dotenv import load_dotenv  # type: ignore

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)
load_dotenv()

from routes.resumes import resumes_bp  # type: ignore
from routes.reviews import reviews_bp  # type: ignore

app = Flask(__name__)

# Max upload limit (e.g. 5MB)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

# Setup CORS to allow Vite frontend and Chrome Extension
client_origin = os.getenv("CLIENT_ORIGIN", "http://localhost:5173")
origins_list = [
    client_origin,
    "http://localhost:5173",
    "http://localhost:5174",
    r"^http:\/\/localhost:\d+$",
    r"^http:\/\/127\.0\.0\.1:\d+$",
    r"^chrome-extension:\/\/.*",
    "*"
]

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": origins_list,
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "X-Requested-With"]
        }
    }
)

@app.before_request
def log_request_info():
    if request.path != "/api/health":
        print(f"[API] {request.method} {request.path} (Origin: {request.headers.get('Origin', 'None')})")

# Register Blueprints
app.register_blueprint(resumes_bp)
app.register_blueprint(reviews_bp)

# Health check
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"ok": True})

# Central error handler
@app.errorhandler(Exception)
def handle_exception(e):
    # Log traceback in console
    import traceback
    traceback.print_exc()
    status_code = getattr(e, "code", 500)
    return jsonify({"error": str(e) or "Server error"}), status_code

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print(f"Python Flask API running on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=True)
