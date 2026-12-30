"""Connection with Home Assistant over its websocket API."""

import asyncio
import itertools
import logging
import os
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import aiohttp

LOG = logging.getLogger("ha")
WS_URL = os.environ.get("HA_WS_URL", "ws://supervisor/core/websocket")
TOKEN = os.environ.get("SUPERVISOR_TOKEN", "")


class HaError(Exception):
    """Message is shown to the user."""


class HomeAssistant:
    def __init__(self, on_action):
        self._on_action = on_action
        self._ws = None
        self._ids = itertools.count(1)
        self._pending: dict[int, asyncio.Future] = {}
        self.connected = asyncio.Event()
        self.timezone = ZoneInfo("Europe/Amsterdam")

    async def run(self):
        """Stay connected, also when Home Assistant restarts."""
        while True:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.ws_connect(
                        WS_URL, heartbeat=30, max_msg_size=0
                    ) as ws:
                        await self._serve(ws)
            except (aiohttp.ClientError, OSError, asyncio.TimeoutError) as err:
                LOG.warning("No connection with Home Assistant: %s", err)
            finally:
                self.connected.clear()
                self._ws = None
                for future in self._pending.values():
                    if not future.done():
                        future.set_exception(
                            HaError("De verbinding met Home Assistant viel weg."))
                self._pending.clear()
            await asyncio.sleep(5)

    async def _serve(self, ws):
        await ws.receive_json(timeout=10)
        await ws.send_json({"type": "auth", "access_token": TOKEN})
        answer = await ws.receive_json(timeout=10)
        if answer.get("type") != "auth_ok":
            LOG.error("Home Assistant refused the connection")
            return
        self._ws = ws
        setup = asyncio.create_task(self._setup())
        try:
            async for message in ws:
                if message.type != aiohttp.WSMsgType.TEXT:
                    continue
                data = message.json()
                if data["type"] == "event":
                    self._on_action(data["event"]["data"])
                elif data["type"] == "result":
                    future = self._pending.pop(data["id"], None)
                    if future and not future.done():
                        if data["success"]:
                            future.set_result(data["result"])
                        else:
                            future.set_exception(HaError(
                                data.get("error", {}).get("message", "Onbekende fout")))
        finally:
            setup.cancel()

    async def _setup(self):
        try:
            config = await self.call("get_config")
            self.timezone = ZoneInfo(config["time_zone"])
            await self.call("subscribe_events",
                            event_type="mobile_app_notification_action")
            self.connected.set()
            LOG.info("Connected with Home Assistant")
        except HaError as err:
            LOG.error("Setup failed: %s", err)

    async def call(self, kind: str, **data):
        if self._ws is None:
            raise HaError("Er is geen verbinding met Home Assistant.")
        number = next(self._ids)
        future = asyncio.get_running_loop().create_future()
        self._pending[number] = future
        try:
            await self._ws.send_json({"id": number, "type": kind, **data})
            return await asyncio.wait_for(future, 30)
        except asyncio.TimeoutError:
            raise HaError("Home Assistant gaf geen antwoord.") from None
        except (aiohttp.ClientError, ConnectionError):
            raise HaError("De verbinding met Home Assistant viel weg.") from None
        finally:
            self._pending.pop(number, None)

    async def notify(self, service: str, message: str, actions: list | None = None):
        name = service.removeprefix("notify.")
        await self.call(
            "call_service", domain="notify", service=name,
            service_data={
                "title": "Zeres",
                "message": message,
                "data": {"tag": "zeres_ere", "actions": actions or []},
            })

    async def charged(self, sensor: str, first: date, last: date) -> float:
        """kWh charged from the start of `first` to the end of `last`."""
        start = datetime.combine(first, time(), self.timezone)
        end = datetime.combine(last + timedelta(days=1), time(), self.timezone)

        async def statistics(begin, until, period, kind):
            result = await self.call(
                "recorder/statistics_during_period",
                start_time=begin.isoformat(), end_time=until.isoformat(),
                statistic_ids=[sensor], period=period, types=[kind],
                units={"energy": "kWh"})
            return result.get(sensor, [])

        rows = await statistics(start, end, "hour", "change")
        if not rows:
            raise HaError(
                f"Home Assistant heeft geen statistieken van {sensor} in deze "
                "periode. Controleer of je de juiste sensor hebt gekozen.")
        if not await statistics(start - timedelta(days=62), start, "day", "sum"):
            raise HaError(
                f"De statistieken van {sensor} gaan niet terug tot {first:%d-%m-%Y}. "
                "Geef deze periode zelf door in het portaal.")
        return sum(row["change"] or 0 for row in rows)
