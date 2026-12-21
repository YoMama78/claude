"""Erzeugt die symbolischen Reiter-Icons (nur gefüllte Flächen, wie GTK es verlangt)."""
import math, sys
from pathlib import Path

root = Path(sys.argv[1])
out = root / "hicolor/scalable/actions"
apps = root / "hicolor/scalable/apps"
out.mkdir(parents=True, exist_ok=True)
apps.mkdir(parents=True, exist_ok=True)
HEAD = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'

def svg(name, *paths):
    body = "".join(f'<path fill="#2e3436" fill-rule="evenodd" d="{p}"/>' for p in paths)
    (out / f"{name}.svg").write_text(HEAD + body + "</svg>\n")

def ring(cx, cy, r_out, r_in, rx_scale=1.0):
    def circ(r, sweep):
        rx = r * rx_scale
        return (f"M{cx - rx:.3f} {cy:.3f}a{rx:.3f} {r:.3f} 0 1 {sweep} {2*rx:.3f} 0"
                f"a{rx:.3f} {r:.3f} 0 1 {sweep} {-2*rx:.3f} 0z")
    return circ(r_out, 1) + circ(r_in, 0)

# 1) Internet: Globus
svg("fritz-internet-symbolic",
    ring(8, 8, 7, 5.6),
    ring(8, 8, 6.2, 4.9, rx_scale=0.47),
    "M1.6 7.3h12.8v1.4H1.6z",
    "M2.6 4.2h10.8v1.2H2.6zM2.6 10.6h10.8v1.2H2.6z")

# 2) DOCSIS: Signalwelle über Kabel-Grundlinie
pts_top, pts_bot = [], []
N = 48
for i in range(N + 1):
    x = 1 + 14 * i / N
    t = (x - 1) / 14 * 2 * math.pi * 1.5
    y = 6.5 - 3.6 * math.sin(t)
    dy = -3.6 * math.cos(t) * (2 * math.pi * 1.5 / 14)
    nx, ny = -dy, 1
    l = math.hypot(nx, ny)
    nx, ny = nx / l * 0.8, ny / l * 0.8
    pts_top.append((x - nx, y - ny))
    pts_bot.append((x + nx, y + ny))
poly = pts_top + pts_bot[::-1]
wave = "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in poly) + "z"
svg("fritz-docsis-symbolic", wave, "M1 13h14v1.6H1z", "M3 11.4h1.4V13H3zM11.6 11.4h1.4V13h-1.4z")

# 3) LAN: RJ45-Buchse
svg("fritz-lan-symbolic",
    "M1 2.5h14v9.5h-3.5v2.5h-7V12H1z"
    "M2.6 4.1v6.3h3.5v2.5h3.8v-2.5h3.5V4.1z",
    "M4 5h1v2.4H4zM5.9 5h1v2.4h-1zM7.8 5h1v2.4h-1zM9.7 5h1v2.4h-1zM11.6 5h.9v2.4h-.9z")

# 4) Ereignisse: Protokoll-Liste
svg("fritz-events-symbolic",
    "M3 1h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V3a2 2 0 0 1 2-2z"
    "M3 2.5a.5.5 0 0 0-.5.5v10a.5.5 0 0 0 .5.5h10a.5.5 0 0 0 .5-.5V3a.5.5 0 0 0-.5-.5z",
    "M4 4.3h1.6v1.6H4zM4 7.2h1.6v1.6H4zM4 10.1h1.6v1.6H4z",
    "M6.8 4.5h5.2v1.2H6.8zM6.8 7.4h5.2v1.2H6.8zM6.8 10.3h3.6v1.2H6.8z")

# 5) Verbrauch: Balkendiagramm
svg("fritz-usage-symbolic",
    "M1 13.6h14V15H1z",
    "M2.2 8.5h2.8v4.3H2.2zM6.6 3h2.8v9.8H6.6zM11 6h2.8v6.8H11z")

# 6) System: Chip mit Anschlüssen
pins = "".join(f"M{x}.0 0.6h1.2v2.4h-1.2zM{x}.0 13h1.2v2.4h-1.2z" for x in (4, 7, 10))
pins += "".join(f"M0.6 {y}.0h2.4v1.2h-2.4zM13 {y}.0h2.4v1.2h-2.4z" for y in (4, 7, 10))
svg("fritz-system-symbolic",
    "M4.5 3h7A1.5 1.5 0 0 1 13 4.5v7a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 3 11.5v-7A1.5 1.5 0 0 1 4.5 3z"
    "M4.6 4.6v6.8h6.8V4.6z",
    "M6.3 6.3h3.4v3.4H6.3z", pins)

# 7) Tools: Terminal-Fenster mit Eingabeaufforderung „>_“
svg("fritz-tools-symbolic",
    "M3 1.5h10A2 2 0 0 1 15 3.5v9a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2z"
    "M3 3a.5.5 0 0 0-.5.5v9a.5.5 0 0 0 .5.5h10a.5.5 0 0 0 .5-.5v-9A.5.5 0 0 0 13 3z",
    "M4.2 5.4l1-1 3 3-3 3-1-1 2-2z",
    "M8.6 9.6h3.4v1.4H8.6z")

# App-Icon (farbig)
(apps / "io.github.fritzinfo.FritzInfo.svg").write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
 <defs>
  <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3c3836"/><stop offset="1" stop-color="#1d2021"/></linearGradient>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#8ec07c"/><stop offset="1" stop-color="#b8bb26"/></linearGradient>
 </defs>
 <rect x="8" y="12" width="112" height="104" rx="22" fill="#141617" opacity=".35"/>
 <rect x="8" y="8" width="112" height="104" rx="22" fill="url(#bg)"/>
 <path d="M18 54 C 30 22, 42 22, 54 54 S 78 86, 90 54 S 106 30, 110 38" fill="none" stroke="url(#g)" stroke-width="7" stroke-linecap="round"/>
 <rect x="22" y="82" width="12" height="18" rx="3" fill="#8ec07c"/>
 <rect x="42" y="74" width="12" height="26" rx="3" fill="#98c379"/>
 <rect x="62" y="88" width="12" height="12" rx="3" fill="#a9b665"/>
 <rect x="82" y="68" width="12" height="32" rx="3" fill="#b8bb26"/>
 <circle cx="104" cy="94" r="6" fill="#fabd2f"/>
</svg>
''')
print("ok")
