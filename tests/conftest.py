import functools
import http.server
import os
import threading

import pytest
from dotenv import load_dotenv

from tests.cryptic_page import CrypticPage
from tests.utils import find_project_root

load_dotenv()

# Optional path to a Chromium binary, if the one bundled with playwright is not installed.
CHROMIUM_EXECUTABLE = os.getenv("CHROMIUM_EXECUTABLE")


class _NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def base_url(base_url):
    """The app under test.

    By default the tests serve this checkout on a local web server. To test an instance that is
    already running instead (e.g. GitHub Pages), pass it with pytest-base-url's standard option:
    `pytest --base-url https://the-human-guy.github.io/cryptic/` (or set PYTEST_BASE_URL).
    """
    if base_url:
        yield base_url.rstrip("/") + "/"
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
def cryptic_page(page, base_url) -> CrypticPage:
    """A freshly loaded Cryptic app in a new browser context (new service worker, empty state)."""
    return CrypticPage(page, base_url).open()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """Fail a test whose page threw an uncaught JavaScript error, even if its own checks passed.

    Done here, right after the test body, rather than in the fixture's teardown: an assert in a
    teardown is reported as an extra "error" of a passed test instead of a failed test.
    """
    result = yield  # if the test itself failed, its exception propagates from here
    cryptic = item.funcargs.get("cryptic_page")
    if cryptic is not None and cryptic.page_errors:
        pytest.fail("uncaught errors in the page:\n" + "\n".join(cryptic.page_errors), pytrace=False)
    return result
