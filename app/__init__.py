
import click

from flask import Flask, jsonify
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import text
from werkzeug.security import generate_password_hash

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "main.login"
    login_manager.login_message = "Please log in to access MediFlow."
    login_manager.login_message_category = "error"

    from app import models
    from app.routes import bp

    app.register_blueprint(bp)

    @app.get("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({
                "status": "ok",
                "database": "ok"
            }), 200
        except Exception:
            app.logger.exception("Database health check failed")
            return jsonify({
                "status": "error",
                "database": "unavailable"
            }), 503

    @app.cli.command("init-db")
    def init_db():
        """Create database tables without deleting existing data."""
        db.create_all()
        click.echo("Database tables created successfully.")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Add fictional demo doctors."""
        from app.models import Doctor

        doctors = [
            ("Dr. Meera Kulkarni", "Cardiology"),
            ("Dr. Arjun Rao", "Orthopedics"),
            ("Dr. Sana Sheikh", "Neurology"),
            ("Dr. Vikram Joshi", "General Medicine"),
        ]

        for name, specialty in doctors:
            existing = db.session.scalar(
                db.select(Doctor).where(Doctor.name == name)
            )
            if not existing:
                db.session.add(Doctor(name=name, specialty=specialty))

        db.session.commit()
        click.echo("Demo doctors added successfully.")

    @app.cli.command("create-admin")
    def create_admin():
        """Create the first administrator interactively."""
        from app.models import User

        db.create_all()

        username = click.prompt("Administrator username").strip()

        if not username:
            raise click.ClickException("Username cannot be empty.")

        existing = db.session.scalar(
            db.select(User).where(User.username == username)
        )

        if existing:
            raise click.ClickException("That username already exists.")

        password = click.prompt(
            "Administrator password",
            hide_input=True,
            confirmation_prompt=True,
        )

        if len(password) < 12:
            raise click.ClickException(
                "Password must contain at least 12 characters."
            )

        user = User(
            username=username,
            password_hash=generate_password_hash(password),
            role="admin",
        )

        db.session.add(user)
        db.session.commit()

        click.echo("Administrator account created successfully.")

    return app
