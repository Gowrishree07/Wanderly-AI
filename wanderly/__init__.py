"""Wanderly app factory."""
from flask import Flask, request, jsonify
from .db import init_db
from .extensions import limiter

def create_app(mongo_client=None):
    app = Flask(__name__, static_folder="../static", static_url_path="")
    app.json.sort_keys = False

    init_db(mongo_client)
    limiter.init_app(app)

    from .routes_auth import bp as auth_bp
    from .routes_chat import bp as chat_bp
    from .routes_profile import bp as profile_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(profile_bp)

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health():
        return jsonify(ok=True, service="wanderly")

    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api"):
            return jsonify(error="Route not found"), 404
        return "Page not found", 404

    @app.errorhandler(429)
    def ratelimited(e):
        return jsonify(error="Too many requests. Please slow down."), 429

    @app.errorhandler(500)
    def server_error(e):
        return jsonify(error="Internal server error"), 500

    return app
