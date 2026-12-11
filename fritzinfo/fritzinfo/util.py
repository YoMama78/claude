"""Formatierung, Bewertung von Pegelwerten und Thread-Helfer."""

import threading
import traceback
import os

from gi.repository import GLib

DEBUG = bool(os.environ.get("FRITZINFO_DEBUG"))


def run_async(fn, on_done=None, on_error=None):
    """fn() in einem Thread ausführen, Ergebnis im GTK-Hauptthread zurückgeben."""

    def deliver(cb, value):
        if cb:
            cb(value)
        return False

    def worker():
        try:
            result = fn()
        except Exception as e:  # noqa: BLE001 – alles an die UI weitergeben
            if DEBUG:
                traceback.print_exc()
            GLib.idle_add(deliver, on_error, e)
        else:
            GLib.idle_add(deliver, on_done, result)

    threading.Thread(target=worker, daemon=True).start()


# ----------------------------------------------------------------- Zahlen
def de_num(x: float, digits: int = 1) -> str:
    s = f"{x:,.{digits}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def fmt_bytes(n) -> str:
    if n is None:
        return "–"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1000 or unit == "TB":
            return f"{de_num(n, 0 if unit == 'B' else (1 if n < 100 else 0))} {unit}"
        n /= 1000
    return "–"


def fmt_bits(bits_per_s) -> str:
    """Bit/s lesbar (Mbit/s, Gbit/s)."""
    if not bits_per_s:
        return "–"
    b = float(bits_per_s)
    if b >= 1e9:
        return f"{de_num(b / 1e9, 2 if b % 1e9 else 0)} Gbit/s"
    if b >= 1e6:
        return f"{de_num(b / 1e6, 1 if b < 1e8 else 0)} Mbit/s"
    if b >= 1e3:
        return f"{de_num(b / 1e3, 0)} kbit/s"
    return f"{de_num(b, 0)} bit/s"


def fmt_rate(bytes_per_s) -> str:
    return fmt_bits((bytes_per_s or 0) * 8) if bytes_per_s else "0 Mbit/s"


def fmt_mbit(mbit) -> str:
    if mbit is None:
        return "–"
    return fmt_bits(mbit * 1e6)


def fmt_duration(seconds) -> str:
    if not seconds:
        return "–"
    s = int(seconds)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, _ = divmod(s, 60)
    parts = []
    if d:
        parts.append(f"{d} Tag" + ("e" if d != 1 else ""))
    if h:
        parts.append(f"{h} Std.")
    if m or not parts:
        parts.append(f"{m} Min.")
    return ", ".join(parts[:3])


def fmt_online(value) -> str:
    """Onlinezeit des Onlinezählers (Minuten oder schon „hh:mm“)."""
    if value in (None, ""):
        return "–"
    if isinstance(value, str) and ":" in value:
        return value + " h"
    try:
        minutes = int(float(value))
    except (TypeError, ValueError):
        return str(value)
    return f"{minutes // 60:02d}:{minutes % 60:02d} h"


# ------------------------------------------------------- Pegelbewertung
# Richtwerte, wie sie Kabelnetzbetreiber (z. B. Vodafone) für FRITZ!Box-Kabel
# nennen. Sie dienen nur zur Orientierung, nicht als Messgerät-Ersatz.
GOOD, WARN, BAD = "success", "warning", "error"


def q_ds_power(p):
    if p is None:
        return None
    if -7 <= p <= 15:
        return GOOD
    if -10 <= p <= 18:
        return WARN
    return BAD


def q_us_power(p):
    if p is None:
        return None
    if 35 <= p <= 51:
        return GOOD
    if 32 <= p <= 54:
        return WARN
    return BAD


def q_mse(v):
    if v is None:
        return None
    v = -abs(v)
    if v <= -33:
        return GOOD
    if v <= -30:
        return WARN
    return BAD


def q_mer(v):
    if v is None:
        return None
    if v >= 35:
        return GOOD
    if v >= 30:
        return WARN
    return BAD


def q_errors(n):
    if n is None:
        return None
    return GOOD if n == 0 else (WARN if n < 10000 else BAD)


def worst(*qs):
    qs = [q for q in qs if q]
    for q in (BAD, WARN, GOOD):
        if q in qs:
            return q
    return None


QUALITY_TEXT = {GOOD: "Gut", WARN: "Grenzwertig", BAD: "Außerhalb der Richtwerte"}
