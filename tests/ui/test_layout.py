"""Ticket 33 (issue #12): the chat area stays inside the window.

Found 2026-12-21: in a chat taller than the window, the message list grew with its content, so the
composer and each new reply dropped below the bottom edge and the whole page scrolled instead.
"""
import pytest

from tests.ui.conftest import NO_PLAYWRIGHT, seed_conversation, sign_in, wait_for_reply

expect = pytest.importorskip("playwright.sync_api", reason=NO_PLAYWRIGHT).expect

LONG_REPLY = "\n\n".join(f"Paragraph {i}: Florentin sold the most challah that week." for i in range(6))

GEOMETRY = """() => {
  const list = document.getElementById('messages'), composer = document.getElementById('composer');
  return {
    viewport: innerHeight,
    pageHeight: document.scrollingElement.scrollHeight,
    composerBottom: composer.getBoundingClientRect().bottom,
    listAtBottom: list.scrollTop + list.clientHeight >= list.scrollHeight - 2,
    lastMessageBottom: list.lastElementChild.getBoundingClientRect().bottom,
    listBottom: list.getBoundingClientRect().bottom,
  };
}"""


def _open_long_chat(page, live_server, user):
    turns = []
    for i in range(12):
        turns += [("user", f"Question {i}"), ("assistant", LONG_REPLY)]
    seed_conversation(user, "A long chat", turns)
    sign_in(page, live_server, user)
    page.get_by_role("button", name="A long chat").click()
    expect(page.locator(".msg")).to_have_count(24)


def test_long_chat_keeps_the_composer_on_screen(page, live_server):
    _open_long_chat(page, live_server, "Layout One")
    g = page.evaluate(GEOMETRY)
    assert g["composerBottom"] <= g["viewport"], g
    assert g["pageHeight"] <= g["viewport"], g  # the page itself does not scroll
    assert g["listAtBottom"], g  # the chat opens at its newest message


def test_new_reply_in_a_long_chat_is_in_view(page, live_server, fake_model):
    _open_long_chat(page, live_server, "Layout Two")
    page.fill("#input", "One more question")
    page.press("#input", "Enter")
    expect(page.locator(".msg.assistant").last).to_contain_text("You said: One more question")
    wait_for_reply(page)
    g = page.evaluate(GEOMETRY)
    assert g["lastMessageBottom"] <= g["listBottom"] + 1, g
    assert g["composerBottom"] <= g["viewport"], g
