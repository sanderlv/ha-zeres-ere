"""The whole route with a real browser, a fake portal and a fake Home Assistant."""

import asyncio
import json
from datetime import datetime

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestServer

import ha as ha_module
import main
import portal as portal_module
from fakes import SIX, Ha, Zeres

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def start(tmp_path, monkeypatch):
    cleanup = []

    async def go(zeres=None, ha=None, **options):
        zeres, ha = zeres or Zeres(), ha or Ha()
        servers = [TestServer(zeres.app()), TestServer(ha.app())]
        for server in servers:
            await server.start_server()
        monkeypatch.setattr(portal_module, "BASE_URL",
                            str(servers[0].make_url("")).rstrip("/"))
        monkeypatch.setattr(ha_module, "WS_URL", str(servers[1].make_url("/")))
        monkeypatch.setattr(ha_module, "SUPERVISOR",
                            str(servers[1].make_url("")).rstrip("/"))
        monkeypatch.setattr(main, "DATA", tmp_path)
        (tmp_path / "options.json").write_text(json.dumps({
            "email": "me@example.com", "energy_sensor": "sensor.charger",
            "notify_service": "notify.mobile_app_phone", "notify_time": "09:00",
            "dry_run": False, **options}))
        app = main.App()
        monkeypatch.setattr(
            app, "now", lambda: datetime(2027, 1, 1, 10, tzinfo=app.ha.timezone))
        connection = asyncio.create_task(app.ha.run())
        cleanup.extend([connection, servers])
        await asyncio.wait_for(app.ha.connected.wait(), 5)
        return app, zeres, ha

    yield go
    cleanup[0].cancel()
    for server in cleanup[1]:
        await server.close()


async def until(condition):
    for _ in range(600):
        if condition():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("Timeout")


async def log_in(app, ha):
    await ha.press(main.START)
    await until(lambda: app.step == "code")
    await ha.press(main.CODE, "123 456")


@pytest.mark.parametrize("field", [None, SIX])
async def test_report(start, field):
    app, zeres, ha = await start(Zeres(code_field=field) if field else None)
    await log_in(app, ha)
    await until(lambda: app.step == "confirm")
    assert zeres.mailed == ["me@example.com"]
    assert zeres.submitted == []
    assert "1.023,4 kWh (1 okt 2026 t/m 31 dec 2026)" in ha.notifications[-1]["message"]
    await ha.press(main.CONFIRM)
    await app.task
    assert zeres.submitted == [["1023,4", "2026-12-31"]]
    assert app.saved["done"] == "2026-12-31"
    query = ha.queries[0]
    assert query["start_time"] == "2026-10-01T00:00:00+02:00"
    assert query["end_time"] == "2027-01-01T00:00:00+01:00"


async def test_dry_run_sends_nothing(start):
    app, zeres, ha = await start(dry_run=True)
    await log_in(app, ha)
    await app.task
    assert "Proef geslaagd" in app.message
    assert zeres.submitted == [] and app.picture and "done" not in app.saved


async def test_cancel_sends_nothing(start):
    app, zeres, ha = await start()
    await log_in(app, ha)
    await until(lambda: app.step == "confirm")
    await ha.press(main.CANCEL)
    await app.task
    assert zeres.submitted == [] and "Gestopt" in app.message


async def test_already_reported(start):
    app, zeres, ha = await start(Zeres(reported=("t/m 31 dec 2026 5 kWh",)))
    await log_in(app, ha)
    await app.task
    assert zeres.submitted == [] and app.saved["done"] == "2026-12-31"


async def test_wrong_code_can_be_retried(start):
    app, _, ha = await start(dry_run=True)
    await ha.press(main.START)
    await until(lambda: app.step == "code")
    await ha.press(main.CODE, "999999")
    await until(lambda: "klopte niet" in app.message)
    await ha.press(main.CODE, "123456")
    await app.task
    assert "Proef geslaagd" in app.message


async def test_missing_history(start):
    app, zeres, ha = await start(ha=Ha(history=False))
    await log_in(app, ha)
    await app.task
    assert app.failed and "gaan niet terug" in app.message and not zeres.submitted


async def test_choose_charger(start):
    app, zeres, ha = await start(Zeres(names=("Laadpaal 1", "Laadpaal 2")))
    await log_in(app, ha)
    await app.task
    assert app.failed and "Laadpaal 1, Laadpaal 2" in app.message
    assert not zeres.submitted
    assert app.saved["chargers"] == ["Laadpaal 1", "Laadpaal 2"]


async def test_settings(start):
    app, _, ha = await start()
    choices = await app.ha.choices()
    assert [s["id"] for s in choices["sensors"]] == ["sensor.house", "sensor.charger"]
    assert choices["phones"] == ["notify.mobile_app_phone"]

    class Request:
        def __init__(self, data):
            self.data = data

        async def json(self):
            return self.data

    data = {"email": " a@b.nl ", "energy_sensor": "sensor.house",
            "notify_service": "", "notify_time": "10:30", "charger_name": ""}
    answer = await app.web_save(Request(data))
    assert answer.status == 200
    assert ha.saved_options == app.options == {
        "email": "a@b.nl", "energy_sensor": "sensor.house", "notify_service": "",
        "notify_time": "10:30", "dry_run": True}
    await app.web_save(Request({**data, "dry_run": False}))
    assert app.options["dry_run"] is False


async def test_already_done_stops_the_reminders(start):
    app, zeres, ha = await start()
    reminders = asyncio.create_task(app.reminders())
    await until(lambda: ha.notifications)
    titles = [a["title"] for a in ha.notifications[0]["data"]["actions"]]
    assert titles == ["Start", "Al doorgegeven"]
    await ha.press(main.DONE + "2026-09-30")  # Old notification: ignored.
    await ha.press(ha.notifications[0]["data"]["actions"][1]["action"])
    await until(lambda: app.saved.get("done") == "2026-12-31")
    reminders.cancel()
    app.saved["asked"] = "2026-12-31"  # Next day: would ask again if still open.
    reminders = asyncio.create_task(app.reminders())
    await asyncio.sleep(0.5)
    reminders.cancel()
    assert len(ha.notifications) == 1 and zeres.mailed == []
