from flask import Flask, jsonify, request
from flask_jwt_extended import JWTManager, verify_jwt_in_request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
from .config import Config
from .models import db
from .schemas import ma
import logging
import os
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    ma.init_app(app)
    jwt = JWTManager(app)
    # CORS: same-origin app needs none; allow only explicitly configured origins
    cors_origins = [o.strip() for o in os.environ.get(
        "CORS_ORIGINS", "http://localhost:5001,http://127.0.0.1:5001").split(",") if o.strip()]
    CORS(app, origins=cors_origins)

    # Logging Configuration
    # (Disabled file-based logging for Vercel compatibility)
    app.logger.setLevel(logging.INFO)
    app.logger.info('AgroSaaS API Startup')

    # Register Blueprints
    from .api.auth import auth_bp
    from .api.sensors import sensors_bp
    from .api.history import history_bp
    from .api.home import home_bp
    from .api.farms import farms_bp
    from .api.weather import weather_bp
    from .api.recommendations import recommendations_bp

    from .api.ml import ml_bp
    app.register_blueprint(home_bp)
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(ml_bp, url_prefix='/api/ml')
    app.register_blueprint(farms_bp, url_prefix='/api/farms')
    app.register_blueprint(sensors_bp, url_prefix='/api/sensors')
    app.register_blueprint(history_bp, url_prefix='/api/history')
    app.register_blueprint(weather_bp, url_prefix='/api/weather')
    app.register_blueprint(recommendations_bp, url_prefix='/api/recommendations')

    # Error Handlers
    @app.errorhandler(404)
    def not_found_error(error):
        app.logger.warning(f"404 Not Found: {request.url}")
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        app.logger.error(f"500 Internal Error on {request.url}: {str(error)}")
        return jsonify({"error": "Internal server error"}), 500

    @app.errorhandler(Exception)
    def handle_exception(e):
        if isinstance(e, HTTPException):
            return jsonify({"error": e.name, "message": e.description}), e.code
        db.session.rollback()
        # Global fallback error handler
        app.logger.error(f"Unhandled Exception: {str(e)}", exc_info=True)
        return jsonify({
            "error": "An unexpected error occurred",
            "message": str(e) if app.debug else "Please contact support if the issue persists."
        }), 500

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "The token has expired"}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        return jsonify({"error": "Signature verification failed"}), 401

    # Baseline security headers on every response
    @app.after_request
    def security_headers(response):
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.headers.setdefault('Permissions-Policy', 'camera=(self), microphone=()')
        return response

    # Request Logging Middleware
    @app.before_request
    def log_request_info():
        # Avoid logging metrics endpoint excessively
        if request.path != '/metrics' and request.path != '/health':
            app.logger.info(f"[{request.method}] {request.url} - IP: {request.remote_addr}")

    # Demo read-only policy: JWTs minted for the built-in demo identity
    # (GET /) carry a signed "demo" claim. Every non-safe method under
    # /api/ is rejected for those tokens so the shared demo account cannot
    # mutate farms, sensors, credentials, prediction history, or any other
    # state — except the two inference endpoints, which perform no
    # persistence for demo identities (ml.py skips PredictionHistory).
    # The signature is verified here only to inspect claims; views still
    # enforce jwt_required, so missing/invalid tokens fall through to the
    # normal 401 path. Login-issued tokens never carry the claim.
    _DEMO_ALLOWED_POSTS = frozenset({
        "/api/ml/crop-yield/predict",
        "/api/ml/plant-disease/predict",
    })

    @app.before_request
    def demo_read_only_guard():
        if request.method in {"GET", "HEAD", "OPTIONS"}:
            return None
        if not request.path.startswith("/api/"):
            return None
        try:
            verified = verify_jwt_in_request(optional=True)
        except Exception:
            return None  # invalid/expired token -> jwt_required returns 401
        # returns (jwt_header, jwt_data); absent optional token -> None
        claims = verified[1] if verified else {}
        if claims.get("demo") and request.path not in _DEMO_ALLOWED_POSTS:
            return jsonify({"error": "demo account is read-only"}), 403
        return None

    @app.route('/health')
    def health_check():
        """Hardened Health check endpoint for Render zero-downtime deployment."""
        from .utils.weather import weather_service
        from .services.ml_service import YIELD_BUNDLE, DISEASE_HEAD

        status = {
            "status": "ok",
            "ai": "integrated" if (YIELD_BUNDLE.exists() and DISEASE_HEAD.exists()) else "unavailable",
            "db": "disconnected",
            "cache": "redis" if weather_service.redis is not None else "in-memory"
        }
        
        try:
            # Check DB connection using text format safely
            db.session.execute(db.text('SELECT 1'))
            status["db"] = "connected"
        except Exception as e:
            status["db"] = "disconnected"
            status["status"] = "degraded"
            app.logger.error(f"Health check DB error (transient drop): {e}")
            
        return jsonify(status), 200 if status["status"] == "ok" else 503

    @app.route('/ready')
    def ready_check():
        """Readiness probe: DB must be reachable. ML/IoT are optional
        components and do not gate readiness (reported as info only)."""
        from .services.ml_service import YIELD_BUNDLE, DISEASE_HEAD

        checks = {"db": "disconnected"}
        try:
            db.session.execute(db.text('SELECT 1'))
            checks["db"] = "connected"
        except Exception as e:
            app.logger.error(f"Ready check DB error: {e}")

        checks["ml"] = ("available" if (YIELD_BUNDLE.exists() and DISEASE_HEAD.exists())
                        else "unavailable")
        ok = checks["db"] == "connected"
        return jsonify({"ready": ok, "checks": checks}), 200 if ok else 503

    @app.route('/metrics')
    def metrics():
        return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}

    return app

