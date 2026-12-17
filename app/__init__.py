import click
from flask import Flask, jsonify, Response
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect, text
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
    if app.config.get("APP_ENV") == "production" and (
        not app.config.get("SECRET_KEY")
        or app.config.get("SECRET_KEY") == "local-development-only-change-me"
    ):
        raise RuntimeError("Set a strong SECRET_KEY before running in production.")

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.login_view = "main.login"
    login_manager.login_message = "Please log in to access MediFlow."
    login_manager.login_message_category = "error"

    from app import models  # noqa: F401
    from app.routes import bp
    app.register_blueprint(bp)

    @app.template_filter("inr")
    def inr_filter(paise):
        value = (int(paise or 0)) / 100
        return f"₹{value:,.2f}"

    @app.get("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="ok", database="ok"), 200
        except Exception:
            app.logger.exception("Database health check failed")
            db.session.rollback()
            return jsonify(status="error", database="unavailable"), 503

    @app.get("/live")
    def live():
        # Liveness should not depend on the database; Kubernetes can restart
        # a wedged process without restarting it during a temporary DB outage.
        return jsonify(status="alive"), 200

    @app.get("/ready")
    def ready():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="ready"), 200
        except Exception:
            db.session.rollback()
            return jsonify(status="not_ready"), 503

    @app.get("/metrics")
    def metrics():
        # Prometheus text exposition format; deliberately exposes counts only.
        from app.models import Appointment, Doctor, Invoice, Patient
        from sqlalchemy import func
        values = {
            "mediflow_patients_total": db.session.scalar(db.select(func.count(Patient.id)).where(Patient.is_active.is_(True))) or 0,
            "mediflow_doctors_total": db.session.scalar(db.select(func.count(Doctor.id)).where(Doctor.is_active.is_(True))) or 0,
            "mediflow_appointments_total": db.session.scalar(db.select(func.count(Appointment.id))) or 0,
            "mediflow_invoices_total": db.session.scalar(db.select(func.count(Invoice.id))) or 0,
        }
        body = "# HELP mediflow_app_up Application health.\n# TYPE mediflow_app_up gauge\nmediflow_app_up 1\n"
        for name, value in values.items():
            body += f"# TYPE {name} gauge\n{name} {value}\n"
        return Response(body, mimetype="text/plain; version=0.0.4; charset=utf-8")

    def migrate_schema():
        """Apply additive, data-preserving schema changes for existing installs."""
        db.create_all()
        inspector = inspect(db.engine)
        additions = {
            "user": ("is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
            "patient": ("is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
            "doctor": ("is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
        }
        for table_name, (column_name, definition) in additions.items():
            if table_name in inspector.get_table_names():
                columns = {column["name"] for column in inspector.get_columns(table_name)}
                if column_name not in columns:
                    # Table/column/definition are fixed constants above, not user input.
                    db.session.execute(text(
                        f'ALTER TABLE "{table_name}" ADD COLUMN "{column_name}" {definition}'
                    ))
        user_columns = {
            column["name"] for column in inspect(db.engine).get_columns("user")
        }
        if "session_version" not in user_columns:
            db.session.execute(text(
                'ALTER TABLE "user" ADD COLUMN "session_version" '
                'INTEGER NOT NULL DEFAULT 1'
            ))
        db.session.commit()

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables and apply safe additive migrations."""
        migrate_schema()
        click.echo("Database initialized; existing records preserved and schema checked.")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Add fictional demo doctors without duplicating existing entries."""
        from app.models import Doctor
        doctors = [
            ("Dr. Meera Kulkarni", "Cardiology"),
            ("Dr. Arjun Rao", "Orthopedics"),
            ("Dr. Sana Sheikh", "Neurology"),
            ("Dr. Vikram Joshi", "General Medicine"),
        ]
        for name, specialty in doctors:
            existing = db.session.scalar(db.select(Doctor).where(Doctor.name == name))
            if not existing:
                db.session.add(Doctor(name=name, specialty=specialty))
        db.session.commit()
        click.echo("Demo doctors added successfully.")

    @app.cli.command("create-admin")
    def create_admin():
        """Create an administrator interactively; refuses duplicate usernames."""
        from app.models import User
        migrate_schema()
        username = click.prompt("Administrator username").strip()
        if not username:
            raise click.ClickException("Username cannot be empty.")
        if db.session.scalar(db.select(User).where(User.username == username)):
            raise click.ClickException("That username already exists.")
        password = click.prompt("Administrator password", hide_input=True, confirmation_prompt=True)
        if len(password) < 12:
            raise click.ClickException("Password must contain at least 12 characters.")
        db.session.add(User(username=username, password_hash=generate_password_hash(password), role="admin"))
        db.session.commit()
        click.echo("Administrator account created successfully.")

    return app
