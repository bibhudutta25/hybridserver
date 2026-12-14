import os

from flask import Flask, jsonify


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index() -> tuple[dict[str, str], int]:
        return jsonify(
            app="BridgeOps Sample",
            version=os.getenv("APP_VERSION", "local"),
            environment=os.getenv("DEPLOYMENT_ENV", "development"),
        ), 200

    @app.get("/health")
    def health() -> tuple[dict[str, str], int]:
        return jsonify(status="ok"), 200

    return app


app = create_app()