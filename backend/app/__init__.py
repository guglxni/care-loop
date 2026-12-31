"""Care Loop Flask application."""

import logging

import click
from dotenv import load_dotenv
from flask import Flask

from app.config import load_settings
from app.db import close_db, init_engine, session_scope
from app.errors import register_error_handlers
from app.ingest import register_ingest_blueprints
from app.routes import register_blueprints
from app.security import register_security


def create_app() -> Flask:
    load_dotenv(override=False)
    app = Flask(__name__, static_folder=None)
    settings = load_settings()
    app.config.update(settings)
    init_engine(settings["DATABASE_URL"])
    # Flask leaves this logger at WARNING, which drops the outbound call audit line.
    app.logger.setLevel(logging.INFO)
    register_error_handlers(app)
    register_security(app)
    register_blueprints(app)
    register_ingest_blueprints(app)
    if settings["DEMO_ENABLED"]:
        _register_demo_ravi(app)
    if settings["DEMO_PASSCODE"]:
        from app.demo_access import bp as demo_access_bp

        app.register_blueprint(demo_access_bp)
    app.teardown_appcontext(close_db)
    _register_commands(app)
    return app


def _register_demo_ravi(app: Flask) -> None:
    """Synthetic Ravi Sharma chart. Does not replace the other blueprints."""
    from app.demo.routes import bp as demo_ravi_bp

    app.register_blueprint(demo_ravi_bp)


def _register_commands(app: Flask) -> None:
    @app.cli.command("seed")
    def seed_command() -> None:
        """Insert the synthetic development chart. Apply database migrations first."""
        from app.services.seed_service import seed, seed_morning_doses

        with session_scope() as session:
            created = seed(session)
            if created:
                seed_morning_doses(session)
        click.echo(
            "Inserted the synthetic Meera Iyer chart."
            if created
            else "Synthetic chart already present."
        )

    @app.cli.command("run-due-calls")
    @click.option("--dry-run", is_flag=True, help="List the calls that are due. Place none.")
    def run_due_calls_command(dry_run: bool) -> None:
        """Place planned check-in calls that are due. Run it every few minutes."""
        from app.services.schedule_service import due_plans, run_due_calls
        from app.timeutil import utcnow

        with session_scope() as session:
            if dry_run or not app.config["SCHEDULED_CALLS_ENABLED"]:
                for plan in due_plans(session, utcnow()):
                    click.echo(f"due: {plan.call_type} at {plan.local_time} for {plan.patient_id}")
                click.echo(
                    "No call was placed. "
                    + ("Dry run." if dry_run else "Set SCHEDULED_CALLS_ENABLED=1 to place calls.")
                )
                return
            counts = run_due_calls(session, utcnow())
            click.echo(", ".join(f"{name}: {count}" for name, count in counts.items()))

    @app.cli.command("review-charts")
    def review_charts_command() -> None:
        """Look for missing readings, unconfirmed doses, and overdue visits on every chart."""
        from sqlalchemy import select

        from app.models import Patient
        from app.services.review_service import review_chart

        with session_scope() as session:
            patient_ids = session.scalars(select(Patient.id)).all()
            for patient_id in patient_ids:
                review_chart(session, str(patient_id))
            click.echo(f"Reviewed {len(patient_ids)} charts.")

    @app.cli.command("upgrade-sqlite")
    def upgrade_sqlite_command() -> None:
        """Add new tables to a local SQLite demo file. Postgres uses the SQL migrations."""
        from app.db import Base, get_engine

        engine = get_engine()
        if engine.dialect.name != "sqlite":
            raise click.ClickException("Apply supabase/migrations to Postgres instead.")
        Base.metadata.create_all(engine)
        click.echo("Tables are up to date.")
