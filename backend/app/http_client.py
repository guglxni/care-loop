"""Outbound HTTP that does not follow redirects.

urllib copies request headers to the redirect target, including one on another
host. These requests carry credentials, so a redirect is an error.
"""

import urllib.request


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def open_without_redirects(request: urllib.request.Request, timeout: float):
    """Open a request. A 3xx response raises urllib.error.HTTPError."""
    return _opener.open(request, timeout=timeout)
