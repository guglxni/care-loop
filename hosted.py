"""Entry point for the hosted API. Locally, run ``flask --app wsgi`` in ``backend/``.

The API needs ``backend/`` and ``intelligence/``, so the host builds from the
repository root and this file puts ``backend/`` on the import path.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app import create_app  # noqa: E402

app = create_app()
