"""Ticket 34 (issue #13): Hebrew reads right to left, English left to right.

Found 2026-12-21: nothing set a text direction, so Hebrew came out left to right: the question mark
jumped to the start of the line, list bullets sat on the left, and titles were cut from the wrong side.
"""
import pytest

from tests.ui.conftest import NO_PLAYWRIGHT, _unavailable, seed_conversation, sign_in

expect = pytest.importorskip("playwright.sync_api", reason=NO_PLAYWRIGHT).expect

HE_QUESTION = "כמה חלות מכרנו באוגוסט 2026?"
HE_REPLY = (
    "באוגוסט 2026 נמכרו **362 חלות**.\n\n"
    "- תל אביב – פלורנטין: 136\n"
    "- רמת גן: 71\n\n"
    "| סניף | חלות |\n|---|---|\n| הרצליה | 62 |"
)
EN_QUESTION = "How many Challah did we sell in August 2026?"
EN_REPLY = "We sold **362 Challah** in August 2026.\n\n- Florentin: 136"

DIRECTIONS = """() => {
  const dir = (el) => !el ? 'missing' : el.matches(':dir(rtl)') ? 'rtl' : 'ltr';
  const [heQ, heA, enQ, enA] = document.querySelectorAll('.msg .body');
  return {
    heQuestion: dir(heQ.querySelector('p')), heParagraph: dir(heA.querySelector('p')),
    heListItem: dir(heA.querySelector('li')), heTableCell: dir(heA.querySelector('td')),
    enQuestion: dir(enQ.querySelector('p')), enParagraph: dir(enA.querySelector('p')),
    enListItem: dir(enA.querySelector('li')),
    title: dir(document.getElementById('conv-title')),
    conversationButton: dir(document.querySelector('#conversations button.active')),
  };
}"""


def test_hebrew_reads_right_to_left_and_english_left_to_right(page, live_server):
    seed_conversation("Rtl Chat", HE_QUESTION, [
        ("user", HE_QUESTION), ("assistant", HE_REPLY), ("user", EN_QUESTION), ("assistant", EN_REPLY),
    ])
    sign_in(page, live_server, "Rtl Chat")
    page.get_by_role("button", name=HE_QUESTION).click()
    expect(page.locator(".msg")).to_have_count(4)
    if not page.evaluate("() => !!window.marked"):
        _unavailable("marked.js did not load from its CDN, so replies have no lists or tables to check")
    assert page.evaluate(DIRECTIONS) == {
        "heQuestion": "rtl", "heParagraph": "rtl", "heListItem": "rtl", "heTableCell": "rtl",
        "enQuestion": "ltr", "enParagraph": "ltr", "enListItem": "ltr",
        "title": "rtl", "conversationButton": "rtl",
    }


def test_text_box_follows_the_language_typed(page, live_server):
    sign_in(page, live_server, "Rtl Box")
    page.fill("#input", HE_QUESTION)
    assert page.eval_on_selector("#input", "el => el.matches(':dir(rtl)')")
    page.fill("#input", EN_QUESTION)
    assert page.eval_on_selector("#input", "el => el.matches(':dir(ltr)')")
