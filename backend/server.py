import logging

from flask import Flask, jsonify, request
from flask_cors import CORS

from middleware import analyze_uploaded_file, fetch_repo_and_analyze

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
CORS(app)


@app.errorhandler(ValueError)
def bad_input(e):
    return jsonify({"error": str(e)}), 400


@app.errorhandler(413)
def too_big(e):
    return jsonify({"error": "Upload too large (limit 50 MB)"}), 413


@app.errorhandler(Exception)
def failure(e):
    logging.exception("analysis failed")
    return jsonify({"error": "Analysis failed"}), 500


@app.route("/upload/", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    f = request.files["file"]
    return jsonify(analyze_uploaded_file(f.filename or "upload", f.read()))


@app.route("/analyze_repo/", methods=["POST"])
def analyze_repo():
    data = request.get_json(silent=True)
    if not data or "github_url" not in data:
        return jsonify({"error": "github_url is required"}), 400
    return jsonify(fetch_repo_and_analyze(data["github_url"]))


if __name__ == "__main__":
    app.run(debug=False)
