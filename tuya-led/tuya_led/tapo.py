"""TP-Link Tapo (und Kasa) über python-kasa – lokal im Heimnetz.

Tapo-Geräte verschlüsseln die lokale Verbindung mit deinen TP-Link-Zugangsdaten
(E-Mail + Passwort der Tapo-App). Die Daten werden nur lokal verwendet.
python-kasa arbeitet mit asyncio – alle Aufrufe laufen deshalb in einer eigenen
Event-Loop in einem Hintergrund-Thread.
"""

from __future__ import annotations

import asyncio
import base64
import re
import threading

from .backend import GenericDevice, Light, log

TYPE_CATEGORY = {
    "bulb": "dj",
    "lightstrip": "dd",
    "dimmer": "tgq",
    "plug": "cz",
    "strip": "pc",
    "wallswitch": "kg",
    "camera": "tapo_camera",
}


def _kasa():
    try:
        import kasa
    except ImportError as exc:
        raise RuntimeError("Das Python-Paket „python-kasa“ fehlt. "
                           "Installieren mit: pip install --user python-kasa") from exc
    return kasa


class _Loop:
    _loop = None
    _lock = threading.Lock()

    @classmethod
    def run(cls, coro, timeout=20):
        with cls._lock:
            if cls._loop is None:
                cls._loop = asyncio.new_event_loop()
                threading.Thread(target=cls._loop.run_forever, daemon=True,
                                 name="tapo-loop").start()
        return asyncio.run_coroutine_threadsafe(coro, cls._loop).result(timeout)


def _type_name(dev) -> str:
    t = getattr(dev, "device_type", "")
    return str(getattr(t, "value", t)).lower().replace("devicetype.", "")


def describe(dev, host: str) -> dict:
    t = _type_name(dev)
    dev_id = getattr(dev, "device_id", None) or getattr(dev, "mac", None) or host
    info = {
        "id": f"tapo-{dev_id}",
        "name": getattr(dev, "alias", None) or getattr(dev, "model", host),
        "vendor": "tapo",
        "ip": host,
        "key": "",
        "category": TYPE_CATEGORY.get(t, f"tapo_{t}"),
        "model": getattr(dev, "model", ""),
    }
    if t not in ("bulb", "lightstrip", "dimmer"):
        specs, labels, _values = switch_specs(dev)
        info["specs"], info["labels"] = specs, labels
    return info


def device_error_code(exc) -> int | None:
    """Fehlercode, den ein Gerät selbst zurückgeschickt hat (sonst None = Verbindungsproblem)."""
    code = getattr(exc, "error_code", None)
    if code is not None:
        try:
            return int(getattr(code, "value", code))
        except (TypeError, ValueError):
            return -1
    m = re.search(r"\((-\d+)\)|error_code'?:\s*(-\d+)", str(exc))
    if m:
        return int(m.group(1) or m.group(2))
    return None


def camera_only_info(host: str, model=None, name: str | None = None) -> dict:
    """Tapo-Kamera nur für das Live-Bild (ohne Steuerung über python-kasa)."""
    try:
        model = str(model) if model else ""
    except Exception:  # noqa: BLE001
        model = ""
    return {
        "id": f"tapo-cam-{host}",
        "name": name or f"Tapo-Kamera {host}",
        "vendor": "tapo",
        "ip": host,
        "key": "",
        "category": "tapo_camera",
        "model": model or "Kamera",
        "camera_only": True,
    }


async def _close(dev):
    """Verbindung eines Geräts schließen (vermeidet „Unclosed client session“)."""
    try:
        await dev.disconnect()
    except Exception:  # noqa: BLE001
        pass


def switch_specs(dev) -> tuple[dict, dict, dict]:
    """Befehlssatz im Tuya-Stil (switch/switch_N, cur_power …), Kanalnamen und Werte."""
    functions, status, values, labels = [], [], {}, {}
    children = list(getattr(dev, "children", None) or [])
    if children:
        for i, child in enumerate(children, 1):
            code = f"switch_{i}"
            functions.append({"code": code, "type": "Boolean", "values": {}})
            values[code] = bool(child.is_on)
            labels[code] = getattr(child, "alias", None) or f"Steckdose {i}"
    else:
        functions.append({"code": "switch", "type": "Boolean", "values": {}})
        values["switch"] = bool(dev.is_on)
        # bei Kameras schaltet „aus“ den Privatsphäre-Modus ein
        labels["switch"] = "Kamera aktiv" if _type_name(dev) == "camera" else "Eingeschaltet"
    energy = _module(dev, "Energy")
    if energy is not None:
        power = getattr(energy, "current_consumption", None)
        if power is not None:
            status.append({"code": "cur_power", "type": "Integer",
                           "values": {"unit": "W", "scale": 1}})
            values["cur_power"] = int(round(float(power) * 10))
        today = getattr(energy, "consumption_today", None)
        if today is not None:
            status.append({"code": "today_energy", "type": "Integer",
                           "values": {"unit": "kWh", "scale": 3}})
            values["today_energy"] = int(round(float(today) * 1000))
    return {"functions": functions, "status": status}, labels, values


def _module(dev, name):
    try:
        return dev.modules.get(getattr(_kasa().Module, name))
    except Exception:  # noqa: BLE001
        return None


def _has(light, feature: str, legacy: str) -> bool:
    try:
        return bool(light.has_feature(feature))
    except AttributeError:
        return bool(getattr(light, legacy, False))


def _temp_range(light) -> tuple[int, int]:
    try:
        f = light.get_feature("color_temp")
        if f is not None:
            return int(f.minimum_value), int(f.maximum_value)
    except Exception:  # noqa: BLE001
        pass
    r = getattr(light, "valid_temperature_range", None)
    if r:
        return int(r[0]), int(r[1])
    return 2500, 6500


# --------------------------------------------------------------------------- #
# Konto
# --------------------------------------------------------------------------- #
class TapoAccount:
    vendor = "tapo"
    last_rejected: list = []

    def __init__(self, acc: dict):
        k = _kasa()
        self.username = acc["username"]
        self.creds = k.Credentials(acc["username"], acc.get("password", ""))
        self._devices: dict = {}   # host -> kasa.Device

    # ---- Suche ----
    def discover(self, timeout: int = 6) -> list[dict]:
        return _Loop.run(self._discover(timeout), timeout=timeout + 90)

    async def _discover(self, timeout):
        k = _kasa()
        try:
            found = await k.Discover.discover(credentials=self.creds, discovery_timeout=timeout)
        except TypeError:  # ältere python-kasa-Versionen
            found = await k.Discover.discover(credentials=self.creds, timeout=timeout)
        out, auth_errors = [], 0
        self.last_rejected = []   # Geräte, die geantwortet, aber die Anmeldung abgelehnt haben
        for host, dev in (found or {}).items():
            try:
                await dev.update()
            except Exception as exc:  # noqa: BLE001
                if "auth" in type(exc).__name__.lower() or "auth" in str(exc).lower():
                    auth_errors += 1
                log.warning("Tapo %s: %s", host, exc)
                self.last_rejected.append({"ip": host, "type": _type_name(dev) or "?",
                                           "error": str(exc)[:120]})
                if _type_name(dev) == "camera":
                    # Neuere Kamera-Firmware lehnt die Steuerungs-Anmeldung ab (-40211).
                    # Für das Live-Bild reicht RTSP mit dem Kamerakonto – also trotzdem aufnehmen.
                    out.append(camera_only_info(host, getattr(dev, "model", None)))
                await _close(dev)
                continue
            self._devices[host] = dev
            out.append(describe(dev, host))
        if not out and auth_errors:
            raise RuntimeError(
                "Tapo-Anmeldung abgelehnt. E-Mail/Passwort prüfen und in der Tapo-App unter "
                "Ich → Tapo Lab → „Kompatibilität mit Drittanbietern“ einschalten.")
        if not out:
            raise RuntimeError(
                "Keine Tapo-/Kasa-Geräte im Heimnetz gefunden. Ist der PC im selben Netz wie "
                "die Geräte (kein Gast-WLAN, kein VPN)?")
        return out

    # ---- Verbindung zu einem Gerät ----
    async def _device(self, host):
        dev = self._devices.get(host)
        if dev is None:
            dev = await _kasa().Discover.discover_single(host, credentials=self.creds)
            self._devices[host] = dev
        return dev

    def close(self, timeout: int = 10) -> None:
        """Alle offenen Geräteverbindungen schließen (z. B. beim Beenden)."""
        async def _close_all():
            for dev in list(self._devices.values()):
                await _close(dev)
            self._devices.clear()
        try:
            _Loop.run(_close_all(), timeout)
        except Exception:  # noqa: BLE001
            pass

    def run(self, func, host: str, timeout: int = 15):
        """Führt func(device) (Koroutine) aus; bei Verbindungsfehlern einmal neu verbinden.

        Antwortet das Gerät mit einem Fehlercode, wird NICHT neu verbunden: Jede neue
        Verbindung ist eine Anmeldung, und Tapo-Geräte sperren sich nach zu vielen
        Anmeldungen in kurzer Zeit (danach nur noch Zeitüberschreitungen).
        """
        async def _go():
            try:
                return await func(await self._device(host))
            except Exception as exc:  # noqa: BLE001
                if device_error_code(exc) is not None:
                    raise
                self._devices.pop(host, None)
                return await func(await self._device(host))
        return _Loop.run(_go(), timeout)


# --------------------------------------------------------------------------- #
# Lampen, Strips, Dimmer
# --------------------------------------------------------------------------- #
# Sync-to-Sound: Der Strip meldet nur, ob es läuft. Den Ton liefert das Handy mit
# der Tapo-App über das WLAN; ohne diesen Datenstrom schaltet der Strip es nach
# wenigen Sekunden selbst wieder ab. Die App zeigt den Zustand daher nur an.
MUSIC_KEY = "music_rhythm_enable"


def device_info(dev) -> dict:
    """Rohe Geräteinfos (get_device_info) eines python-kasa-Geräts."""
    for attr in ("sys_info", "_info"):
        try:
            info = getattr(dev, attr, None)
        except Exception:  # noqa: BLE001
            info = None
        if isinstance(info, dict) and info:
            return info
    return {}


def _effect_raw(dev, eff) -> dict | None:
    """Rohdaten des laufenden Lichteffekts oder None, wenn keiner läuft.

    Strips melden Effekte in mehreren Feldern der Geräteinfo: „lighting_effect“ (Effekte)
    und „segment_effect“ (Segment-Effekte, z. B. „Warm Aurora“ bei L920/L930). Geprüft
    werden alle Felder, die auf „_effect“ enden – so kommen künftige Felder mit. Das Feld
    steht im Ergebnis unter „_key“.
    """
    info = dict(device_info(dev))
    try:
        le = (getattr(eff, "data", None) or {}).get("lighting_effect")
        if isinstance(le, dict):
            info["lighting_effect"] = le
    except Exception:  # noqa: BLE001
        pass
    keys = sorted((k for k, v in info.items() if k.endswith("_effect") and isinstance(v, dict)),
                  key=lambda k: (k != "lighting_effect", k))
    for key in keys:
        raw = info[key]
        if raw.get("enable") and raw.get("name") != "softAP":
            return {**raw, "_key": key}
    if keys:
        return None
    try:                                # Birnen mit Party/Relax: nur der Name
        name = eff.effect
    except Exception:  # noqa: BLE001
        return None
    off = getattr(eff, "LIGHT_EFFECTS_OFF", "Off")
    return {"name": name, "_key": "lighting_effect"} if name and name != off else None


def _effect_name(raw: dict) -> str:
    """Anzeigename eines Effekts; Tapo liefert eigene Namen teils base64-kodiert."""
    name = str(raw.get("name") or "").strip()
    if name and len(name) % 4 == 0 and " " not in name:
        try:
            dec = base64.b64decode(name, validate=True).decode("utf-8")
            if dec.isprintable() and dec.strip():
                name = dec.strip()
        except Exception:  # noqa: BLE001
            pass
    return name


def _saved_data(entry) -> dict:
    """Gemerkter Tapo-Effekt: {"tapo": Daten} (ab 3.16.1) oder alte Rohdaten (3.16.0)."""
    if isinstance(entry, dict):
        return dict(entry.get("tapo", entry))
    return {}


class TapoLight(Light):
    vendor = "tapo"
    _fx_raw: dict | None = None   # Rohdaten des laufenden Effekts
    _fx_builtin: list = []        # eingebaute Effekte laut Gerät
    music_on = False          # Sync-to-Sound läuft gerade (aus der Tapo-App gestartet)

    @property
    def can_local(self) -> bool:
        return bool(self.ip)

    def _acc(self) -> TapoAccount:
        if not self.account:
            raise RuntimeError("Kein Tapo-Konto verbunden")
        if not self.ip:
            raise RuntimeError("IP-Adresse unbekannt")
        return self.account

    def refresh(self):
        with self._io_lock:
            try:
                self._acc().run(self._read, self.ip)
                self.state.online, self.state.transport = True, "lokal"
            except Exception as exc:  # noqa: BLE001
                log.info("%s nicht erreichbar: %s", self.name, exc)
                self.state.online, self.state.transport = False, ""
            return self.state

    async def _read(self, dev):
        await dev.update()
        st = self.state
        st.on = bool(dev.is_on)
        light = _module(dev, "Light")
        if light is None:
            st.has_white = st.has_temp = st.has_colour = False
            return
        st.has_white = _has(light, "brightness", "is_dimmable")
        st.has_temp = _has(light, "color_temp", "is_variable_color_temp")
        st.has_colour = _has(light, "hsv", "is_color")
        if st.has_white:
            st.brightness = int(light.brightness or 0)
        kelvin = 0
        if st.has_temp:
            lo, hi = _temp_range(light)
            kelvin = int(light.color_temp or 0)
            if kelvin and hi > lo:
                st.temp = max(0, min(100, round((kelvin - lo) * 100 / (hi - lo))))
        if st.has_colour:
            h, s, v = light.hsv
            st.hue, st.sat, st.val = int(h), int(s), int(v)
        st.mode = "colour" if st.has_colour and not (st.has_temp and kelvin) else "white"
        info = device_info(dev)
        self.music_on = bool(info.get(MUSIC_KEY, False))
        self._read_effects(dev)

    # ---------------- Effekte ----------------
    def _read_effects(self, dev):
        """Effektliste kommt vom Gerät (Strips: Aurora, Ocean …; Birnen: Party, Relax …).

        Ob ein Effekt läuft, liest die App aus den Rohdaten („lighting_effect“), nicht aus
        python-kasa: Eigene Effekte aus der Tapo-App erkennt python-kasa nicht immer. Läuft ein
        unbekannter Effekt, zeigt die Lampenseite „Effekt aus der App“ und „Merken …“.
        """
        eff = _module(dev, "LightEffect")
        self._fx_raw = None
        if eff is None:
            self.effects = []
            return
        off = getattr(eff, "LIGHT_EFFECTS_OFF", "Off")
        builtin = [e for e in (eff.effect_list or []) if e != off]
        self._fx_builtin = builtin
        raw = _effect_raw(dev, eff)
        if raw is not None:
            self._fx_raw = raw
            self.state.mode = "scene"
            name = _effect_name(raw)
            if name in builtin:
                self.state.effect = name
            else:
                self.state.effect = self._saved_match(raw)   # "" = unbekannt → merkbar
        else:
            self.state.effect = ""
        self.effects = builtin + [n for n in self.saved_effects if n not in builtin]

    def _saved_match(self, raw: dict) -> str:
        """Gemerkten Effekt zu laufenden Rohdaten finden (über die Effekt-ID, sonst den Namen)."""
        rid, rname, rkey = raw.get("id"), _effect_name(raw), raw.get("_key")
        for name, entry in self.saved_effects.items():
            data = _saved_data(entry)
            if rid and data.get("id") == rid and data.get("_key", "lighting_effect") == rkey:
                return name
        for name, entry in self.saved_effects.items():
            if rname and _effect_name(_saved_data(entry)) == rname:
                return name
        return ""

    def can_capture_effect(self) -> bool:
        return bool(self._fx_raw) and self.state.mode == "scene" and not self.state.effect

    def suggested_effect_name(self) -> str:
        return _effect_name(self._fx_raw or {})

    def capture_effect(self, name: str) -> dict:
        if not self._fx_raw:
            raise RuntimeError("Gerade läuft kein Effekt – bitte zuerst in der Tapo-App einen starten")
        data = dict(self._fx_raw)

        key = data.get("_key", "lighting_effect")
        getter = {"lighting_effect": "get_lighting_effect",
                  "segment_effect": "get_segment_effect_rule"}.get(key, f"get_{key}")

        async def full(dev):            # vollständige Effektdaten (Farben, Abfolge) holen
            for call in (lambda: dev._query_helper(getter),
                         lambda: dev.protocol.query({getter: None})):
                try:
                    res = await call()
                except Exception as exc:  # noqa: BLE001
                    log.info("get_lighting_effect: %s", exc)
                    continue
                if isinstance(res, dict):
                    res = res.get(getter, res)
                    if isinstance(res, dict) and res:
                        return res
            return {}
        try:
            extra = self._acc().run(full, self.ip, timeout=8)
        except Exception as exc:  # noqa: BLE001
            log.info("Effektdaten nicht lesbar: %s", exc)
            extra = {}
        if extra and (not data.get("id") or extra.get("id") in (None, data.get("id"))):
            data = {**data, **extra, "_key": key}
        self.remember_effect(name, {"tapo": data})
        self.effects = list(self._fx_builtin) + [n for n in self.saved_effects if n not in self._fx_builtin]
        self.state.effect = name
        return data

    async def _write_effect(self, dev, name: str):
        eff = _module(dev, "LightEffect")
        if eff is None:
            raise RuntimeError(f"{self.name}: kann keine Effekte")
        if name in (eff.effect_list or []):
            await eff.set_effect(name)
        elif name in self.saved_effects:
            data = {**_saved_data(self.saved_effects[name]), "enable": 1}
            data.pop("bAdjusted", None)
            key = data.pop("_key", "lighting_effect")
            if key == "lighting_effect":
                await eff.set_custom_effect(data)
                return
            await self._apply_rule(dev, key, data, name)
        else:
            raise RuntimeError(f"Effekt „{name}“ ist auf {self.name} nicht verfügbar. Eigene "
                               "Effekte in der Tapo-App starten und hier mit „Merken …“ speichern.")

    async def _apply_rule(self, dev, key: str, data: dict, name: str):
        """Segment-Effekt (oder künftiges Effektfeld) starten."""
        data = dict(data)
        if not data.get("brightness"):          # Geräteinfo meldet teils 0
            light = _module(dev, "Light")
            data["brightness"] = int(getattr(light, "brightness", 0) or 100)
        # Kurzform wie in der Geräteinfo – falls das Gerät Zusatzfelder ablehnt (-1008)
        short = {k: data[k] for k in ("brightness", "custom", "display_colors", "enable", "id",
                                      "name") if k in data}
        last = None
        # Segment-Effekte (L920/L930) startet die Tapo-App mit apply_segment_effect_rule
        for method in (f"apply_{key}_rule", f"set_{key}_rule", f"set_{key}"):
            for payload in (data, short):
                try:
                    await dev._query_helper(method, payload)
                    log.info("%s: Effekt „%s“ über %s gestartet", self.name, name, method)
                    return
                except Exception as exc:  # noqa: BLE001
                    last = exc
                    log.info("%s: %s abgelehnt: %s", self.name, method, exc)
        raise RuntimeError(f"{self.name} nimmt den Effekt „{name}“ nicht an ({last})")

    def _send(self, cmd: dict):
        with self._io_lock:
            self._acc().run(lambda dev: self._write(dev, cmd), self.ip)
            self.state.online, self.state.transport = True, "lokal"

    async def _write(self, dev, cmd: dict):
        if "on" in cmd and not cmd["on"]:
            await dev.turn_off()
            return
        if "effect" in cmd:
            if cmd.get("on"):
                await dev.turn_on()
            await self._write_effect(dev, cmd["effect"])
            saved = _saved_data(self.saved_effects.get(cmd["effect"]))
            if "brightness" in cmd and saved.get("_key", "lighting_effect") == "lighting_effect":
                eff = _module(dev, "LightEffect")
                await eff.set_brightness(int(max(1, cmd["brightness"])))
            return
        eff = _module(dev, "LightEffect")
        off = getattr(eff, "LIGHT_EFFECTS_OFF", "Off") if eff is not None else "Off"
        raw = _effect_raw(dev, eff) if eff is not None else None
        # Welcher Effekt läuft? Zuerst nach dem, was die App zuletzt gesetzt hat – die
        # zwischengespeicherte Geräteinfo kann direkt nach dem Start noch veraltet sein.
        key, data = None, None
        name = self.state.effect if self.state.mode == "scene" else ""
        if name and name in self.saved_effects:
            data = _saved_data(self.saved_effects[name])
            key = data.pop("_key", "lighting_effect")
        elif name and eff is not None and name in (eff.effect_list or []):
            key = "lighting_effect"
        elif raw is not None:
            key = raw.get("_key", "lighting_effect")
            data = {k: v for k, v in raw.items() if k != "_key"}
        effect_running = eff is not None and (key is not None or raw is not None)
        if effect_running and "brightness" in cmd and not ({"colour", "temp"} & set(cmd)) \
                and cmd.get("mode") in (None, "scene"):
            level = int(max(1, cmd["brightness"]))
            if key == "lighting_effect":
                await eff.set_brightness(level)                         # Effekt läuft weiter
            else:                                                       # Segment-Effekt neu starten
                data.pop("bAdjusted", None)
                await self._apply_rule(dev, key, {**data, "enable": 1, "brightness": level},
                                       name or "Effekt")
            if cmd.get("on") and not dev.is_on:
                await dev.turn_on()
            return
        if effect_running and ({"colour", "temp"} & set(cmd) or cmd.get("mode") in ("colour", "white")):
            await eff.set_effect(off)                                # Farbe/Weiß beendet Effekt
        light = _module(dev, "Light")
        if light is not None:
            if "colour" in cmd:
                h, s, v = cmd["colour"]
                await light.set_hsv(int(h), int(s), int(max(1, v)))
            elif ("temp" in cmd or cmd.get("mode") == "white") and \
                    _has(light, "color_temp", "is_variable_color_temp"):
                lo, hi = _temp_range(light)
                pct = cmd.get("temp", self.state.temp)
                await light.set_color_temp(int(lo + (hi - lo) * pct / 100))
            if "brightness" in cmd and "colour" not in cmd:
                await light.set_brightness(int(max(1, cmd["brightness"])))
        if cmd.get("on"):
            await dev.turn_on()


# --------------------------------------------------------------------------- #
# Steckdosen, Leisten, Schalter & Co.
# --------------------------------------------------------------------------- #
class TapoDevice(GenericDevice):
    vendor = "tapo"

    def __init__(self, *args, **kwargs):
        self.labels: dict = {}
        self._last_specs = None
        super().__init__(*args, **kwargs)

    @property
    def can_local(self) -> bool:
        return bool(self.ip)

    def label(self, code) -> str:
        return self.labels.get(code) or super().label(code)

    def _acc(self) -> TapoAccount:
        if not self.account:
            raise RuntimeError("Kein Tapo-Konto verbunden")
        if not self.ip:
            raise RuntimeError("IP-Adresse unbekannt")
        return self.account

    def refresh(self):
        with self._io_lock:
            try:
                self._acc().run(self._read, self.ip)
                self.state.online, self.state.transport = True, "lokal"
            except Exception as exc:  # noqa: BLE001
                log.info("%s nicht erreichbar: %s", self.name, exc)
                self.state.online, self.state.transport = False, ""
            return self.state

    async def _read(self, dev):
        await dev.update()
        specs, labels, values = switch_specs(dev)
        self.set_tapo_meta(specs, labels)
        self.values.update(values)

    def set_tapo_meta(self, specs: dict, labels: dict):
        self.labels = dict(labels)
        if specs != self._last_specs:
            self._last_specs = specs
            self.set_meta({}, specs)

    def _send(self, changes: dict):
        with self._io_lock:
            self._acc().run(lambda dev: self._write(dev, changes), self.ip)
            self.state.online, self.state.transport = True, "lokal"

    async def _write(self, dev, changes: dict):
        children = list(getattr(dev, "children", None) or [])
        for code, val in changes.items():
            if code == "switch":
                target = dev
            elif code.startswith("switch_") and children:
                target = children[int(code.split("_")[1]) - 1]
            else:
                continue
            await (target.turn_on() if val else target.turn_off())


# --------------------------------------------------------------------------- #
# Kamera schwenken/neigen (z. B. Tapo C200/C210/C220)
# --------------------------------------------------------------------------- #
PTZ_LIMIT_CODE = -100000   # Kamera meldet am Endanschlag INTERNAL_UNKNOWN_ERROR


class PTZLimitReached(RuntimeError):
    """Die Kamera ist in dieser Richtung am Anschlag (Antwort des Geräts, kein Verbindungsfehler)."""
    error_code = PTZ_LIMIT_CODE
async def ptz_supported(dev) -> bool:
    await dev.update()
    if _module(dev, "PanTilt") is not None:
        return True
    comps = getattr(dev, "_components", None) or {}
    return "ptz" in comps


async def ptz_move(dev, x: int, y: int):
    """Relativ bewegen: x > 0 nach rechts, y > 0 nach oben. Am Anschlag: PTZLimitReached."""
    try:
        return await _ptz_move(dev, x, y)
    except Exception as exc:  # noqa: BLE001
        if device_error_code(exc) == PTZ_LIMIT_CODE:
            raise PTZLimitReached("Endanschlag erreicht") from exc
        raise


async def _ptz_move(dev, x: int, y: int):
    mod = _module(dev, "PanTilt")
    if mod is not None:
        if hasattr(mod, "move"):
            try:
                return await mod.move(pan=x, tilt=y)
            except TypeError:
                pass
        done = False
        if x and hasattr(mod, "pan"):
            await mod.pan(x)
            done = True
        if y and hasattr(mod, "tilt"):
            await mod.tilt(y)
            done = True
        if done:
            return None
    # Rückfall: Motorbefehl der Tapo-Kamera-API direkt senden
    return await dev._query_helper("do", {"motor": {"move": {"x_coord": str(x), "y_coord": str(y)}}})
