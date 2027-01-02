"""Reports the charged kWh of a quarter to Zeres, with the user in control."""

import asyncio
import json
import logging
import os
import re
from datetime import date, datetime
from pathlib import Path

from aiohttp import web
from playwright.async_api import Error as BrowserError

from ha import HaError, HomeAssistant
from period import (first_open_day, nl_date, nl_number, previous_quarter_end,
                    quarter_label, reminder_due, round_down)
from portal import Portal, PortalError

LOG = logging.getLogger("app")
DATA = Path(os.environ.get("DATA_DIR", "/data"))
PORT = int(os.environ.get("PORT", "8099"))
INGRESS_IP = os.environ.get("INGRESS_IP", "172.30.32.2")
CODE_TIMEOUT = 10 * 60
CONFIRM_TIMEOUT = 30 * 60

START = "ZERES_ERE_START"
CODE = "ZERES_ERE_CODE"
CONFIRM = "ZERES_ERE_CONFIRM"
CANCEL = "ZERES_ERE_CANCEL"
# Followed by the last day of the quarter, so an old notification does no harm.
DONE = "ZERES_ERE_DONE_"


class Cancelled(Exception):
    pass


class App:
    def __init__(self):
        self.options = json.loads((DATA / "options.json").read_text())
        self.state_file = DATA / "state.json"
        self.saved = (json.loads(self.state_file.read_text())
                      if self.state_file.exists() else {})
        self.ha = HomeAssistant(self.on_action)
        self.step = "idle"
        self.message = ""
        self.failed = False
        self.picture: bytes | None = None
        self.answer: asyncio.Future | None = None
        self.task: asyncio.Task | None = None

    # ---- input: phone and web page use the same actions ----

    def on_action(self, data: dict):
        self.act(data.get("action"), data.get("reply_text"))

    def act(self, action: str | None, text: str | None = None):
        if action == START and (self.task is None or self.task.done()):
            self.task = asyncio.create_task(self.run())
            return
        if action and action.startswith(DONE):
            self.mark_done(action.removeprefix(DONE))
            return
        if self.answer is None or self.answer.done():
            return
        if action == CANCEL:
            self.answer.set_exception(Cancelled())
        elif action == CODE and self.step == "code":
            digits = re.sub(r"\D", "", text or "")
            if digits:
                self.answer.set_result(digits)
        elif action == CONFIRM and self.step == "confirm":
            self.answer.set_result(True)

    def mark_done(self, quarter_end: str):
        """The user reported this quarter in the portal; stop asking."""
        end = previous_quarter_end(self.now().date())
        if quarter_end == end.isoformat() and self.step == "idle":
            self.save(done=quarter_end)
            self.show("idle", f"Genoteerd. Je krijgt geen meldingen meer over "
                              f"{quarter_label(end)}.")

    async def wait_for_user(self, step: str, message: str, timeout: int):
        self.answer = asyncio.get_running_loop().create_future()
        self.show(step, message)
        try:
            actions = {
                "code": [
                    {"action": CODE, "title": "Code invullen",
                     "behavior": "textInput",
                     "textInputButtonTitle": "Verder",
                     "textInputPlaceholder": "Code uit de mail"},
                    {"action": CANCEL, "title": "Stoppen"}],
                "confirm": [
                    {"action": CONFIRM, "title": "Doorgeven"},
                    {"action": CANCEL, "title": "Stoppen"}],
            }[step]
            await self.notify(message, actions)
            return await asyncio.wait_for(self.answer, timeout)
        except asyncio.TimeoutError:
            raise PortalError(
                "Je reageerde niet op tijd. Er is niets verstuurd.") from None
        finally:
            self.answer = None

    # ---- output ----

    def show(self, step: str, message: str, failed: bool = False):
        self.step, self.message, self.failed = step, message, failed

    async def notify(self, message: str, actions: list | None = None):
        """The web page keeps working when the notification fails."""
        if not self.options["notify_service"]:
            return
        try:
            await self.ha.notify(self.options["notify_service"], message, actions)
        except HaError as err:
            LOG.warning("Notification failed: %s", err)

    async def finish(self, message: str, failed: bool = False):
        self.show("idle", message, failed)
        await self.notify(message)

    def save(self, **values):
        self.saved.update(values)
        self.state_file.write_text(json.dumps(self.saved))

    def now(self) -> datetime:
        return datetime.now(self.ha.timezone)

    # ---- the work ----

    async def run(self):
        self.picture = None
        try:
            for key in ("email", "energy_sensor"):
                if not self.options[key]:
                    raise PortalError(
                        "Vul eerst je e-mailadres en de sensor in bij "
                        "Instellingen.")
            await self.report(previous_quarter_end(self.now().date()))
        except Cancelled:
            await self.finish("Gestopt. Er is niets verstuurd.")
        except (PortalError, HaError) as err:
            await self.finish(str(err), failed=True)
        except BrowserError as err:
            LOG.error("Browser: %s", err.message.splitlines()[0])
            await self.finish(
                "Het portaal van Zeres reageerde anders dan verwacht. Controleer "
                "in het portaal of er iets is doorgegeven.", failed=True)
        except Exception:
            LOG.exception("Unexpected error")
            await self.finish("Er ging iets mis. Kijk in het logboek van de app.",
                              failed=True)

    async def report(self, end: date):
        self.show("busy", "Bezig met inloggen bij Zeres…")
        async with Portal() as portal:
            await portal.request_code(self.options["email"])
            question = "Zeres heeft je een code gemaild. Vul die hier in."
            for _ in range(3):
                code = await self.wait_for_user("code", question, CODE_TIMEOUT)
                self.show("busy", "Bezig met inloggen bij Zeres…")
                if await portal.enter_code(code):
                    break
                question = "Die code klopte niet. Probeer het nog een keer."
            else:
                raise PortalError(
                    "De code werd drie keer geweigerd. Begin opnieuw.")

            self.show("busy", "Bezig met het invullen van het formulier…")
            try:
                last = await portal.open_charger(self.options.get("charger_name"))
            finally:
                if portal.chargers:
                    self.save(chargers=portal.chargers)
            if last and last >= end:
                self.save(done=end.isoformat())
                await self.finish(
                    f"Je laadstroom staat al doorgegeven t/m {nl_date(last)}. "
                    f"Er is niets te doen voor {quarter_label(end)}.")
                return
            first = first_open_day(last, end)
            kwh = round_down(await self.ha.charged(
                self.options["energy_sensor"], first, end))
            if kwh <= 0:
                self.save(done=end.isoformat())
                await self.finish(
                    f"Er is niet geladen van {nl_date(first)} t/m {nl_date(end)}. "
                    "Er is niets doorgegeven.")
                return
            await portal.fill(kwh, end)
            self.picture = await portal.screenshot()
            summary = (f"{nl_number(kwh)} kWh "
                       f"({nl_date(first)} t/m {nl_date(end)})")

            if self.options["dry_run"]:
                await self.finish(
                    f"Proef geslaagd: {summary} is ingevuld, maar niet verstuurd.")
                return
            await self.wait_for_user(
                "confirm", f"{summary} doorgeven aan Zeres?", CONFIRM_TIMEOUT)
            self.show("busy", "Bezig met versturen…")
            await portal.submit(end)
            self.save(done=end.isoformat())
            self.picture = await portal.screenshot()
            await self.finish(f"Gelukt: {summary} is doorgegeven aan Zeres.")

    async def reminders(self):
        """Ask once a day in the first weeks of a new quarter."""
        while True:
            await self.ha.connected.wait()
            now = self.now()
            today, end = now.date(), previous_quarter_end(now.date())
            if (reminder_due(today)
                    and now.strftime("%H:%M") >= self.options["notify_time"]
                    and self.saved.get("done") != end.isoformat()
                    and self.saved.get("asked") != today.isoformat()
                    and (self.task is None or self.task.done())):
                self.save(asked=today.isoformat())
                await self.notify(
                    f"Laadstroom van {quarter_label(end)} doorgeven?",
                    [{"action": START, "title": "Start"},
                     {"action": f"{DONE}{end}", "title": "Al doorgegeven"}])
            await asyncio.sleep(60)

    # ---- web page ----

    async def web_page(self, _request):
        return web.FileResponse(Path(__file__).parent / "index.html")

    async def web_state(self, _request):
        end = previous_quarter_end(self.now().date())
        return web.json_response({
            "step": self.step, "message": self.message, "failed": self.failed,
            "picture": self.picture is not None,
            "dry_run": self.options["dry_run"],
            "quarter": quarter_label(end),
            "quarter_end": end.isoformat(),
            "done": self.saved.get("done") == end.isoformat(),
        })

    async def web_picture(self, _request):
        if self.picture is None:
            raise web.HTTPNotFound
        return web.Response(body=self.picture, content_type="image/png",
                            headers={"Cache-Control": "no-store"})

    async def web_settings(self, _request):
        try:
            choices = await self.ha.choices()
        except HaError as err:
            return web.json_response({"error": str(err)}, status=503)
        return web.json_response({
            "options": self.options, **choices,
            "chargers": self.saved.get("chargers", [])})

    async def web_save(self, request):
        data = await request.json()
        if self.task and not self.task.done():
            return web.json_response(
                {"error": "Wacht tot het doorgeven klaar is."}, status=409)
        options = {key: str(data.get(key, "")).strip() for key in
                   ("email", "energy_sensor", "notify_service", "notify_time")}
        # Only an explicit "off" may turn the dry run off.
        options["dry_run"] = data.get("dry_run") is not False
        if charger := str(data.get("charger_name") or "").strip():
            options["charger_name"] = charger
        try:
            await self.ha.save_options(options)
        except HaError as err:
            return web.json_response({"error": str(err)}, status=400)
        self.options = options
        return web.json_response({})

    async def web_action(self, request):
        data = await request.json()
        self.act(data.get("action"), data.get("text"))
        return web.json_response({})


@web.middleware
async def only_ingress(request, handler):
    if request.remote != INGRESS_IP:
        raise web.HTTPForbidden
    return await handler(request)


async def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    app = App()
    server = web.Application(middlewares=[only_ingress])
    server.add_routes([
        web.get("/", app.web_page),
        web.get("/state", app.web_state),
        web.get("/picture", app.web_picture),
        web.post("/action", app.web_action),
        web.get("/settings", app.web_settings),
        web.post("/settings", app.web_save),
    ])
    runner = web.AppRunner(server)
    await runner.setup()
    await web.TCPSite(runner, port=PORT).start()
    await asyncio.gather(app.ha.run(), app.reminders())


if __name__ == "__main__":
    asyncio.run(main())
