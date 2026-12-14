"""Single-user local application. Uploaded files live only in this process."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge, UnsupportedMediaType

from engine import LIMIT, Library
from models import Models


def create_app(library=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = LIMIT + 65536
    lib = library if library is not None else Library(Models())
    lock = Lock()
    queue = ThreadPoolExecutor(max_workers=1, thread_name_prefix="indexer")

    @app.before_request
    def local_only():
        if request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
            return jsonify(error="Local access only."), 403
        if request.method == "POST" and request.headers.get("X-TrailDesk") != "1":
            return jsonify(error="Use the local workspace."), 403

    @app.after_request
    def private(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    @app.errorhandler(RequestEntityTooLarge)
    def too_big(_):
        return jsonify(error="Choose a file under 5 MB."), 413

    @app.errorhandler(BadRequest)
    @app.errorhandler(UnsupportedMediaType)
    def invalid_request(exc):
        return jsonify(error="Check the request format and content type."), exc.code

    @app.errorhandler(ValueError)
    def bad_input(exc):
        return jsonify(error=str(exc)), 400

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/api/library")
    def documents():
        with lock:
            return jsonify(
                [
                    {"name": name, "count": len(d["parts"]), "demo": d["demo"]}
                    for name, d in lib.docs.items()
                ]
            )

    @app.get("/api/metrics")
    def metrics():
        return jsonify(
            json.loads((Path(__file__).parent / "evaluation/results.json").read_text())[
                "metrics"
            ]
        )

    @app.get("/api/stress")
    def stress():
        return jsonify(
            json.loads((Path(__file__).parent / "evaluation/stress.json").read_text())[
                "metrics"
            ]
        )

    @app.get("/api/comparison")
    def comparison():
        report = json.loads(
            (Path(__file__).parent / "evaluation/comparison.json").read_text()
        )
        return jsonify(report["metrics"])

    @app.post("/api/search")
    def search():
        body = request.get_json()
        if not isinstance(body, dict):
            return jsonify(error="Invalid search."), 400
        q, scope = body.get("query"), body.get("scope", "all")
        if not isinstance(q, str) or not 2 <= len(q.strip()) <= 360:
            raise ValueError("Enter a question of 2–360 characters.")
        with lock:
            if not isinstance(scope, str) or (
                scope not in ("all", "uploads") and scope not in lib.docs
            ):
                raise ValueError("Choose a document from the library.")
            result = lib.answer(q.strip(), scope, top_k=body.get("top_k"))
            result.pop("draft", None)
            return jsonify(result)

    def ingest(name, data):
        with lock:
            lib.add(name, data)
            return len(lib.docs[name]["parts"])

    @app.post("/api/upload")
    def upload():
        file = request.files.get("file")
        if not file or not file.filename:
            raise ValueError("Choose a file.")
        name = Path(file.filename.replace("\\", "/")).name.strip()
        if not name or len(name) > 128 or not name.isprintable():
            raise ValueError("Use a shorter, printable filename.")
        count = queue.submit(ingest, name, file.read(LIMIT + 1)).result()
        return jsonify(name=name, count=count), 201

    @app.post("/api/remove")
    def remove():
        data = request.get_json()
        name = data.get("name") if isinstance(data, dict) else None
        with lock:
            if (
                not isinstance(name, str)
                or name not in lib.docs
                or lib.docs[name]["demo"]
            ):
                raise ValueError("Select an uploaded document.")
            del lib.docs[name]
            lib.rebuild()
        return jsonify(ok=True)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8765, debug=False, use_reloader=False)
