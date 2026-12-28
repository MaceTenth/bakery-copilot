"""Ticket 37 (issue #16): sign-in message, example questions, tool chips, invoices panel.

Found 2026-12-21: a wrong password said "Please sign in."; two of the three example questions asked
about dates after the data ends and were not buttons; each tool call showed two chips, one of them raw
JSON; the invoices panel wrapped dates, dropped the currency symbol and did not refresh while open.
"""
import re
from datetime import date

import pytest
from sqlalchemy import func

from app.agent import ModelEvent
from app.costs import Usage
from app.db import Invoice, Sale, SessionLocal
from tests.ui.conftest import NO_PLAYWRIGHT, sign_in, wait_for_reply

expect = pytest.importorskip("playwright.sync_api", reason=NO_PLAYWRIGHT).expect

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
MONTHS_HE = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי",
             "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]


def _tool_turn(tool_id, name, tool_input):
    return [ModelEvent(type="stop", stop_reason="tool_use", usage=Usage(50, 10),
                       content=[{"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}])]


def _text_turn(text):
    return [ModelEvent(type="text", text=text),
            ModelEvent(type="stop", stop_reason="end_turn", usage=Usage(80, 10), content=[{"type": "text", "text": text}])]


def test_wrong_password_says_so(page, live_server):
    page.goto(live_server)
    page.fill("#login-name", "Polish One")
    page.fill("#login-password", "not-the-password")
    page.press("#login-password", "Enter")
    expect(page.locator("#login-error")).to_have_text("Wrong password.")


@pytest.mark.parametrize("locale, months, direction", [("en-US", MONTHS, "ltr"), ("he-IL", MONTHS_HE, "rtl")])
def test_example_questions_are_buttons_inside_the_data_that_send(browser, live_server, fake_model, locale, months, direction):
    """Ticket 39: nine questions in three groups, in the browser's language."""
    with SessionLocal() as db:
        first, last = db.query(func.min(Sale.order_date), func.max(Sale.order_date)).one()
    context = browser.new_context(viewport={"width": 1280, "height": 800}, locale=locale)
    page = context.new_page()
    page.set_default_timeout(10_000)
    sign_in(page, live_server, f"Polish Two {locale[:2]}")
    expect(page.locator(".empty .hint-group h3")).to_have_count(3)
    hints = page.locator(".empty .hint")
    expect(hints).to_have_count(9)
    texts = hints.all_inner_texts()
    assert len(set(texts)) == 9, texts
    for i, text in enumerate(texts):
        assert hints.nth(i).evaluate("el => el.tagName") == "BUTTON", text
        assert hints.nth(i).evaluate("el => getComputedStyle(el).direction") == direction, text
        named = re.findall(r"(%s) (\d{4})" % "|".join(months), text)
        assert named, f"{text!r} names no month, so its answer depends on today's date"
        for month, year in named:
            assert first.replace(day=1) <= date(int(year), months.index(month) + 1, 1) <= last, text

    hints.first.click()
    expect(page.locator(".msg.user").first).to_contain_text(texts[0])  # sent, not just typed
    expect(page.locator(".msg.assistant").last).to_contain_text("(fake model)")
    context.close()


def test_one_chip_per_tool_call_without_raw_json(page, live_server, fake_model):
    fake_model.turns.extend([
        _tool_turn("tu_ui_chip", "sales_query",
                   {"metric": "revenue", "group_by": "branch", "date_from": "2026-08-01", "date_to": "2026-08-31"}),
        _text_turn("Florentin led August."),
    ])
    sign_in(page, live_server, "Polish Three")
    page.fill("#input", "Revenue by branch for August 2026")
    page.press("#input", "Enter")
    reply = page.locator(".msg.assistant").last
    expect(reply).to_contain_text("Florentin led August.")
    wait_for_reply(page)
    chips = reply.locator(".chip.tool")
    expect(chips).to_have_count(1)
    text = chips.first.inner_text()
    assert text.startswith("✓ sales_query"), text  # spec §7 check 3: the tool call stays visible
    assert "{" not in text, text


def test_invoice_panel_shows_currency_keeps_dates_on_one_line_and_refreshes(page, live_server, fake_model):
    with SessionLocal() as db:
        db.add(Invoice(supplier="Panel Test Supplier", invoice_number="PT-1", amount=5460.0, currency="EUR",
                       invoice_date=date(2026, 12, 15), status="logged", flagged=True, source_ref="ui-test-panel-1"))
        db.commit()
    sign_in(page, live_server, "Polish Four")
    page.click("#toggle-invoices")
    row = page.locator("#invoice-rows tr", has_text="Panel Test Supplier")
    expect(row.locator("td").nth(2)).to_have_text("€5,460.00")
    date_lines = row.locator("td").first.evaluate(
        "td => { const r = document.createRange(); r.selectNodeContents(td);"
        " return new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size; }")
    assert date_lines == 1

    fake_model.turns.extend([
        _tool_turn("tu_ui_log", "log_invoice", {
            "supplier": "Refresh Test Supply", "invoice_number": "RT-9", "amount": 120.5, "currency": "ILS",
            "invoice_date": "2026-12-20", "source_ref": "ui-test-refresh-1"}),
        _text_turn("Logged Refresh Test Supply RT-9."),
    ])
    page.fill("#input", "Log this invoice")
    page.press("#input", "Enter")
    wait_for_reply(page)
    new_row = page.locator("#invoice-rows tr", has_text="Refresh Test Supply")
    expect(new_row).to_be_visible()  # the open panel refreshed by itself
    expect(new_row.locator("td").nth(2)).to_have_text("₪120.50")
