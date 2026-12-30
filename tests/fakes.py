"""A stand-in for the Zeres portal and for Home Assistant."""

from aiohttp import web

LOGIN = """<body><div id=a><input name=username placeholder=E-mailadres>
<button type=submit id=usernamePrimaryButton>Volgende</button></div>
<div id=b hidden>%s<p id=err></p><button type=submit id=v>Volgende</button></div>
<script>
usernamePrimaryButton.onclick=async()=>{await fetch('/mail',{method:'POST',body:document.querySelector('[name=username]').value});a.hidden=true;a.querySelector('button').remove();b.hidden=false}
const boxes=[...b.querySelectorAll('input')];
boxes.forEach((x,i)=>x.oninput=()=>{if(boxes.length>1&&boxes[i+1])boxes[i+1].focus()})
v.onclick=()=>{if(boxes.map(x=>x.value).join('')==='123456')location='/nl/portal/dashboard';else{err.textContent='fout'}}
</script></body>"""
ONE = "<input name=otc>"
SIX = "".join(f"<input id=codeEntry-{i} maxlength=1 size=1>" for i in range(6))

CHARGER = """<style>body{{width:560px}}h2{{font:600 20px sans-serif}}
label{{display:block;margin:12px 0 4px}}form input,form button{{font:inherit;padding:9px;width:100%;box-sizing:border-box}}
form button{{margin-top:14px}}ul{{padding-left:20px}}</style>
<h2>{name}</h2><div style="padding:16px;font:18px sans-serif"><b>Laadstroom doorgeven</b>
<form action="javascript:void 0"><input type=hidden name=chargePointId value=x>
<label for=k{i}>Laadstroom (kWh)</label> <input id=k{i} required name=readingKwh>
<label for=d{i}>Datum</label> <input id=d{i} required><input type=hidden name=readingDate>
<button type=submit>Doorgeven</button></form><ul>{items}</ul></div>"""
SCRIPT = """<script>document.querySelectorAll('form').forEach(f=>{
const d=f.querySelector('[id^=d]');d.oninput=()=>{const p=d.value.split('-');f.readingDate.value=p.reverse().join('-')};
f.onsubmit=async e=>{e.preventDefault();const r=await fetch('/submit',{method:'POST',body:JSON.stringify([f.readingKwh.value,f.readingDate.value])});
const li=document.createElement('li');li.textContent=await r.text();f.parentElement.querySelector('ul').append(li)}})</script>"""


class Zeres:
    def __init__(self, reported=("t/m 30 sep 2026 900 kWh",), names=("Laadpaal 1",),
                 code_field=ONE):
        self.reported, self.names, self.code_field = reported, names, code_field
        self.mailed, self.submitted = [], []

    def app(self):
        app = web.Application()
        html = lambda text: web.Response(text=text, content_type="text/html")

        async def login(_):
            return html(LOGIN % self.code_field)

        async def mail(request):
            self.mailed.append(await request.text())
            return web.Response()

        async def dashboard(_):
            return html("dashboard")

        async def chargers(_):
            items = "".join(f"<li>{text}</li>" for text in self.reported)
            return html("".join(CHARGER.format(name=n, i=i, items=items)
                                for i, n in enumerate(self.names)) + SCRIPT)

        async def submit(request):
            self.submitted.append(__import__("json").loads(await request.text()))
            return web.Response(text="t/m 31 dec 2026 1.023,4 kWh")

        app.add_routes([
            web.get("/api/auth/entra/start", login), web.post("/mail", mail),
            web.get("/nl/portal/dashboard", dashboard),
            web.get("/nl/portal/chargepoints", chargers),
            web.post("/submit", submit)])
        return app


class Ha:
    def __init__(self, history=True):
        self.history = history
        self.notifications, self.queries = [], []
        self.ws = None
        self.event_id = None
        self.saved_options = None

    async def press(self, action, text=None):
        await self.ws.send_json({"type": "event", "id": self.event_id, "event": {
            "data": {"action": action, "reply_text": text}}})

    def app(self):
        async def handler(request):
            ws = self.ws = web.WebSocketResponse()
            await ws.prepare(request)
            await ws.send_json({"type": "auth_required"})
            await ws.receive_json()
            await ws.send_json({"type": "auth_ok"})
            async for message in ws:
                data = message.json()
                result = None
                if data["type"] == "get_config":
                    result = {"time_zone": "Europe/Amsterdam"}
                elif data["type"] == "subscribe_events":
                    self.event_id = data["id"]
                elif data["type"] == "get_states":
                    energy = {"device_class": "energy",
                              "state_class": "total_increasing"}
                    result = [
                        {"entity_id": "sensor.house", "attributes":
                            {**energy, "friendly_name": "Huis verbruik"}},
                        {"entity_id": "sensor.charger", "attributes":
                            {**energy, "friendly_name": "Laadpaal totaal"}},
                        {"entity_id": "sensor.power", "attributes":
                            {"device_class": "power"}}]
                elif data["type"] == "get_services":
                    result = {"notify": {"mobile_app_phone": {}, "notify": {}}}
                elif data["type"] == "call_service":
                    self.notifications.append(data["service_data"])
                elif data["type"] == "recorder/statistics_during_period":
                    self.queries.append(data)
                    sensor = data["statistic_ids"][0]
                    rows = ([{"change": 100.27}, {"change": None}, {"change": 923.2}]
                            if data["types"] == ["change"]
                            else [{"sum": 1}] if self.history else [])
                    result = {sensor: rows}
                await ws.send_json({"id": data["id"], "type": "result",
                                    "success": True, "result": result})
            return ws

        async def options(request):
            self.saved_options = (await request.json())["options"]
            return web.json_response({"result": "ok"})

        app = web.Application()
        app.router.add_post("/addons/self/options", options)
        app.router.add_get("/", handler)
        return app
