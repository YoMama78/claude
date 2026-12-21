"""Hauptfenster mit Reitern."""

from datetime import datetime

from gi.repository import Adw, Gio, GLib, GObject, Gtk

from . import config, external, theme
from .dialogs import RawDataDialog, SetupDialog
from .fritzbox import AuthError, FritzBox
from .pages.connection import ConnectionPage
from .pages.devices import DevicesPage
from .pages.docsis import DocsisPage
from .pages.events import EventsPage
from .pages.usage import UsagePage
from .pages.system import SystemPage
from .pages.tools import ToolsPage
from .util import run_async

RATE_INTERVAL = 2  # Sekunden


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, demo=False):
        super().__init__(application=app, title="FritzInfo", default_width=1060, default_height=800)
        self.set_size_request(640, 400)   # acht Reiter in der unteren Leiste brauchen ~624 px
        self.cfg = config.load()
        self.backend = None
        self._rates_busy = False
        self._refresh_timer = None
        self._pending = 0

        # ---------- Reiter
        self.view = Adw.ViewStack(vexpand=True)
        self.p_conn = ConnectionPage()
        self.p_docsis = DocsisPage()
        self.p_lan = DevicesPage("lan")
        self.p_wlan = DevicesPage("wlan")
        self.p_events = EventsPage()
        self.p_usage = UsagePage()
        self.p_system = SystemPage()
        self.p_tools = ToolsPage()
        self.p_tools.get_presets = self._tool_presets
        self.pages = {}
        for name, title, icon, page in (
            ("internet", "Internet", "fritz-internet-symbolic", self.p_conn),
            ("docsis", "DOCSIS", "fritz-docsis-symbolic", self.p_docsis),
            ("lan", "LAN", "fritz-lan-symbolic", self.p_lan),
            ("wlan", "WLAN", "network-wireless-symbolic", self.p_wlan),
            ("events", "Ereignisse", "fritz-events-symbolic", self.p_events),
            ("usage", "Verbrauch", "fritz-usage-symbolic", self.p_usage),
            ("system", "System", "fritz-system-symbolic", self.p_system),
            ("tools", "Tools", "fritz-tools-symbolic", self.p_tools),
        ):
            self.pages[name] = self.view.add_titled_with_icon(page, name, title, icon)
            page.on_retry = self.refresh
        self.p_docsis.on_quality = self._docsis_quality
        self.p_conn.on_external_toggle = self.set_external_enabled
        self.p_conn.on_external_refresh = self.refresh_external
        self.p_conn.external_enabled = bool(self.cfg.get("external_ip"))

        # ---------- Kopfleiste
        header = self.header = Adw.HeaderBar()
        self.plain_title = Adw.WindowTitle(title="FritzInfo")
        # Acht Reiter: eigene Zeile unter der Kopfleiste, damit alle Titel voll lesbar sind
        self.switcher = Adw.ViewSwitcher(stack=self.view, policy=Adw.ViewSwitcherPolicy.WIDE,
                                         hexpand=True)
        self.switcher_row = Gtk.Box(margin_start=6, margin_end=6, margin_bottom=6)
        self.switcher_row.append(self.switcher)
        header.set_title_widget(self.plain_title)
        self.refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic",
                                      tooltip_text="Aktualisieren (F5)", action_name="win.refresh")
        header.pack_start(self.refresh_btn)
        self.busy = Gtk.Spinner(visible=False)
        header.pack_start(self.busy)

        menu = Gio.Menu()
        sec1 = Gio.Menu()
        sec1.append("Verbindung einrichten …", "win.setup")
        sec1.append("Demo-Modus", "win.demo")
        menu.append_section(None, sec1)
        design = Gio.Menu()
        for key, title in theme.THEMES.items():
            design.append(title, f"app.theme::{key}")
        look = Gio.Menu()
        look.append_submenu("Design", design)
        menu.append_section(None, look)
        look.append("Adressen aus Sicht des Internets", "win.external")
        sec2 = Gio.Menu()
        sec2.append("Rohdaten anzeigen (Diagnose)", "win.raw")
        menu.append_section(None, sec2)
        sec3 = Gio.Menu()
        sec3.append("Über FritzInfo", "app.about")
        menu.append_section(None, sec3)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       primary=True, tooltip_text="Hauptmenü"))

        self.switcher_bar = Adw.ViewSwitcherBar(stack=self.view)

        # ---------- Begrüßung (noch nicht verbunden)
        welcome = Adw.StatusPage(
            icon_name="io.github.fritzinfo.FritzInfo", title="FritzInfo",
            description="Verbindungsdaten, DOCSIS-Werte, Heimnetzgeräte, Ereignisse und "
                        "Onlinezähler deiner FRITZ!Box auf einen Blick.")
        btns = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER)
        b1 = Gtk.Button(label="Mit FRITZ!Box verbinden", action_name="win.setup")
        b1.add_css_class("pill")
        b1.add_css_class("suggested-action")
        b2 = Gtk.Button(label="Demo ansehen", action_name="win.demo")
        b2.add_css_class("pill")
        btns.append(b1)
        btns.append(b2)
        welcome.set_child(btns)

        self.main_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.main_stack.add_named(welcome, "welcome")
        self.main_stack.add_named(self.view, "main")
        self.toasts = Adw.ToastOverlay(child=self.main_stack)

        tv = Adw.ToolbarView()
        tv.add_top_bar(header)
        tv.add_top_bar(self.switcher_row)
        tv.set_content(self.toasts)
        tv.add_bottom_bar(self.switcher_bar)
        self.set_content(tv)
        self.connect("close-request", lambda *_: (self.p_tools.shutdown(), False)[1])

        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 900sp"))
        bp.add_setter(self.switcher_bar, "reveal", GObject.Value(bool, True))
        bp.add_setter(self.switcher_row, "visible", GObject.Value(bool, False))
        self.add_breakpoint(bp)

        # ---------- Aktionen
        for name, cb in (("refresh", lambda *_: self.refresh()),
                         ("setup", lambda *_: self.show_setup()),
                         ("demo", lambda *_: self.start_demo()),
                         ("raw", lambda *_: self.show_raw())):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", cb)
            self.add_action(act)
        ext = Gio.SimpleAction.new_stateful("external", None,
                                            GLib.Variant("b", bool(self.cfg.get("external_ip"))))
        ext.connect("change-state", lambda a, v: self.set_external_enabled(v.get_boolean()))
        self.add_action(ext)
        self._ext_busy = False
        self._set_connected_ui(False)

        GLib.timeout_add_seconds(RATE_INTERVAL, self._tick_rates)

        if demo:
            GLib.idle_add(lambda: self.start_demo() and False)
        else:
            GLib.idle_add(self._auto_connect)

    # ---------------------------------------------------------- Verbinden
    def _auto_connect(self):
        host, user = self.cfg.get("host"), self.cfg.get("user")
        pw = config.get_password(host, user) if self.cfg.get("save_password", True) else None
        if not pw:
            if config.CONFIG_FILE.exists():
                self.show_setup()
            return False
        box = FritzBox(host, user, pw)
        self.busy.set_visible(True)
        self.busy.start()
        run_async(box.connect, lambda model: self.use_backend(box, model),
                  lambda err: (self._stop_busy(), self.show_setup(error=err)))
        return False

    def show_setup(self, error=None):
        SetupDialog(self.cfg, self.use_backend, error=error).present(self)

    def start_demo(self):
        from .demo import DemoBox
        box = DemoBox()
        self.use_backend(box, box.connect())

    def _tool_presets(self):
        """Vorschläge für das Ziel im Reiter Tools."""
        out = []
        if self.backend is not None:
            out.append(("FRITZ!Box", getattr(self.backend, "host", "fritz.box")
                        if getattr(self.backend, "host", "demo") != "demo" else "fritz.box"))
        conn = self.p_conn.conn or {}
        for srv in sorted((conn.get("dns") or {}).get("servers") or [], key=lambda x: not x.get("best"))[:2]:
            name = srv.get("operator") or "DNS-Server"
            out.append((f"DNS-Server ({name})", srv["addr"]))
        if conn.get("ipv4"):
            out.append(("Öffentliche IPv4 der Box", conn["ipv4"]))
        out += [("Cloudflare DNS", "1.1.1.1"), ("Quad9 DNS", "9.9.9.9"), ("Beispiel-Domain", "example.org")]
        seen, unique = set(), []
        for title, target in out:   # jedes Ziel nur einmal
            if target.lower() not in seen:
                seen.add(target.lower())
                unique.append((title, target))
        return unique

    def use_backend(self, backend, model):
        self._stop_busy()
        self.backend = backend
        from .demo import DemoBox
        self.p_tools.demo = isinstance(backend, DemoBox)
        for p in (self.p_conn, self.p_docsis, self.p_lan, self.p_wlan, self.p_events, self.p_usage,
                  self.p_system):
            p.reset()
        self.p_conn.external = None
        self.p_conn.graph.rx.clear()
        self.p_conn.graph.tx.clear()
        self._set_connected_ui(True)
        self.main_stack.set_visible_child_name("main")
        self.set_title(f"FritzInfo – {model}")
        self.plain_title.set_subtitle(model)
        self.show_toast(f"Verbunden mit {model}", seconds=5)
        self.refresh()
        self._schedule_refresh()

    def show_toast(self, text, seconds=5):
        """Meldung, die nach `seconds` sicher verschwindet. libadwaita hält den eigenen
        Countdown an, solange das Fenster nicht aktiv ist – daher selbst ausblenden."""
        toast = Adw.Toast(title=GLib.markup_escape_text(text), timeout=0)
        self.toasts.add_toast(toast)
        GLib.timeout_add_seconds(seconds, lambda: (toast.dismiss(), False)[1])
        return toast

    def _set_connected_ui(self, on):
        self.switcher_row.set_visible(on)
        self.switcher_bar.set_visible(on)
        if not on:
            self.plain_title.set_subtitle("")
        for name in ("refresh", "raw"):
            self.lookup_action(name).set_enabled(on)

    # ------------------------------------------------ Aus Sicht des Internets
    def set_external_enabled(self, on):
        on = bool(on)
        act = self.lookup_action("external")
        if act.get_state().get_boolean() != on:
            act.set_state(GLib.Variant("b", on))
        if bool(self.cfg.get("external_ip")) != on:
            self.cfg["external_ip"] = on
            config.save_setting("external_ip", on)
        if self.p_conn.external_enabled != on:
            self.p_conn.set_external_enabled(on)
        if on:
            self.refresh_external()

    def refresh_external(self):
        if not self.cfg.get("external_ip") or self._ext_busy or not self.backend:
            return
        self._ext_busy = True
        fetch = getattr(self.backend, "get_external", None) or external.fetch
        backend = self.backend

        def done(res):
            self._ext_busy = False
            if backend is self.backend and self.cfg.get("external_ip"):
                self.p_conn.set_external(res)

        def fail(err):
            self._ext_busy = False
            if backend is self.backend:
                self.p_conn.set_external({"time": datetime.now(),
                                          "errors": {"ipv4": str(err), "ipv6": str(err)}})

        run_async(fetch, done, fail)

    def _schedule_refresh(self):
        if self._refresh_timer:
            GLib.source_remove(self._refresh_timer)
            self._refresh_timer = None
        interval = int(self.cfg.get("interval") or 0)
        from .demo import DemoBox
        if interval > 0 and not isinstance(self.backend, DemoBox):
            self._refresh_timer = GLib.timeout_add_seconds(interval, self._auto_refresh)

    def _auto_refresh(self):
        if self.backend and self._pending == 0:
            self.refresh()
        return True

    # ------------------------------------------------------- Aktualisieren
    def refresh(self):
        b = self.backend
        if not b or self._pending:
            return
        jobs = [
            (b.get_connection, [self.p_conn.update], [self.p_conn]),
            (b.get_docsis, [self.p_docsis.update, self.p_conn.set_docsis], [self.p_docsis]),
            (b.get_hosts, [self.p_lan.update, self.p_wlan.update], [self.p_lan, self.p_wlan]),
            (b.get_events, [self.p_events.update], [self.p_events]),
            (b.get_usage, [self.p_usage.update], [self.p_usage]),
            (b.get_system, [self.p_system.update], [self.p_system]),
        ]
        self._pending = len(jobs)
        self.refresh_external()
        self.busy.set_visible(True)
        self.busy.start()
        self.refresh_btn.set_sensitive(False)
        for fn, oks, pages in jobs:
            for p in pages:
                p.set_loading()
            run_async(fn, self._ok(b, oks), self._fail(b, pages))

    def _ok(self, backend, callbacks):
        def cb(result):
            if backend is self.backend:
                for c in callbacks:
                    try:
                        c(result)
                    except Exception as e:  # noqa: BLE001 – Darstellungsfehler nicht verschlucken
                        import traceback
                        traceback.print_exc()
                        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(
                            f"Anzeigefehler: {e}")))
            self._job_done()
        return cb

    def _fail(self, backend, pages):
        def cb(err):
            if backend is self.backend:
                for p in pages:
                    p.show_error(err)
                if isinstance(err, AuthError) and pages[0] is self.p_conn:
                    self.show_setup(error=err)
            self._job_done()
        return cb

    def _job_done(self):
        self._pending = max(self._pending - 1, 0)
        if self._pending == 0:
            self._stop_busy()
            self.refresh_btn.set_sensitive(True)

    def _stop_busy(self):
        self.busy.stop()
        self.busy.set_visible(False)

    def _tick_rates(self):
        b = self.backend
        if b and not self._rates_busy and self.get_visible():
            self._rates_busy = True

            def ok(r):
                self._rates_busy = False
                if b is self.backend:
                    self.p_conn.push_rates(r)
                    self.p_usage.push_rates(r)

            def fail(_err):
                self._rates_busy = False

            run_async(b.get_rates, ok, fail)
        return True

    def _docsis_quality(self, q):
        self.pages["docsis"].set_needs_attention(q == "error")

    def show_raw(self):
        if self.backend:
            RawDataDialog(self.backend.raw).present(self)
