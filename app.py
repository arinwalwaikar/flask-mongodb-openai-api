import logging
from flask import Flask, jsonify
from pymongo.errors import PyMongoError

from config import Config
from db import seed_default_prompt
from routes import api_bp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_app():
    app = Flask(__name__)
    app.register_blueprint(api_bp)

    @app.errorhandler(404)
    def handle_not_found(_error):
        return jsonify({"error": "Endpoint not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_error):
        return jsonify({"error": "Method not allowed."}), 405

    @app.errorhandler(500)
    def handle_internal_error(_error):
        return jsonify({"error": "Internal server error."}), 500

    return app


app = create_app()


if __name__ == "__main__":
    try:
        seed_default_prompt()
    except PyMongoError as exc:
        logger.warning("Could not auto-seed default prompt on startup: %s", exc)

    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.FLASK_DEBUG)
