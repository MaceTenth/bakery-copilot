"""Ticket 36 (issue #15, includes #6): the composer handles a photo on its own.

Found 2026-12-21: a photo with an empty text box was blocked by the browser ("Please fill out this
field"), an attachment showed only its file name with no way to remove it, an image over 5 MB opened
an alert(), and the attach control could not be reached with the keyboard.
"""
import base64

import pytest

from tests.ui.conftest import NO_PLAYWRIGHT, sign_in, wait_for_reply

expect = pytest.importorskip("playwright.sync_api", reason=NO_PLAYWRIGHT).expect

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _attach(page, size: int | None = None):
    data = PNG if size is None else PNG + b"\0" * (size - len(PNG))
    page.set_input_files("#image", files=[{"name": "invoice.png", "mimeType": "image/png", "buffer": data}])


def _sent_an_image(fake_model) -> bool:
    content = fake_model.last_messages[-1]["content"]
    return not isinstance(content, str) and any(block.get("type") == "image" for block in content)


def test_photo_without_text_sends(page, live_server, fake_model):
    sign_in(page, live_server, "Composer One")
    _attach(page)
    page.click("#send")
    expect(page.locator(".msg.user img")).to_be_visible()
    expect(page.locator(".msg.assistant").last).to_contain_text("(fake model)")
    wait_for_reply(page)
    assert _sent_an_image(fake_model)


def test_attachment_shows_a_thumbnail_and_can_be_removed(page, live_server, fake_model):
    sign_in(page, live_server, "Composer Two")
    _attach(page)
    expect(page.locator("#attachment img")).to_be_visible()
    page.get_by_role("button", name="Remove attachment").click()
    expect(page.locator("#attachment")).to_be_hidden()

    page.fill("#input", "Text only")
    page.press("#input", "Enter")
    expect(page.locator(".msg.assistant").last).to_contain_text("You said: Text only")
    wait_for_reply(page)
    assert not _sent_an_image(fake_model)


def test_image_over_5_mb_shows_a_message_not_an_alert(page, live_server):
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    sign_in(page, live_server, "Composer Three")
    _attach(page, size=5 * 1024 * 1024 + 1)
    expect(page.locator("#attachment")).to_contain_text("5 MB")
    expect(page.locator("#attachment img")).to_have_count(0)
    assert dialogs == []


def test_attach_button_is_reachable_with_the_keyboard(page, live_server):
    sign_in(page, live_server, "Composer Four")
    page.focus("#input")
    page.keyboard.press("Shift+Tab")
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Attach an invoice photo"
