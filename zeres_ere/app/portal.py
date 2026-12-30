"""Operates the Mijn Zeres portal with a headless browser."""

import logging
import os
from datetime import date

from playwright.async_api import Error, TimeoutError, async_playwright

from period import form_number, parse_reported_dates

LOG = logging.getLogger("portal")
BASE_URL = os.environ.get("ZERES_BASE_URL", "https://mijn.zeres.nl")

EMAIL = "input[name=username]:visible, input[name=loginfmt]:visible"
NEXT = "button[type=submit]:visible, input[type=submit]:visible"
CODE = (
    "input[name=otc]:visible, input[autocomplete=one-time-code]:visible, "
    "input[id^=codeEntry]:visible, input[name=oneTimeCode]:visible"
)
PASSWORD = "input[type=password]:visible"
STAY_SIGNED_IN = "#idBtn_Back:visible, #declineButton:visible"
FORM = "form:has(input[name=readingKwh])"


class PortalError(Exception):
    """Message is shown to the user."""


class Portal:
    def __init__(self):
        self._playwright = None
        self._browser = None
        self.page = None
        self._form = None
        self.chargers: list[str] = []

    async def __aenter__(self):
        self._playwright = await async_playwright().start()
        try:
            self._browser = await self._playwright.chromium.launch(
                args=["--no-sandbox", "--disable-dev-shm-usage"],
                executable_path=os.environ.get("CHROMIUM_PATH"))
            context = await self._browser.new_context(
                locale="nl-NL", timezone_id="Europe/Amsterdam",
                viewport={"width": 1100, "height": 1000})
            self.page = await context.new_page()
            self.page.set_default_timeout(30000)
        except BaseException:
            await self.__aexit__()
            raise
        return self

    async def __aexit__(self, *_):
        if self._browser:
            await self._browser.close()
        await self._playwright.stop()

    async def request_code(self, email: str):
        """Enter the email address, so that Zeres sends the code."""
        await self.page.goto(f"{BASE_URL}/api/auth/entra/start?locale=nl")
        await self.page.locator(EMAIL).first.fill(email)
        await self.page.locator(NEXT).first.click()
        try:
            await self.page.locator(f"{CODE}, {PASSWORD}").first.wait_for()
        except TimeoutError:
            raise PortalError(
                "Zeres vroeg niet om een code. Controleer je e-mailadres bij "
                "Instellingen.") from None
        if not await self.page.locator(CODE).count():
            raise PortalError(
                "Zeres vraagt om een wachtwoord. Deze app werkt alleen met "
                "inloggen via een code per mail.")

    async def enter_code(self, code: str) -> bool:
        """Returns False when the code is refused."""
        field = self.page.locator(CODE).first
        await field.click()
        await self.page.keyboard.press("Control+A")
        # Typing works for one field and for a separate box per digit.
        await self.page.keyboard.type(code, delay=60)
        await self.page.wait_for_timeout(1000)
        try:
            if await self.page.locator(CODE).count():
                await self.page.locator(NEXT).first.click(timeout=3000)
        except (TimeoutError, Error):
            pass  # The page continued by itself after the last digit.
        for _ in range(40):
            if self.page.url.startswith(f"{BASE_URL}/nl/portal"):
                return True
            stay = self.page.locator(STAY_SIGNED_IN)
            try:
                if await stay.count():
                    await stay.first.click(timeout=2000)
            except (TimeoutError, Error):
                pass
            await self.page.wait_for_timeout(500)
        if await self.page.locator(CODE).count():
            return False
        raise PortalError("Het inloggen bij Zeres liep vast na de code.")

    async def open_charger(self, name: str | None) -> date | None:
        """Find the charger and return the last date that was reported."""
        await self.page.goto(f"{BASE_URL}/nl/portal/chargepoints")
        forms = self.page.locator(FORM)
        try:
            await forms.first.wait_for()
        except TimeoutError:
            raise PortalError(
                "Het formulier voor de laadstroom staat niet in het portaal. "
                "Misschien is je laadpaal al gekoppeld of is het portaal "
                "veranderd.") from None
        heading = "xpath=preceding::*[self::h2 or self::h3][1]"
        names = [
            (await forms.nth(i).locator(heading).inner_text()).strip()
            for i in range(await forms.count())
        ]
        self.chargers = names
        if name:
            matches = [i for i, found in enumerate(names)
                       if found.lower() == name.strip().lower()]
        else:
            matches = list(range(len(names)))
        if len(matches) != 1:
            raise PortalError(
                "Kies bij Instellingen welke laadpaal het is. In het portaal "
                f"staan: {', '.join(names)}.")
        self._form = forms.nth(matches[0])
        dates = parse_reported_dates(await self._reported())
        return max(dates, default=None)

    async def _reported(self) -> list[str]:
        return await self._form.locator("xpath=..").locator("li").all_inner_texts()

    async def fill(self, kwh: float, day: date):
        """Fill in the form and check that it holds what we meant."""
        await self._form.locator("input[name=readingKwh]").fill(form_number(kwh))
        field = self._form.get_by_label("Datum")
        await field.click()
        await field.fill(day.strftime("%d-%m-%Y"))
        await field.press("Tab")
        await self.page.wait_for_timeout(500)
        shown_kwh = await self._form.locator("input[name=readingKwh]").input_value()
        shown_day = await self._form.locator("input[name=readingDate]").input_value()
        if shown_kwh != form_number(kwh) or shown_day[:10] not in (
            day.isoformat(), day.strftime("%d-%m-%Y")
        ):
            raise PortalError(
                "Het formulier nam het getal of de datum niet goed over. "
                "Er is niets verstuurd.")

    async def submit(self, day: date):
        before = len(parse_reported_dates(await self._reported()))
        await self._form.locator("button[type=submit]").click()
        for _ in range(40):
            dates = parse_reported_dates(await self._reported())
            if len(dates) > before and day in dates:
                return
            await self.page.wait_for_timeout(500)
        raise PortalError(
            "De opgave is verstuurd, maar staat niet in de lijst. Controleer "
            "het zelf in het portaal voordat je het opnieuw probeert.")

    async def screenshot(self) -> bytes:
        """The form with its list, without other personal details."""
        target = self._form.locator("xpath=..") if self._form else self.page
        return await target.screenshot()
