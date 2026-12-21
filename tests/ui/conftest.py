"""Browser tests (ticket 38): the real UI in headless Chromium, against a live server with the fake model.

The parent conftest has already set the environment (fake model, throwaway SQLite), so the server
started here runs the same app object the API tests use, in a background thread.

Locally the tests skip when Playwright or a browser is missing. CI sets REQUIRE_UI_TESTS=1, so there
a missing browser fails the run instead of hiding the tests.
"""
import os
import socket
import threading
import time

import pytest
import uvicorn

from app import agent as agent_module
from app.db import Conversation, Message, SessionLocal, User
from app.main import app

PASSWORD = "test-pass"  # set by tests/conftest.py
REQUIRED = os.environ.get("REQUIRE_UI_TESTS") == "1"
NO_PLAYWRIGHT = "Playwright is not installed (pip install -r requirements-dev.txt)"

if REQUIRED:
    import playwright  # noqa: F401 - in CI a missing Playwright is an error, not a skip


def _unavailable(reason: str):
    if REQUIRED:
        pytest.fail(f"UI tests are required here but cannot run: {reason}")
    pytest.skip(reason)


@pytest.fixture(scope="session")
def live_server():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 30
    while not server.started:
        if time.time() > deadline or not thread.is_alive():
            raise RuntimeError("the UI test server did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="session")
def browser():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        _unavailable(NO_PLAYWRIGHT)
    pw = sync_playwright().start()
    launched, errors = None, []
    # Playwright's own Chromium first (CI installs it); the machine's Chrome as a local fallback.
    for options in ({}, {"channel": "chrome"}):
        try:
            launched = pw.chromium.launch(**options)
            break
        except Exception as e:  # noqa: BLE001 - any launch failure means "try the next browser"
            errors.append(str(e).strip().splitlines()[0])
    if launched is None:
        pw.stop()
        _unavailable("no browser for Playwright (python -m playwright install chromium): " + "; ".join(errors))
    yield launched
    launched.close()
    pw.stop()


@pytest.fixture
def page(browser):
    """A desktop-sized page with its own cookies."""
    context = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-US")
    p = context.new_page()
    p.set_default_timeout(10_000)
    yield p
    context.close()


@pytest.fixture
def phone(browser):
    """A phone-sized page (375 x 812, touch) with its own cookies."""
    context = browser.new_context(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True, locale="en-US")
    p = context.new_page()
    p.set_default_timeout(10_000)
    yield p
    context.close()


@pytest.fixture
def fake_model(live_server):
    """The scripted fake model behind the live server; tests push turns onto it."""
    fake = agent_module.FakeModelClient()
    app.state.model_client = fake
    yield fake
    fake.turns.clear()


def sign_in(page, base_url: str, name: str) -> None:
    page.goto(base_url)
    page.fill("#login-name", name)
    page.fill("#login-password", PASSWORD)
    page.press("#login-password", "Enter")
    page.wait_for_selector("#app", state="visible")


def seed_conversation(user_name: str, title: str, turns: list[tuple[str, str]]) -> int:
    """Store a conversation of (role, text) messages straight in the database; returns its id."""
    with SessionLocal() as db:
        user = db.query(User).filter_by(name=user_name).one_or_none()
        if user is None:
            user = User(name=user_name)
            db.add(user)
            db.flush()
        conv = Conversation(user_id=user.id, title=title)
        db.add(conv)
        db.flush()
        for role, text in turns:
            db.add(Message(conversation_id=conv.id, user_id=user.id, role=role, content=text))
        db.commit()
        return conv.id


def wait_for_reply(page) -> None:
    """Wait until the streamed reply has finished (the Send button comes back)."""
    page.wait_for_function("() => !document.getElementById('send').disabled")
