"""Ticket 35 (issue #14): at phone width the conversation list can be opened.

Found 2026-12-21 at 375 x 812: the sidebar became one horizontal row, the conversation list was
squeezed to 16 px, "+ New chat" wrapped onto three lines and the page scrolled sideways.
"""
import pytest

from tests.ui.conftest import NO_PLAYWRIGHT, seed_conversation, sign_in

expect = pytest.importorskip("playwright.sync_api", reason=NO_PLAYWRIGHT).expect

TITLES = ("Morning order", "Supplier check", "August revenue")


def _seed(user):
    for title in TITLES:
        seed_conversation(user, title, [("user", title)])


def test_phone_page_does_not_scroll_sideways(phone, live_server):
    _seed("Phone One")
    sign_in(phone, live_server, "Phone One")
    assert phone.evaluate("document.scrollingElement.scrollWidth") <= 375
    assert phone.locator("#new-chat").bounding_box()["height"] <= 48  # one line, not three


def test_phone_menu_opens_the_conversation_list(phone, live_server):
    _seed("Phone Two")
    sign_in(phone, live_server, "Phone Two")
    sidebar = phone.locator(".sidebar")
    expect(sidebar).not_to_be_in_viewport()

    phone.get_by_role("button", name="Open conversations").click()
    target = phone.get_by_role("button", name="Supplier check")
    expect(target).to_be_in_viewport()
    assert target.bounding_box()["width"] >= 200

    target.click()
    expect(phone.locator("#conv-title")).to_have_text("Supplier check")
    expect(sidebar).not_to_be_in_viewport()
