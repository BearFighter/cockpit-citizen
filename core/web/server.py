from __future__ import annotations

import asyncio
import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Set

from aiohttp import web, WSMsgType

from core.state.model import TelemetryState

log = logging.getLogger(__name__)


def _state_to_dict(state: TelemetryState) -> Dict[str, Any]:
    v = state.vehicle
    w = state.weapons
    ff = state.force_feedback
    return {
        "connected": state.connected,
        "receiving": state.receiving,
        "status": state.status,
        "error": state.error,
        "context": state.context.value,
        "last_sequence": state.last_sequence,
        "last_update_epoch_ms": state.last_update_epoch_ms,
        "game": {"present": state.game.present, "mode": state.game.mode, "state": state.game.state},
        "vehicle": {
            "present": v.present,
            "name": v.vehicle_name,
            "class_name": v.class_name,
            "type": v.vehicle_type,
            "health": v.health,
            "g_meter": v.g_meter,
            "g_limit": v.g_limit,
            "speed_mps": v.speed_mps,
            "shields": {"present": v.shields.present, "level": v.shields.level, "faces": v.shields.faces},
            "power": {
                "present": v.power.present, "powerplants": v.power.powerplants, "engines": v.power.engines,
                "coolers": v.power.coolers, "life_support": v.power.life_support, "sensors": v.power.sensors,
                "shield_emitters": v.power.shield_emitters, "shield_generators": v.power.shield_generators, "weapons": v.power.weapons,
            },
            "flight": {
                "gear_deployed": v.flight.gear_deployed, "vtol_deployed": v.flight.vtol_deployed, "is_landed": v.flight.is_landed,
                "boost_ratio": v.flight.boost_ratio, "boost_engaged": v.flight.boost_engaged,
                "hydrogen_fuel": v.flight.hydrogen_fuel, "quantum_fuel": v.flight.quantum_fuel,
                "atmospheric_density": v.flight.atmospheric_density, "radar_altitude": v.flight.radar_altitude,
                "vertical_speed_mps": v.flight.vertical_speed_mps, "heading_deg": v.flight.heading_deg,
            },
            "annunciators": v.annunciators,
        },
        "weapons": {
            "present": w.present, "gunfire_active": w.gunfire_active, "preset_index": w.preset_index,
            "gimbals_locked": w.gimbals_locked, "decoy_count": w.decoy_count, "noise_count": w.noise_count,
            "weapons": [{"name": x.name, "is_powered": x.is_powered, "ready_to_fire": x.ready_to_fire, "contained_in_preset": x.contained_in_preset} for x in w.weapons],
        },
        "force_feedback": {
            "present": ff.present, "gunfire": ff.gunfire, "stick_shaker": ff.stick_shaker,
            "angular_x": {"resistance": ff.angular_x.resistance, "damping": ff.angular_x.damping},
            "angular_y": {"resistance": ff.angular_y.resistance, "damping": ff.angular_y.damping},
            "angular_z": {"resistance": ff.angular_z.resistance, "damping": ff.angular_z.damping},
            "linear_x": {"resistance": ff.linear_x.resistance, "damping": ff.linear_x.damping},
            "linear_y": {"resistance": ff.linear_y.resistance, "damping": ff.linear_y.damping},
            "linear_z": {"resistance": ff.linear_z.resistance, "damping": ff.linear_z.damping},
        },
    }

class TelemetryWebServer:
    def __init__(self, host: str = "0.0.0.0", port: int = 8765, webui_dir: str | Path = "webui", layouts_dir: str | Path = "webui_layouts") -> None:
        self.host = host
        self.port = port
        self.webui_dir = Path(webui_dir)
        self.layouts_dir = Path(layouts_dir)
        self.layouts_dir.mkdir(parents=True, exist_ok=True)
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._runner: Optional[web.AppRunner] = None
        self._clients: Set[web.WebSocketResponse] = set()
        self._latest_json: str = json.dumps(_state_to_dict(TelemetryState()))
        self._lock = threading.Lock()
        self._running = False

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="telemetry-web", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._shutdown(), self._loop)

    def publish_state(self, state: TelemetryState) -> None:
        payload = json.dumps(_state_to_dict(state))
        with self._lock:
            self._latest_json = payload
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._broadcast(payload), self._loop)

    async def _broadcast(self, payload: str) -> None:
        dead = []
        for ws in list(self._clients):
            try:
                await ws.send_str(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._clients.discard(ws)

    async def _shutdown(self) -> None:
        for ws in list(self._clients):
            try:
                await ws.close()
            except Exception:
                pass
        if self._runner:
            await self._runner.cleanup()

    def _run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._amain())

    async def _amain(self) -> None:
        app = web.Application()
        app.router.add_get("/ws", self._ws_handler)
        app.router.add_get("/api/state", self._state_handler)
        app.router.add_get("/api/layouts", self._list_layouts)
        app.router.add_get("/api/layouts/{name}", self._get_layout)
        app.router.add_put("/api/layouts/{name}", self._put_layout)
        app.router.add_delete("/api/layouts/{name}", self._delete_layout)
        app.router.add_get("/", self._index)
        app.router.add_static("/", self.webui_dir, show_index=True)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self.host, self.port)
        await site.start()
        log.info("Web UI serving on http://%s:%s", self.host, self.port)
        while self._running:
            await asyncio.sleep(0.5)

    async def _index(self, request: web.Request) -> web.FileResponse:
        return web.FileResponse(self.webui_dir / "index.html")

    async def _ws_handler(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self._clients.add(ws)
        with self._lock:
            payload = self._latest_json
        await ws.send_str(payload)
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT and msg.data == "ping":
                    await ws.send_str('{"type":"pong"}')
                elif msg.type in (WSMsgType.ERROR, WSMsgType.CLOSE):
                    break
        finally:
            self._clients.discard(ws)
        return ws

    async def _state_handler(self, request: web.Request) -> web.Response:
        with self._lock:
            payload = self._latest_json
        return web.Response(text=payload, content_type="application/json")

    def _layout_path(self, name: str) -> Path:
        safe = "".join(c for c in name if c.isalnum() or c in ("-", "_", ".")).strip(".") or "layout"
        if not safe.endswith(".json"):
            safe += ".json"
        return self.layouts_dir / safe

    async def _list_layouts(self, request: web.Request) -> web.Response:
        items = sorted(p.stem for p in self.layouts_dir.glob("*.json"))
        return web.json_response({"layouts": items})

    async def _get_layout(self, request: web.Request) -> web.Response:
        p = self._layout_path(request.match_info["name"])
        if not p.exists():
            return web.json_response({"error": "not found"}, status=404)
        return web.json_response(json.loads(p.read_text(encoding="utf-8")))

    async def _put_layout(self, request: web.Request) -> web.Response:
        p = self._layout_path(request.match_info["name"])
        data = await request.json()
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return web.json_response({"ok": True, "name": p.stem})

    async def _delete_layout(self, request: web.Request) -> web.Response:
        p = self._layout_path(request.match_info["name"])
        if p.exists():
            p.unlink()
        return web.json_response({"ok": True})
