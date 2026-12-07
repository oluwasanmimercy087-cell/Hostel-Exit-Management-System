import os
from flask import Flask

def create_app():
    app = Flask(__name__)

    app.config['SECRET_KEY'] = os.environ.get(
        'SECRET_KEY',
        'development-only-secret-key'
    )

    from app.routes import main
    app.register_blueprint(main)

    from app.database import init_db

    with app.app_context():
        init_db()

    return app