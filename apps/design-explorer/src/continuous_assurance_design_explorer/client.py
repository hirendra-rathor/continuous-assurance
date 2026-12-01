"""Open an origin-bound HTTP client using the path printed by ca browse --no-open."""

from __future__ import annotations

import ipaddress
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from xml.etree import ElementTree

from .access import LAUNCH_ROUTE, SESSION_ROUTE


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ExplorerSession:
    """Redeem a private launch file once, then request paths on that server."""

    def __init__(self, launch_file: Path):
        form = ElementTree.parse(launch_file).find(".//form[@id='launch']")
        field = form.find("input[@name='ticket']") if form is not None else None
        if form is None or field is None:
            raise ValueError("Select the launch file printed by ca browse --no-open.")
        url = urlsplit(form.attrib["action"])
        if (url.scheme != "http" or not ipaddress.IPv4Address(url.hostname).is_loopback
                or url.username is not None or url.password is not None or url.path != LAUNCH_ROUTE
                or url.query or url.fragment != "open"):
            raise ValueError("Invalid Explorer launch file.")
        self.origin = f"http://{url.netloc}"
        # Both the ticket and the session must reach only the bound server.
        self._opener = build_opener(ProxyHandler({}), _NoRedirect())
        request = Request(self.origin + SESSION_ROUTE, method="POST")
        request.add_unredirected_header("Authorization", "Bearer " + field.attrib["value"])
        with self._opener.open(request, timeout=10) as response:
            self._credential = json.load(response)["credential"]

    def open(self, path: str, *, method="GET", data=None, headers=None, timeout=90):
        """Return a urllib response. The caller closes it after reading."""
        if not path.startswith("/") or path.startswith("//") or "\\" in path:
            raise ValueError("Select a path on the current Explorer server.")
        request = Request(self.origin + path.partition("#")[0], data=data, headers=headers or {}, method=method)
        request.add_unredirected_header("Authorization", "Bearer " + self._credential)
        return self._opener.open(request, timeout=timeout)
