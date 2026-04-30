"""Flask entrypoint for the Olist e-commerce backend."""

import datetime as dt
import decimal
from pathlib import Path

from flask import Flask, jsonify
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS

from config import Config
import db
from routes.orders import bp as orders_bp
from routes.analytics import bp as analytics_bp
from routes.reviews import bp as reviews_bp

FRONTEND_DIR = (Path(__file__).resolve().parent.parent / "frontend").resolve()


class CustomJSONProvider(DefaultJSONProvider):
    """ISO-format datetimes and float Decimals so the API is frontend-friendly."""

    def default(self, obj):
        if isinstance(obj, (dt.datetime, dt.date)):
            return obj.isoformat()
        if isinstance(obj, decimal.Decimal):
            return float(obj)
        return super().default(obj)


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )
    app.json = CustomJSONProvider(app)
    CORS(app)

    db.init_pool()

    app.register_blueprint(orders_bp,    url_prefix="/api/orders")
    app.register_blueprint(analytics_bp, url_prefix="/api/analytics")
    app.register_blueprint(reviews_bp,   url_prefix="/api/reviews")

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health():
        try:
            row = db.fetch_one("SELECT 1 AS ok")
            return jsonify(status="ok", db=bool(row and row["ok"] == 1))
        except Exception as e:
            return jsonify(status="error", error=str(e)), 500

    @app.errorhandler(404)
    def not_found(e):
        return jsonify(error="not found"), 404

    @app.errorhandler(400)
    def bad_request(e):
        return jsonify(error=str(e.description)), 400

    @app.errorhandler(500)
    def server_error(e):
        return jsonify(error="internal server error"), 500

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(
        host=Config.FLASK_HOST,
        port=Config.FLASK_PORT,
        debug=Config.FLASK_DEBUG,
    )
