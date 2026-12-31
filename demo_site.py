"""The shared demo in one container: the website, the API, and fresh sample charts.

The database is a file inside the container. It is rebuilt each time the container
starts, so every start shows the same fictional charts. Run it with one worker.
"""

import os
import tempfile
from pathlib import Path

database = Path(tempfile.mkdtemp(prefix="care-loop-")) / "demo.db"
os.environ["DATABASE_URL"] = f"sqlite:///{database}"

from hosted import app as api  # noqa: E402  (puts backend/ on the import path)

from app.db import Base, get_engine, session_scope  # noqa: E402
from app.demo.ravi import reset_ravi  # noqa: E402
from app.services.seed_service import seed, seed_morning_doses  # noqa: E402
from app.website import Website  # noqa: E402

if not api.config["DEMO_PASSCODE"]:
    raise RuntimeError("DEMO_PASSCODE is required. This site is for a shared demo only.")

with api.app_context():
    Base.metadata.create_all(get_engine())
    with session_scope() as session:
        seed(session)
        seed_morning_doses(session)
        reset_ravi(session)

site = Website(api, Path(__file__).resolve().parent / "web" / "dist")
