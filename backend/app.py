from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from .config import BASE_DIR, DEFAULT_TOP_K
from .database import SearchDatabase
from .engine import SearchEngineService


database = SearchDatabase()
database.initialize()
engine = SearchEngineService(database)

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})
FRONTEND_DIR = BASE_DIR / "frontend"
FRONTEND_DIST_DIR = FRONTEND_DIR / "dist"


@app.route("/health", methods=["GET"])
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/search", methods=["GET"])
@app.route("/api/search", methods=["GET"])
def search():
    query = request.args.get("q", "")
    user_id = request.args.get("userId", "guest")
    session_id = request.args.get("sessionId")
    enable_fuzzy = request.args.get("fuzzy", "0").lower() in {"1", "true", "yes"}
    limit = int(request.args.get("limit", DEFAULT_TOP_K))
    return jsonify(
        engine.search(
            query=query,
            user_id=user_id,
            session_id=session_id,
            enable_fuzzy=enable_fuzzy,
            limit=limit,
        )
    )


@app.route("/insert", methods=["POST"])
@app.route("/api/insert", methods=["POST"])
def insert():
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    frequency = int(payload.get("frequency", 1))
    user_id = payload.get("userId", "guest")

    try:
        result = engine.insert(text=text, frequency=frequency, user_id=user_id)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    return jsonify({"message": "Entry inserted successfully.", "word": result}), 201


@app.route("/click", methods=["POST"])
@app.route("/api/click", methods=["POST"])
def click():
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    user_id = payload.get("userId", "guest")
    session_id = payload.get("sessionId")

    try:
        result = engine.track_click(text=text, user_id=user_id, session_id=session_id)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except LookupError as error:
        return jsonify({"error": str(error)}), 404

    return jsonify({"message": "Click tracked.", "word": result})


@app.route("/trending", methods=["GET"])
@app.route("/api/trending", methods=["GET"])
def trending():
    limit = int(request.args.get("limit", 10))
    return jsonify({"items": engine.get_trending(limit=limit)})


@app.route("/analytics", methods=["GET"])
@app.route("/api/analytics", methods=["GET"])
def analytics():
    limit = int(request.args.get("limit", 5))
    user_id = request.args.get("userId")
    return jsonify(engine.get_analytics(limit=limit, user_id=user_id))


@app.route("/", methods=["GET"])
def frontend():
    if FRONTEND_DIST_DIR.exists():
        return send_from_directory(FRONTEND_DIST_DIR, "index.html")
    return jsonify(
        {
            "message": "React frontend is not built yet. Run `npm install` and `npm run build` inside the frontend folder, or start the dev server with `npm run dev`."
        }
    )


@app.route("/assets/<path:filename>", methods=["GET"])
def frontend_assets(filename: str):
    if FRONTEND_DIST_DIR.exists():
        return send_from_directory(FRONTEND_DIST_DIR / "assets", filename)
    return send_from_directory(Path(FRONTEND_DIR), filename)


@app.route("/<path:path>", methods=["GET"])
def frontend_spa(path: str):
    if FRONTEND_DIST_DIR.exists():
        asset_path = FRONTEND_DIST_DIR / path
        if asset_path.exists() and asset_path.is_file():
            return send_from_directory(FRONTEND_DIST_DIR, path)
        return send_from_directory(FRONTEND_DIST_DIR, "index.html")
    return jsonify({"message": "Frontend dev server not running and production build not found."}), 404


if __name__ == "__main__":
    app.run(debug=True)
