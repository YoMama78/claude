"""Hauptfenster: Netzliste mit Details, Kanalbelegung und Signalverlauf."""

import json
import math
import time
from datetime import datetime

from gi.repository import Adw, Gio, GLib, GObject, Gtk

from . import scanner, theme, wifi
from .charts import HistoryChart, SpectrumChart
from .config import APP_ID, APP_NAME, REPO_URL, VERSION
from .export import write_csv
from .hunt import HuntDialog
from .widgets import ColorDot, SignalBar

STALE = 60          # Sekunden ohne Beacon → Netz wird blass dargestellt
INTERVALS = (("5", "Alle 5 Sekunden"), ("10", "Alle 10 Sekunden"), ("30", "Alle 30 Sekunden"), ("60", "Jede Minute"))
HISTORY = (("2", "2 Minuten"), ("5", "5 Minuten"), ("10", "10 Minuten"), ("30", "30 Minuten"))

ABOUT_DETAILS = (
    "Der WLAN-Scanner zeigt alle Funknetze in Reichweite – mit Name, BSSID, Hersteller, Band, Kanal, "
    "Kanalbreite, Signalstärke in dBm, Verschlüsselung, WLAN-Standard (Wi-Fi 4 bis 7), Anzahl verbundener "
    "Geräte und Kanalauslastung, soweit der Router sie meldet.\n\n"
    "Die Ansicht „Kanäle“ zeichnet die Belegung im 2,4-, 5- und 6-GHz-Band wie ein Spektrum, markiert den "
    "DFS-Bereich und schlägt die am wenigsten gestörten Kanäle für das eigene Netz vor. Der Signalverlauf "
    "zeigt, wie sich die Stärke der Netze über die letzten Minuten ändert. Mit „Verfolgen“ lässt sich ein "
    "einzelnes Netz anpeilen, etwa um den besten Platz für einen Router oder Repeater zu finden.\n\n"
    "Gescannt wird ohne Root-Rechte: NetworkManager (nmcli) stößt die Scans an, das Programm iw liest den "
    "Scan-Speicher des Kernels mit echten dBm-Werten und Details aus. Auf Wunsch löst ein Schnellscan nach "
    "einmaliger Freigabe per pkexec alle 2 Sekunden einen Scan aus. Ergebnisse lassen sich als CSV oder JSON "
    "speichern. Vorbild war Sparrow-wifi von ghostop14.\n\n"
    "Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."
)


class NetItem(GObject.Object):
    __gtype_name__ = "WlanNetItem"
    rev = GObject.Property(type=int, default=0)

    def __init__(self, rec):
        super().__init__()
        self.rec = rec


def _ord(a, b):
    if a < b:
        return Gtk.Ordering.SMALLER
    if a > b:
        return Gtk.Ordering.LARGER
    return Gtk.Ordering.EQUAL


def _ago(sec):
    sec = max(0, int(sec))
    if sec < 5:
        return "gerade"
    if sec < 60:
        return f"vor {sec} s"
    if sec < 3600:
        return f"vor {sec // 60} min"
    return f"vor {sec // 3600} h"


def _clock(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")


def _band_text(n):
    return wifi.BANDS.get(n.band, "–")


def _dbm(v, est=False):
    return f"{'≈ ' if est else ''}{v:.0f} dBm".replace("-", "−")


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        w, h = app.settings.get("window")
        super().__init__(application=app, title=APP_NAME, default_width=w, default_height=h)
        if app.settings.get("maximized"):
            self.maximize()
        self.app = app
        self.settings = app.settings
        self.store = scanner.NetworkStore()
        self.items = {}
        self.selected = None
        self.hunt = None
        self.paused = False
        self.last_result = None
        self._timer = 0
        self._error_shown = ""
        self.scanner = scanner.Scanner(self._on_result, GLib.idle_add)
        self.root = scanner.RootTrigger(self._on_root_stopped, GLib.idle_add)
        self.ifaces = scanner.interfaces()

        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)
        tv = Adw.ToolbarView()
        self.toasts.set_child(tv)
        tv.add_top_bar(self._build_header())
        tv.add_top_bar(self._build_filter_bar())
        tv.set_content(self._build_pages())
        tv.add_bottom_bar(self._build_status())

        self._actions()
        app.styles.listeners.append(self._redraw_all)
        self.connect("close-request", self._on_close)
        GLib.timeout_add_seconds(1, self._tick)
        if not self.ifaces:
            self.net_stack.set_visible_child_name("noiface")
            self.status.set_label("Keine WLAN-Schnittstelle gefunden")
        else:
            GLib.idle_add(lambda: (self._scan(rescan=False), False)[1])   # erst die bekannte Liste, dann frisch scannen

    # ------------------------------------------------------------ Aufbau
    def _build_header(self):
        header = Adw.HeaderBar()
        self.pause_btn = Gtk.ToggleButton(icon_name="media-playback-pause-symbolic",
                                          tooltip_text="Scannen anhalten (Strg+P)")
        self.pause_btn.connect("toggled", self._on_pause)
        header.pack_start(self.pause_btn)
        header.pack_start(Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Jetzt scannen (Strg+R)",
                                     action_name="win.scan"))
        self.spinner = Gtk.Spinner()
        header.pack_start(self.spinner)
        self.view_stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher(stack=self.view_stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)
        header.pack_end(self._main_menu())
        self.fast_btn = Gtk.ToggleButton(icon_name="power-profile-performance-symbolic",
                                         tooltip_text="Schnellscan alle 2 Sekunden (braucht einmal Root-Rechte)",
                                         action_name="win.fast")
        header.pack_end(self.fast_btn)
        return header

    def _main_menu(self):
        menu = Gio.Menu()
        s1 = Gio.Menu()
        s1.append("Jetzt scannen", "win.scan")
        s1.append("Schnellscan (Root)", "win.fast")
        s1.append("Ausgewähltes Netz verfolgen", "win.hunt")
        s1.append("Liste leeren", "win.clear")
        menu.append_section(None, s1)
        s2 = Gio.Menu()
        s2.append("Als CSV speichern …", "win.export::csv")
        s2.append("Als JSON speichern …", "win.export::json")
        menu.append_section(None, s2)
        look = Gio.Menu()
        design = Gio.Menu()
        for key, label in theme.THEMES.items():
            design.append(label, f"app.theme::{key}")
        look.append_submenu("Design", design)
        iv = Gio.Menu()
        for val, label in INTERVALS:
            iv.append(label, f"win.interval::{val}")
        look.append_submenu("Scan-Intervall", iv)
        hi = Gio.Menu()
        for val, label in HISTORY:
            hi.append(label, f"win.history::{val}")
        look.append_submenu("Signalverlauf", hi)
        look.append("Spalten zurücksetzen", "win.reset-columns")
        menu.append_section(None, look)
        s3 = Gio.Menu()
        s3.append("Tastenkürzel", "win.shortcuts")
        s3.append(f"Über {APP_NAME}", "win.about")
        s3.append("Beenden", "app.quit")
        menu.append_section(None, s3)
        return Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True, tooltip_text="Hauptmenü")

    def _build_filter_bar(self):
        bar = Gtk.Box(spacing=8, css_classes=["filter-bar"])
        self.search = Gtk.SearchEntry(placeholder_text="Suchen: Name, BSSID, Hersteller, Kanal", hexpand=True)
        self.search.set_size_request(260, -1)
        self.search.connect("search-changed", lambda *_: self._refilter())
        self.search.connect("stop-search", lambda *_: self.search.set_text(""))
        bar.append(self.search)
        self.band_btns = {}
        bands = set(self.settings.get("bands") or [])
        for key, label in wifi.BANDS.items():
            b = Gtk.ToggleButton(label=label, active=key in bands, css_classes=["band-chip"])
            b.connect("toggled", self._on_band)
            self.band_btns[key] = b
            bar.append(b)
        if len(self.ifaces) > 1:
            bar.append(Gtk.Label(label="Schnittstelle", css_classes=["dim-label"], margin_start=8))
            self.iface_dd = Gtk.DropDown.new_from_strings([i[1] for i in self.ifaces])
            cur = self.settings.get("iface")
            names = [i[0] for i in self.ifaces]
            if cur in names:
                self.iface_dd.set_selected(names.index(cur))
            self.iface_dd.connect("notify::selected", self._on_iface)
            bar.append(self.iface_dd)
        return bar

    def _build_pages(self):
        # --- Netzwerke
        self.net_stack = Gtk.Stack()
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, shrink_end_child=False, resize_end_child=False)
        paned.set_position(self.settings.get("paned"))
        self.paned = paned
        paned.set_start_child(self._build_table())
        paned.set_end_child(self._build_details())
        self.net_stack.add_named(paned, "table")
        self.net_stack.add_named(Adw.StatusPage(icon_name="network-wireless-disabled-symbolic",
                                                title="Keine WLAN-Schnittstelle gefunden",
                                                description="Ist ein WLAN-Adapter eingesteckt und eingeschaltet? "
                                                            "Der Scanner braucht NetworkManager (nmcli) oder das Programm iw."),
                                 "noiface")
        self.net_stack.add_named(Adw.StatusPage(icon_name="network-wireless-acquiring-symbolic",
                                                title="Suche nach Netzen …",
                                                description="Der erste Scan dauert ein paar Sekunden."), "waiting")
        self.net_stack.set_visible_child_name("waiting")
        self.view_stack.add_titled_with_icon(self.net_stack, "networks", "Netzwerke", "network-wireless-symbolic")

        # --- Kanäle
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, css_classes=["page-content"])
        tips = Gtk.Box(spacing=12, homogeneous=True)
        self.tip_cards = {}
        for key, title in (("own", "Dein Netz"), ("2.4", "Bester Kanal 2,4 GHz"), ("5", "Bester Bereich 5 GHz")):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, css_classes=["card", "tip-card"])
            card.append(Gtk.Label(label=title, xalign=0, css_classes=["tip-title"]))
            big = Gtk.Label(label="–", xalign=0, css_classes=["tip-big"])
            sub = Gtk.Label(label="", xalign=0, wrap=True, css_classes=["dim-label"])
            card.append(big)
            card.append(sub)
            tips.append(card)
            self.tip_cards[key] = (big, sub)
        box.append(tips)
        self.spectra = {}
        for band, label in wifi.BANDS.items():
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["card", "chart-card"])
            card.append(Gtk.Label(label=f"Kanalbelegung {label}", xalign=0, css_classes=["chart-title"]))
            chart = SpectrumChart(band, self._chart_source_current, self.select_bssid,
                                  height=200 if band == "2.4" else 230)
            card.append(chart)
            box.append(card)
            self.spectra[band] = (card, chart)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        sc.set_child(Adw.Clamp(maximum_size=1600, child=box))
        self.view_stack.add_titled_with_icon(sc, "channels", "Kanäle", "network-cellular-signal-excellent-symbolic")

        # --- Signalverlauf
        hbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["page-content"])
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["card", "chart-card"], vexpand=True)
        self.history_title = Gtk.Label(xalign=0, css_classes=["chart-title"])
        card.append(self.history_title)
        self.history = HistoryChart(self._chart_source, lambda: int(self.settings.get("history")), height=380)
        self.history.set_vexpand(True)
        card.append(self.history)
        hbox.append(card)
        hint = Gtk.Label(label="Ein Netz in der Liste auswählen, um seinen Verlauf hervorzuheben. "
                               "Die Suche und die Bandfilter gelten auch hier.",
                         xalign=0, wrap=True, css_classes=["dim-label"])
        hbox.append(hint)
        self.view_stack.add_titled_with_icon(hbox, "history", "Signalverlauf", "document-open-recent-symbolic")
        self.view_stack.connect("notify::visible-child", lambda *_: self._redraw_charts())
        self._update_history_title()
        return self.view_stack

    def _build_status(self):
        bar = Gtk.Box(spacing=12, css_classes=["status-bar"])
        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=3, css_classes=["dim-label"])
        self.status_right = Gtk.Label(xalign=1, css_classes=["dim-label"])
        bar.append(self.status)
        bar.append(self.status_right)
        return bar

    # ------------------------------------------------------------ Tabelle
    def _build_table(self):
        self.list_store = Gio.ListStore(item_type=NetItem)
        self.filter = Gtk.CustomFilter.new(self._filter_func)
        self.filter_model = Gtk.FilterListModel(model=self.list_store, filter=self.filter)
        self.view = Gtk.ColumnView(reorderable=True, show_column_separators=False, css_classes=["net-table"])
        self.sort_model = Gtk.SortListModel(model=self.filter_model, sorter=self.view.get_sorter())
        self.selection = Gtk.SingleSelection(model=self.sort_model, autoselect=False, can_unselect=True)
        self.selection.connect("notify::selected-item", self._on_selected)
        self.view.set_model(self.selection)
        self.view.connect("activate", lambda *_: self.activate_action("win.hunt", None))
        self.sorters = []
        self.col_defaults = []          # (Spalten-ID, Standardbreite) in der ursprünglichen Reihenfolge
        self._col_timer = 0
        saved_widths = (self.settings.get("columns") or {}).get("widths") or {}

        def add(title, setup, bind, key, expand=False, width=-1):
            f = Gtk.SignalListItemFactory()
            f.connect("setup", lambda _f, li: li.set_child(setup()))

            def do_bind(_f, li):
                item = li.get_item()
                child = li.get_child()
                child._upd = lambda *_: bind(child, item.rec, item.rec.age() > STALE)
                child._hid = item.connect("notify::rev", child._upd)
                child._item = item
                child._upd()

            def do_unbind(_f, li):
                child = li.get_child()
                if getattr(child, "_item", None) is not None:
                    child._item.disconnect(child._hid)
                    child._item = None

            f.connect("bind", do_bind)
            f.connect("unbind", do_unbind)
            cid = title or "Farbe"
            col = Gtk.ColumnViewColumn(title=title, factory=f, expand=expand, resizable=True, id=cid)
            self.col_defaults.append((cid, width))
            saved = saved_widths.get(cid)
            if isinstance(saved, int) and saved > 0:
                width = saved
            if width > 0:
                col.set_fixed_width(width)
            col.connect("notify::fixed-width", lambda *_: self._save_columns_later())
            if key:
                sorter = Gtk.CustomSorter.new(lambda a, b, _d: _ord(key(a.rec), key(b.rec)), None)
                col.set_sorter(sorter)
                self.sorters.append(sorter)
            self.view.append_column(col)
            return col

        def label(css=(), xalign=0.0):
            return lambda: Gtk.Label(xalign=xalign, ellipsize=3, css_classes=list(css))

        def set_label(lbl, s, dim):
            lbl.set_label(s)
            if dim:
                lbl.add_css_class("cell-dim")
            else:
                lbl.remove_css_class("cell-dim")

        # Farbe + verbunden
        def dot_setup():
            b = Gtk.Box(spacing=4)
            b.dot = ColorDot()
            b.icon = Gtk.Image(icon_name="network-wireless-connected-symbolic", css_classes=["connected-icon"],
                               tooltip_text="Verbunden")
            b.append(b.dot)
            b.append(b.icon)
            return b

        def dot_bind(b, rec, dim):
            b.dot.set(rec.color, dim)
            b.icon.set_visible(rec.net.in_use)

        add("", dot_setup, dot_bind, lambda r: (not r.net.in_use, r.color), width=46)

        def ssid_bind(lbl, rec, dim):
            set_label(lbl, rec.net.name, dim)
            lbl.set_tooltip_text(rec.net.name)
            (lbl.add_css_class if rec.net.hidden else lbl.remove_css_class)("cell-hidden")

        add("Name (SSID)", label(("cell-ssid",)), ssid_bind, lambda r: (r.net.hidden, r.net.name.lower()), expand=True, width=200)
        add("BSSID", label(("cell-mono",)), lambda l, r, d: set_label(l, r.net.bssid.upper(), d),
            lambda r: r.net.bssid, width=142)
        add("Hersteller", label(), lambda l, r, d: (set_label(l, r.net.vendor or "–", d), l.set_tooltip_text(r.net.vendor or None)),
            lambda r: r.net.vendor.lower(), width=124)
        add("Band", label(("cell-num",)), lambda l, r, d: set_label(l, _band_text(r.net), d),
            lambda r: (r.net.freq, r.net.channel), width=72)
        add("Kanal", label(("cell-num",), 1.0), lambda l, r, d: set_label(l, str(r.net.channel or "–"), d),
            lambda r: (r.net.band, r.net.channel), width=58)
        add("Breite", label(("cell-num",), 1.0), lambda l, r, d: set_label(l, f"{r.net.width} MHz", d),
            lambda r: r.net.width, width=82)

        def sig_setup():
            b = Gtk.Box(spacing=8)
            b.bar = SignalBar()
            b.lbl = Gtk.Label(xalign=1, width_chars=8, css_classes=["cell-num"])
            b.append(b.bar)
            b.append(b.lbl)
            return b

        def sig_bind(b, rec, dim):
            b.bar.set(rec.net.signal, dim)
            set_label(b.lbl, _dbm(rec.net.signal), dim)
            b.set_tooltip_text(f"{wifi.quality_text(rec.net.signal)} · etwa {wifi.dbm_to_percent(rec.net.signal)} %"
                               + (" (aus NetworkManager umgerechnet)" if rec.net.signal_estimated else ""))

        self.signal_col = add("Signal", sig_setup, sig_bind, lambda r: (r.age() <= STALE, r.net.signal), width=150)

        def sec_bind(lbl, rec, dim):
            set_label(lbl, rec.net.security or "–", dim)
            (lbl.add_css_class if rec.net.low_security else lbl.remove_css_class)("sec-bad")
            lbl.set_tooltip_text(" · ".join(x for x in (rec.net.auth, rec.net.ciphers) if x) or None)

        add("Sicherheit", label(), sec_bind, lambda r: r.net.security, width=162)
        add("Standard", label(), lambda l, r, d: set_label(l, r.net.standard or "–", d), lambda r: r.net.standard, width=88)
        add("Geräte", label(("cell-num",), 1.0),
            lambda l, r, d: set_label(l, "–" if r.net.stations is None else str(r.net.stations), d),
            lambda r: -1 if r.net.stations is None else r.net.stations, width=68)
        add("Zuletzt", label(("cell-num",)), lambda l, r, d: set_label(l, _ago(r.age()), d),
            lambda r: r.last_seen, width=90)
        add("Zuerst", label(("cell-num",)), lambda l, r, d: set_label(l, _clock(r.first_seen), d),
            lambda r: r.first_seen, width=82)

        self._restore_column_order()
        self.view.get_columns().connect("items-changed", lambda *_: self._save_columns_later())
        self.view.sort_by_column(self.signal_col, Gtk.SortType.DESCENDING)
        sc = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sc.set_child(self.view)
        sc.set_size_request(520, -1)
        return sc

    # ------------------------------------------------------------ Spaltenbreiten und -reihenfolge merken
    def _columns(self):
        cols = self.view.get_columns()
        return [cols.get_item(i) for i in range(cols.get_n_items())]

    def _restore_column_order(self):
        order = (self.settings.get("columns") or {}).get("order") or []
        by_id = {c.get_id(): c for c in self._columns()}
        pos = 0
        for cid in order:
            col = by_id.get(cid)
            if col is not None:
                self.view.insert_column(pos, col)     # verschiebt die vorhandene Spalte
                pos += 1

    def _save_columns_later(self):
        if self._col_timer:
            GLib.source_remove(self._col_timer)
        self._col_timer = GLib.timeout_add(600, self._save_columns)

    def _save_columns(self):
        self._col_timer = 0
        cols = self._columns()
        self.settings.set("columns", {
            "widths": {c.get_id(): c.get_fixed_width() for c in cols if c.get_fixed_width() > 0},
            "order": [c.get_id() for c in cols],
        })
        return False

    def _reset_columns(self):
        by_id = {c.get_id(): c for c in self._columns()}
        for pos, (cid, width) in enumerate(self.col_defaults):
            col = by_id[cid]
            self.view.insert_column(pos, col)
            col.set_fixed_width(width)
        self.settings.set("columns", {})
        if self._col_timer:
            GLib.source_remove(self._col_timer)
            self._col_timer = 0
        self.toasts.add_toast(Adw.Toast(title="Spalten zurückgesetzt", timeout=2))

    def _filter_func(self, item):
        n = item.rec.net
        bands = [k for k, b in self.band_btns.items() if b.get_active()]
        if n.band and n.band not in bands:
            return False
        q = self.search.get_text().strip().lower()
        if not q:
            return True
        hay = " ".join((n.name, n.bssid, n.vendor, n.wps_device, n.security, str(n.channel), n.standard)).lower()
        return all(part in hay for part in q.split())

    def _refilter(self):
        self.filter.changed(Gtk.FilterChange.DIFFERENT)
        self._redraw_charts()
        self._update_status()

    def _resort(self):
        for s in self.sorters:
            s.changed(Gtk.SorterChange.DIFFERENT)

    def _visible_records(self):
        return [self.filter_model.get_item(i).rec for i in range(self.filter_model.get_n_items())]

    def _chart_source(self):
        return self._visible_records(), self.selected

    def _chart_source_current(self):
        return [r for r in self._visible_records() if r.age() <= STALE], self.selected

    # ------------------------------------------------------------ Details
    DETAIL_GROUPS = (
        ("Funk", (("band", "Band"), ("channel", "Kanal"), ("freq", "Frequenz"), ("width", "Kanalbreite"),
                  ("standard", "Standard"), ("rate", "Max. Datenrate"), ("country", "Land"))),
        ("Signal", (("sig_now", "Aktuell"), ("sig_min", "Minimum"), ("sig_max", "Maximum"), ("sig_avg", "Durchschnitt"),
                    ("count", "Messungen"))),
        ("Sicherheit", (("security", "Verfahren"), ("auth", "Anmeldung"), ("ciphers", "Verschlüsselung"),
                        ("pmf", "Geschützte Management-Frames"), ("wps", "WPS"))),
        ("Gerät", (("vendor", "Hersteller (MAC)"), ("wps_device", "Gerätename (WPS)"), ("mode", "Modus"),
                   ("stations", "Verbundene Geräte"), ("utilization", "Kanalauslastung"), ("beacon", "Beacon-Intervall"))),
        ("Beobachtung", (("first", "Zuerst gesehen"), ("last", "Zuletzt gesehen"), ("source", "Quelle"))),
    )

    def _build_details(self):
        self.detail_stack = Gtk.Stack(css_classes=["detail-pane"])
        self.detail_stack.set_size_request(340, -1)
        self.detail_stack.add_named(Adw.StatusPage(icon_name="network-wireless-signal-good-symbolic",
                                                   title="Kein Netz ausgewählt",
                                                   description="Wähle links ein Netz aus, um alle Details zu sehen. "
                                                               "Doppelklick startet „Verfolgen“."), "empty")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, css_classes=["detail-box"])
        head = Gtk.Box(spacing=10)
        self.d_dot = ColorDot(16)
        head.append(self.d_dot)
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.d_title = Gtk.Label(xalign=0, wrap=True, selectable=True, css_classes=["detail-title"])
        self.d_sub = Gtk.Label(xalign=0, selectable=True, css_classes=["dim-label", "cell-mono"])
        tbox.append(self.d_title)
        tbox.append(self.d_sub)
        head.append(tbox)
        box.append(head)
        sig = Gtk.Box(spacing=12)
        self.d_signal = Gtk.Label(xalign=0, css_classes=["detail-signal"])
        self.d_quality = Gtk.Label(xalign=0, valign=Gtk.Align.CENTER, hexpand=True, css_classes=["dim-label"])
        sig.append(self.d_signal)
        sig.append(self.d_quality)
        box.append(sig)
        btns = Gtk.Box(spacing=8)
        hb = Gtk.Button(label="Verfolgen", action_name="win.hunt", css_classes=["suggested-action", "pill"])
        cb = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text="BSSID kopieren", css_classes=["circular"])
        cb.connect("clicked", lambda *_: self._copy_bssid())
        btns.append(hb)
        btns.append(cb)
        box.append(btns)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card", "chart-card"])
        self.d_chart = HistoryChart(self._chart_source, lambda: int(self.settings.get("history")), height=140,
                                    only="", labels=False)
        card.append(self.d_chart)
        box.append(card)
        self.d_rows = {}
        for title, rows in self.DETAIL_GROUPS:
            g = Adw.PreferencesGroup(title=title)
            for key, label in rows:
                row = Adw.ActionRow(title=label)
                val = Gtk.Label(xalign=1, wrap=True, selectable=True, max_width_chars=30, justify=Gtk.Justification.RIGHT,
                                natural_wrap_mode=Gtk.NaturalWrapMode.NONE)
                row.add_suffix(val)
                g.add(row)
                self.d_rows[key] = (row, val)
            box.append(g)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        sc.set_child(box)
        self.detail_stack.add_named(sc, "details")
        return self.detail_stack

    def _update_details(self):
        rec = self.store.records.get(self.selected) if self.selected else None
        if rec is None:
            self.detail_stack.set_visible_child_name("empty")
            return
        self.detail_stack.set_visible_child_name("details")
        n = rec.net
        self.d_dot.set(rec.color)
        self.d_title.set_label(n.name + ("  · verbunden" if n.in_use else ""))
        self.d_sub.set_label(n.bssid.upper())
        self.d_signal.set_label(_dbm(n.signal, n.signal_estimated))
        stale = rec.age() > STALE
        self.d_quality.set_label("nicht mehr in Reichweite" if stale else
                                 f"{wifi.quality_text(n.signal)}\netwa {wifi.dbm_to_percent(n.signal)} %")
        width = f"{n.width} MHz"
        if n.width > 20 and n.center:
            width += f" (Mitte {n.center} MHz, Kanal {wifi.freq_to_channel(n.center)})"
        dfs = n.band == "5" and wifi.DFS_5GHZ[0] <= n.freq <= wifi.DFS_5GHZ[1]
        vals = {
            "band": _band_text(n), "channel": f"{n.channel}" + (" · DFS" if dfs else ""),
            "freq": f"{n.freq} MHz", "width": width, "standard": n.standard, "rate": n.rate, "country": n.country,
            "sig_now": _dbm(n.signal, n.signal_estimated), "sig_min": _dbm(rec.min), "sig_max": _dbm(rec.max),
            "sig_avg": _dbm(rec.avg), "count": str(rec.count),
            "security": n.security, "auth": n.auth, "ciphers": n.ciphers, "pmf": n.pmf,
            "wps": "eingeschaltet" if n.wps else "",
            "vendor": n.vendor, "wps_device": n.wps_device, "mode": n.mode,
            "stations": "" if n.stations is None else str(n.stations),
            "utilization": "" if n.utilization is None else f"{n.utilization} %",
            "beacon": "" if n.beacon is None else f"{n.beacon} TU (≈ {n.beacon * 1.024:.0f} ms)",
            "first": _clock(rec.first_seen), "last": f"{_clock(rec.last_seen)} ({_ago(rec.age())})",
            "source": " + ".join(n.sources),
        }
        for key, (row, lbl) in self.d_rows.items():
            v = vals.get(key) or ""
            row.set_visible(bool(v))
            lbl.set_label(v)
        sec_lbl = self.d_rows["security"][1]
        (sec_lbl.add_css_class if n.low_security else sec_lbl.remove_css_class)("sec-bad")
        self.d_chart.only = n.bssid
        self.d_chart.queue_draw()

    def _on_selected(self, *_):
        item = self.selection.get_selected_item()
        self.selected = item.rec.net.bssid if item else None
        self._update_details()
        self._redraw_charts()

    def select_bssid(self, bssid):
        for i in range(self.sort_model.get_n_items()):
            if self.sort_model.get_item(i).rec.net.bssid == bssid:
                self.selection.set_selected(i)
                try:
                    self.view.scroll_to(i, None, Gtk.ListScrollFlags.NONE, None)
                except (AttributeError, TypeError):
                    pass
                return

    def _copy_bssid(self):
        if self.selected:
            self.get_clipboard().set(self.selected.upper())
            self.toasts.add_toast(Adw.Toast(title="BSSID kopiert", timeout=2))

    # ------------------------------------------------------------ Scannen
    @property
    def iface(self):
        if not self.ifaces:
            return ""
        names = [i[0] for i in self.ifaces]
        if hasattr(self, "iface_dd"):
            return names[self.iface_dd.get_selected()]
        cur = self.settings.get("iface")
        return cur if cur in names else names[0]

    def _scan(self, rescan=True):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        if not self.ifaces:
            return
        if self.scanner.scan(self.iface, rescan=rescan and not self.root.running):
            self.spinner.start()

    def _schedule(self, delay=None):
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = 0
        if self.paused or not self.ifaces:
            return
        if delay is None:
            delay = 2 if self.root.running else int(self.settings.get("interval"))

        def fire():
            self._timer = 0
            self._scan()
            return False

        self._timer = GLib.timeout_add(int(delay * 1000), fire)

    def _on_result(self, res):
        self.spinner.stop()
        self.last_result = res
        if res.error and not res.nets:
            if res.error != self._error_shown:
                self._error_shown = res.error
                self.toasts.add_toast(Adw.Toast(title=f"Scan fehlgeschlagen: {res.error}", timeout=6))
        else:
            self._error_shown = ""
        new, _changed = self.store.update(res)
        for b in new:
            item = NetItem(self.store.records[b])
            self.items[b] = item
            self.list_store.append(item)
        for item in self.items.values():
            item.rev += 1
        self._resort()
        self.filter.changed(Gtk.FilterChange.DIFFERENT)
        if self.store.records:
            self.net_stack.set_visible_child_name("table")
        elif res.error:
            self.net_stack.set_visible_child_name("waiting")
        self._update_details()
        self._update_tips()
        self._redraw_charts()
        self._update_status()
        if self.hunt:
            self.hunt.refresh()
        first = res.source and len(self.store.records) == len(new) and new
        self._schedule(0.3 if first else None)

    def _update_status(self):
        total = len(self.store.records)
        now = time.time()
        active = sum(1 for r in self.store.records.values() if r.age(now) <= STALE)
        shown = self.filter_model.get_n_items()
        parts = [f"{active} Netze in Reichweite"]
        if total > active:
            parts.append(f"{total} gesehen")
        if shown != total:
            parts.append(f"{shown} angezeigt")
        res = self.last_result
        if res and res.source:
            parts.append(f"Quelle: {res.source}")
        if self.ifaces:
            parts.append(self.iface)
        if res and res.source and "iw" not in res.source and "Demo" not in res.source:
            parts.append("ohne iw nur geschätzte dBm")
        self.status.set_label(" · ".join(parts))
        right = []
        if self.root.running:
            right.append("Schnellscan aktiv")
        if self.paused:
            right.append("angehalten")
        if res:
            right.append(f"letzter Scan {_clock(res.time)}")
        self.status_right.set_label(" · ".join(right))

    def _tick(self):
        page = self.view_stack.get_visible_child_name()
        if page == "history":
            self.history.queue_draw()
        if self.selected:
            self.d_chart.queue_draw()
        if self.hunt:
            self.hunt.tick()
        return True

    def _redraw_charts(self):
        page = self.view_stack.get_visible_child_name()
        if page == "channels":
            for _card, chart in self.spectra.values():
                chart.queue_draw()
        elif page == "history":
            self.history.queue_draw()

    def _redraw_all(self):
        for _card, chart in self.spectra.values():
            chart.queue_draw()
        self.history.queue_draw()
        self.d_chart.queue_draw()
        self.d_dot.queue_draw()
        for item in self.items.values():
            item.rev += 1
        if self.hunt:
            self.hunt.redraw()

    def _update_history_title(self):
        self.history_title.set_label(f"Signalstärke der letzten {self.settings.get('history')} Minuten")

    # ------------------------------------------------------------ Kanalempfehlung
    def _update_tips(self):
        now = time.time()
        recs = [r for r in self.store.records.values() if r.age(now) <= STALE]
        own = next((r for r in recs if r.net.in_use), None)
        own_ssid = own.net.ssid if own and own.net.ssid else None
        own_dev = own.net.bssid[:14] if own else None     # weitere Netze desselben Routers (z. B. Gäste-WLAN)
        others = [r.net for r in recs if not r.net.in_use and not (own_ssid and r.net.ssid == own_ssid)
                  and not (own_dev and r.net.bssid[:14] == own_dev)]

        def load(a, b):
            total, count, strongest = 0.0, 0, None
            for n in others:
                na, nb = n.span()
                ov = min(b, nb) - max(a, na)
                if ov <= 0:
                    continue
                total += (ov / (b - a)) * 10 ** (n.signal / 10)
                count += 1
                strongest = n.signal if strongest is None else max(strongest, n.signal)
            return (10 * math.log10(total) if total > 0 else -200), count, strongest

        def overl(count, strongest):
            if not count:
                return "keine fremden Netze überlappen"
            return f"{count} fremde{'s' if count == 1 else ''} Netz{'e' if count != 1 else ''}, stärkstes {_dbm(strongest)}"

        # 2,4 GHz: die drei überlappungsfreien Kanäle
        scores = []
        for ch in (1, 6, 11):
            f = wifi.channel_to_freq(ch, "2.4")
            scores.append((load(f - 10, f + 10), ch))
        best = min(scores, key=lambda s: s[0][0])
        big, sub = self.tip_cards["2.4"]
        big.set_label(f"Kanal {best[1]}")
        sub.set_label("am wenigsten gestört: " + overl(*best[0][1:]) + "\n" + " · ".join(f"Kanal {ch}: {c} Netz{'e' if c != 1 else ''}"
                                                               for (_, c, _s), ch in scores))
        # 5 GHz: 80-MHz-Blöcke (in Deutschland 36–144)
        blocks = ((36, False), (52, True), (100, True), (116, True), (132, True))
        res = []
        for start, dfs in blocks:
            a = wifi.channel_to_freq(start, "5") - 10
            res.append((load(a, a + 80), start, dfs))
        best = min(res, key=lambda r: r[0][0])
        free_nodfs = [r for r in res if not r[2]]
        if best[2] and free_nodfs and free_nodfs[0][0][0] <= best[0][0] + 3:
            best = free_nodfs[0]
        big, sub = self.tip_cards["5"]
        big.set_label(f"Kanal {best[1]}–{best[1] + 12}")
        sub.set_label(f"80 MHz{' · DFS' if best[2] else ' · ohne DFS'} · {overl(*best[0][1:])}")
        # Eigenes Netz
        big, sub = self.tip_cards["own"]
        if own:
            n = own.net
            a, b = n.span()
            _, cnt, strongest = load(a, b)
            big.set_label(f"Kanal {n.channel} · {_band_text(n)}")
            sub.set_label(f"{n.name}, {_dbm(n.signal, n.signal_estimated)}, {n.width} MHz\n{overl(cnt, strongest)}")
        else:
            big.set_label("nicht verbunden")
            sub.set_label("Mit einem WLAN verbunden? Dann erscheint hier, wie stark dein Kanal belegt ist.")

    # ------------------------------------------------------------ Aktionen
    def _actions(self):
        def add(name, cb, param=None, accels=()):
            act = Gio.SimpleAction.new(name, GLib.VariantType.new(param) if param else None)
            act.connect("activate", cb)
            self.add_action(act)
            if accels:
                self.app.set_accels_for_action(f"win.{name}", list(accels))
            return act

        add("scan", lambda *_: self._scan(), accels=("<Control>r", "F5"))
        add("pause", lambda *_: self.pause_btn.set_active(not self.pause_btn.get_active()), accels=("<Control>p",))
        add("clear", lambda *_: self._clear(), accels=("<Control>l",))
        add("reset-columns", lambda *_: self._reset_columns())
        add("search", lambda *_: self.search.grab_focus(), accels=("<Control>f",))
        self.hunt_action = add("hunt", lambda *_: self._open_hunt(), accels=("<Control>t",))
        add("export", lambda _a, v: self._export(v.get_string()), "s")
        self.app.set_accels_for_action("win.export::csv", ["<Control>e"])
        add("about", lambda *_: self._show_about())
        add("shortcuts", lambda *_: self._show_shortcuts(), accels=("<Control>question",))
        for i, name in enumerate(("networks", "channels", "history"), 1):
            add(f"page-{name}", lambda *_a, n=name: self.view_stack.set_visible_child_name(n), accels=(f"<Control>{i}",))

        fast = Gio.SimpleAction.new_stateful("fast", None, GLib.Variant("b", False))
        fast.connect("change-state", self._on_fast)
        fast.set_enabled(scanner.RootTrigger.available() and bool(self.ifaces))
        self.add_action(fast)
        self.fast_action = fast
        for name, key in (("interval", "interval"), ("history", "history")):
            act = Gio.SimpleAction.new_stateful(name, GLib.VariantType.new("s"), GLib.Variant("s", str(self.settings.get(key))))
            act.connect("change-state", self._on_setting, key)
            self.add_action(act)

    def _on_setting(self, action, value, key):
        action.set_state(value)
        self.settings.set(key, int(value.get_string()))
        if key == "interval":
            self._schedule()
        else:
            self._update_history_title()
            self._redraw_all()

    def _on_pause(self, btn):
        self.paused = btn.get_active()
        btn.set_icon_name("media-playback-start-symbolic" if self.paused else "media-playback-pause-symbolic")
        btn.set_tooltip_text("Scannen fortsetzen (Strg+P)" if self.paused else "Scannen anhalten (Strg+P)")
        if self.paused:
            if self._timer:
                GLib.source_remove(self._timer)
                self._timer = 0
        else:
            self._scan()
        self._update_status()

    def _on_band(self, _btn):
        self.settings.set("bands", [k for k, b in self.band_btns.items() if b.get_active()])
        self._refilter()

    def _on_iface(self, *_):
        self.settings.set("iface", self.iface)
        if self.root.running:
            self.root.stop()
            self.fast_action.set_state(GLib.Variant("b", False))
        self._clear()

    def _on_fast(self, action, value):
        on = value.get_boolean()
        action.set_state(GLib.Variant("b", on))
        if on:
            self.root.start(self.iface, 2)
            self.toasts.add_toast(Adw.Toast(title="Schnellscan: einmal mit deinem Passwort freigeben", timeout=4))
        else:
            self.root.stop()
        self._schedule(0.5)
        self._update_status()

    def _on_root_stopped(self, msg):
        self.fast_action.set_state(GLib.Variant("b", False))
        self.toasts.add_toast(Adw.Toast(title=msg, timeout=4))
        self._update_status()
        self._schedule()
        return False

    def _clear(self):
        self.store.clear()
        self.items.clear()
        self.list_store.remove_all()
        self.selected = None
        self._update_details()
        self._redraw_charts()
        self._scan(rescan=False)

    def _open_hunt(self):
        if not self.selected:
            self.toasts.add_toast(Adw.Toast(title="Erst ein Netz in der Liste auswählen", timeout=3))
            return
        if self.hunt:
            self.hunt.close()
        self.hunt = HuntDialog(self, self.selected)
        self.hunt.connect("closed", lambda *_: setattr(self, "hunt", None))
        self.hunt.present(self)

    # ------------------------------------------------------------ Export
    def _export(self, fmt):
        if not self.store.records:
            self.toasts.add_toast(Adw.Toast(title="Noch keine Netze zum Speichern", timeout=3))
            return
        dlg = Gtk.FileDialog(title="Scan speichern", initial_name=f"wlan-scan-{datetime.now():%Y-%m-%d-%H%M}.{fmt}")
        dlg.save(self, None, self._export_done, fmt)

    def _export_done(self, dlg, result, fmt):
        try:
            gfile = dlg.save_finish(result)
        except GLib.Error:
            return
        path = gfile.get_path()
        recs = sorted(self.store.records.values(), key=lambda r: -r.net.signal)
        try:
            if fmt == "json":
                data = {"app": f"{APP_NAME} {VERSION}", "time": datetime.now().isoformat(timespec="seconds"),
                        "interface": self.iface, "networks": [r.to_dict() for r in recs]}
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False, indent=2)
            else:
                write_csv(path, recs)
        except OSError as exc:
            self.toasts.add_toast(Adw.Toast(title=f"Speichern fehlgeschlagen: {exc.strerror}", timeout=5))
            return
        self.toasts.add_toast(Adw.Toast(title=f"{len(recs)} Netze gespeichert", timeout=3))

    # ------------------------------------------------------------ Dialoge
    def _show_about(self):
        about = Adw.AboutDialog(
            application_name=APP_NAME, application_icon=APP_ID, version=VERSION,
            developer_name="Andreas Rohr", license_type=Gtk.License.GPL_3_0,
            comments=GLib.markup_escape_text(ABOUT_DETAILS),   # wird als Markup gelesen („&“!)
        )
        about.add_link("Quellcode auf GitHub", REPO_URL)
        about.add_link("Vorbild: Sparrow-wifi", "https://github.com/ghostop14/sparrow-wifi")
        about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])
        about.present(self)

    def _show_shortcuts(self):
        dlg = Adw.Dialog(title="Tastenkürzel", content_width=420)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup()
        for keys, what in (("Strg+R / F5", "Jetzt scannen"), ("Strg+P", "Scannen anhalten / fortsetzen"),
                           ("Strg+F", "Suchen"), ("Strg+1 / 2 / 3", "Netzwerke / Kanäle / Signalverlauf"),
                           ("Strg+T / Doppelklick", "Ausgewähltes Netz verfolgen"), ("Strg+E", "Als CSV speichern"),
                           ("Strg+L", "Liste leeren"), ("Strg+Q", "Beenden")):
            row = Adw.ActionRow(title=what)
            lbl = Gtk.Label(label=keys)
            lbl.add_css_class("dim-label")
            row.add_suffix(lbl)
            g.add(row)
        page.add(g)
        tv.set_content(page)
        dlg.set_child(tv)
        dlg.present(self)

    def _on_close(self, *_):
        self.root.stop()
        if self._col_timer:
            GLib.source_remove(self._col_timer)
        self._save_columns()
        self.settings.data["paned"] = self.paned.get_position()
        # get_default_size() folgt dem Größenziehen; get_width() wäre ohne Schatten und ließe das Fenster schrumpfen
        if not self.is_maximized():
            w, h = self.get_default_size()
            if w > 0 and h > 0:
                self.settings.data["window"] = [w, h]
        self.settings.set("maximized", self.is_maximized())
        return False

