"""Ticket 38 (issue #17): the browser harness itself, on spec.md §7 check 1."""
import pytest

from tests.ui.conftest import NO_PLAYWRIGHT, sign_in

expect = pytest.importorskip("playwright.sync_api", reason=NO_PLAYWRIGHT).expect


def test_sign_in_shows_an_empty_chat(page, live_server):
    sign_in(page, live_server, "Smoke Test")
    expect(page.locator("#conv-title")).to_have_text("New chat")
    expect(page.locator("#messages .empty")).to_be_visible()
    expect(page.locator("#who")).to_contain_text("Smoke Test")
