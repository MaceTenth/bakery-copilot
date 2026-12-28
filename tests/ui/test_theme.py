"""Ticket 39: the light theme. Readable text, a sidebar button that stays in the sidebar, and a text box
without a scrollbar (issue #20)."""
from datetime import date

import pytest

from app.db import Invoice, SessionLocal
from tests.ui.conftest import NO_PLAYWRIGHT, seed_conversation, sign_in

expect = pytest.importorskip("playwright.sync_api", reason=NO_PLAYWRIGHT).expect

# WCAG contrast between an element's text and the first opaque background behind it.
CONTRAST = """el => {
  const rgba = (s) => { const n = s.match(/[\\d.]+/g).map(Number); return n.length < 4 ? [...n, 1] : n; };
  const lum = (c) => { const [r, g, b] = c.slice(0, 3).map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; });
    return .2126 * r + .7152 * g + .0722 * b; };
  let box = el, bg = rgba(getComputedStyle(box).backgroundColor);
  while (bg[3] < 1 && box.parentElement) { box = box.parentElement; bg = rgba(getComputedStyle(box).backgroundColor); }
  const [hi, lo] = [lum(rgba(getComputedStyle(el).color)), lum(bg)].sort((a, b) => b - a);
  return { ratio: (hi + .05) / (lo + .05), background: lum(bg) };
}"""

NO_SCROLLBAR = "el => el.scrollHeight <= el.clientHeight && el.offsetWidth - el.clientWidth <= 4"


def _check(page, selectors):
    for selector in selectors:
        found = page.locator(selector).first
        expect(found).to_be_visible()
        ratio = found.evaluate(CONTRAST)["ratio"]
        assert ratio >= 4.5, f"{selector}: contrast {ratio:.2f}"


def test_the_page_is_light_and_its_text_is_readable(page, live_server):
    with SessionLocal() as db:
        for i, (status, flagged) in enumerate([("logged", True), ("needs_a_look", False)]):
            db.add(Invoice(supplier=f"Theme Supplier {i}", invoice_number=f"TH-{i}", amount=10.0, currency="ILS",
                           invoice_date=date(2026, 12, 15), status=status, flagged=flagged, source_ref=f"ui-test-theme-{i}"))
        db.commit()
    seed_conversation("Theme One", "Theme check", [("user", "Revenue?"), ("assistant", "**One**\n\n| Branch | Orders |\n|---|---|\n| Herzliya | 1 |")])
    page.goto(live_server)
    _check(page, [".kicker", "#login-title", ".card label", ".card button"])
    sign_in(page, live_server, "Theme One")
    for selector in ("body", "#sidebar", ".topbar", "#input"):
        assert page.locator(selector).evaluate(CONTRAST)["background"] > 0.8, f"{selector} is not light"
    _check(page, [".empty p", ".hint-group h3", ".hint", "#new-chat", "#who", "#conversations button", "#logout", "#send"])
    page.click("#conversations button")
    page.click("#toggle-invoices")
    _check(page, [".msg.user .author", ".msg.assistant .author", ".tag", ".time", ".body th", ".body td", "#conversations .active",
                  ".panel th", ".badge.logged", ".badge.needs_a_look", ".badge.flag"])


def test_new_chat_button_stays_inside_the_sidebar(page, live_server):
    sign_in(page, live_server, "Theme Two")
    sidebar, button = (page.locator(s).bounding_box() for s in ("#sidebar", "#new-chat"))
    assert button["x"] >= sidebar["x"]
    assert button["x"] + button["width"] <= sidebar["x"] + sidebar["width"]


def test_text_box_has_no_scrollbar_when_narrow(page, phone, live_server):
    sign_in(phone, live_server, "Theme Three")
    sign_in(page, live_server, "Theme Three")
    page.click("#toggle-invoices")
    for p in (phone, page):
        box = p.locator("#input")
        assert box.evaluate(NO_SCROLLBAR), "empty text box scrolls"
        fits = box.evaluate("""el => { const s = getComputedStyle(el), c = document.createElement("canvas").getContext("2d"); c.font = s.font;
          return c.measureText(el.placeholder).width <= el.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); }""")
        assert fits, "placeholder is cut"
        box.fill("Hi")
        assert box.evaluate(NO_SCROLLBAR), "one line of text scrolls"
