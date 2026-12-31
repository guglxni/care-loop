"""Serves the built website beside the API, for a host that runs one container.

Paths under ``/api/`` go to the API unchanged, with its own access rules. Everything
else is a file from the website build, or the page itself for the app's own routes.
"""

from pathlib import Path

from flask import Flask
from werkzeug.exceptions import MethodNotAllowed, NotFound
from werkzeug.utils import send_from_directory
from werkzeug.wrappers import Response

from app.demo_access import has_demo_session

PAGE = "index.html"
# Pages whose own file is sent only to a visitor who gave the passcode.
PRIVATE_FILES = ("assets/ProposalPage",)

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow",
    "Strict-Transport-Security": "max-age=31536000",
}


class Website:
    def __init__(self, api: Flask, folder: Path) -> None:
        if not (folder / PAGE).is_file():
            raise RuntimeError(f"The website is not built: {folder / PAGE} is missing")
        self.api = api
        # Only these exact names are served, so no other spelling of a path reaches a file.
        self.folder = folder.resolve()
        self.files = frozenset(
            item.relative_to(self.folder).as_posix() for item in self.folder.rglob("*") if item.is_file()
        )

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")
        if path == "/api" or path.startswith("/api/"):
            return self.api(environ, start_response)
        response = self._file(environ, path.removeprefix("/"))
        response.headers.update(_HEADERS)
        return response(environ, start_response)

    def _file(self, environ, name: str) -> Response:
        if environ["REQUEST_METHOD"] not in {"GET", "HEAD"}:
            return MethodNotAllowed(["GET", "HEAD"]).get_response(environ)
        if name not in self.files:
            # A missing file is an error. Any other path is a page of the app.
            if name.startswith("assets/"):
                return NotFound().get_response(environ)
            name = PAGE
        private = name.startswith(PRIVATE_FILES)
        if private and not self._may_open(environ):
            return NotFound().get_response(environ)
        response = send_from_directory(self.folder, name, environ)
        if private:
            response.headers["Cache-Control"] = "no-store"
        elif name.startswith("assets/"):
            # The file name changes with its contents.
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response

    def _may_open(self, environ) -> bool:
        if not self.api.config.get("DEMO_PASSCODE"):
            return True
        with self.api.request_context(environ):
            return has_demo_session()
