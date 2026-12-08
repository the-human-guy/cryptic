import functools
import http.server
import os
import threading

import pytest
from dotenv import load_dotenv

from tests.cryptic_page import CrypticPage
from tests.utils import find_project_root

load_dotenv()

# Set CRYPTIC_URL to test a deployed instance (e.g. https://the-human-guy.github.io/cryptic/)
# instead of a local server started by the tests.
CRYPTIC_URL = os.getenv("CRYPTIC_URL")
# Optional path to a Chromium binary, if the one bundled with playwright is not installed.
CHROMIUM_EXECUTABLE = os.getenv("CHROMIUM_EXECUTABLE")


class _NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def cryptic_url():
    if CRYPTIC_URL:
        yield CRYPTIC_URL.rstrip("/") + "/"
        return
    handler = functools.partial(_NoCacheHandler, directory=str(find_project_root()))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    args = dict(browser_type_launch_args)
    if CHROMIUM_EXECUTABLE:
        args["executable_path"] = CHROMIUM_EXECUTABLE
    return args


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "accept_downloads": True,
        "permissions": ["clipboard-read", "clipboard-write"],
    }


@pytest.fixture
def cryptic_page(page, cryptic_url) -> CrypticPage:
    """A freshly loaded Cryptic app in a new browser context (new service worker, empty state)."""
    cryptic = CrypticPage(page, cryptic_url)
    cryptic.open()
    yield cryptic
    assert cryptic.page_errors == [], "uncaught errors in the page"
